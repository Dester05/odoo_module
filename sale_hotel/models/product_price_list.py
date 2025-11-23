# -*- coding: utf-8 -*-

'''
Created on 17 Nov. 2020

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . import function
import logging
import json
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp



class ProductPriceList(models.Model):

    _inherit = "product.pricelist"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)


class ProductPriceListItem(models.Model):

    _name = 'product.pricelist.item'
    _inherit = ['product.pricelist.item', 'portal.mixin', 'mail.thread', 'mail.activity.mixin']

    price_unit_limit = fields.Float(string=_("Prix Unitaire limit"), track_visibility="onchange",
                                    help="Indique le prix unitaire limit de l'article")



