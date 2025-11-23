# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from ..models import integerToWord

class BtpReportProjectTaskWizard(models.TransientModel):
    """

    """
    _name = "report.btp.project.task.wizard"
    _description = "Report  banque des tâches wizard"

    name = fields.Char(string=_("Nom"), default="Impression listing banque des Tâches")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)

    def print_listing_banque_task(self):
        return self.env.ref('btp.report_btp_project_task_wizard_report').report_action(self.id)

    def get_task(self):
        list = self.env['btp.project.task'].search([('nature','=','task')])
        return list

    def get_list_task_project(self, id_task):
        list_all = []
        list_task = []
        bloc_task = []
        bloc_human = []
        bloc_mat = []
        bloc_financial = []
        bloc_charge_com = []
        ligne_bloc = []
        ligne_bloc_human = []
        ligne_bloc_mat = []
        ligne_bloc_financial = []
        ligne_bloc_charge_com = []
        total_bloc = 0
        total_bloc_human = 0
        total_bloc_mat = 0
        total_bloc_finan = 0
        total_bloc_charge_com = 0
        # for actvity in self.activity_ids:
        tasks = self.env['btp.project.task'].browse(id_task)
        for task in tasks:
            for res in task.resource_ids:
                resource_time_prev = ""
                if res.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fo').id]:
                    resource_time_prev = round(res.resource_time_prev, 2)
                ligne_bloc.append({'ressource': res.resource_id.name,
                                         'quantity': round(res.quantity,2),
                                         'task_unit_time': round(res.time_unit,2),
                                         'coefficient': res.coefficient,
                                         'resource_time_prev': resource_time_prev,
                                         'uom': res.uom_time_resource_id.name,
                                         'price_unit_prev': self.separateur_millier_with_vide(res.price_unit,' '),
                                         'total_resource_time_prev': res.total_resource_time_prev,
                                         'total_amount_prev': self.separateur_millier_with_vide(res.total_amount_prev, ' ')
                                         })
                total_bloc += res.total_amount_prev

            bloc_task.append({'ligne': ligne_bloc, 'total': total_bloc_human})

            list_task.append({'name': task.name.upper(),
                              'bloc_task': bloc_task,
                              'task':task,
                              'sale_amount': task.provisional_total_amount,
                              'quantity': task.quantity,
                              'provisional_total_amount': task.provisional_total_amount,
                              'coef_margin': 0})
            ligne_bloc = []
            bloc_task = []

        return list_task


    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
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

