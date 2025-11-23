# -*- coding: utf-8 -*-

'''
Created on 23 Juiellet. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)

class BTPHrEmployee(models.Model):
    """

    """
    _inherit = "hr.employee"

