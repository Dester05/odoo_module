# -*- coding: utf-8 -*-

'''
Created on 03 Octobre. 2019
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

class BTPhackPaiement(models.Model):
    """

    """
    _inherit = "hr.hack.payment"
    _description = "Class paiement du personnel intérimaire d'un projet"
    _rec_name = "task_resource_employee_id"
    _order = "id desc"

    # name = fields.Char(string=_("Nom"), help="")
    task_resource_employee_id = fields.Many2one("btp.task.resource.employee", string=_("Employée"), help="")

    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    budget_post_id = fields.Many2one("account.budget.post", string=_("Position/Poste Budgetaire"), index=True,
                                             help="Indique le poste budgetaire de la categorie de ressource")
    analytic_tag_ids = fields.Many2many("account.analytic.tag", string=_("Etiquettes analytiques"), copy=True,
                                        help=("Indiques les étiquettes analytiques de la ressource"))

    hackpaiement_token = fields.Char(string=_("Hackpaiement token"), help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), help="")


    @api.onchange("task_resource_employee_id")
    def onchange_task_resource_employee_id(self):
        self.employee_id = self.task_resource_employee_id.id
        self.hourly_cost = self.task_resource_employee_id.price_unit
        self.budget_post_id = self.task_resource_employee_id.btp_resource_id.resource_id.account_budget_post_id.id
        self.analytic_tag_ids = self.task_resource_employee_id.btp_resource_id.resource_id.analytic_tag_ids.ids

    
    @api.depends("task_resource_employee_id")
    def _compute_timesheet(self):
        for rec in self:
            btp_task_time_res = self.env['account.analytic.line'].search([('project_id','=',rec.project_id.id),('employee_id','=',rec.task_resource_employee_id.employee_id.id)])
            total = 0
            for time_res in btp_task_time_res:
                total += time_res.unit_amount
            rec.timesheet = total

    
    @api.depends("purchase_id","task_resource_employee_id")
    def _compute_timesheet_payed(self):
        total = 0
        for rec in self:
            purchases = self.env['purchase.order'].search([('partner_id','=',rec.task_resource_employee_id.employee_id.address_home_id.id),
                                                            ('state','in',['purchase']),('project_id','=',rec.project_id.id) ])
            total = 0
            for p in purchases:
                for line in p.order_line:
                    if line.product_id.id == self.get_product_product(self.env.ref('myrapayroll.prod_paiement_hack_service').id).id:
                        total += line.product_qty
            self.timesheet_payed = total
        return total

    
    @api.depends("timesheet_payed","timesheet")
    def _compute_timesheet_not_payed(self):
        for rec in self:
            rec.timesheet_not_payed = rec.timesheet - rec.timesheet_payed
        return (self.timesheet - self.timesheet_payed)

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product

    def validated(self):
        res = super(BTPhackPaiement, self).validated()
        self.purchase_id.write({'budget_id':self.project_id.budget_id.id,
                                'project_id':self.project_id.id})
        for line in self.purchase_id.order_line:
            if line.product_id.id == self.get_product_product(self.env.ref('myrapayroll.prod_paiement_hack_service').id).id:
                line.write({'project_id':self.project_id.id,
                           'task_id': self.task_resource_employee_id.task_id.id,
                          'btp_resource_id': self.task_resource_employee_id.btp_resource_id.id,
                          'budget_post_id': self.task_resource_employee_id.btp_resource_id.resource_id.account_budget_post_id.id,
                          'account_analytic_id': self.project_id.analytic_account_id.id,
                          'analytic_tag_ids': [(6, 0, self.task_resource_employee_id.btp_resource_id.resource_id.analytic_tag_ids.ids)],
                          })
        return res


    def get_amount_base_line_data(self):
        ligne = []
        for line in self.purchase_id.order_line:
            if line.product_id.id == self.get_product_product(self.env.ref('myrapayroll.prod_paiement_hack_service').id).id:
                ligne.append({'code':line.product_id.default_code,'name':line.name,'amount':line.price_subtotal})
        return ligne

    def get_net_a_percevoir_data(self):
        if self.purchase_id:
            return self.purchase_id.amount_total
        return 0


    def get_net_a_percevoir_letter(self):
        if self.purchase_id:
            return self.purchase_id.amount_ttc_letter

    def get_taxe_line_data(self):
        ligne = []
        if self.tps_subject:
            ligne.append({'code': self.env.ref('myrapayroll.tax_tps_purchase_5_5').name, 'name': 'Retenue TPS', 'amount': self.tps_rate*self.amount_total/100})
        return ligne

    # reçois une date de type date
    def getNameDate(self, dat):
        dat = parser.parse(dat)
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[dat.month - 1]
        d = dat.day
        y = dat.year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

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

    # def button_print_hack_paiement(self):
    #     return self.env.ref('myrapayroll.btp_hack_payment_report').report_action(self.id)


    def get_amount_receved(self):
        if self.purchase_id:
            for line in self.purchase_id.order_line:
                if line.product_id.id == self.get_product_product(self.env.ref('myrapayroll.prod_paiement_hack_service').id).id:
                    return line.price_subtotal
        return 0


class BTPHrhackPaiementList(models.Model):
    """

    """
    _inherit = "hr.hack.payment.list"

    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
