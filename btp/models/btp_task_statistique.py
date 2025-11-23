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

class BTPTaskStatistique(models.Model):
    """

    """

    _name = "btp.task.statistik"
    _description = "BTP Task Statistique"

    name = fields.Char(string=_("Statistique"), help="")