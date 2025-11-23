# -*- coding: utf-8 -*-

'''
Created on 23 Dec. 2020

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import logging
from . import integerToWord
_logger = logging.getLogger(__name__)

class ResCompany(models.Model):
    """ """
    _inherit = "res.company"

    default_note_saleorder = fields.Text()