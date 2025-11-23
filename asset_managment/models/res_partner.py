#  -*- coding: utf-8 -*-

'''
Created on 03 april. 2017

@author: DESTER
'''

from odoo import fields, models, api, modules,  _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)

class ResPartner(models.Model):


    _inherit = "res.partner"

    regime_id = fields.Many2one("partner.regime", string=_("Regime"), help="")
    total_due = fields.Float(string=_("Total due"))



class PartnerRegime(models.Model):
    """ """
    _name = "partner.regime"
    _description = "Partner Regime"

    name = fields.Char(string=_("Régime"), help="")