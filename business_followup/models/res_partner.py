# -*- coding: utf-8 -*-
'''
Created on 11 Fev. 2021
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

class ResPartner(models.Model):

    _inherit = "res.partner"

    tag_ids = fields.Many2many("crm.tag", string=_("Etiquette"))

