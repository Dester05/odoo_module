#  -*- coding: utf-8 -*-

'''
Created on 05 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)

class ProductPriceLimitUpdate(models.TransientModel):
    """

    """
    _name = "product.price.limit.update.wizard"
    _description = "Product Price Limit Update"

    product_id = fields.Many2one("product.template", string=_("Produit"), help="")
    price_unit_limit = fields.Float(string=_("Prix Unitaire limit"), track_visibility="onchange", help="Indique le prix unitaire limit de l'article")


    def update_price_limit(self):
        if self.price_unit_limit >= 0:
            self.product_id.write({'price_unit_limit':self.price_unit_limit})