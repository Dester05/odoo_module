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

class BTPResPartner(models.Model):
    """

    """
    _inherit = "res.partner"

    is_synchronized = fields.Boolean(string=_("Peut être envoyé sur un smartphone"), default=True,
                                     help="Indique si le produit peut être synchroniser sur un téléphone/Tablette pour travail à distance")

