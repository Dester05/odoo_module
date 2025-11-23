# -*- coding: utf-8 -*-

'''
Created on 26 Juin. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from . import integerToWord
import logging
import xlrd

from itertools import groupby
from odoo.osv import expression
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
from odoo.tools.float_utils import float_compare, float_is_zero
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import formatLang, get_lang

_logger = logging.getLogger(__name__)

class BTPPurchaseOrder(models.Model):
    """

    """
    _inherit = "purchase.order"

    project_id = fields.Many2one("project.project", string=_("Projet"), index=True, help="")

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"),
                                     translate=True, help="") #readonly=False, store=True, compute="_compute_amount_ttc_letter"
    purchase_number = fields.Char(string=("N° Commande"), readonly=True,
                                  help="Indique le numero d'un bon d'achat fournisseur")
    date_validate_purchase = fields.Date(string=_("Date Bon d'Achat"),
                                         readonly=False, help="Indique la date a laquelle on a valider la commande")
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    user_id = fields.Many2one("res.users", string=_("Suivi par"), default=lambda self: self.env.user,
                              help="Personne qui suit la commande")
    validate_user_id = fields.Many2one("res.users", string=_(u"Validé par"),
                                       help=u"Personne ayant validé la demande de prix en bon d'achat")
    group_transit = fields.Many2one("group.category.visibly", string=_("Departement / Groupe"))
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)
    doc_attachment_id = fields.Many2one("ir.attachment", string=_("Bon Excel"), tracking=True, )
    doc_number = fields.Integer(string=_("Nb Doc"), compute="_get_attachment_number")

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name,}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)

    @api.onchange("project_id","partner_id")
    def onchange_project_id(self):
        self.analytic_account_id = self.project_id.analytic_account_id.id
        self.budget_id = self.project_id.budget_id.id
        # self.take_budget_in_account = True
        if self.project_id.is_btp:
            self.picking_type_id = self.project_id.stock_picking_type_receip_id.id

    
    @api.depends("group_transit", "write_date")
    def compute_group_doc(self):
        chn = ""
        liste = []
        for rec in self:
            if len(rec.group_transit.group_doc_ids) != 0:
                for d in rec.group_transit.group_doc_ids:
                    liste.append(d.id)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    
    def button_confirm(self):
        self.validate_user_id = self.env.user.id
        self.date_validate_purchase = date.today()
        sequence_po_number = self.env['ir.sequence'].next_by_code('btp.purchase.order')
        self.purchase_number = sequence_po_number
        return super(BTPPurchaseOrder, self).button_confirm()

    
    # def action_view_invoice(self):
    #     '''
    #     This function returns an action that display existing vendor bills of given purchase order ids.
    #     When only one found, show the vendor bill immediately.
    #     '''
    #     result = super(BTPPurchaseOrder, self).action_view_invoice()
    #     result['context'].update({'default_project_id': self.project_id.id})
    #
    #     return result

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

    def button_print_quotation(self):
        return self.env.ref('btp.btp_purchase_report').report_action(self.id)


    # 
    # @api.depends("amount_total")
    # def _compute_amount_ttc_letter(self):
    #     for rec in self:
    #         if rec.amount_total:
    #             chn = ""
    #             chn = integerToWord.printer(int(rec.amount_total))
    #             chn = chn + " " + (rec.currency_id.symbol or " ")
    #             rec.amount_ttc_letter = chn

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + " FRANCS " + symbol
        return chn


    def myra_action_create_invoice(self):
        """Create the invoice associated to the PO.
        """
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')

        # 1) Prepare invoice vals and clean-up the section lines
        invoice_vals_list = []
        for order in self:
            if order.invoice_status != 'to invoice':
                continue

            order = order.with_company(order.company_id)
            pending_section = None
            # Invoice values.
            invoice_vals = order._prepare_invoice()
            # Invoice line values (keep only necessary sections).
            for line in order.order_line:
                if line.display_type == 'line_section':
                    pending_section = line
                    continue
                if not float_is_zero(line.qty_to_invoice, precision_digits=precision):
                    if pending_section:
                        invoice_vals['invoice_line_ids'].append((0, 0, pending_section._prepare_account_move_line()))
                        pending_section = None
                    invoice_vals['invoice_line_ids'].append((0, 0, line._prepare_account_move_line()))
            invoice_vals_list.append(invoice_vals)

        if not invoice_vals_list:
            raise UserError(_('There is no invoiceable line. If a product has a control policy based on received quantity, please make sure that a quantity has been received.'))

        # 2) group by (company_id, partner_id, currency_id) for batch creation
        new_invoice_vals_list = []
        for grouping_keys, invoices in groupby(invoice_vals_list, key=lambda x: (x.get('company_id'), x.get('partner_id'), x.get('currency_id'))):
            origins = set()
            payment_refs = set()
            refs = set()
            ref_invoice_vals = None
            for invoice_vals in invoices:
                if not ref_invoice_vals:
                    ref_invoice_vals = invoice_vals
                else:
                    ref_invoice_vals['invoice_line_ids'] += invoice_vals['invoice_line_ids']
                origins.add(invoice_vals['invoice_origin'])
                payment_refs.add(invoice_vals['payment_reference'])
                refs.add(invoice_vals['ref'])
            ref_invoice_vals.update({
                'ref': ', '.join(refs)[:2000],
                'invoice_origin': ', '.join(origins),
                'payment_reference': len(payment_refs) == 1 and payment_refs.pop() or False,
            })
            new_invoice_vals_list.append(ref_invoice_vals)
        invoice_vals_list = new_invoice_vals_list

        # 3) Create invoices.
        moves = self.env['account.move']
        AccountMove = self.env['account.move'].with_context(default_move_type='in_invoice')
        for vals in invoice_vals_list:
            moves |= AccountMove.with_company(vals['company_id']).create(vals)

        # 4) Some moves might actually be refunds: convert them if the total amount is negative
        # We do this after the moves have been created since we need taxes, etc. to know if the total
        # is actually negative or not
        moves.filtered(lambda m: m.currency_id.round(m.amount_total) < 0).action_switch_invoice_into_refund_credit_note()

        # return self.action_view_invoice(moves)
        action_vals = {
            'name': _('Facture'),
            'domain': [('id', 'in', moves.ids), ('project_id', '=', self.project_id.id)],
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(moves) == 1:
            action_vals.update({'res_id': moves[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    def convert_chn_float(self, nb):
        if nb == '' or nb == '-':
            return 0
        return float(nb)

    def validate_loading_file(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        cpt = 1
        _logger.info("INTA............1")
        if not self.doc_attachment_id:
            raise ValidationError("Attention, vous devriez télécharger et attacher un fichier excel de l'achat ")

        if self.doc_attachment_id:
            file_name, file_full_path = ir_attachment_model._get_path_(None, self.doc_attachment_id.checksum)
            message = ""
            message_bad = ""
            nb_success = 0
            nb_echec = 0
            nb_exist = 0
            _logger.info("INTA............2...."+str(file_full_path)+".........."+str(file_name))
            try:
                book = xlrd.open_workbook(filename=file_full_path)
            except FileNotFoundError:
                raise ValidationError('No such file or directory found. \n%s.' % file_full_path)
            except xlrd.biffh.XLRDError:
                raise ValidationError('Only excel files are supported.')
            for sheet in book.sheets():#BASE DE DONNEE
                try:
                    _logger.info("sheet.nrows..........."+str(sheet.nrows))
                    for row in range(sheet.nrows):
                        _logger.info("row..........." + str(row))
                        if row >= 1:
                            row_values = sheet.row_values(row)
                            _logger.info("ROW VALUE......"+str(row_values))
                            tab_ligne = row_values
                            if len(str(tab_ligne[0])) != 0:

                                id_prod_chn = int(self.convert_chn_float((tab_ligne[0])))
                                id_purchase = id_prod_chn.strip().split('#')[0]
                                id_line_purchase = id_prod_chn.strip().split('#')[1]
                                id_prod = id_prod_chn.strip().split('#')[2]
                                ref_prod = int(self.convert_chn_float((tab_ligne[1])))
                                pu_unit = int(self.convert_chn_float((tab_ligne[5])))

                                date_dispo = tab_ligne[6]
                                year, month, day, hour, minute, sec = xlrd.xldate_as_tuple(int(tab_ligne[6]),
                                                                                           book.datemode)
                                if len(str(tab_ligne[6])) >= 6:
                                    date_dispo = str(year) + "-" + str(month) + "-" + str(day)

                                observation = tab_ligne[7].strip()
                                ref_prod_four = tab_ligne[8].strip()

                                purchase = self.env['purchase.order'].search([('id', '=', id_purchase)])
                                if len(purchase) == 0:
                                    if len(tab_ligne) >= 8 :
                                        purchase_line = self.env['purchase.order.line'].search([('id', '=', id_line_purchase)], limit=1)
                                        prod = self.env['product.product'].search([('id','=',id_prod)], limit = 1)
                                        data_value = {
                                             'product_id': prod.id,
                                             'date_planned': date_dispo,
                                             'price_unit': pu_unit,
                                             }

                                        _logger.info("DATA___VALUE............"+str(data_value))
                                        if purchase_line:
                                            purchase_line.write(data_value)
                                    nb_success += 1

                                else:
                                    nb_exist += 1

                        message += "Importation Ligne " + str(nb_success) + " Réussie(s) \n"
                        message_bad += "Ligne " + str(nb_exist) + " déjà existante \n"

                except IndexError:
                    ValidationError("Error Reading File Excel imported")
                    pass
        self.env.cr.commit()
        return {}


class BTPPurcharseOrderLine(models.Model):
    """

    """
    _inherit = "purchase.order.line"

    project_id = fields.Many2one("project.project", string=_("Projet"),  store=True) #related="order_id.project_id",
    task_id = fields.Many2one("project.task", string=_("Tâches"), help="")
    btp_resource_id = fields.Many2one("btp.task.resource", string=_("Tâche Resource"),  help="")
    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    budget_post_id = fields.Many2one(string="Budget post", comodel_name="account.budget.post", default=False,
                                     domain=[('budget_position_type', '=', 'expense')])
    budget_line_id = fields.Many2one(string="Budget line", comodel_name="crossovered.budget.lines", default=False,
                                     domain=[('budget_line_type', '=', 'expense')])
    account_analytic_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    # === Analytic fields === #
    analytic_line_ids = fields.One2many(
        comodel_name='account.analytic.line', inverse_name='move_line_id',
        string='Ligne Analityc',
    )
    analytic_distribution = fields.Json(
    )  # # add the inverse function used to trigger the creation/update of the analytic lines accordingly (field originally defined in the analytic mixin)



    @api.onchange("task_id")
    def onchange_task_id(self):
        btp_res_lines = None
        self.project_id = self.order_id.project_id.id
        self.account_analytic_id = self.project_id.analytic_account_id.id
        btp_res_lines = self.env['btp.task.resource'].search([('task_id', '=', self.task_id.id)])
        return {'domain': {'btp_resource_id': [('id', 'in', btp_res_lines.ids)]}}


    @api.onchange("btp_resource_id")
    def onchange_btp_resource_id(self):
        self.budget_post_id = self.btp_resource_id.resource_id.account_budget_post_id.id
        self.analytic_tag_ids = self.btp_resource_id.resource_id.analytic_tag_ids.ids


    @api.onchange('project_id','product_id')
    def onchange_project_id(self):
        tasks_lines = None
        tasks_lines = self.env['project.task'].search([('project_id', '=', self.project_id.id)]) #,('subtask_count','=',0)
        return {'domain': {'task_id': [('id', 'in', tasks_lines.ids)]}}


class ExportImportPurchaseLoading(models.Model):
    """
    """

    _inherit = 'ir.attachment'

    @api.model
    def create(self, vals):
        res = super(ExportImportPurchaseLoading, self).create(vals)
        if res.res_model and res.res_model == "purchase.order":
            if res.res_model and res.res_id:
                obj = self.env[res.res_model].search([('id', '=', res.res_id)])

                if obj:
                    obj.write({'doc_attachment_id':res.id})
        return res