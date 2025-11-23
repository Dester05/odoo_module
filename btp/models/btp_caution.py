# -*- coding: utf-8 -*-

'''
Created on 14 Octobre. 2020
@author: DESTER
'''


from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import json
import logging
from . import integerToWord
_logger = logging.getLogger(__name__)

class BTPCaution(models.Model):
    """ class caution line """

    _name = "btp.caution"
    _description = "BTP caution add Project"

    TYPE_CAUTION = [
        ('doc_consigne', 'Document Consigné'),
        ('retenu_decompte', 'Retenus Sur Décompte'),
    ]


    @api.model
    def _default_project_id(self):
        context = dict(self._context or {})
        project = context.get('project', False)
        return project


    @api.model
    def create(self, vals_list):
        res = super(BTPCaution, self).create(vals_list)
        if res.rate < 0 or res.rate > 100:
            raise exceptions.ValidationError(_("Attention le taux doit être compris entre 0 et 100"))
        if res.rate_plafond < 0 or res.rate_plafond > 100:
            raise exceptions.ValidationError(_("Attention le taux doit être compris entre 0 et 100"))
        return res



    project_id = fields.Many2one("project.project",string=_("Projet"), default=_default_project_id, help="")
    name = fields.Char(string=_("Nom"), index=True, required=True, help="Indique le nom de la caution")
    description = fields.Text(string=_("Description"), help="Indique la description de la caution")
    type_caution = fields.Selection(TYPE_CAUTION, string=_("Type Document"), default="doc_consigne", help="Indique le type de document")
    nature_document = fields.Char(string=_("Nature Document"),  help="Indique la nature de document")
    document_name = fields.Char(string=_("Nom document"), help="Indique le nom de document")
    document_number = fields.Char(string=_("N° Document"), help="Indique la numéro de document")
    date_caution = fields.Date(string=_("Date Caution"), default=date.today(), help="Indique la nature de caution")
    rate = fields.Float(string=_("Taux (% au montant HT du marché) à considérer à chaque decompte)"), default=10, help="Indique le taux % par rapport au montant HT du marché ")
    rate_plafond = fields.Float(string=_("Taux plafond"), default=100, help="Indique le taux Plafond % par rapport au montant HT du marché ")
    rate_cumul = fields.Float(string=_("Cumul taux déjà considéré"), default=0, help="")
    amount = fields.Float(string=_("Montant/valeur"), help="")
    amount_plafond = fields.Float(string=_("Montant plafond"), help="")
    amount_cumul = fields.Float(string=_("Montant cumul"), default=0, help="")
    effective_date = fields.Date(string=_("Date effective"))
    duration = fields.Float(string=_("Durée (jours)"), help="")
    close_date = fields.Date(string=_("Date fin"))
    reminder_date = fields.Date(string=_("Date Rappel"), help="")
    state = fields.Selection([('consigne','consigné'),
                              ('open', 'encours'),
                              ('retired','retiré'),
                              ('paid','entièrement payé'),
                              ], default="open", required=True, string=_("Status"), help="")
    # is_impacted_decompte = fields.Boolean(string=_("Impacte les decomptes"), required=1, help="")
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")
    amount_total_untaxed = fields.Float(string=_("Montant Total HT"), help="")
    account_move_id = fields.Many2one("account.move", string=_("Facture caution"), help="Facture caution")
    account_payment_id = fields.Many2one("account.payment", string=_("Paiement caution"), help="Paiement caution")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    @api.onchange("project_id")
    def onchange_project_id(self):
        if self.project_id and self.project_id.sale_id:
            sale = self.env['sale.order'].browse(self.project_id.sale_id)
            self.amount_total_untaxed = sale.amount_untaxed



    @api.onchange("effective_date","duration")
    def onchange_effective_date(self):
        if self.effective_date and self.duration:
            d2 = parser.parse(self.effective_date.strftime('%Y-%m-%d')) + timedelta(days=(self.duration))
            self.close_date = d2.strftime('%Y-%m-%d')

    @api.onchange("amount","rate_plafond")
    def onchange_rate(self):
        self.amount_plafond = self.amount*self.rate_plafond/100


    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name,'default_document_nature':self.project_id.project_group_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)


    def create_invoice_caution(self):
        if self.project_id and self.project_id.sale_id:
            sale = self.env['sale.order'].browse(self.project_id.sale_id)
            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'move_type': 'out_invoice',
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'project_id': self.project_id.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': self.env['account.move']._get_default_journal().id,
                                                       'company_id': sale.company_id.id,

                                                       })

            # add section
            invoice.write({'invoice_line_ids': [(0, 0, {'name': "CAUTION",
                                                        'display_type': 'line_section',
                                                        'move_id': invoice.id,
                                                        'sale_line_id': False,
                                                        'decompte_line_id': False,
                                                        'item': 1,
                                                        'is_line_retenu': False,
                                                        }
                                                 )]})

            # add ligne invoices
            invoice.write({'invoice_line_ids': [(0, 0, {'product_id': self.env.ref("btp.product_product_caution").id,
                                                        'name': "facture  " + (self.name or ""),
                                                        'quantity': 1,
                                                        'product_uom_id': self.env.ref("btp.product_product_caution").uom_id.id,
                                                        'rate': 100,
                                                        'price_unit': self.amount,
                                                        'discount': 0,
                                                        'account_id': self.env.ref("btp.product_product_caution").categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'sale_line_id': False,
                                                        'decompte_line_id': False,
                                                        'item': 1,
                                                        'is_line_retenu': False,
                                                        })]})
            self.account_move_id = invoice.id
            return {}


    def action_invoice_register_payment(self):
        return self.env['account.payment']\
            .with_context(active_ids=self.account_move_id.ids, active_model='account.move', active_id=self.account_move_id.id)\
            .action_register_payment()