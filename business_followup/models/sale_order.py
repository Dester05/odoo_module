# -*- coding: utf-8 -*-
'''
Created on 11 Fev. 2021

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
import qrcode
import base64
from io import BytesIO

from . import integerToWord
from odoo.exceptions import *

import logging

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    """ """
    _inherit = "sale.order"

    business_followup_id = fields.Many2one("crm.business.followup", string=_("Affaire"), help="")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data("Société: "+ (self.company_id.name or "") +" \n - Cotation: "+ ( self.name or "") +" \n - Client: "+(self.partner_id.name or "")+" \n - Montant Cotation: "+str(self.amount_total))
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def action_confirm(self):
        self.generate_qr_code()
        return super(SaleOrder, self).action_confirm()
