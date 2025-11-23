# -*- coding: utf-8 -*-

'''
Created on 14 Juin. 2018

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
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
from odoo.addons import decimal_precision as dp
from . import integerToWord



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
    'out_invoice': 'out_refund',        # Customer Invoice
    'in_invoice': 'in_refund',          # Vendor Bill
    'out_refund': 'out_invoice',        # Customer Credit Note
    'in_refund': 'in_invoice',          # Vendor Credit Note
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

    
    @api.depends('decompte_invoice_line_ids.price_subtotal','decompte_invoice_line_ids.advance_actual_amount',
                 'currency_id', 'company_id', 'date_decompte', 'type') #'tax_line_ids.amount', 'tax_line_ids.amount_rounding'
    def _compute_amount(self):
        for rec in self:
            round_curr = rec.currency_id.round
            rec.amount_untaxed = sum(line.price_subtotal for line in rec.decompte_invoice_line_ids)
            rec.amount_advance_actual = sum(line.advance_actual_amount for line in rec.decompte_invoice_line_ids)
            rec.amount_tax = sum(round_curr(line.amount*rec.amount_advance_actual/100) for line in rec.decompte_invoice_line_ids.decompte_invoice_line_tax_ids)
            rec.amount_total = rec.amount_untaxed + rec.amount_tax
            rec.amount_advance_actual_total = rec.amount_advance_actual + rec.amount_tax
            amount_total_company_signed = rec.amount_total
            amount_untaxed_signed = rec.amount_untaxed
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
        track_visibility='onchange', copy=False,
        help=" * The 'Draft' status is used when a user is encoding a new and unconfirmed Invoice.\n"
             " * The 'Open' status is used when user creates invoice, an invoice number is generated. It stays in the open status till the user pays the invoice.\n"
             " * The 'In Payment' status is used when payments have been registered for the entirety of the invoice in a journal configured to post entries at bank reconciliation only, and some of them haven't been reconciled with a bank statement line yet.\n"
             " * The 'Paid' status is set automatically when the invoice is paid. Its related journal entries may or may not be reconciled.\n"
             " * The 'Cancelled' status is used when user cancel invoice.")
    date_decompte = fields.Date(string=_('Date décompte'),
                               readonly=True, states={'draft': [('readonly', False)]}, index=True,
                               help="Keep empty to use the current date", copy=False)
    invoice_count = fields.Integer(string=_("Facture générée"), compute="_compute_invoice_count")

    partner_id = fields.Many2one("res.partner", string=_("Client"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    origin = fields.Char(string=_("Origine"), help="Origine décompte")
    sale_order_id = fields.Many2one("sale.order", string=_("Cotation origine"), help="")
    account_invoice_ids = fields.Many2many("account.move", string=_("Facture lié"), help="")
    decompte_number = fields.Char(string=_("Numéro décompte"), help="")

    decompte_invoice_line_ids = fields.One2many('decompte.invoice.line', 'decompte_id', string=_('Ligne décompte'),
                                       readonly=True, states={'draft': [('readonly', False)]}, copy=True)
    # tax_line_ids = fields.One2many('account.invoice.tax', 'decompte_id', string='Tax Lines',
    #                                readonly=True, states={'draft': [('readonly', False)]}, copy=True)

    currency_id = fields.Many2one('res.currency', string='Currency',
                                  required=True, readonly=True, states={'draft': [('readonly', False)]},
                                  default=_default_currency, track_visibility='always')
    company_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string="Company Currency",
                                          readonly=True)
    journal_id = fields.Many2one('account.journal', string='Journal',
                                 required=True, readonly=True, states={'draft': [('readonly', False)]},
                                 default=_default_journal,
                                 )
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True, states={'draft': [('readonly', False)]},
                                 default=lambda self: self.env['res.company']._company_default_get('account.move'))
    move_id = fields.Many2one('account.move', string='Journal Entry',
                              readonly=True, index=True, ondelete='restrict', copy=False,
                              help="Link to the automatically generated Journal Items.")
    account_id = fields.Many2one('account.account', string='Account',
                                 readonly=True, states={'draft': [('readonly', False)]},
                                  help="The partner account used for this invoice.")

    amount_untaxed = fields.Monetary(string='Montant hors taxe',store=True, readonly=True, compute='_compute_amount', track_visibility='always')
    amount_advance_actual = fields.Monetary(string='Montant Actuel hors taxe',store=True, readonly=True, compute='_compute_amount', track_visibility='always')
    amount_untaxed_signed = fields.Monetary(string='Montant hors taxe en devise société',
                                            currency_field='company_currency_id',
                                            store=True, readonly=True, compute='_compute_amount')

    amount_tax = fields.Monetary(string=_('Taxe'),
                                 store=True, readonly=True, compute='_compute_amount')
    amount_total = fields.Monetary(string=_('Montant Total'),store=True, readonly=True, compute='_compute_amount')
    amount_advance_actual_total = fields.Monetary(string=_('Montant Avance Total'),store=True, readonly=True, compute='_compute_amount')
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
    ], readonly=True, states={'draft': [('readonly', False)]}, index=True, change_default=True,
        default=lambda self: self._context.get('type', 'out_invoice'),
        track_visibility='always')
    user_id = fields.Many2one('res.users', string=_("Responsable"), track_visibility='onchange',
                              readonly=True, states={'draft': [('readonly', False)]},
                              default=lambda self: self.env.user, copy=False)

    comment = fields.Text('Additional Information', readonly=True, states={'draft': [('readonly', False)]})
    decompte_retenus_ids = fields.One2many("decompte.retenus","decompte_id", string=_("Retenus"))



    
    @api.depends("project_id","state")
    def _compute_name(self):
        for rec in self:
            decomptes = self.env['decompte.invoice'].search(
                [('project_id', '=', self.project_id.id), ('state', '=', 'close')])

            if rec.project_id and rec.project_id.sale_order_id:
                rec.name = rec.project_id.sale_order_id.name +"."+ str(len(decomptes)+1)

            else:
                rec.name = "New"

    def _get_currency_rate_date(self):
        return self.date_decompte


    def set_closed(self):
        for rec in self:
            for line in rec.decompte_invoice_line_ids:
                line.compute_qty_advance()

            rec.write({'state': 'close'})

    def set_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})


    def update_qty_advance(self):
        for line in self.decompte_invoice_line_ids:
            line.compute_qty_advance()

        self.add_caution_garanti_line_retenu()
        self.add_line_retenus_invoice()


    def generate_decompte_number(self):
        sale_number = self.project_id.sale_order_id.sale_number
        decomptes = self.env['decompte.invoice'].search([('project_id','=',self.project_id.id),('state','=','close')])
        self.write({'decompte_number':sale_number+"."+str(len(decomptes)+1),'name':sale_number+"."+str(len(decomptes)+1)})


    def test_activity_quantity_changed(self, activity):
        result = False
        for task in activity.task_ids:
            for line in self.decompte_invoice_line_ids:
                if line.task_id and task.id == line.task_id.id:
                    if line.advance_actual_qty != 0:
                        result = True
        return result

    def get_last_retenus_decompte(self):
        decomptes = self.env['decompte.invoice'].search( [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
        list_all = []
        ligne = []

        for dec in decomptes:
            for ret in dec.decompte_retenus_ids:
                ligne.append({'name':ret.name,'amount':ret.amount})
        list_all.append({'ligne':ligne})

        return list_all


    def get_total_last_retenus_decompte(self):
        decomptes = self.env['decompte.invoice'].search( [('project_id', '=', self.project_id.id), ('state', '=', 'close')])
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
            rate = total_qty_realisee/total_qty_prev * 100

        return round( rate ,2)


    def action_create_decompte_invoice(self):
        invoice = self.env['account.move'].search( [('decompte_id', '=', self.id)])
        if not invoice:
            if not self.account_id and len(self.project_id.sale_order_id) == 0 or self.project_id.sale_order_id.state not in ['sale','deliver','deliver_not_paid']:
                raise Warning(_("Veuillez d'abord générer le dévis du projet "+str(self.project_id.name or " ")+" ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.project_id.sale_order_id.id)

            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                        'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                        'invoice_date_due': sale.validity_date,
                                                        'type': 'out_invoice',
                                                        'currency_id': sale.currency_id.id,
                                                        'invoice_origin': sale.name,
                                                        'project_id': self.project_id.id,
                                                        'invoice_payment_term_id': sale.payment_term_id.id,
                                                        'journal_id': self.env['account.move']._get_default_journal().id,
                                                        'company_id': sale.company_id.id,
                                                       'type_decompte_generate':'single',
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
                                                        'name': "facture suivant décompte numéro " +(self.decompte_number or ""),
                                                        'quantity': 1,
                                                        'product_uom_id': self.env.ref("btp.product_product_decompte").uom_id.id,
                                                        'rate': 100,
                                                        'price_unit': self.get_total_general_decompte_ht(),
                                                        'discount': 0,
                                                        'account_id': self.env.ref("btp.product_product_decompte").categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'sale_line_id': False,
                                                        'decompte_line_id': False,
                                                        'item': 1,
                                                        'is_line_retenu': False,
                                                        })]})
            invoice._recompute_tax_lines()
            invoice.write({'decompte_number': self.decompte_number, 'decompte_id': self.id})

        else:
            # Facture deja creer non encore payé
            if invoice and invoice.state in ['draft', 'open']:
                for line_invoice in invoice.invoice_line_ids:
                    if self.env.ref("btp.product_product_decompte").id == line_invoice.product_id.id:
                        line_invoice.write({
                                            'price_unit': self.get_total_general_decompte_ht(),
                                            })

                invoice._recompute_tax_lines()

        self.env.user.notify_info(message=_(u"Facture généré avec succès !"),
                                  title="INFOS", sticky="red")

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





    #Generer decompte partielle
    def action_create_invoice(self):
        invoice = self.env['account.move'].search([('decompte_id', '=', self.id),('type_decompte_generate','=','single')])

        if not invoice: #self.state in ['draft','open']
            if not self.account_id and len(self.project_id.sale_order_id) == 0 or self.project_id.sale_order_id.state not in ['sale','deliver','deliver_not_paid']:
                raise Warning(_("Veuillez d'abord générer le dévis du projet "+str(self.project_id.name or " ")+" ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.project_id.sale_order_id.id)

            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                        'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                        'invoice_date_due': sale.validity_date,
                                                        'type': 'out_invoice',
                                                        'currency_id': sale.currency_id.id,
                                                        'invoice_origin': sale.name,
                                                        'project_id': self.project_id.id,
                                                        'invoice_payment_term_id': sale.payment_term_id.id,
                                                        'journal_id': self.env['account.move']._get_default_journal().id,
                                                        'company_id': sale.company_id.id,
                                                       'type_decompte_generate':'single',
                    })


            for line in self.decompte_invoice_line_ids:
                if line.display_type != 'line_section' :
                    # cas des ligne basé sur les taches dans la decompte
                    if line.task_id and line.task_id.activity_id and self.test_activity_quantity_changed(line.task_id.activity_id):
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
                                                                        'tax_ids': [(6, 0, line.decompte_invoice_line_tax_ids.ids)],
                                                                        'item': line.item,
                                                                        'is_line_retenu': line.is_line_retenu,
                                                                        })]})

                    else:
                        if not line.task_id: # cas des ligne non basé sur les ligne de taches dans la decompte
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
                                                                        'tax_ids': [(6, 0, line.decompte_invoice_line_tax_ids.ids)],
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
                        if not line.activity_id:# cas des ligne non basé sur les activités dans la decompte
                            invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                        'display_type': 'line_section',
                                                                        'move_id': invoice.id,
                                                                        'sale_line_id': line.sale_line_id.id,
                                                                        'decompte_line_id': line.id,
                                                                        'item': line.item,
                                                                        'is_line_retenu': line.is_line_retenu,
                                                                        }
                                                                 )]})

            invoice._recompute_tax_lines()
            self.generate_decompte_number()
            self.write({'name':self.decompte_number})
            invoice.write({'decompte_number':self.decompte_number,'decompte_id':self.id})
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


                invoice._recompute_tax_lines()

        self.env.user.notify_info(message=_(u"Facture généré avec succès !"),
                                          title="INFOS", sticky="red")
        self.update_qty_advance()
        return {}






    #Generer la decompte global
    def action_create_invoice_global(self):
        invoice = self.env['account.move'].search([('decompte_id', '=', self.id),('type_decompte_generate','=','global')])

        if not invoice:  # self.state in ['draft','open']
            if not self.account_id and len(
                    self.project_id.sale_order_id) == 0 or self.project_id.sale_order_id.state not in ['sale',
                                                                                                       'deliver',
                                                                                                       'deliver_not_paid']:
                raise Warning(_("Veuillez d'abord générer le dévis du projet " + str(
                    self.project_id.name or " ") + " ou valider le devis déjà généré !"))

            sale = self.env['sale.order'].browse(self.project_id.sale_order_id.id)

            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'type': 'out_invoice',
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'project_id': self.project_id.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': self.env['account.move']._get_default_journal().id,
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

            invoice._recompute_tax_lines()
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
                invoice._recompute_tax_lines()

        self.env.user.notify_info(message=_(u"Facture généré avec succès !"),
                                  title="INFOS", sticky="red")
        self.update_qty_advance()
        return {}


    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id),('decompte_id','=',self.id)])
        return action


    def _compute_invoice_count(self):
        for rec in self:
            invoices = self.env['account.move'].search([('project_id', '=', rec.project_id.id),('decompte_id','=',rec.id)])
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
        self.write({'state':'open'})
        self.generate_decompte_number()
        self.write({'name': self.decompte_number})
        self.update_qty_advance()


        #Permet d'ajouter les differents retenus dans le decompte
    def add_caution_garanti_line_retenu(self):
        for caution in self.project_id.caution_ids:
            if caution.type_caution == "retenu_decompte" and not self.test_caution_in_lines_retenu_decompte(caution.id):
                if (caution.rate_cumul + caution.rate) <= caution.rate_plafond:
                    self.write({'decompte_retenus_ids':[(0,0,{'name':caution.name,
                                                              'description':caution.description,
                                                              'amount': self.amount_total*caution.rate/100,
                                                              'caution_id': caution.id,
                                                              'decompte_id':self.id,
                                                              'date':self.date_decompte,
                                                              'rate': caution.rate,
                                                              })]})
                    caution.write({'rate_cumul': caution.rate_cumul + caution.rate,
                                   'amount_cumul': caution.amount_cumul + self.amount_total * caution.rate / 100})


    #ajoute les lignes de retenus daans les lignes decomptes
    def add_line_retenus_invoice(self):
        #Ajout des cautions automatiques definis depuis le projet
        self.add_caution_garanti_line_retenu()

        #ADD SECTION RETENUS /CAUTION
        item = len(self.project_id.activity_ids) + 2
        cpt = 1
        test_section_ret = False

        for line in self.decompte_invoice_line_ids:
            if line.name == 'RETENUS':
                test_section_ret = True

        if not test_section_ret:
            self.write({'decompte_invoice_line_ids':[(0, 0, {'name': 'RETENUS',
                                                                'display_type': 'line_section',
                                                                'decompte_id': self.id,
                                                                'sale_line_id': False,
                                                                'item': item*10,
                                                                'activity_id':False,
                                                             'is_line_retenu':True,
                                                                }
                                                            )]})
        #ADD LINE RETENUS DECOMPTE
        retenus = self.env['decompte.retenus'].search([('decompte_id','=',self.id)])

        product_ret = self.env['product.product'].search(['|',('default_code','in',['RET','RET1','RET2','RET3','RET4','RET5','RET6','RET7','RET8','RET9','RET10']),('name','like','Retenu')])

        for ret in retenus:
            if not ret.product_id:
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
                                                                                  'is_line_retenu':True,
                                                                                 })
                        cpt += 1
                        ret.write({'product_id':prod.id})
                        break

        self.update_line_retenus_invoice()


    def update_line_retenus_invoice(self):
        retenus = self.env['decompte.retenus'].search([('decompte_id', '=', self.id)])

        for ret in retenus:
            for line in self.decompte_invoice_line_ids:
                if ret.product_id.id == line.product_id.id:
                    line.write({'price_unit': -1* ret.amount,
                                'advance_actual_qty':1,
                                'quantity':0})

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
        return self.env.ref('btp.btp_decompte_report').report_action(self.id)

    def separateur_millier(self, n, sep = "."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s


class DecompteInvoiceLine(models.Model):
    """"""

    _name = "decompte.invoice.line"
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
                taxes = rec.decompte_invoice_line_tax_ids.compute_all(price, currency, rec.quantity, product=rec.product_id,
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
        if self._context.get('journal_id'):
            journal = self.env['account.journal'].browse(self._context.get('journal_id'))
            if self._context.get('type') in ('out_invoice', 'in_refund'):
                return journal.default_credit_account_id.id
            return journal.default_debit_account_id.id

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
    price_unit = fields.Float(string=_("PU"), required=True, digits=dp.get_precision('Product Price'))
    price_subtotal = fields.Monetary(string='Amount (without Taxes)',
                                     store=True, readonly=True, compute='_compute_price',
                                     help="Total amount without taxes")

    price_total = fields.Monetary(string='Amount (with Taxes)',
                                  store=True, readonly=True, compute='_compute_price', help="Total amount with taxes")
    price_subtotal_signed = fields.Monetary(string='Amount Signed', currency_field='company_currency_id',
                                            store=True, readonly=True, compute='_compute_price',
                                            help="Total amount in the currency of the company, negative for credit note.")
    price_tax = fields.Monetary(string='Tax Amount', compute='_get_price_tax', store=False)
    quantity = fields.Float(string='Quantity', digits=dp.get_precision('Product Unit of Measure'),
                            required=True, default=1)
    discount = fields.Float(string=_('Remise (%)'), digits=dp.get_precision('Softbati'),
                            default=0.0)
    decompte_invoice_line_tax_ids = fields.Many2many('account.tax',
                                            'decompte_account_invoice_line_tax', 'decompte_invoice_line_id', 'tax_id',
                                            string='Taxes',
                                            )

    advance_prec_qty = fields.Float(string=_("Quantité précedent"), default=0, help="")
    advance_actual_qty = fields.Float(string=_("Quantité Actuelle"), default=0,  help="")
    advance_cumul_qty = fields.Float(string=_("Cumul Quantité"), default=0, help="")

    advance_prec_amount = fields.Float(string=_("Montant précedent"), compute="_compute_amount_advance", store=True, help="")
    advance_actual_amount = fields.Float(string=_("Montant Actuelle"), compute="_compute_amount_advance", store=True, help="")
    advance_cumul_amount = fields.Float(string=_("Cumul Montant"), compute="_compute_amount_advance", store=True, help="")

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




    
    @api.depends("decompte_id","decompte_id.decompte_number","write_date","price_unit","advance_actual_qty","advance_prec_qty","advance_actual_qty")
    def _compute_amount_advance(self):
        for rec in self:
            rec.advance_actual_amount = rec.price_unit * rec.advance_actual_qty * (1 - (rec.discount or 0.0) / 100.0)
            rec.advance_prec_amount = rec.price_unit * rec.advance_prec_qty * (1 - (rec.discount or 0.0) / 100.0)
            rec.advance_cumul_amount = rec.price_unit * rec.advance_cumul_qty * (1 - (rec.discount or 0.0) / 100.0)


    def compute_qty_advance(self):
        decomptes = self.env['decompte.invoice'].search( [('project_id', '=', self.project_id.id), ('state', 'in', ['close']), ('id', '!=', self.id)], order="id asc")
        for rec in self:
            total_qty_prec = 0
            qty_prec = 0
            total_qty_cumul = 0
            for d in decomptes:
                for line in d.decompte_invoice_line_ids:
                    if line.product_id.id == rec.product_id.id:
                        total_qty_prec += line.advance_actual_qty
                        total_qty_cumul += line.advance_actual_qty
            rec.write({'advance_prec_qty':total_qty_prec})
            rec.write({'advance_cumul_qty':  total_qty_cumul + rec.advance_actual_qty})


    @api.model
    def create(self, vals):
        if vals.get('display_type', self.default_get(['display_type'])['display_type']):
            vals.update(price_unit=0, account_id=False, quantity=0)

        return super(DecompteInvoiceLine, self).create(vals)


    def write(self, values):
        if 'display_type' in values and self.filtered(lambda line: line.display_type != values.get('display_type')):
            raise UserError(
                "You cannot change the type of an invoice line. Instead you should delete the current line and create a new line of the proper type.")
        return super(DecompteInvoiceLine, self).write(values)

    _sql_constraints = [
        ('accountable_required_fields',
         "CHECK(display_type IS NOT NULL OR account_id IS NOT NULL)",
         "Missing required account on accountable invoice line."),

        ('non_accountable_fields_null',
         "CHECK(display_type IS NULL OR (price_unit = 0 AND account_id IS NULL and quantity = 0))",
         "Forbidden unit price, account and quantity on non-accountable invoice line"),
    ]

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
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

    project_id = fields.Many2one("project.project", string=_("Projet"), help="Indique le projet par rapport auquel on fait le payment")



class DecompteRetenus(models.Model):
    """ Class Decompte retenu """

    _name = "decompte.retenus"
    _description = "Decompte retenu"

    name = fields.Char(string=_("Nom"), help="")
    description = fields.Text(string=_("Description"), help="")
    amount = fields.Float(string=_("Montant"),  help="")
    rate = fields.Float(string=_("Taux"), help="")
    date = fields.Date(string=_("Date"), default=date.today(), help="")
    decompte_id = fields.Many2one("decompte.invoice", string=_("Décompte"))
    product_id = fields.Many2one('product.product', string=_('Produit'),
                                 index=True)
    caution_id = fields.Many2one("btp.caution", string=_("Caution"))

    @api.onchange("decompte_id")
    def onchange_decompte_id(self):
        if self.decompte_id.date_decompte:
            self.date = self.decompte_id.date_decompte