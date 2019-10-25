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


class DryCleaningProduct(models.Model):
    """

    """
    _inherit = "product.template"

    def update_default_code(self):
        code = "3000"
        prods = self.env['product.template'].search([])
        for p in prods:
            if p.default_code == False:
                p.write({'default_code':code})
                code = str( int(code) +1)
                print ("TTTTTTTTTTTT........."+str(p.id))
        self.env.cr.commit()

