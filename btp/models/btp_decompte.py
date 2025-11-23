# -*- coding: utf-8 -*-

'''
Created on 14 Juin. 2018

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import logging
from odoo.exceptions import *
from odoo.tools import email_re, email_split, email_escape_char, float_is_zero, float_compare, \
    pycompat, date_utils
import json
import logging
import qrcode
import base64
from io import BytesIO
from odoo.addons import decimal_precision as dp
from . import integerToWord
import xlrd
import xlwt

_logger = logging.getLogger(__name__)

# mapping invoice type to journal type
TYPE2JOURNAL = {
    'out_invoice': 'sale',
    'in_invoice': 'purchase',
    'out_refund': 'sale',
    'in_refund': 'purchase',
}

# mapping invoice type to refund type
TYPE2REFUND = {
    'out_invoice': 'out_refund',  # Customer Invoice
    'in_invoice': 'in_refund',  # Vendor Bill
    'out_refund': 'out_invoice',  # Customer Credit Note
    'in_refund': 'in_invoice',  # Vendor Credit Note
}


class DecompteInvoice(models.Model):
    """ """

    _name = "decompte.invoice"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Decompte facture"

    @api.depends(
        'state', 'currency_id', 'decompte_invoice_line_ids.price_subtotal',
        'move_id.line_ids.amount_residual',
        'move_id.line_ids.currency_id')
    def _compute_residual(self):
        for rec in self:
            residual = 0.0
            residual_company_signed = 0.0
            sign = rec.type in ['in_refund', 'out_refund'] and -1 or 1
            for line in self.sudo().move_id.line_ids:
                if line.account_id == rec.account_id:
                    residual_company_signed += line.amount_residual
                    if line.currency_id == rec.currency_id:
                        residual += line.amount_residual_currency if line.currency_id else line.amount_residual
                    else:
                        from_currency = line.currency_id or line.company_id.currency_id
                        residual += from_currency._convert(line.amount_residual, rec.currency_id, line.company_id,
                                                           line.date or fields.Date.today())
            rec.residual_company_signed = abs(residual_company_signed) * sign
            rec.residual_signed = abs(residual) * sign
            rec.residual = abs(residual)
            digits_rounding_precision = rec.currency_id.rounding
            if float_is_zero(rec.residual, precision_rounding=digits_rounding_precision):
                rec.reconciled = True
            else:
                rec.reconciled = False

    @api.depends('decompte_invoice_line_ids.price_subtotal', 'decompte_invoice_line_ids.advance_actual_amount',
                 'currency_id', 'company_id', 'date_decompte',
                 'type')  # 'tax_line_ids.amount', 'tax_line_ids.amount_rounding'
    def _compute_amount(self):
        for rec in self:
            round_curr = rec.currency_id.round
            rec.amount_untaxed = sum(line.price_subtotal for line in rec.decompte_invoice_line_ids)

            rec.amount_advance_actual = sum(line.advance_actual_amount for line in rec.decompte_invoice_line_ids if
                                            line.advance_actual_amount >= 0)

            rec.amount_tax = sum(round_curr(line.amount * rec.amount_advance_actual / 100) for line in
                                 rec.decompte_invoice_line_ids.decompte_invoice_line_tax_ids)
            rec.amount_total = rec.amount_untaxed + rec.amount_tax
            rec.amount_advance_actual_total = rec.amount_advance_actual + rec.amount_tax
            rec.guarantee_deposit = rec.amount_total_untaxed_discount * rec.guarantee_deposit_rate / 100
            rec.amount_discount = rec.amount_advance_actual * rec.discount / 100
            rec.amount_total_untaxed_discount = rec.amount_advance_actual - rec.amount_discount
            amount_total_company_signed = rec.amount_total
            amount_untaxed_signed = rec.amount_untaxed

            rec.amount_net_ht = rec.amount_total_untaxed_discount - rec.guarantee_deposit - rec.amount_total_retained
            rec.amount_tax = sum(line.amount * rec.amount_total_untaxed_discount / 100 for line in rec.tax_ids)
            rec.amount_advance_actual_total = rec.amount_net_ht + rec.amount_tax

            if rec.currency_id and rec.company_id and rec.currency_id != rec.company_id.currency_id:
                currency_id = rec.currency_id
                amount_total_company_signed = currency_id._convert(rec.amount_total, rec.company_id.currency_id,
                                                                   rec.company_id,
                                                                   rec.date_decompte or fields.Date.today())
                amount_untaxed_signed = currency_id._convert(rec.amount_untaxed, rec.company_id.currency_id,
                                                             rec.company_id, rec.date_decompte or fields.Date.today())
            sign = rec.type in ['in_refund', 'out_refund'] and -1 or 1
            rec.amount_total_company_signed = amount_total_company_signed * sign
            rec.amount_total_signed = rec.amount_total * sign
            rec.amount_untaxed_signed = amount_untaxed_signed * sign

    @api.model
    def _default_journal(self):
        if self._context.get('default_journal_id', False):
            return self.env['account.journal'].browse(self._context.get('default_journal_id'))
        inv_type = self._context.get('type', 'out_invoice')
        inv_types = inv_type if isinstance(inv_type, list) else [inv_type]
        company_id = self._context.get('company_id', self.env.user.company_id.id)
        domain = [
            ('type', 'in', [TYPE2JOURNAL[ty] for ty in inv_types if ty in TYPE2JOURNAL]),
            ('company_id', '=', company_id),
        ]
        journal_with_currency = False
        if self._context.get('default_currency_id'):
            currency_clause = [('currency_id', '=', self._context.get('default_currency_id'))]
            journal_with_currency = self.env['account.journal'].search(domain + currency_clause, limit=1)
        return journal_with_currency or self.env['account.journal'].search(domain, limit=1)

    @api.model
    def _default_currency(self):
        journal = self._default_journal()
        return journal.currency_id or journal.company_id.currency_id or self.env.user.company_id.currency_id

    name = fields.Char(string='Reference/Description', index=True, default="new",
                       readonly=True, copy=False, compute="_compute_name", store=True,
                       help='The name that will be used on account move lines')
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('open', 'Ouvert'),
        ('close', 'Validé'),
        ('cancel', 'Annulé'),
    ], string='Status', index=True, readonly=True, default='draft',
        tracking=True, copy=False,
        help=" * The 'Draft' status is used when a user is encoding a new and unconfirmed Invoice.\n"
             " * The 'Open' status is used when user creates invoice, an invoice number is generated. It stays in the open status till the user pays the invoice.\n"
             " * The 'In Payment' status is used when payments have been registered for the entirety of the invoice in a journal configured to post entries at bank reconciliation only, and some of them haven't been reconciled with a bank statement line yet.\n"
             " * The 'Paid' status is set automatically when the invoice is paid. Its related journal entries may or may not be reconciled.\n"
             " * The 'Cancelled' status is used when user cancel invoice.")
    date_decompte = fields.Date(string=_('Date décompte'),
                                readonly=True, index=True,
                                help="Keep empty to use the current date", copy=False)
    invoice_count = fields.Integer(string=_("Facture générée"), compute="_compute_invoice_count")

    partner_id = fields.Many2one("res.partner", string=_("Client"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    origin = fields.Char(string=_("Origine"), help="Origine décompte")
    sale_order_id = fields.Many2one("sale.order", string=_("Cotation origine"), help="")
    account_invoice_ids = fields.Many2many("account.move", string=_("Facture lié"), help="")
    decompte_number = fields.Char(string=_("Numéro décompte"), help="")
    decompte_manual_number = fields.Char(string=_("N° décompte"), help="")
    decompte_invoice_line_ids = fields.One2many('decompte.invoice.line', 'decompte_id', string=_('Ligne décompte'),
                                                copy=True)

    currency_id = fields.Many2one('res.currency', string='Currency',
                                  required=True, readonly=True,
                                  default=_default_currency, tracking=True)
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency",
                                          readonly=True)
    journal_id = fields.Many2one('account.journal', string='Journal',
                                 required=True, readonly=True,
                                 default=_default_journal,
                                 )
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env['res.company']._company_default_get('account.move'))
    move_id = fields.Many2one('account.move', string='Journal Entry',
                              readonly=True, index=True, ondelete='restrict', copy=False,
                              help="Link to the automatically generated Journal Items.")
    account_id = fields.Many2one('account.account', string='Account',
                                 readonly=True,
                                 help="The partner account used for this invoice.")

    amount_untaxed = fields.Monetary(string='Montant hors taxe', store=True, readonly=True, compute='_compute_amount',
                                     tracking=True)
    amount_advance_actual = fields.Monetary(string='Montant Actuel hors taxe', store=True, readonly=True,
                                            compute='_compute_amount', tracking=True)
    amount_untaxed_signed = fields.Monetary(string='Montant hors taxe en devise société',
                                            currency_field='company_currency_id',
                                            store=True, readonly=True, compute='_compute_amount')

    amount_tax = fields.Monetary(string=_('Taxe'),
                                 store=True, readonly=True, compute='_compute_amount')
    amount_net_ht = fields.Float(string=_("Net à payer HT"), store=True, readonly=True, compute='_compute_amount')
    amount_total = fields.Monetary(string=_('Montant Total'), store=True, readonly=True, compute='_compute_amount')
    amount_advance_actual_total = fields.Monetary(string=_('Montant Avance Total'), store=True, readonly=True,
                                                  compute='_compute_amount')
    amount_total_signed = fields.Monetary(string='Total in Invoice Currency', currency_field='currency_id',
                                          store=True, readonly=True, compute='_compute_amount',
                                          help="Total amount in the currency of the invoice, negative for credit notes.")
    amount_total_company_signed = fields.Monetary(string='Total in Company Currency',
                                                  currency_field='company_currency_id',
                                                  store=True, readonly=True, compute='_compute_amount',
                                                  help="Total amount in the currency of the company, negative for credit notes.")

    residual = fields.Monetary(string=_('Montant due'),
                               compute='_compute_residual', store=True, help="Remaining amount due.")
    residual_signed = fields.Monetary(string='Amount Due in Invoice Currency', currency_field='currency_id',
                                      compute='_compute_residual', store=True,
                                      help="Remaining amount due in the currency of the invoice.")
    residual_company_signed = fields.Monetary(string='Amount Due in Company Currency',
                                              currency_field='company_currency_id',
                                              compute='_compute_residual', store=True,
                                              help="Remaining amount due in the currency of the company.")
    reconciled = fields.Boolean(string='Paid/Reconciled', store=True, readonly=True, compute='_compute_residual',
                                help="It indicates that the invoice has been paid and the journal entry of the invoice has been reconciled with one or several journal entries of payment.")

    type = fields.Selection([
        ('out_invoice', 'Customer Invoice'),
        ('in_invoice', 'Vendor Bill'),
        ('out_refund', 'Customer Credit Note'),
        ('in_refund', 'Vendor Credit Note'),
    ], readonly=True, index=True, change_default=True,
        default=lambda self: self._context.get('type', 'out_invoice'),
        tracking=True)
    user_id = fields.Many2one('res.users', string=_("Responsable"), tracking=True,
                              readonly=True,
                              default=lambda self: self.env.user, copy=False)

    comment = fields.Text('Additional Information')
    decompte_retenus_ids = fields.One2many("decompte.retenus", "decompte_id", string=_("Retenus"))

    tax_ids = fields.Many2many('account.tax', string='Taxes', )
    discount = fields.Float(string=_("Remise"), help="")
    amount_discount = fields.Float(string=_("Remise"), compute="_compute_amount", store=True)
    amount_total_untaxed_discount = fields.Float(string=_("Montant total rémisé"), compute="_compute_amount",
                                                 store=True)
    payment_term_id = fields.Many2one("account.payment.term", string=_("Condition de paiement"),
                                      related="project_id.payment_term_id", store=True, help="")

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), compute="_compute_amount", store=True,
                                     help=u"Represente 5 à 10% du montant de marché")
    amount_total_retained = fields.Float(string=_("Autre retenue"), compute="_compute_amount_total_retained",
                                         store=True, help=u"Represente 5 à 10% du montant de marché")

    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"),
                                          help=u"Represente 5 à 10% du montant de marché")

    decompte_advance_invoice_count = fields.Integer(string=_("Nb Facture"),
                                                    compute="_compute_decompte_advance_invoice_count", store=True)

    is_avenant = fields.Boolean(default=False, string=_("Decompte Avenant"), help="")
    avenant_number = fields.Char(string=_("N° Avenant"), help="")
    last_decompte_id = fields.Many2one("decompte.invoice", string=_("decompte précedente"))

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    file_name = fields.Binary('Télécharger Fichier ', readonly=True)
    summary_data = fields.Char('Name', size=256)

    zone_signature_enterprise = fields.Boolean(default=True, string=_("Afficher Zone Entreprise"))
    zone_signature_moa = fields.Boolean(default=True, string=_("Afficher Zone MOA"))
    zone_signature_moa_delegue = fields.Boolean(default=False, string=_("Afficher Zone MOA delegue"))
    zone_signature_moe = fields.Boolean(default=True, string=_("Afficher Zone MOE"))
    zone_signature_mission_control = fields.Boolean(default=True, string=_("Afficher Zone Mission Control"))
    zone_signature_ing_maket = fields.Boolean(default=False, string=_("Afficher Zone Ingenieur Marché"))
    zone_signature_new_page = fields.Boolean(string=_("Décaler Zone Signature sur Nouvelle Page"), default=False)

    advance_demarage = fields.Float(string=_("Avance de demarage"))
    cumul_advance_demarage = fields.Float(string=_("Cumul Avance de demarage"))
    sale_order_amount = fields.Float(string=_("Montant TTC Devis"), default=1)
    sfont_size = fields.Float(string=_("Font Size"), default=0.9)

    def get_number_col(self):
        nb = 0
        if self.zone_signature_enterprise:
            nb += 1
        if self.zone_signature_moa:
            nb += 1
        if self.zone_signature_moa_delegue:
            nb += 1
        if self.zone_signature_moe:
            nb += 1
        if self.zone_signature_mission_control:
            nb += 1
        if self.zone_signature_ing_maket:
            nb += 1
        if nb == 0 or nb == 1:
            nb = 1
        return nb

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(
            "Société: " + self.company_id.name + " \n - Decompte: " + self.name + " \n - Client: " + self.partner_id.name + " \n - Projet: " + self.project_id.name)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#00a67e", back_color="white")
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def action_get_ligne_decompte_view(self):
        decompte_action = self.env.ref('btp.decompte_invoice_line_action')
        action = decompte_action.read()[0]
        action['context'] = {'default_decompte_id': self.id}
        action['domain'] = str([('decompte_id', '=', self.id)])
        return action

    @api.depends("project_id", "state")
    def _compute_name(self):
        for rec in self:
            decomptes = self.env['decompte.invoice'].search(
                [('project_id', '=', self.project_id.id), ('state', '=', 'close')])

            if rec.project_id and rec.sale_order_id:
                rec.name = rec.sale_order_id.name + "." + str(len(decomptes) + 1)
                rec.origin = rec.sale_order_id.name

            else:
                rec.name = "New"

    def set_name_decompte(self):
        decomptes = self.env['decompte.invoice'].search(
            [('project_id', '=', self.project_id.id)], order="id asc")  # ('state', '=', 'close')
        cpt = 1
        for dec in decomptes:
            if dec.project_id and dec.sale_order_id:
                dec.name = dec.sale_order_id.name + "." + str(cpt)
                cpt = cpt + 1

    def _get_currency_rate_date(self):
        return self.date_decompte

    @api.depends("guarantee_deposit", "amount_total", "amount_advance_actual_total")
    def _compute_amount_total_retained(self):
        total = 0
        for line in self.decompte_retenus_ids:
            total += line.amount
        self.amount_total_retained = total  # + self.guarantee_deposit

    def _compute_decompte_advance_invoice_count(self):
        dav_inv = self.env['decompte.advance.invoice'].search([('decompte_id', '=', self.id)])
        self.decompte_advance_invoice_count = len(dav_inv)

    def set_closed(self):
        for rec in self:
            for line in rec.decompte_invoice_line_ids:
                line.compute_qty_advance()
            rec.set_cumul_value_save()
            rec.write({'state': 'close'})

    def set_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})

    def set_close(self):
        for rec in self:
            rec.write({'state': 'close'})

    def set_open(self):
        for rec in self:
            rec.write({'state': 'open'})

    def get_quantity_realisee_task(self):
        for rec in self:
            for line in rec.decompte_invoice_line_ids:
                line.get_quantity_realisee_task()

    def update_qty_advance(self):
        for rec in self:

            if rec.sale_order_amount == 1:
                rec.write({'sale_order_amount': rec.sale_order_id.amount_total})

            for line in rec.decompte_invoice_line_ids:
                if line.sale_line_id:
                    if line.quantity == 0:
                        line.quantity = line.sale_line_id.product_uom_qty
                        line.price_unit = line.sale_line_id.price_unit
                line.write({'discount': rec.discount})
                line.get_quantity_realisee_task()
                line.compute_qty_advance()

            rec._compute_amount()
            rec.add_caution_garanti_line_retenu()
            rec.add_line_retenus_invoice()
            rec.set_cumul_value_save()

    def generate_decompte_number(self):
        if self.decompte_number == False or len(self.decompte_number) == 0:
            sale_number = self.sale_order_id.name or ""
            decomptes = self.env['decompte.invoice'].search(
                [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
            if decomptes:
                self.write({'decompte_number': sale_number + "." + str(len(decomptes) + 1),
                            'name': sale_number + "." + str(len(decomptes) + 1)})
            else:
                self.write({'decompte_number': sale_number + "." + str(0), 'name': sale_number + "." + str(0)})

    def test_activity_quantity_changed(self, activity):
        result = False
        for task in activity.task_ids:
            for line in self.decompte_invoice_line_ids:
                if line.task_id and task.id == line.task_id.id:
                    if line.advance_actual_qty != 0:
                        result = True
        return result

    def get_last_retenus_decompte(self):
        decomptes = self.env['decompte.invoice'].search(
            [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
        list_all = []
        ligne = []

        for dec in decomptes:
            for ret in dec.decompte_retenus_ids:
                ligne.append({'name': ret.name, 'amount': ret.amount})
        list_all.append({'ligne': ligne})

        return list_all

    def get_total_last_retenus_decompte(self):
        decomptes = self.env['decompte.invoice'].search(
            [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
        total = 0

        for dec in decomptes:
            for ret in dec.decompte_retenus_ids:
                total = total + ret.amount

        return int(total) - self.get_total_retenus()

    def get_total_retenus(self):
        total = 0
        for ret in self.decompte_retenus_ids:
            total = total + ret.amount
        return int(total)

    def get_total_travaux(self):
        return int(self.amount_advance_actual) + self.get_total_retenus()

    def get_total_general_decompte_ht(self):
        return int(self.amount_advance_actual)

    def get_taux_realisation(self):
        total_qty_prev = 0
        total_qty_realisee = 0
        rate = 0
        for rec in self.decompte_invoice_line_ids:
            total_qty_prev = total_qty_prev + rec.quantity
            total_qty_realisee = total_qty_realisee + rec.advance_prec_qty + rec.advance_actual_qty

        if total_qty_prev != 0:
            rate = total_qty_realisee / total_qty_prev * 100

        return round(rate, 2)

    def get_subtotal_decompte(self, name):
        cpt = 0
        total = 0
        for line in self.decompte_invoice_line_ids:
            if line.display_type == "line_section" and line.name == name:
                cpt = 1

            if cpt == 1 and line.display_type != "line_section":
                total += line.price_unit * line.quantity

            if line.display_type == "line_section" and line.name != name and cpt == 1:
                cpt = 2

            if cpt == 2:
                return total
        return 1

    def get_subtotal_to_paid_decompte(self, name):
        cpt = 0
        total = 0
        for line in self.decompte_invoice_line_ids:
            if line.display_type == "line_section" and line.name == name:
                cpt = 1

            if cpt == 1 and line.display_type != "line_section":
                total += line.price_unit * line.advance_actual_qty

            if line.display_type == "line_section" and line.name != name and cpt == 1:
                cpt = 2

            if cpt == 2:
                return total
        return total

    # Permet de creer le premier avancement de demarrage
    def action_create_decompte_advance(self):
        if self.sale_order_id:
            # self.sale_order_id.create_product_product_line_section()
            decompte_adv = self.env['decompte.advance.invoice'].create(
                {'name': self.env['ir.sequence'].next_by_code('btp.decompte.advance.number'),
                 'project_id': self.project_id.id,
                 'sale_order_id': self.sale_order_id.id,
                 'decompte_id': self.id,
                 'date': date.today(),
                 'discount': self.discount,
                 'tax_ids': [(6, 0, self.tax_ids.ids)],
                 'payment_term_id': self.payment_term_id.id,
                 'rate_guaranteed_holdback': self.guarantee_deposit_rate,
                 })
            total = 0
            cpt = 1
            for line in self.sale_order_id.order_line:
                total += line.price_unit * line.product_uom_qty
                if line.display_type == "line_section":
                    amount_total = self.get_subtotal_decompte(line.name)
                    amount_to_paid = self.get_subtotal_to_paid_decompte(line.name)
                    rate = 0
                    if amount_to_paid != 0:
                        rate = round(amount_to_paid / amount_total, 2) * 100
                    line_advance = self.env['decompte.advance.invoice.line'].create(
                        {'product_id': self.get_product_product_name(line.name).id,
                         'rate': rate,
                         'name': self.get_product_product_name(line.name).name,
                         'amount_total': amount_total,
                         'amount_to_paid': amount_to_paid,
                         'item': cpt,
                         'decompte_advance_id': decompte_adv.id,
                         })
                    cpt = cpt + 1
            # def btp_invoice_action(self):

            action_vals = {
                'name': _('Decompte advance paiement'),
                'domain': [('id', 'in', decompte_adv.ids)],
                'res_model': 'decompte.advance.invoice',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(decompte_adv) == 1:
                action_vals.update({'res_id': decompte_adv[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        else:
            raise UserError(_("Devis non existant !!"))

    def get_product_product_name(self, prod_name):
        prod = self.env['product.template'].sudo().search([('name', '=', prod_name)], order="id asc", limit=1)
        _logger.info("Inta..............." + str(prod_name))
        if not prod:
            _logger.info("Inta..............." + str(prod))
            prod = self.env['product.template'].sudo().create({'name': prod_name,
                                                               'sale_ok': True,
                                                               'purchase_ok': False,
                                                               'type': 'service',
                                                               'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                               'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                               'categ_id': 1,
                                                               })
            product = self.env['product.product'].search([('product_tmpl_id', '=', prod.id)])
            return product
        for p in prod:
            product = self.env['product.product'].search([('product_tmpl_id', '=', prod.id)])
            return product
        return False

    def action_create_decompte_invoice(self):
        invoice = self.env['account.move'].search([('decompte_id', '=', self.id)])
        if not invoice:
            if not self.account_id and len(self.project_id.sale_order_id) == 0 or self.sale_order_id.state not in [
                'sale', 'deliver', 'deliver_not_paid']:
                raise ValidationError(_("Veuillez d'abord générer le dévis du projet " + str(
                    self.project_id.name or " ") + " ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.project_id.sale_order_id.id)
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'move_type': 'out_invoice',
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'project_id': self.project_id.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': default_journal_id.id,
                                                       'company_id': sale.company_id.id,
                                                       'type_decompte_generate': 'single',
                                                       })

            # add section
            invoice.write({'invoice_line_ids': [(0, 0, {'name': "AVANCEMENT TRAVAUX",
                                                        'display_type': 'line_section',
                                                        'move_id': invoice.id,
                                                        'sale_line_id': False,
                                                        'decompte_line_id': False,
                                                        'item': 1,
                                                        'is_line_retenu': False,
                                                        }
                                                 )]})

            # add ligne invoices
            invoice.write({'invoice_line_ids': [(0, 0, {'product_id': self.env.ref("btp.product_product_decompte").id,
                                                        'name': "facture suivant décompte numéro " + (
                                                                    self.decompte_number or ""),
                                                        'quantity': 1,
                                                        'product_uom_id': self.env.ref(
                                                            "btp.product_product_decompte").uom_id.id,
                                                        'rate': 100,
                                                        'price_unit': self.get_total_general_decompte_ht(),
                                                        'discount': 0,
                                                        'account_id': self.env.ref(
                                                            "btp.product_product_decompte").categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'sale_line_id': False,
                                                        'decompte_line_id': False,
                                                        'item': 1,
                                                        'is_line_retenu': False,
                                                        })]})
            invoice._compute_amount()
            invoice.write({'decompte_number': self.decompte_number, 'decompte_id': self.id})

        else:
            # Facture deja creer non encore payé
            if invoice and invoice.state in ['draft', 'open']:
                for line_invoice in invoice.invoice_line_ids:
                    if self.env.ref("btp.product_product_decompte").id == line_invoice.product_id.id:
                        line_invoice.write({
                            'price_unit': self.get_total_general_decompte_ht(),
                        })

                invoice._compute_amount()

        _logger.warning("Facture généré avec succès !")

        action_vals = {
            'name': _('Facture'),
            'domain': [('id', 'in', invoice.ids), ('project_id', '=', self.project_id.id)],
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(invoice) == 1:
            action_vals.update({'res_id': invoice[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    # Generer decompte partielle
    def action_create_invoice(self):
        invoice = self.env['account.move'].search(
            [('decompte_id', '=', self.id), ('type_decompte_generate', '=', 'single')])

        if not invoice:  # self.state in ['draft','open']
            if not self.account_id and len(self.sale_order_id) == 0 or self.sale_order_id.state not in ['sale',
                                                                                                        'deliver',
                                                                                                        'deliver_not_paid']:
                raise ValidationError(_("Veuillez d'abord générer le dévis du projet " + str(
                    self.project_id.name or " ") + " ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.sale_order_id.id)
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'move_type': 'out_invoice',
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'project_id': self.project_id.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': default_journal_id.id,
                                                       'company_id': sale.company_id.id,
                                                       'type_decompte_generate': 'single',
                                                       })

            for line in self.decompte_invoice_line_ids:
                if line.display_type != 'line_section':
                    # cas des ligne basé sur les taches dans la decompte
                    if line.task_id and line.task_id.activity_id and self.test_activity_quantity_changed(
                            line.task_id.activity_id):
                        if line.advance_actual_qty != 0:
                            invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                        'name': line.name,
                                                                        'quantity': line.advance_actual_qty,
                                                                        'product_uom_id': line.uom_id.id,
                                                                        'rate': 100,
                                                                        'price_unit': line.price_unit,
                                                                        'discount': line.discount,
                                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                        'move_id': invoice.id,
                                                                        'sale_line_id': line.sale_line_id.id,
                                                                        'decompte_line_id': line.id,
                                                                        'tax_ids': [(6, 0,
                                                                                     line.decompte_invoice_line_tax_ids.ids)],
                                                                        'item': line.item,
                                                                        'is_line_retenu': line.is_line_retenu,
                                                                        })]})

                    else:
                        if not line.task_id:  # cas des ligne non basé sur les ligne de taches dans la decompte
                            if line.advance_actual_qty != 0:
                                invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                            'name': line.name,
                                                                            'quantity': line.advance_actual_qty,
                                                                            'product_uom_id': line.uom_id.id,
                                                                            'rate': 100,
                                                                            'price_unit': line.price_unit,
                                                                            'discount': line.discount,
                                                                            'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                            'move_id': invoice.id,
                                                                            'sale_line_id': line.sale_line_id.id,
                                                                            'decompte_line_id': line.id,
                                                                            'tax_ids': [(6, 0,
                                                                                         line.decompte_invoice_line_tax_ids.ids)],
                                                                            'item': line.item,
                                                                            'is_line_retenu': line.is_line_retenu,
                                                                            })]})

                else:
                    # cas des ligne basé sur les activités (ligne de section) dans la decompte
                    if line.activity_id and self.test_activity_quantity_changed(line.activity_id):
                        invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                    'display_type': 'line_section',
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.sale_line_id.id,
                                                                    'decompte_line_id': line.id,
                                                                    'item': line.item,
                                                                    'is_line_retenu': line.is_line_retenu,
                                                                    }
                                                             )]})

                    else:
                        if not line.activity_id:  # cas des ligne non basé sur les activités dans la decompte
                            invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                        'display_type': 'line_section',
                                                                        'move_id': invoice.id,
                                                                        'sale_line_id': line.sale_line_id.id,
                                                                        'decompte_line_id': line.id,
                                                                        'item': line.item,
                                                                        'is_line_retenu': line.is_line_retenu,
                                                                        }
                                                                 )]})

            invoice._compute_amount()
            self.generate_decompte_number()
            self.write({'name': self.decompte_number})
            invoice.write({'decompte_number': self.decompte_number, 'decompte_id': self.id})
            self.write({'state': 'open'})
            self.update_qty_advance()

        else:
            # Facture deja creer non encore payé
            if invoice and invoice.state in ['draft', 'open']:
                for line in self.decompte_invoice_line_ids:
                    for line_invoice in invoice.invoice_line_ids:
                        if line.product_id.id == line_invoice.product_id.id:
                            if line.display_type != 'line_section':
                                line_invoice.write({'product_id': line.product_id.id,
                                                    'name': line.name,
                                                    'quantity': line.advance_actual_qty,
                                                    'product_uom_id': line.uom_id.id,
                                                    'rate': 100,
                                                    'price_unit': line.price_unit,
                                                    'discount': line.discount,
                                                    'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                    'move_id': invoice.id,
                                                    'sale_line_id': line.sale_line_id.id,
                                                    'decompte_line_id': line.id,
                                                    'tax_ids': [(6, 0, line.decompte_invoice_line_tax_ids.ids)],
                                                    'item': line.item,
                                                    'is_line_retenu': line.is_line_retenu,
                                                    })

                invoice._compute_amount()

        self.env.user.notify_info(message=_(u"Facture généré avec succès !"),
                                  title="INFOS", sticky="red")
        self.update_qty_advance()
        return {}

    # Generer la decompte global
    def action_create_invoice_global(self):
        invoice = self.env['account.move'].search(
            [('decompte_id', '=', self.id), ('type_decompte_generate', '=', 'global')])

        if not invoice:  # self.state in ['draft','open']
            if not self.account_id and len(self.sale_order_id) == 0 or self.sale_order_id.state not in ['sale',
                                                                                                        'deliver',
                                                                                                        'deliver_not_paid']:
                raise ValidationError(_("Veuillez d'abord générer le dévis du projet " + str(
                    self.project_id.name or " ") + " ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.sale_order_id.id)
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'move_type': 'out_invoice',
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'project_id': self.project_id.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': default_journal_id.id,
                                                       'company_id': sale.company_id.id,
                                                       'type_decompte_generate': 'global',
                                                       })

            self.project_id.account_invoice_id = invoice.id

            for line in self.decompte_invoice_line_ids:
                if line.display_type != 'line_section':
                    invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                'name': line.name,
                                                                'quantity': line.advance_actual_qty,
                                                                'product_uom_id': line.uom_id.id,
                                                                'rate': 100,
                                                                'price_unit': line.price_unit,
                                                                'discount': line.discount,
                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                'move_id': invoice.id,
                                                                'sale_line_id': line.sale_line_id.id,
                                                                'decompte_line_id': line.id,
                                                                'tax_ids': [
                                                                    (6, 0, line.decompte_invoice_line_tax_ids.ids)],
                                                                'item': line.item,
                                                                'is_line_retenu': line.is_line_retenu,
                                                                })]})

                else:
                    invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                'display_type': 'line_section',
                                                                'move_id': invoice.id,
                                                                'sale_line_id': line.sale_line_id.id,
                                                                'decompte_line_id': line.id,
                                                                'item': line.item,
                                                                'is_line_retenu': line.is_line_retenu,
                                                                }
                                                         )]})

            invoice._compute_amount()
            self.generate_decompte_number()
            self.write({'name': self.decompte_number})
            invoice.write({'decompte_number': self.decompte_number, 'decompte_id': self.id})
            self.write({'state': 'open'})
            self.update_qty_advance()

        else:
            # Facture deja creer non encore payé
            if invoice and invoice.state in ['draft', 'open']:
                for line in self.decompte_invoice_line_ids:
                    for line_invoice in invoice.invoice_line_ids:
                        if line.product_id.id == line_invoice.product_id.id:
                            if line.display_type != 'line_section':
                                line_invoice.write({'product_id': line.product_id.id,
                                                    'name': line.name,
                                                    'quantity': line.advance_actual_qty,
                                                    'product_uom_id': line.uom_id.id,
                                                    'rate': 100,
                                                    'price_unit': line.price_unit,
                                                    'discount': line.discount,
                                                    'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                    'move_id': invoice.id,
                                                    'sale_line_id': line.sale_line_id.id,
                                                    'decompte_line_id': line.id,
                                                    'tax_ids': [(6, 0, line.decompte_invoice_line_tax_ids.ids)],
                                                    'item': line.item,
                                                    'is_line_retenu': line.is_line_retenu,
                                                    })

                            # else:
                            #     line_invoice.write( {'name': line.name,
                            #                                     'display_type': 'line_section',
                            #                                     'move_id': invoice.id,
                            #                                     'sale_line_id': line.sale_line_id.id,
                            #                                     'decompte_line_id': line.id,
                            #                                     'item': line.item,
                            #                                     })
                invoice._compute_amount()

        self.env.user.notify_info(message=_(u"Facture généré avec succès !"),
                                  title="INFOS", sticky="red")
        self.update_qty_advance()
        return {}

    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id), ('decompte_id', '=', self.id)])
        return action

    def btp_decompte_advance_action(self):
        invoice_action = self.env.ref('btp.decompte_advance_action')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,
                             'default_decompte_id': self.id,
                             'default_sale_order_id': self.sale_order_id.id,
                             }
        action['domain'] = str([('project_id', '=', self.project_id.id), ('decompte_id', '=', self.id)])
        return action

    def _compute_invoice_count(self):
        for rec in self:
            invoices = self.env['account.move'].search(
                [('project_id', '=', rec.project_id.id), ('decompte_id', '=', rec.id)])
            rec.invoice_count = len(invoices)

    def test_product_in_lines_decompte(self, product):
        result = False

        for line in self.decompte_invoice_line_ids:
            if product.id == line.product_id.id:
                result = True

        return result

    def test_caution_in_lines_retenu_decompte(self, id_caution):
        result = False

        for line in self.decompte_retenus_ids:
            if id_caution == line.caution_id.id:
                result = True

        return result

    def button_validated(self):
        self.add_caution_garanti_line_retenu()
        self.write({'state': 'open'})
        self.generate_decompte_number()
        self.write({'name': self.decompte_number})
        self.update_qty_advance()

        # Permet d'ajouter les differents retenus dans le decompte

    def add_caution_garanti_line_retenu(self):
        for caution in self.project_id.caution_ids:
            if caution.type_caution == "retenu_decompte" and not self.test_caution_in_lines_retenu_decompte(caution.id):
                if (caution.rate_cumul + caution.rate) <= caution.rate_plafond:
                    self.write({'decompte_retenus_ids': [(0, 0, {'name': caution.name,
                                                                 'description': caution.description,
                                                                 'amount': self.amount_total * caution.rate / 100,
                                                                 'caution_id': caution.id,
                                                                 'decompte_id': self.id,
                                                                 'date': self.date_decompte,
                                                                 'rate': caution.rate,
                                                                 })]})
                    caution.write({'rate_cumul': caution.rate_cumul + caution.rate,
                                   'amount_cumul': caution.amount_cumul + self.amount_total * caution.rate / 100})

    # ajoute les lignes de retenus daans les lignes decomptes
    def add_line_retenus_invoice(self):
        # Ajout des cautions automatiques definis depuis le projet
        self.add_caution_garanti_line_retenu()

        # ADD SECTION RETENUS /CAUTION
        item = len(self.project_id.activity_ids) + 2
        cpt = 1
        test_section_ret = False

        for line in self.decompte_invoice_line_ids:
            if line.name == 'RETENUS':
                test_section_ret = True

        if not test_section_ret:
            self.write({'decompte_invoice_line_ids': [(0, 0, {'name': 'RETENUS',
                                                              'display_type': 'line_section',
                                                              'decompte_id': self.id,
                                                              'sale_line_id': False,
                                                              'item': item * 10,
                                                              'activity_id': False,
                                                              'is_line_retenu': True,
                                                              }
                                                       )]})
        # ADD LINE RETENUS DECOMPTE
        retenus = self.env['decompte.retenus'].search([('decompte_id', '=', self.id)])

        for ret in retenus:
            if not ret.product_id:
                product_ret = self.env['product.product'].search([('name', 'like', 'Retenu')], limit=1)
                for prod in product_ret:
                    if not self.test_product_in_lines_decompte(prod):
                        decompte_line = self.env['decompte.invoice.line'].create({'product_id': prod.id,
                                                                                  'name': ret.name,
                                                                                  'quantity': 0,
                                                                                  'advance_actual_qty': 1,
                                                                                  'uom_id': prod.uom_id.id,
                                                                                  'price_unit': -1 * ret.amount,
                                                                                  'discount': 0,
                                                                                  'account_id': prod.categ_id.property_account_income_categ_id.id,
                                                                                  'decompte_id': self.id,
                                                                                  'sale_line_id': False,
                                                                                  'project_id': self.project_id.id,
                                                                                  'task_id': False,
                                                                                  'item': cpt,
                                                                                  'is_line_retenu': True,
                                                                                  })
                        cpt += 1
                        ret.write({'product_id': prod.id})
                        break

        self.update_line_retenus_invoice()

    def update_line_retenus_invoice(self):
        retenus = self.env['decompte.retenus'].search([('decompte_id', '=', self.id)])

        for ret in retenus:
            for line in self.decompte_invoice_line_ids:
                if ret.product_id.id == line.product_id.id and line.is_line_retenu:
                    line.write({'price_unit': -1 * ret.amount,
                                'advance_actual_qty': 1,
                                'quantity': 0})

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + " FRANCS" + symbol
        return chn

    def add_payment_caution_in_circulation(self):
        return True

    def button_print_decompte_invoice(self):
        self.generate_qr_code()
        # return self.env.ref('btp.btp_decompte_report').report_action(self.id)
        return self.env.ref('btp.btp_decompte_invoice_report3').report_action(self.id)

    def button_print_decompte_attachement(self):
        self.generate_qr_code()
        return self.env.ref('btp.project_managment_decompte_attachement_report').report_action(self.id)

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def button_print_decompte_invoice2(self):
        self.generate_qr_code()
        return self.env.ref('btp.btp_decompte_invoice_report2').report_action(self.id)

    cumul_ht = fields.Float(string=_("Cumul HT"))
    cumul_discount = fields.Float(string=_("Cumul Remise"))
    cumul_discount_ht = fields.Float(string=_("Cumul Total HT Remise"))
    cumul_taxe = fields.Float(string=_("Cumul Taxe"))
    cumul_retenu_garanti = fields.Float(string=_("Cumul Retenu Garantis"))
    cumul_retenu_other = fields.Float(string=_("Cumul Autre Retenu"))
    cumul_net_payer = fields.Float(string=_("Cumul Net a Payer"))
    cumul_ttc = fields.Float(string=_("Cumul TTC"))
    colspan = fields.Integer(string=_("colspan"))

    def set_cumul_value_save(self):
        for rec in self:
            rec.write({'cumul_ht': rec.get_cumul_value_save()[0],
                       'cumul_discount': rec.get_cumul_value_save()[1],
                       'cumul_discount_ht': rec.get_cumul_value_save()[2],
                       'cumul_taxe': rec.get_cumul_value_save()[3],
                       'cumul_retenu_garanti': rec.get_cumul_value_save()[4],
                       'cumul_advance_demarage': rec.get_cumul_value_save()[9],
                       'cumul_retenu_other': rec.get_cumul_value_save()[5],
                       'cumul_net_payer': rec.get_cumul_value_save()[6] + rec.advance_demarage,
                       'cumul_ttc': rec.get_cumul_value_save()[7] + rec.advance_demarage,
                       })

    def get_cumul_value_save(self):
        for rec in self:
            # GET cumul_ht current decompte
            cumul_ht = 0
            cumul_prec_ht = 0
            cumul_taxe = 0
            cumul_retenu_garanti = 0
            cumul_retenu_other = 0
            cumul_discount = 0
            cumul_discount_ht = 0
            cumult_avance_demarrage = 0
            cumul_net_payer = 0
            cumul_ttc = 0
            for line in rec.decompte_invoice_line_ids:
                if line.advance_cumul_amount >= 0:
                    cumul_ht += line.advance_cumul_amount
                    cumul_prec_ht += line.advance_prec_amount
            colspan = len(rec.decompte_retenus_ids)
            if rec.last_decompte_id:
                return (rec.last_decompte_id.cumul_ht + rec.amount_advance_actual,
                        rec.last_decompte_id.cumul_discount + rec.amount_discount,
                        rec.last_decompte_id.cumul_discount_ht + rec.amount_total_untaxed_discount,
                        rec.last_decompte_id.cumul_taxe + rec.amount_tax,
                        rec.last_decompte_id.cumul_retenu_garanti + rec.guarantee_deposit,
                        rec.last_decompte_id.cumul_retenu_other + rec.amount_total_retained,
                        rec.last_decompte_id.cumul_net_payer + rec.amount_net_ht,
                        rec.last_decompte_id.cumul_ttc + rec.amount_advance_actual_total,
                        colspan,
                        rec.last_decompte_id.cumul_advance_demarage + rec.advance_demarage
                        )
            return (rec.amount_advance_actual,
                    rec.amount_discount,
                    rec.amount_total_untaxed_discount,
                    rec.amount_tax,
                    rec.guarantee_deposit,
                    rec.amount_total_retained,
                    rec.amount_net_ht,
                    rec.amount_advance_actual_total,
                    colspan,
                    rec.advance_demarage
                    )

    def set_cumul_value(self):
        for rec in self:
            rec.write({'cumul_ht': rec.get_cumul_value_save()[0],
                       'cumul_discount': rec.get_cumul_value_save()[1],
                       'cumul_discount_ht': rec.get_cumul_value_save()[2],
                       'cumul_taxe': rec.get_cumul_value_save()[3],
                       'cumul_retenu_garanti': rec.get_cumul_value_save()[4],
                       'cumul_advance_demarage': rec.get_cumul_value_save()[9],
                       'cumul_retenu_other': rec.get_cumul_value_save()[5],
                       'cumul_net_payer': rec.get_cumul_value_save()[6] + rec.advance_demarage,
                       'cumul_ttc': rec.get_cumul_value_save()[7] + rec.advance_demarage,
                       })

    def get_cumul_value(self):
        # Get List Decompte Precedent
        list_last_decompte = []
        last_dec = self.last_decompte_id
        # while len(last_dec) != 0:
        #     list_last_decompte.append(last_dec.id)
        #     last_dec = last_dec.last_decompte_id
        if self.last_decompte_id:
            list_last_decompte.append(self.last_decompte_id.id)

        list_last_decompte.append(self.id)  # Ajout decompte en cours
        decomptes = self.env['decompte.invoice'].search([('id', 'in', list_last_decompte)])

        cumul_ht = 0
        cumul_prec_ht = 0
        cumul_taxe = 0
        cumul_retenu_garanti = 0
        cumul_retenu_other = 0
        cumul_discount = 0
        cumul_discount_ht = 0
        cumult_avance_demarrage = 0
        cumul_net_payer = 0
        cumul_ttc = 0

        # GET cumul_ht
        for line in self.decompte_invoice_line_ids:
            if line.advance_cumul_amount >= 0:
                cumul_ht += line.advance_cumul_amount
                cumul_prec_ht += line.advance_prec_amount

        if self.amount_tax != 0:
            cumul_taxe = cumul_ht * 0.1925
        else:
            cumul_taxe = 0

        total_cumul_retenu_other = 0
        actual_retenu_other = 0
        colspan = len(self.decompte_retenus_ids)
        for dec in decomptes:  # self.decompte_id.last_decompte_id:
            # cumul_ht += dec.amount_advance_actual
            # cumul_taxe += dec.amount_tax
            cumul_discount += dec.amount_discount
            # cumul_discount_ht += dec.amount_total_untaxed_discount
            # cumul_retenu_garanti += dec.guarantee_deposit
            # cumul_retenu_other += dec.amount_total_retained
            # cumul_net_payer += dec.amount_net_ht
            # cumul_ttc += dec.amount_advance_actual_total
            for r in dec.decompte_retenus_ids:
                total_cumul_retenu_other += r.amount

        for ret in self.decompte_retenus_ids:
            actual_retenu_other += ret.amount

        cumul_discount_ht = cumul_ht - cumul_discount
        if self.guarantee_deposit != 0:
            cumul_retenu_garanti = cumul_ht * self.guarantee_deposit_rate / 100  # 0.05

        if self.amount_total_retained != 0:
            cumul_retenu_other = actual_retenu_other + cumul_prec_ht * 0.1  # actual_retenu_other + total_cumul_retenu_other

        cumul_net_payer = cumul_discount_ht - cumul_retenu_garanti - cumul_retenu_other
        cumul_ttc = cumul_net_payer + cumul_taxe
        return (cumul_ht, cumul_discount, cumul_discount_ht, cumul_taxe, cumul_retenu_garanti, cumul_retenu_other,
                cumul_net_payer, cumul_ttc, colspan)

    def export_decompte_data_to_excel(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        workbook = xlwt.Workbook(encoding="UTF-8")
        worksheet = workbook.add_sheet('DATA LIGNE DECOMPTE ' + self.name or "", cell_overwrite_ok=True)
        style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        file_name = "decompte_" + self.project_id.name + "_" + self.name + ".xls"

        # entete deocmpte
        worksheet.write(1, 0, "PROJET", style_text_wrap_font_bold_black_color)  # ligne 1
        worksheet.write(1, 1, self.project_id.name, style_text_wrap_font_bold_black_color)

        worksheet.write(2, 0, "OBJET", style_text_wrap_font_bold_black_color)  # ligne 2
        worksheet.write(2, 1, self.project_id.object, style_text_wrap_font_bold_black_color)

        worksheet.write(3, 0, "COMMANDE N°", style_text_wrap_font_bold_black_color)  # ligne 3
        worksheet.write(3, 1, self.origin, style_text_wrap_font_bold_black_color)

        worksheet.write(4, 0, "CLIENT", style_text_wrap_font_bold_black_color)  # ligne 4
        worksheet.write(4, 1, self.partner_id.name, style_text_wrap_font_bold_black_color)

        worksheet.write(5, 0, "DECOMPTE N", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(5, 1, self.decompte_manual_number, style_text_wrap_font_bold_black_color)

        worksheet.write(5, 0, "DECOMPTE N", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(5, 1, self.decompte_manual_number, style_text_wrap_font_bold_black_color)

        # Add Titre
        tilte = ['id', 'ref', 'description', 'qty', 'unite', 'PV.Unit', 'Rem(%)', 'Total HT', 'Qty Prec', 'Qty actuel',
                 'Qty cumul', 'Prec HT', 'Actuel HT', 'Cumul HT']
        col_width = 128 * 30
        col = 0

        for tl in tilte:
            worksheet.write(7, col, tl, style_text_wrap_font_bold_black_color)
            worksheet.col(col).width = col_width
            col += 1

        # Format Date
        style1 = xlwt.XFStyle()
        style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = xlwt.XFStyle()
        style2.num_format_str = '$#,##0.00'

        # Format Float
        style3 = xlwt.XFStyle()
        style3.num_format_str = '0.00'

        # Add Data body content
        row = 8
        count_section_line = 0
        count_single_line = 0
        # merge_format = workbook.add_format({
        #     'bold': 1,
        #     'border': 1,
        #     'align': 'center',
        #     'valign': 'vcenter',
        #     'fg_color': 'yellow'})

        for line in self.decompte_invoice_line_ids:
            if line.display_type == "line_section":
                count_section_line = line.item
                count_single_line = count_section_line + 1
                worksheet.write(row, 0, line.item or "", style_text_wrap_font_bold_black_color)
                worksheet.write_merge(row, row, 1, len(tilte), line.name or "", style_text_wrap_font_bold_black_color)
                row = row + 1
            else:
                if line.advance_actual_amount >= 0:
                    worksheet.write(row, 0, str(line.id) or "")
                    worksheet.write(row, 1, str(count_section_line) + "." + str(count_single_line), style1)
                    worksheet.write(row, 2, line.name or "")
                    worksheet.write(row, 3,
                                    str('{0:,.2f}'.format(line.sale_line_id.product_uom_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 4, line.uom_id.name or "")
                    worksheet.write(row, 5, line.sale_line_id.price_unit)
                    worksheet.write(row, 6, str(round(line.sale_line_id.discount, 2)).replace('.', ',') or "", style3)
                    worksheet.write(row, 7, int(line.sale_line_id.product_uom_qty * line.sale_line_id.price_unit))
                    worksheet.write(row, 8, str('{0:,.2f}'.format(line.advance_prec_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 9, str('{0:,.2f}'.format(line.advance_actual_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 10, str('{0:,.2f}'.format(line.advance_cumul_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 11, line.advance_prec_amount)
                    worksheet.write(row, 12, line.advance_actual_amount)
                    worksheet.write(row, 13, line.advance_actual_amount)
                    worksheet.write(row, 14, line.advance_cumul_amount)
                    row = row + 1
                    count_single_line += 1
        row += 1
        worksheet.write(row, 0, "Libelle", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, "Actuel", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, "Cumul", style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Total Hors Taxe", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_advance_actual, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[0], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Remise(" + str('{0:,.2f}'.format(self.discount)).replace('.', ',') + " %)",
                        style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 2, self.amount_discount, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[1], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Montant Total Remise Hors Taxes", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_total_untaxed_discount, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[2], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Taxe (TVA 19.25%°)", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_tax, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[3], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Taxe (TVA 19.25%°)", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_tax, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[3], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Retenue de Garanti (" + str('{0:,.2f}'.format(self.guarantee_deposit_rate)) + " %)",
                        style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.guarantee_deposit, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[4], style_text_wrap_font_bold_black_color)

        for ret in self.decompte_retenus_ids:
            row += 1
            worksheet.write(row, 0, ret['name'], style_text_wrap_font_bold_black_color)  # ligne 5
            worksheet.write(row, 1, ret['amount'], style_text_wrap_font_bold_black_color)
            worksheet.write(row, 2, str(self.get_cumul_value()[8]) + " - " + str(self.get_cumul_value()[5]),
                            style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Net à payer HT", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_net_ht, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[6], style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.write(row, 0, "Total TTC", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, self.amount_advance_actual_total, style_text_wrap_font_bold_black_color)
        worksheet.write(row, 2, self.get_cumul_value()[7], style_text_wrap_font_bold_black_color)

        fp = BytesIO()
        workbook.save(fp)
        self.write({'file_name': base64.encodestring(fp.getvalue()),
                    'summary_data': file_name})
        fp.close()

        return {}


class DecompteInvoiceLine(models.Model):
    """"""

    _name = "decompte.invoice.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Ligne Decompte facture"

    @api.depends('price_unit', 'discount', 'decompte_invoice_line_tax_ids', 'quantity',
                 'product_id', 'decompte_id.partner_id', 'decompte_id.currency_id', 'decompte_id.company_id',
                 'decompte_id.date_decompte', 'decompte_id.date_decompte')
    def _compute_price(self):
        for rec in self:
            currency = rec.decompte_id and rec.decompte_id.currency_id or None
            price = rec.price_unit * (1 - (rec.discount or 0.0) / 100.0)
            taxes = False
            if rec.decompte_invoice_line_tax_ids:
                taxes = rec.decompte_invoice_line_tax_ids.compute_all(price, currency, rec.quantity,
                                                                      product=rec.product_id,
                                                                      partner=rec.decompte_id.partner_id)
            rec.price_subtotal = price_subtotal_signed = taxes['total_excluded'] if taxes else rec.quantity * price
            rec.price_total = taxes['total_included'] if taxes else rec.price_subtotal
            if rec.decompte_id.currency_id and rec.decompte_id.currency_id != rec.decompte_id.company_id.currency_id:
                currency = rec.decompte_id.currency_id
                date = rec.decompte_id._get_currency_rate_date()
                price_subtotal_signed = currency._convert(price_subtotal_signed, rec.decompte_id.company_id.currency_id,
                                                          rec.company_id or rec.env.user.company_id,
                                                          date or fields.Date.today())
            sign = rec.decompte_id.type in ['in_refund', 'out_refund'] and -1 or 1
            rec.price_subtotal_signed = price_subtotal_signed * sign

    @api.model
    def _default_account(self):
        if self.product_id.categ_id.property_account_income_categ_id:
            return self.product_id.categ_id.property_account_income_categ_id.id
        if self._context.get('journal_id'):
            journal = self.env['account.journal'].browse(self._context.get('journal_id'))
            if self._context.get('type') in ('out_invoice', 'in_refund'):
                return journal.default_account_id.id
            return journal.default_account_id.id
        return False

    def _get_price_tax(self):
        for l in self:
            l.price_tax = l.price_total - l.price_subtotal

    name = fields.Text(string='Description', required=True)
    origin = fields.Char(string='Source Document',
                         help="Reference of the document that produced this invoice.")
    sequence = fields.Integer(default=10,
                              help="Gives the sequence of this line when displaying the invoice.")
    decompte_id = fields.Many2one('decompte.invoice', string='Décompte',
                                  ondelete='cascade', index=True)
    currency_id = fields.Many2one('res.currency', related='decompte_id.currency_id', store=True, related_sudo=False,
                                  readonly=False)
    company_currency_id = fields.Many2one('res.currency', related='decompte_id.company_currency_id', readonly=True,
                                          related_sudo=False)

    uom_id = fields.Many2one('uom.uom', string=_('Udm'),
                             ondelete='set null', index=True, oldname='uos_id')
    product_id = fields.Many2one('product.product', string=_('Product'),
                                 ondelete='restrict', index=True)
    product_image = fields.Binary('Product Image', related="product_id.image_1920", store=False, readonly=True)
    account_id = fields.Many2one('account.account', string='Account', domain=[('deprecated', '=', False)],
                                 default=_default_account,
                                 help="The income or expense account related to the selected product.")
    price_unit = fields.Float(string=_("PU"), required=True, digits='Product Price', tracking=True)
    price_subtotal = fields.Monetary(string='Amount (without Taxes)',
                                     store=True, readonly=True, compute='_compute_price',
                                     help="Total amount without taxes")

    price_total = fields.Monetary(string='Amount (with Taxes)',
                                  store=True, readonly=True, compute='_compute_price', help="Total amount with taxes")
    price_subtotal_signed = fields.Monetary(string='Amount Signed', currency_field='company_currency_id',
                                            store=True, readonly=True, compute='_compute_price',
                                            help="Total amount in the currency of the company, negative for credit note.")
    price_tax = fields.Monetary(string='Tax Amount', compute='_get_price_tax', store=False)
    quantity = fields.Float(string='Quantity', digits='Product Unit of Measure', required=True, tracking=True,
                            default=1)
    discount = fields.Float(string=_('Remise (%)'), digits='btp_coef', default=0.0)
    decompte_invoice_line_tax_ids = fields.Many2many('account.tax',
                                                     'decompte_account_invoice_line_tax', 'decompte_invoice_line_id',
                                                     'tax_id',
                                                     string='Taxes',
                                                     )

    advance_prec_qty = fields.Float(string=_("Quantité précedent"), default=0, tracking=True, help="")
    advance_actual_qty = fields.Float(string=_("Quantité Actuelle"), default=0, tracking=True, help="")
    advance_cumul_qty = fields.Float(string=_("Cumul Quantité"), default=0, tracking=True, help="")

    advance_prec_amount = fields.Float(string=_("Montant précedent"), compute="_compute_amount_advance", store=True,help="")
    advance_actual_amount = fields.Float(string=_("Montant Actuelle"), compute="_compute_amount_advance", store=True,tracking=True, help="")
    advance_cumul_amount = fields.Float(string=_("Cumul Montant"), compute="_compute_amount_advance", store=True,help="")

    advance_prec_qty_rate = fields.Float(string=_("Taux préc"), default=0, help="")
    advance_actual_qty_rate = fields.Float(string=_("Taux Act"), default=0, help="")
    avancement_qty_rate = fields.Float(string=_("Avancement"), default=0, help="")

    advance_prec_amount_rate = fields.Float(string=_("Mtant préc."), compute="_compute_amount_advance", store=True,help="")
    advance_actual_amount_rate = fields.Float(string=_("Mtant Act."), compute="_compute_amount_advance", store=True, help="")
    avancement_amount_rate = fields.Float(string=_("Mtant Avancmt"), compute="_compute_amount_advance", store=True,help="")

    realisation_rate = fields.Float(string=_("Taux realisation"), compute="_compute_realisation_rate", strore=True)

    amount_section = fields.Float(string=_("Montant Section"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), help="")

    sale_line_id = fields.Many2one("sale.order.line", string=_("ligne commande"), help="")
    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    is_line_retenu = fields.Boolean(default=False)
    display_type = fields.Selection([
        ('line_section', "Section"),
        ('line_note', "Note")], default=False, help="Technical field for UX purpose.")

    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)

    def get_quantity_realisee_task(self):
        for rec in self:
            if rec.task_id:
                rec.task_id.set_quantity_realise_task()
                qty_realise_task = rec.task_id.quantity_realise
                return qty_realise_task - rec.advance_prec_qty
        return 0

    @api.depends("advance_cumul_qty", "quantity")
    def _compute_realisation_rate(self):
        for rec in self:
            rec.realisation_rate = 0
            if rec.quantity != 0:
                rec.realisation_rate = (rec.advance_cumul_qty / rec.quantity) * 100

    @api.depends("decompte_id", "decompte_id.decompte_number", "write_date", "price_unit", "advance_actual_qty",
                 "advance_prec_qty", "advance_actual_qty","advance_actual_qty","advance_actual_qty_rate","avancement_qty_rate")
    def _compute_amount_advance(self):
        for rec in self:
            rec.advance_actual_amount = rec.price_unit * rec.advance_actual_qty  * (1 - (rec.discount or 0.0) / 100.0)
            rec.advance_prec_amount = rec.price_unit * rec.advance_prec_qty  * (1 - (rec.discount or 0.0) / 100.0)
            rec.advance_cumul_amount = rec.price_unit * rec.advance_cumul_qty * (1 - (rec.discount or 0.0) / 100.0)

            rec.advance_prec_amount_rate = (rec.price_unit * rec.quantity * (1 - (rec.discount or 0.0) / 100.0)) * rec.advance_prec_qty_rate / 100
            rec.advance_actual_amount_rate = (rec.price_unit * rec.quantity * (1 - (rec.discount or 0.0) / 100.0)) * rec.advance_actual_qty_rate / 100
            rec.avancement_amount_rate = (rec.price_unit * rec.quantity * (1 - (rec.discount or 0.0) / 100.0)) * rec.avancement_qty_rate / 100

    def compute_qty_advance(self):
        for rec in self:
            # decomptes = self.env['decompte.invoice'].search([('project_id','=',self.project_id.id),
            #                                                  ('sale_order_id','=',self.decompte_id.sale_order_id.id),
            #                                                  ('state','in',['close']),
            #                                                  ('id','<',self.decompte_id.id)],
            #                                                 order="id asc")
            total_qty_prec = 0
            total_qty_rate_prec = 0
            qty_prec = 0
            total_qty_cumul = 0
            total_avancement_qty_rate = 0
            for d in rec.decompte_id.last_decompte_id:
                for line in d.decompte_invoice_line_ids:
                    if line.product_id.id == rec.product_id.id and line.task_id.id == rec.task_id.id:
                        total_qty_prec += line.advance_cumul_qty
                        total_qty_cumul += line.advance_cumul_qty

                        total_qty_rate_prec += line.advance_actual_qty_rate
                        total_avancement_qty_rate += (rec.advance_actual_qty_rate - line.advance_actual_qty_rate)

            advance_actual_qty = round((rec.advance_actual_qty_rate * rec.quantity) / 100, 2)

            if rec.decompte_id.last_decompte_id:
                # rec.write({'advance_actual_qty': advance_actual_qty})
                rec.write({'advance_prec_qty': total_qty_prec})
                rec.write({'advance_cumul_qty': total_qty_cumul + rec.advance_actual_qty})

                rec.write({'advance_prec_qty_rate': total_qty_rate_prec})
                rec.write({'avancement_qty_rate': total_avancement_qty_rate})
            else:
                rec.write({'advance_cumul_qty': rec.advance_prec_qty + rec.advance_actual_qty})
                rec.write({'advance_prec_qty_rate': 0})
                rec.write({'avancement_qty_rate': rec.advance_actual_qty_rate})

    @api.model
    def create(self, vals):
        if vals.get('display_type', self.default_get(['display_type'])['display_type']):
            vals.update(price_unit=0, account_id=False, quantity=1)
        return super(DecompteInvoiceLine, self).create(vals)

    def write(self, values):
        if 'display_type' in values and self.filtered(lambda line: line.display_type != values.get('display_type')):
            raise UserError(
                "You cannot change the type of an invoice line. Instead you should delete the current line and create a new line of the proper type.")
        return super(DecompteInvoiceLine, self).write(values)

    # _sql_constraints = [
    #     ('accountable_required_fields',
    #      "CHECK( (price_unit != 0 AND account_id IS NULL and quantity != 0) )",
    #      "Missing required account on accountable invoice line........."),
    #     #
    #     # ('non_accountable_fields_null',
    #     #  "CHECK(display_type IS NULL OR (price_unit = 0 AND account_id IS NULL and quantity = 0))",
    #     #  "Forbidden unit price, account and quantity on non-accountable invoice line"),
    # ]

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id', '=', id_product_template)], limit=1)
        return product

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id


# class AccountInvoiceTax(models.Model):
#     """"
#     """
#
#     _inherit = "account.invoice.tax"
#
#     decompte_id = fields.Many2one('decompte.invoice', string=_("Décompte"),
#                                   ondelete='cascade', index=True)


class AccountPayment(models.Model):
    """ """
    _inherit = "account.payment"

    project_id = fields.Many2one("project.project", string=_("Projet"),
                                 help="Indique le projet par rapport auquel on fait le payment")


class DecompteRetenus(models.Model):
    """ Class Decompte retenu """

    _name = "decompte.retenus"
    _description = "Decompte retenu"

    name = fields.Char(string=_("Nom"), help="")
    description = fields.Text(string=_("Description"), help="")
    amount = fields.Float(string=_("Montant"), help="")
    rate = fields.Float(string=_("Taux"), help="")
    date = fields.Date(string=_("Date"), default=date.today(), help="")
    decompte_id = fields.Many2one("decompte.invoice", string=_("Décompte"))
    product_id = fields.Many2one('product.product', string=_('Produit'), index=True)
    caution_id = fields.Many2one("btp.caution", string=_("Caution"))
    amount_total_untaxed_discount = fields.Float(string=_("Montant total rémisé"),
                                                 related="decompte_id.amount_total_untaxed_discount",
                                                 store=True)

    @api.onchange("decompte_id")
    def onchange_decompte_id(self):
        for rec in self:
            if rec.decompte_id.date_decompte:
                rec.date = rec.decompte_id.date_decompte
                if rec.rate != 0:
                    rec.amount = rec.decompte_id.amount_total_untaxed_discount * rec.rate / 100

    @api.onchange("decompte_id", "rate")
    def onchange_decompte_new_id(self):
        for rec in self:
            if rec.decompte_id:
                if rec.rate != 0:
                    rec.amount = rec.decompte_id.amount_total_untaxed_discount * rec.rate / 100

    def compute_amount(self):
        for rec in self:
            if rec.decompte_id:
                if rec.rate != 0:
                    rec.amount = rec.decompte_id.amount_total_untaxed_discount * rec.rate / 100


class DecompteAdvance(models.Model):
    _name = "decompte.advance.invoice"
    _description = "Decompte des Avancement travaux"

    name = fields.Char(string=_("Nom"), help="")
    date = fields.Date(string=_("Date"), help="")
    state = fields.Selection([('open', 'Brouillon'), ('done', 'Terminé')], default="open", string=_("Status"))
    sale_order_id = fields.Many2one("sale.order", string=_("Devis"))
    project_id = fields.Many2one("project.project", string=_("Projet"))
    decompte_id = fields.Many2one("decompte.invoice", string=_("Decompte"), help="")
    invoice_id = fields.Many2one("account.move", string=_("Facture"))
    tax_ids = fields.Many2many('account.tax', string='Taxes', )
    amount_total = fields.Float(string=_("Montant TTC"), compute="_compute_all", store=True)
    amount_total_untaxed = fields.Float(string=_("Montant HT"), compute="_compute_all", store=True)
    amount_tax = fields.Float(string=_("Montant Taxe"), compute="_compute_all", store=True)
    amount_net_ht = fields.Float(string=_("Net à payer HT"), store=True, readonly=True, compute='_compute_all')
    discount = fields.Float(string=_("Remise"), default=0)
    amount_discount = fields.Float(string=_("Remise"), compute="_compute_all", store=True)
    amount_total_untaxed_discount = fields.Float(string=_("Montant total rémisé"), compute="_compute_all",
                                                 store=True)
    lines_ids = fields.One2many("decompte.advance.invoice.line", "decompte_advance_id", string=_("Line advance"),
                                help="")
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)
    rate_guaranteed_holdback = fields.Float(string=_("Taux retenue de garantie"))
    guaranteed_holdback = fields.Float(string=_("Retenue de garantie"))
    payment_term_id = fields.Many2one("account.payment.term", string=_("Condition de paiement"), help="")
    amount_total_retained = fields.Float(string=_("Autre retenue"), related="decompte_id.amount_total_retained",
                                         store=True,
                                         help=u"Represente 5 à 10% du montant de marché")
    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    @api.depends("lines_ids")
    def _compute_all(self):
        self.amount_total_untaxed = sum(line.amount_to_paid for line in self.lines_ids)
        self.amount_discount = self.amount_total_untaxed * self.discount / 100
        self.amount_total_untaxed_discount = self.amount_total_untaxed - self.amount_discount
        self.guaranteed_holdback = self.amount_total_untaxed * self.rate_guaranteed_holdback / 100
        self.amount_net_ht = self.amount_total_untaxed_discount - self.guaranteed_holdback - self.amount_total_retained
        self.amount_tax = sum(line.amount * self.amount_total_untaxed_discount / 100 for line in self.tax_ids)
        self.amount_total = self.amount_net_ht + self.amount_tax

    def actual_compute(self):
        for rec in self:
            rec.amount_total_untaxed = sum(line.amount_to_paid for line in rec.lines_ids)
            rec.amount_discount = rec.amount_total_untaxed * rec.discount / 100
            rec.amount_total_untaxed_discount = rec.amount_total_untaxed - rec.amount_discount
            rec.guaranteed_holdback = rec.amount_total_untaxed * rec.rate_guaranteed_holdback / 100
            rec.amount_net_ht = rec.amount_total_untaxed_discount - rec.guaranteed_holdback - rec.amount_total_retained
            rec.amount_tax = sum(line.amount * rec.amount_total_untaxed_discount / 100 for line in rec.tax_ids)
            rec.amount_total = rec.amount_net_ht + rec.amount_tax

    def set_done(self):
        self.write({'state': 'done'})

    def set_open(self):
        self.write({'state': 'open'})

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.company_id.currency_id.symbol:
            symbol = self.company_id.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn

    def generate_qr_code(self):
        for rec in self:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(
                "Société: " + rec.company_id.name or "" + " \n - Avance Decompte: " + rec.name or "" + " \n - Client: " + rec.decompte_id.partner_id.name or "" + " \n - Montant Decompte: " + str(
                    rec.amount_total))
            qr.make(fit=True)
            img = qr.make_image()
            temp = BytesIO()
            img.save(temp, format="PNG")
            qr_image = base64.b64encode(temp.getvalue())
            rec.qr_code = qr_image
            rec.qr_code_url = qr_image

    def get_total_last_retenus_decompte(self):
        decomptes = self.env['decompte.invoice'].search(
            [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
        total = 0
        for dec in decomptes:
            for ret in dec.decompte_retenus_ids:
                total = total + ret.amount
        return int(total) - self.get_total_retenus()

    def get_total_retenus(self):
        total = 0
        for ret in self.decompte_retenus_ids:
            total = total + ret.amount

        return int(total)

    def get_total_travaux(self):
        return int(self.amount_advance_actual) + self.get_total_retenus()

    def get_total_general_decompte_ht(self):
        return int(self.amount_advance_actual)

    def get_taux_realisation(self):
        total_qty_prev = 0
        total_qty_realisee = 0
        rate = 0
        for rec in self.decompte_invoice_line_ids:
            total_qty_prev = total_qty_prev + rec.quantity
            total_qty_realisee = total_qty_realisee + rec.advance_prec_qty + rec.advance_actual_qty

        if total_qty_prev != 0:
            rate = total_qty_realisee / total_qty_prev * 100

        return round(rate, 2)

    def action_create_invoice_advance(self):
        if not self.invoice_id or len(self.invoice_id) == 0:
            self.actual_compute()
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            sale = self.sale_order_id
            invoice = self.env['account.move'].create({'ref': str(self.project_id.partner_id.id) or '',
                                                       'move_type': 'out_invoice',
                                                       'narration': sale.name,
                                                       'currency_id': sale.pricelist_id.currency_id.id,
                                                       'campaign_id': sale.campaign_id.id,
                                                       'medium_id': sale.medium_id.id,
                                                       'source_id': sale.source_id.id,
                                                       'invoice_user_id': sale.user_id and sale.user_id.id,
                                                       'team_id': sale.team_id.id,
                                                       'partner_id': sale.partner_invoice_id.id,
                                                       'partner_shipping_id': sale.partner_shipping_id.id,
                                                       'fiscal_position_id': sale.fiscal_position_id.id or sale.partner_invoice_id.property_account_position_id.id,
                                                       'journal_id': default_journal_id.id,
                                                       # company comes from the journal
                                                       'invoice_origin': sale.name,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'invoice_line_ids': [],
                                                       'invoice_date': sale.date_order,
                                                       'invoice_date_due': sale.validity_date,
                                                       'journal_id': default_journal_id.id,
                                                       'company_id': sale.company_id.id,
                                                       'decompte_id': self.decompte_id.id,
                                                       'user_id': self.project_id.user_id.id,
                                                       'project_id': self.project_id.id,
                                                       }
                                                      )
            cpt_item = 1
            for line in self.lines_ids:
                invoice.write({'invoice_line_ids': [(0, 0,
                                                     {'product_id': line.product_id.id,
                                                      'name': line.name,
                                                      'quantity': 1,
                                                      'price_unit': line.amount_to_paid,
                                                      'discount': self.discount,
                                                      'product_uom_id': line.product_id.uom_id.id,
                                                      'tax_ids': [(6, 1, self.tax_ids.ids)],
                                                      'rate': line.rate,
                                                      'sale_line_ids': False,
                                                      'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                      'account_analytic_id': self.project_id.analytic_account_id.id,
                                                      'move_id': invoice.id}

                                                     )]})
                cpt_item += 1
            if self.guaranteed_holdback != 0:
                invoice.write({'invoice_line_ids': [
                    (0, 0, {'product_id': line.product_id.id,
                            'name': line.name,
                            'quantity': 1,
                            'price_unit': line.amount_to_paid,
                            'discount': self.discount,
                            'product_uom_id': line.product_id.uom_id.id,
                            'tax_ids': [(6, 1, self.tax_ids.ids)],
                            'rate': line.rate,
                            'sale_line_ids': False,
                            'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                            'account_analytic_id': self.project_id.analytic_account_id.id,
                            'move_id': invoice.id}
                     )]})

            sale._get_invoiced()
            invoice.write({'decompte_number': self.name, 'decompte_id': self.decompte_id.id})
            self.write({'invoice_id': invoice.id})
        else:
            # Facture deja creer non encore payé
            invoice = self.invoice_id
            if invoice and invoice.state in ['draft', 'open']:
                invoice.write({'invoice_line_ids': [(5, 0)]})
                for line in self.lines_ids:
                    invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                'name': line.name,
                                                                'quantity': 1,
                                                                'uom_id': line.product_id.uom_id.id,
                                                                'rate': line.rate,
                                                                'price_unit': line.amount_to_paid,
                                                                'discount': self.discount,
                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                'invoice_id': invoice.id,
                                                                'sale_line_id': False,
                                                                'decompte_line_id': False,
                                                                'tax_ids': [(6, 1, self.tax_ids.ids)],
                                                                'account_analytic_id': self.project_id.analytic_account_id.id,
                                                                })]})

        action = self.env['ir.actions.actions']._for_xml_id('account.action_move_out_invoice_type')
        action['domain'] = str([('id', 'in', invoice.ids)])
        action_vals = {
            'name': _('Facture'),
            'domain': [('id', 'in', invoice.ids)],
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        _logger.info("..........action_vals....." + str(action_vals))
        if len(invoice) == 1:
            action_vals.update({'res_id': invoice[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action

    def btp_invoice_action(self):
        invoice = False
        if self.invoice_id:
            invoice = self.invoice_id

        action = self.env['ir.actions.actions']._for_xml_id('account.action_move_out_invoice_type')
        action['context'] = {'default_project_id': self.project_id.id}
        if invoice:
            action['domain'] = str([('id', 'in', invoice.ids)])
        if len(invoice) == 1:
            action.update({'res_id': invoice[0].id, 'view_mode': 'form'})
        else:
            action['view_mode'] = 'tree,form'
        return action

    def separateur_millier(self, n, sep="."):
        s = str(int(n))

        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def button_print_decompte_advance_invoice(self):
        return  self.env.ref('btp.btp_decompte_advance_report').report_action(self.invoice_id.id)


class DecompteAdvanceLine(models.Model):
    _name = "decompte.advance.invoice.line"
    _description = "Ligne Decompte des Avancement travaux"

    name = fields.Char(string=_("Description"), help="")
    decompte_advance_id = fields.Many2one("decompte.advance.invoice", string=_("Avance decompte"))
    product_id = fields.Many2one('product.product', string=_('Produit'),
                                 ondelete='restrict', index=True)
    rate = fields.Float(string=_("Taux"))
    amount_total = fields.Float(string=_("Montant marché"))
    amount_to_paid = fields.Float(string=_("Montant à payé"))
    item = fields.Integer(string=_("Item"))

    @api.onchange("amount_total", "rate")
    def onchange_rate(self):
        self.amount_to_paid = self.rate * self.amount_total / 100

    @api.onchange("product_id")
    def onchange_product(self):
        self.name = self.product_id.name

