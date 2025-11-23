# -*- coding: utf-8 -*-

'''
Created on 27 Juillet. 2019
@author: DESTER
'''


from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)

class BTPSalesSheet(models.Model):
    """

    """

    _name = "btp.sale.sheet.margin"
    _description = "BTP Sale Sheet"

    # name = fields.Char(string=_("Statistique"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    resource_id = fields.Many2one("resource.resource", string=_('Ressource'), help="")
    rate = fields.Float(string=_("Taux"), help="")
    amount = fields.Float(string=_("Montant"),  help="") #compute="_compute_amount", store=True, readonly=False,
    # cumul_res_prev_amount = fields.Float(string=_("Montant Prévu Projet"), related="project_id.cumul_res_prev_amount", store=True, help="")
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env['res.company']._company_default_get())

    # 
    # @api.depends("rate","project_id.cumul_res_prev_amount")
    # def _compute_amount(self):
    #     self.amount = self.project_id.get_cumul_res_prev_amount() * self.rate/100

    # @api.onchange("rate", "project_id")
    # def onchange_rate(self):
    #     self.amount = self.cumul_res_prev_amount * self.rate / 100

