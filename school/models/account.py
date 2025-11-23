# -*- coding: utf-8 -*-

'''
Created on 21 Octobre. 2020

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import logging
from . import integerToWord
_logger = logging.getLogger(__name__)

class SchoolAccount(models.Model):
    """Class School account """

    _inherit = "account.move"

    student_student_id = fields.Many2one("student.student", string=_("Admission"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, help="")
    discount_student_aply = fields.Boolean(string=_("Remise Appliqué"), default=False)

    priority_order_payment = fields.Integer(string=_("Priorité de paiment"))


    
    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(self.amount_total))
        chn = chn + " " + symbol
        self.amount_ttc_letter = chn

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


    def put_remise(self):
        for line in self.invoice_line_ids:
            if (line.price_unit - self.student_student_id.discount) > 0 and not self.student_student_id.discount_student_aply:
                line.price_unit = (line.price_unit - self.student_student_id.discount)
                self.write({'discount_student_aply':True})
                self.student_student_id.write({'discount_student_aply':True})
            else:
                raise Warning(_("Attention la remise "+str(self.student_student_id.discount)+" rend le prix unitaire de la facture négatif"))

    def get_number_count_payment(self):
        nb = len(self.payment_ids)
        nb = str(nb)
        if len(nb) == 1:
            nb = '0'+nb
        return nb

    # retourne la date en lettre en francais d'une date au format AAAA-MM-JJ
    def getNameDate(self, dat):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[parser.parse(dat).month - 1]
        d = parser.parse(dat).day
        y = parser.parse(dat).year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

    def get_data_line_payment_to_print(self):
        data_payment = []
        designation = ""
        for p in self.payment_ids:
            data_payment.append({'code':p.id,'date':p.payment_date,'memo':p.communication,'montant':int(p.amount)})
        return data_payment

    def button_print_payment_invoice(self):
        return self.env.ref('school.school_payment_invoice_report').report_action(self.ids)




class SchoolPayment(models.Model):
    """ Class School payment """

    _inherit = "account.payment"

    student_student_id = fields.Many2one("student.student", string=_("Admission"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, help="")

    
    @api.depends("amount")
    def _compute_amount_ttc_letter(self):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(self.amount))
        chn = chn + " " + symbol
        self.amount_ttc_letter = chn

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

    def button_print_account_payment(self):
        return self.env.ref('school.school_payment_single_report').report_action(self.id)

    def get_paiement_circulation_partner(self, id_partner):
        total_payment_circulation = 0
        paiements = self.env['account.payment'].search([('partner_id', '=', id_partner)])
        for p in paiements:
            total_amount_invoice = 0
            for invoice in p.invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.residual)
            if p.amount > total_amount_invoice:
                if p.payment_type == "inbound":
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
                if p.payment_type == "outbound":
                    total_payment_circulation = total_payment_circulation - (p.amount - total_amount_invoice)

        return total_payment_circulation

    # retourne la date en lettre en francais d'une date au format AAAA-MM-JJ
    def getNameDate(self, dat):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[parser.parse(dat).month - 1]
        d = parser.parse(dat).day
        y = parser.parse(dat).year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)