# -*- coding: utf-8 -*-

'''
Created on 10 Mai. 2019

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . import function
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp

class SaleMajInvoice(models.Model):
    """

    """
    _inherit = "account.move"

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    invoice_number = fields.Char(string=_("Numéro Facture"), help="")
    old_name = fields.Char(string=_("Ancien Nom"), help="")

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    objet = fields.Text(string=_("Objet"), help="")
    expense_type_id = fields.Many2one("hr.expense.type", string=_("Nature"), help="")
    expense_sheet_id = fields.Many2one(comodel_name='hr.expense.sheet', ondelete='set null', copy=False,
                                       index='btree_not_null')
    is_fiscal = fields.Boolean(string=_("Facture Fiscal"), default=False)
    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)
    signature_auto = fields.Boolean(default=False)

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(
            "Société: " + (self.company_id.name or "") + " \n - Facture: " + (self.name or "") + " \n - Client: " + (
                        self.partner_id.name or ""))
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def get_amount_letter(self, nb):
        if nb != False:
            chn = ""
            chn = integerToWord.printer(int(nb))
            chn = chn + " FRANCS " + (self.currency_id.symbol or " ") + " "
            c = chn[0].upper()
            chn = c + chn[1:len(chn)]
            return chn
        return ""

    def get_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(self.name+"  "+self.partner_id.name)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        return qr_image

    def action_post(self):
        res = super(SaleMajInvoice, self).action_post()
        self.set_deliver()
        return res

    def get_objet_sale_order(self):
        for rec in self:
            sale = self.env['sale.order'].search([('name','=',rec.invoice_origin)])
            for s in sale:
                rec.write({'objet':s.objet})
                return s.objet
            return ""

    def separateur_millier(self, n, sep = "."):
        s = str(n)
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

    def button_print_invoice(self):
        self.update_amount_total_folio()
        return self.env.ref('sale_hotel.sale_maj_invoice2_report').report_action(self.id)


    
    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            chn = ""
            if rec.amount_total < 0:
                chn = "-"
            symbol = ""
            if rec.currency_id.symbol:
                symbol = rec.currency_id.symbol
            chn = integerToWord.printer(int(abs(rec.amount_total)))
            chn = chn + " " + symbol
            rec.amount_ttc_letter = chn

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn


    def get_payment_invoice(self):
        payment = None
        journal = self.env['account.journal'].search(
            [('type', 'in', ['cash'])], limit=1)
        payment = self.env['account.payment'].create({'payment_type': 'inbound',
                                                      'partner_type': 'customer',
                                                      'amount': self.amount_residual,
                                                      'partner_id': self.partner_id.id,
                                                      'journal_id': journal.id,
                                                      'payment_date': self.date_invoice,
                                                      'payment_method_id': self.env.ref(
                                                          'account.account_payment_method_manual_in').id,
                                                      'communication': self.number,
                                                      'invoice_ids':[(4, self.id)],
                                                      })
        payment.post()
        return {}




    def set_deliver(self):
        for rec in self:
            if rec.state in ['open','draft']:
                sales = self.env['sale.order'].search([('name', '=', rec.invoice_origin)], limit=1)
                for s in sales:
                    s.set_deliver()

    def set_deliver_paid(self):
        for rec in self:
            if rec.state in ['paid']:
                sales = self.env['sale.order'].search([('name', '=', rec.invoice_origin)], limit=1)
                for s in sales:
                    s.set_deliver_invoice()


    
    # def action_invoice_open(self):
    #     res = super(SaleMajInvoice, self).action_invoice_open()
    #     if self.type in ['in_invoice','in_refund']:
    #         self.invoice_number = self.env['ir.sequence'].next_by_code('account.move.in_invoice.number')
    #     if self.type in ['out_invoice']:
    #         self.invoice_number = self.env['ir.sequence'].next_by_code('account.move.out_invoice.number')
    #     return res


    def set_invoice_fiscalist(self):
        for rec in self:
            if rec.type in ['in_invoice', 'in_refund']:
                rec.invoice_number = self.env['ir.sequence'].next_by_code('account.invoice.in_invoice.number')
            if rec.type in ['out_invoice']:
                rec.invoice_number = self.env['ir.sequence'].next_by_code('account.invoice.out_invoice.number')
            rec.write({'is_fiscal':True})

    def unset_invoice_fiscalist(self):
        for rec in self:
            rec.write({'is_fiscal':False,'invoice_number':""})



    def get_partner_shipping_id(self):

        sale = self.env['sale.order'].search([('name', '=', self.invoice_origin)], limit=1)
        if sale:
            return sale.partner_shipping_id.name
        else:
            return ""

    def get_avance(self):
        invoices = self.env['account.move'].search([('id', '=', self.id)])
        avance = 0
        amount_residual = 0
        if invoices:
            for inv in invoices:
                amount_residual += inv.amount_residual_signed
            avance = self.amount_total_signed - amount_residual
        else:
            avance = 0
        return avance

    def get_reste(self):
        invoices = self.env['account.move'].search([('id', '=', self.id)])
        reste = 0
        amount_residual = 0
        if invoices:
            for inv in invoices:
                amount_residual += inv.amount_residual_signed
            reste = amount_residual
        else:
            reste = self.amount_total_signed
        return reste

    def is_invoice_cancel(self):
        invoices = self.env['account.move'].search([('type', 'in', ['out_refund','in_refund'])])
        if invoices:
            return True
        else:
            return False


class AccountShoppingInvoiceLine(models.Model):
    """"""
    _inherit = "account.move.line"

    discount = fields.Float(string='Discount (%)', digits=dp.get_precision('sale_hotel'), default=0.0)



class AccountJournal(models.Model):
    """ """
    _inherit = "account.journal"

    # @api.model
    # def create(self, vals):
    #     res = super(AccountJournal, self).create(vals)
    #     code = "5711" + "%"
    #     account = self.env['account.account'].search([('code', '=like', code)], order="id asc")
    #     for ac in account:
    #         if res.type in ['cash']:
    #             acc = ac.copy({'name': res.name})
    #             res.default_debit_account_id = acc.id
    #             res.default_credit_account_id = acc.id
    #             break
    #     return res

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    is_treso_reel = fields.Boolean(default=True, string=_("Tresorerie réelle"))


class AccountAssert(models.Model):
    """ """
    _inherit = "account.asset"

    @api.model
    def create(self, vals):
        res = super(AccountAssert, self).create(vals)
        seq = "IMMO" + res.account_asset_id.code[0:3] + self.env["ir.sequence"].next_by_code("assert.assert.number")
        res.write({'ref':seq})
        return res

    ref = fields.Char(string=_("Réference"), index=True)
    observation = fields.Char(string=_("Observation"),)
    piece_number = fields.Char(string=_("N° Piece"), )
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"))
    is_import = fields.Boolean(default=False)

    def confirm_import_asset(self):
        assets = self.env['account.asset'].browse(self.id)   #search([('is_import','=',True),('state','=','draft')])
        cpt = 1
        for ass in assets:
            ass.validate()
            for line in ass.depreciation_move_ids:
                today = date.today().strftime('%Y-%m-%d')
                if datetime.strptime(line.date.strftime('%Y-%m-%d'), '%Y-%m-%d') <= datetime.strptime(today, '%Y-%m-%d') :
                    line.action_post()
            self.env.cr.commit()
        return {}