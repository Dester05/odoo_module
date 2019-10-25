# -*- coding: utf-8 -*-

# -*- coding: utf-8 -*-

'''
Created on 04 Sep. 2019

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import json
import logging
_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    """
        Class Dry Cleaning
    """

    _inherit = "res.partner"

    report_deb_date = fields.Date()
    report_end_date = fields.Date()


