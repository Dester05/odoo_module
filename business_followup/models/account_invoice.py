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
from odoo.exceptions import *
import qrcode
import base64
from io import BytesIO

from . import integerToWord
import logging
_logger = logging.getLogger(__name__)

class AccountMove(models.Model):
    """ """
    _inherit = "account.move"

    business_followup_id = fields.Many2one("crm.business.followup", string=_("Affaire"), help="")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    def generate_qr_code(self):
        for rec in self:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data("Société: "+ (rec.company_id.name or "") +" \n - Invoice: "+ (rec.name or "") +" \n - Client: "+(rec.partner_id.name or "")+" \n - Montant : "+str(rec.amount_total))
            qr.make(fit=True)
            img = qr.make_image()
            temp = BytesIO()
            img.save(temp, format="PNG")
            qr_image = base64.b64encode(temp.getvalue())
            rec.qr_code = qr_image
            rec.qr_code_url = qr_image

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + symbol
        return chn

    def separateur_millier(self, n, sep = "."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s



    def action_post(self):
        self.generate_qr_code()
        res = super(AccountMove, self).action_post()
        return res

