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
from odoo.addons import decimal_precision as dp

import logging
_logger = logging.getLogger(__name__)

class BTPSalesSheet(models.Model):
    """
    """

    _name = "btp.sale.sheet.margin"
    _description = "BTP Sale Sheet"

    # name = fields.Char(string=_("Statistique"), help="")
    config_setting_id = fields.Many2one("project.config.settings", string=_("Configuration"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    resource_id = fields.Many2one("resource.resource", string=_('Ressource'), help="")
    rate = fields.Float(string=_("Taux"),digits='btp', help="")
    amount = fields.Float(string=_("Montant"),digits='btp',  help="") #compute="_compute_amount", store=True, readonly=False,
    # cumul_res_prev_amount = fields.Float(string=_("Montant Prévu Projet"), related="project_id.cumul_res_prev_amount", store=True, help="")
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    item = fields.Char(string=_("Item"))
    type = fields.Selection([('general_fee', "Frais généraux"),
                             ('profit', "Bénéfice"),
                             ('other', "Autre")], string=_("Type"), tracking=True, )
    project_price_detail_id = fields.Many2one("project.price.detail", string=_("Détail prix"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

