#  -*- coding: utf-8 -*-

'''
Created on 05 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)

class DrycleaningReportWizard(models.TransientModel):
    """

    """
    _name = "drycleaning.report.wizard"

    @api.model
    def _default_date_in(self):
        return parser.parse(str(date.today().year) + "-" + str(date.today().month) + "-01").strftime('%Y-%m-%d')

    @api.model
    def _default_res_partner_id(self):
        if self.env.context.get('operation',None) in ["fiche_client","payment_detail","payment_detail_four","fiche_fournisseur"]:
            return self.env.context.get('active_id', None)

    date_in = fields.Date(string=_("Date Début"), default=_default_date_in, help="")
    date_off = fields.Date(string=_("Date Fin"), default=date.today(), help="")
    res_partner_id = fields.Many2one("res.partner", string=_("Partenaire"), default=_default_res_partner_id, help="")

    @api.multi
    def button_validaded(self):
        operation =  self.env.context.get('operation',None)
        model_active = self.env.context.get('active_model',None)
        id_active  = self.env.context.get('active_id',None)
        if operation == "list_sale":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_operation_sale_customer()

        if operation == "list_sale_detail":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_operation_sale_customer_detail()

        if operation == "etat_caisse":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_caisse_detail()

        if operation == "etat_ca":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_chiffre_affaire()

        return {}