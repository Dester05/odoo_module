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
_logger = logging.getLogger(__name__)

class BTPSaleOrder(models.Model):
    """

    """
    _inherit = "sale.order"



    project_id = fields.Many2one("project.project", string=_("BTP Chantier"), index=True, help="")
    # btp_task_ressource_id = fields.Many2one("btp.task.ressource", string=_("Tâches Chantier"), index=True, help="")

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                     translate=True, store=True, help="") #readonly=False,
    sale_number = fields.Char(string=("Commande N°"), store=True, readonly=True,
                              help="Indique le numero d'un bon d'achat fournisseur")
    date_validate_sale = fields.Date(string=_("Date validation"), store=True,
                                     readonly=False, help="Indique la date a laquelle on a valider la commande")

    validate_user_id = fields.Many2one("res.users", string=_(u"Validé par"),
                                       help=u"Personne ayant validé le devis")
    group_transit = fields.Many2one("ged.documents.category", string=_("Departement / Groupe"))
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)


    @api.onchange("date_order","amount_total")
    def onchange_date_order(self):
        self.note = self.env.user.company_id.default_note_saleorder
    
    @api.depends("group_transit", "write_date")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            if len(rec.group_transit.group_doc_ids) != 0:
                for d in rec.group_transit.group_doc_ids:
                    liste.append(d.id)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    @api.onchange("project_id")
    def onchange_project_id(self):
        self.analytic_account_id = self.project_id.analytic_account_id.id
        self.budget_id = self.project_id.budget_id.id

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
        return self.env.ref('btp.btp_sale_report2').report_action(self.id)


    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            if rec.amount_total != False:
                chn = ""
                chn = integerToWord.printer(int(rec.amount_total))
                chn = chn + " FRANCS " + (rec.currency_id.symbol or " ")
                rec.amount_ttc_letter = chn

    
    def action_confirm(self):
        self.date_validate_sale = date.today()
        self.validate_user_id = self.env.user.id
        sequence_so_number = self.env['ir.sequence'].next_by_code('btp.sale.order')
        self.sale_number = sequence_so_number
        return super(BTPSaleOrder, self).action_confirm()

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn

    # Convertir un entier en chaine
    def intToString(self, nb):
        return integerToWord.printer(int(abs(nb)))

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id

    def get_remise(self):
        total = 0
        for order in self.order_line:
            total += order.price_unit * order.product_uom_qty * order.discount / 100
        return total

    def get_remise_value(self):
        if self.amount_untaxed != 0:
            return round((self.discount_amount/self.amount_untaxed)*100)
        return 0

    def get_total_hors_taxe_remise(self):
        return self.get_total_vente() - self.get_remise()

    def get_total_vente(self):
        return self.amount_untaxed + self.get_remise()







class BTPSaleOrderLine(models.Model):
    """

    """
    _inherit = "sale.order.line"

    budget_post_id = fields.Many2one(string="Budget post", comodel_name="account.budget.post", default=False,
                                     domain=[('budget_position_type', '=', 'income')])
    budget_line_id = fields.Many2one(string="Budget line", comodel_name="crossovered.budget.lines", default=False,
                                     domain=[('budget_line_type', '=', 'income')])

    @api.onchange("budget_post_id")
    def onchange_budget_post_id(self):
        self.analytic_tag_ids = self.budget_post_id.analytic_tag_ids.ids

    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), help="")


    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product


    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id
