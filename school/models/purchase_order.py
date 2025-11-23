# -*- coding: utf-8 -*-

'''
Created on 21 Octobre. 2020

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import logging
from . import integerToWord

_logger = logging.getLogger(__name__)


class SchoolPurchaseOrder(models.Model):
    """ Class purchase order """

    _inherit = "purchase.order"

    student_student_id = fields.Many2one("student.student", string=_("Admission"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, help="")

    
    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            chn = ""
            symbol = ""
            if rec.currency_id.symbol:
                symbol = rec.currency_id.symbol
            chn = integerToWord.printer(int(rec.amount_total))
            chn = chn + " " + symbol
            rec.amount_ttc_letter = chn

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s
