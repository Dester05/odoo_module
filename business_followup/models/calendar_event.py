# -*- coding: utf-8 -*-
'''
Created on 26 Mai. 2021

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)


class CalendarEvent(models.Model):
    """ """
    _inherit = "calendar.event"

    business_followup_id = fields.Many2one("crm.business.followup", string=_("Affaire"), help="")
