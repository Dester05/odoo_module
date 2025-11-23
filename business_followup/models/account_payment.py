# -*- coding: utf-8 -*-
'''
Created on 11 Fev. 2021

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)

class AccountPayment(models.Model):
    """ """
    _inherit = "account.payment"

    business_followup_id = fields.Many2one("crm.business.followup", string=_("Affaire"), help="")
