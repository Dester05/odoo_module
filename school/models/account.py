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
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)

class SchoolAccount(models.Model):
    """Class School account """

    _inherit = "account.move"
    _order = "priority_order_payment asc"

    student_student_id = fields.Many2one("student.student", string=_("Admission"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, help="")
    discount_student_aply = fields.Boolean(string=_("Remise Appliqué"), default=False)

    priority_order_payment = fields.Integer(string=_("Priorité de paiment"))

    school_id = fields.Many2one('school.school', 'Ecole',)
    standard_id = fields.Many2one('school.standard', 'Classe', related="student_student_id.standard_id", store=True)

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    comple_name = fields.Char(string=_("Nom Facture"))

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data("Ecole: "+(self.school_id.name or "")+ " Année Academique: "+(self.academic_year_id.name or "")+"Classe: "+(self.standard_id.name or "") +"Nom Eleve: "+(self.student_id.name or "") +"Sequence : "+(self.type_sequence or "")+"Trimestre : "+(self.trimestre_section or "")+ "- Moyenne Sequence:"+str(self.student_sequencial_average or "")+"- Moyenne trimmestre:"+str(self.student_quarterly_average or "")+"- Moyenne Annuel:"+str(self.student_annual_average or "")+"- Rang Sequence "+str(self.student_sequencial_rank or "")+"- Rang trimestre:"+str(self.student_quarterly_rank or "")+"- Rang Annuel "+str(self.standard_annual_rank or ""))
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image


    def action_post(self):
        res = super(SchoolAccount, self).action_post()
        if self.student_student_id:
            self.student_student_id.get_solde_student()
        return res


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


    def put_remise(self):
        for line in self.invoice_line_ids:
            discount_rate = 0
            discount = 0
            if self.student_student_id.discount_student_type == "rate":
                discount_rate = self.student_student_id.discount_rate

            if self.student_student_id.discount_student_type == "amount":
                discount = self.student_student_id.discount

            if (line.price_unit - discount) > 0 and not self.student_student_id.discount_student_aply:
                line.write({'price_unit':line.price_unit - discount,'discount':discount_rate})
                self.write({'discount_student_aply':True})
                self.student_student_id.write({'discount_student_aply':True})
            else:
                raise Warning(_("Attention la remise "+str(self.student_student_id.discount)+" rend le prix unitaire de la facture négatif"))

    def get_number_count_payment(self):
        payments = self.env['account.payment'].search([('partner_id','=',self.partner_id.id),
                                                       ('student_student_id','=',self.student_student_id.id)])
        nb = len(payments)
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
        payments = self.env['account.payment'].search([('partner_id','=',self.partner_id.id)])
        for p in payments:
            if self.id in p.invoice_ids.ids:
                data_payment.append({'code':p.id,'date':p.payment_date,'memo':p.communication,'montant':int(p.amount)})
        return data_payment

    def button_print_payment_invoice(self):
        return self.env.ref('school.school_payment_invoice_report').report_action(self.ids)

    def get_avance(self):
        invoices = self.env['account.move'].search([('id', '=', self.id)])
        avance = 0
        residual = 0
        if invoices:
            for inv in invoices:
                residual += inv.residual_signed
            avance = self.amount_total_signed - residual
        else:
            avance = 0
        return avance

    def get_reste(self):
        invoices = self.env['account.move'].search([('id', '=', self.id)])
        reste = 0
        residual = 0
        if invoices:
            for inv in invoices:
                residual += inv.residual_signed
            reste = residual
        else:
            reste = self.amount_total_signed
        return reste

    def is_invoice_cancel(self):
        invoices = self.env['account.move'].search([('invoice_origin', '=', self.name)])
        if invoices:
            return True
        else:
            return False



class SchoolPayment(models.Model):
    """ Class School payment """

    _inherit = "account.payment"

    student_student_id = fields.Many2one("student.student", compute="_compute_student_student", store=True, readonly=False, string=_("Admission"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, help="")
    expense_sheet_id = fields.Many2one("hr.expense.sheet", string=_("Dépense"), help="")


    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data("Ecole: "+(self.school_id.name or "")+ " Année Academique: "+(self.academic_year_id.name or "")+"Classe: "+(self.standard_id.name or "") +"Nom Eleve: "+(self.student_id.name or "") +"Sequence : "+(self.type_sequence or "")+"Trimestre : "+(self.trimestre_section or "")+ "- Moyenne Sequence:"+str(self.student_sequencial_average or "")+"- Moyenne trimmestre:"+str(self.student_quarterly_average or "")+"- Moyenne Annuel:"+str(self.student_annual_average or "")+"- Rang Sequence "+str(self.student_sequencial_rank or "")+"- Rang trimestre:"+str(self.student_quarterly_rank or "")+"- Rang Annuel "+str(self.standard_annual_rank or ""))
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    
    def post(self):
        res = super(SchoolPayment, self).post()
        context = dict(self._context or {})
        expense_sheet = context.get('expense_sheet', False)
        if expense_sheet:
            self.write({'expense_sheet_id': expense_sheet})
            sheet = self.env['hr.expense.sheet'].browse(expense_sheet)
            sheet.set_amount_rest_to_paid()
        return res

    
    @api.depends("amount")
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

    def button_print_account_payment(self):
        return self.env.ref('school.school_payment_single_report').report_action(self.id)

    def button_print_account_payment_mat(self):
        return self.env.ref('school.school_payment_mat_report').report_action(self.id)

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


    
    @api.depends("partner_id","amount")
    def _compute_student_student(self):
        for rec in self:
            parents = self.env['school.parent'].search([('partner_id','=',rec.partner_id.id)])
            if parents and len(parents) != 0:
                for p in parents:
                    rec.student_student_id = p.student_student_id.id
                    break
            user = self.env['res.users'].search([('partner_id','=',rec.partner_id.id)], limit=1)
            if user and len(user) !=0:
                students = self.env['student.student'].search([('user_id','=',user.id)])
                if students:
                    for st in students:
                        rec.student_student_id = st.id
                        break

