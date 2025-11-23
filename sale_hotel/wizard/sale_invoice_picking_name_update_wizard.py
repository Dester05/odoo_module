#  -*- coding: utf-8 -*-

'''
Created on 25 Sep. 2021

@author: DESTER
'''


from odoo import fields, models, api, _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
import json
_logger = logging.getLogger(__name__)


class SaleInvoicePickingNameUpdateWizard(models.TransientModel):

    _name = "sale.invoice.picking.date.update.wizard"
    _description = "Class Pour mise a jour date"

    name = fields.Char(string=_("Nom"), default="Mise à jour des Opérations")
    type = fields.Selection([('sale','Ventes'),
                             ('pos','Vente POS'),
                             ('move','Factures'),
                             ('payment','paiement'),
                             ('picking','Transferts'),
                             ('expense','Depenses')], default='sale', string=_("Modèle Concerné"))
    sale_order_ids = fields.Many2many("sale.order", string=_("Vente"), help="")
    pos_order_ids = fields.Many2many("pos.order", string=_("Vente POS"), help="")
    account_move_ids = fields.Many2many("account.move",  string=_("Factures"), help="") #domain=[('move_type','in',['out_invoice','in_invoice','out_refund','in_refund'])],
    pickind_ids = fields.Many2many("stock.picking", string=_("Transferts"), help="")
    payment_ids = fields.Many2many("account.payment", string=_("Paiement"), help="")
    hr_expense_ids = fields.Many2many("hr.expense", string=_("Depense"), help="")
    date = fields.Date(string=_("Nouvelle Date"), help="")
    date_time = fields.Datetime(string=_("Nouvelle Date"), help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur/Vendeur"), help="")
    journal_id = fields.Many2one("account.journal", string=_("Caisse/Journal"), help="")
    analytic_account_id = fields.Many2one("account.analytic.account",
                                          string=_("Compte analytique"), index=True,
                                          help="")#account_analytic_id
    amount = fields.Float(string=_("Nouveau Montant"), help="")

    @api.onchange("date_time")
    def onchange_date(self):
        for rec in self:
            if rec.date_time:
                rec.date = rec.date_time.strftime("%Y-%m-%d")

    def validate_user(self):
        if self.type == 'sale' and len(self.sale_order_ids) != 0:
            list_sle_name = ""
            list_sale_id = ""
            list_move_id = ""
            list_move_line_id = ""
            for sle in self.sale_order_ids:
                list_sle_name += "'"+sle.name+"',"
                list_sale_id += str(sle.id)+','
                move = self.env['account.move'].search([('invoice_origin','=',sle.name)])
                for mv in move:
                    list_move_id += str(mv.id)+','
                    for line in mv.line_ids:
                        list_move_line_id += str(line.id)+','

            list_sale_id = list_sale_id[0:len(list_sale_id)-1]

            if self.user_id:
                query_user = '''update sale_order set user_id = '%s' where id in (%s) ''' % (
                self.user_id.id, list_sale_id)
                self._cr.execute(query_user)

        if self.type == 'pos' and len(self.pos_order_ids) != 0:
            list_sle_name = ""
            list_pos_id = ""
            list_pos_payment_id = ""
            list_move_id = ""
            list_move_line_id = ""
            emp_obj = self.env['hr.employee'].search([('user_id','=',self.user_id.id)], limit=1)
            emp = False
            for sle in self.pos_order_ids:
                list_sle_name += "'"+sle.name+"',"
                list_pos_id += str(sle.id)+','
                payments = self.env['pos.payment'].search([('pos_order_id','=',sle.id)])
                for pay in payments:
                    list_pos_payment_id += str(pay.id) + ','

            _logger.info("check........inta......"+str(self.pos_order_ids))
            _logger.info("check........inta...list_pos_id..."+str(list_pos_id))
            _logger.info("check........inta...list_pos_payment_id..."+str(list_pos_payment_id))

            if emp_obj:
                emp = emp_obj.id
            list_pos_id = list_pos_id[0:len(list_pos_id)-1]
            list_pos_payment_id = list_pos_payment_id[0:len(list_pos_payment_id)-1]

            if self.user_id:
                query_pos_user = '''update pos_order set user_id = '%s', create_uid = '%s', employee_id = '%s' where id in (%s) ''' % (
                self.user_id.id,self.user_id.id,emp, list_pos_id)
                query_pos_pay_user = '''update pos_payment set create_uid = '%s', employee_id = '%s' where id in (%s) ''' % (
                    self.user_id.id,emp, list_pos_payment_id)

                _logger.info("query_pos_user.........."+str(query_pos_user))
                _logger.info("query_pos_pay_user.........."+str(query_pos_pay_user))
                self._cr.execute(query_pos_user)
                self._cr.execute(query_pos_pay_user)


        if self.type == 'move' and len(self.account_move_ids) != 0:
            list_move_id = ""
            list_move_line_id = ""
            for mv in self.account_move_ids:
                list_move_id += str(mv.id) + ','
                for line in mv.invoice_line_ids:
                    list_move_line_id += str(line.id) + ','

            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]


            if self.user_id:
                query_move_user = '''update account_move set invoice_user_id = '%s', create_uid = '%s' where id in (%s) ''' % (self.user_id.id,self.user_id.id, list_move_id)
                query_move_line_user = '''update account_move_line set create_uid = '%s' where id in (%s) ''' % (self.user_id.id,list_move_line_id)
                self._cr.execute(query_move_user)
                self._cr.execute(query_move_line_user)

        if self.type == 'payment' and len(self.payment_ids) != 0:
            list_payment_id = ""
            list_move_id = ""
            list_move_line_id = ""
            for mv in self.payment_ids:
                list_payment_id += str(mv.id) + ','
                mline = self.env['account.move.line'].search([('payment_id','=',mv.id)])
                for ml in mline:
                    list_move_line_id += str(ml.id) + ','
                    list_move_id += str(ml.move_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]

            if self.user_id:
                query_user = '''update account_payment set create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, list_payment_id)
                self._cr.execute(query_user)

                query_move_user = '''update account_move set invoice_user_id = '%s', create_uid = '%s' where id in (%s) ''' % (
                    self.user_id.id, self.user_id.id, list_move_id)
                query_move_line_user = '''update account_move_line set create_uid = '%s' where id in (%s) ''' % (
                    self.user_id.id, list_move_line_id)
                self._cr.execute(query_move_user)
                self._cr.execute(query_move_line_user)

        if self.type == "expense":
            list_payment_id = ""
            list_move_line_id = ""
            list_move_line_debit_id = ""
            list_move_line_credit_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            list_move_id = ""
            for exp in self.hr_expense_ids:
                list_expense_id += str(exp.id) + ','
                list_expense_sheet_id += str(exp.sheet_id.id) + ','
                for mv in exp.sheet_id.account_move_ids:
                    list_move_id += str(mv.id) + ','
                    for line in mv.line_ids:
                        list_move_line_id += str(line.id) + ','

                paiements = self.env['account.payment'].search([('expense_sheet_id', '=', exp.sheet_id.id)])
                for pay in paiements:
                    list_payment_id += str(pay.id) + ','
                    mline = self.env['account.move.line'].search([('payment_id', '=', pay.id)])
                    for ml in mline:
                        list_move_line_id += str(ml.id) + ','
                        list_move_id += str(ml.move_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]
            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]

            query_pay_user = '''update account_payment set create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, list_payment_id)

            query_move_user = '''update account_move set invoice_user_id = '%s', create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, self.user_id.id, list_move_id)
            query_move_line_user = '''update account_move_line set create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, list_move_line_id)

            query_expense_user = '''update hr_expense set create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, list_expense_id)

            query_expense_sheet_user = '''update hr_expense_sheet set create_uid = '%s' where id in (%s) ''' % (
                self.user_id.id, list_expense_sheet_id)

            if self.user_id:
                self._cr.execute(query_pay_user)
                self._cr.execute(query_move_user)
                self._cr.execute(query_move_line_user)
                self._cr.execute(query_expense_user)
                self._cr.execute(query_expense_sheet_user)


    def validate_date_operation(self):
        if not self.date:
            raise ValidationError("Vous devriez indiquer une date!!!")

        if not self.date_time:
            raise ValidationError("Vous devriez indiquer une date heure!!!")

        if self.type == 'sale' and len(self.sale_order_ids) != 0:
            list_sle_name = ""
            list_sale_id = ""
            list_move_id = ""
            list_move_line_id = ""
            for sle in self.sale_order_ids:
                list_sle_name += "'"+sle.name+"',"
                list_sale_id += str(sle.id)+','
                move = self.env['account.move'].search([('origin','=',sle.name)])
                for mv in move:
                    list_move_id += str(mv.id)+','
                    for line in mv.invoice_line_ids:
                        list_move_line_id += str(line.id)+','

            list_sale_id = list_sale_id[0:len(list_sale_id)-1]
            list_move_id = list_move_id[0:len(list_move_id)-1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id)-1]

            query_sale = '''update sale_order set date_order = '%s' where id in (%s) ''' % (self.date_time.strftime("%Y-%m-%d %H:%M:%S"), list_sale_id)
            query_move = '''update account_move set invoice_date = '%s' where id in (%s) ''' % (self.date_time.strftime("%Y-%m-%d %H:%M:%S"), list_move_id)
            # query_move_line = '''update account_invoice_line set date = '%s' where id in (%s) ''' % (self.date.strftime("%Y-%m-%d"), list_move_line_id)

            if self.user_id:
                query_user = '''update sale_order set user_id = '%s' where id in (%s) ''' % (
                self.user_id.id, list_sale_id)
                self._cr.execute(query_user)

            self._cr.execute(query_sale)
            self._cr.execute(query_move)
            # self._cr.execute(query_move_line)


        if self.type == 'pos' and len(self.pos_order_ids) != 0:
            list_sle_name = ""
            list_pos_id = ""
            list_pos_payment_id = ""
            list_move_id = ""
            list_move_line_id = ""
            for sle in self.pos_order_ids:
                list_sle_name += "'"+sle.name+"',"
                list_pos_id += str(sle.id)+','
                payments = self.env['pos.payment'].search([('pos_order_id', '=', sle.id)])
                for pay in payments:
                    list_pos_payment_id += str(pay.id) + ','


            list_pos_id = list_pos_id[0:len(list_pos_id)-1]
            list_pos_payment_id = list_pos_payment_id[0:len(list_pos_payment_id)-1]

            query_pos = '''update pos_order set date_order = '%s' where id in (%s) ''' % (self.date_time.strftime("%Y-%m-%d %H:%M:%S"), list_pos_id)
            query_pos_pay = '''update pos_payment set payment_date = '%s' where id in (%s) ''' % (self.date_time.strftime("%Y-%m-%d %H:%M:%S"), list_pos_payment_id)

            _logger.info("query_pos_pay..............."+str(query_pos_pay))

            self._cr.execute(query_pos)
            self._cr.execute(query_pos_pay)


        if self.type == 'move' and len(self.account_move_ids) != 0:
            list_move_id = ""
            list_move_line_id = ""
            for mv in self.account_move_ids:
                list_move_id += str(mv.id) + ','
                for line in mv.invoice_line_ids:
                    list_move_line_id += str(line.id) + ','

            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]

            query_move = '''update account_move set invoice_date = '%s' where id in (%s) ''' % (
            self.date.strftime("%Y-%m-%d"), list_move_id)
            query_move_line = '''update account_move_line set date = '%s' where id in (%s) ''' % (
            self.date.strftime("%Y-%m-%d"), list_move_line_id)

            self._cr.execute(query_move)
            # self._cr.execute(query_move_line)


        if self.type == 'payment' and len(self.payment_ids) != 0:

            list_payment_id = ""
            list_move_id = ""
            list_move_line_debit_id = ""
            list_move_line_credit_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            list_move = []
            for mv in self.payment_ids:
                list_payment_id += str(mv.id) + ','
                compte_journal = mv.journal_id.default_account_id
                move_lines_debit = []
                move_lines_credit = []

                move = False
                move = False
                move_lines = self.env['account.move.line'].search([('payment_id', '=', mv.id)])
                for mline in move_lines:
                    move = mline.move_id
                    list_move.append(mline.move_id.id)
                    if mline.expense_id:
                        list_expense_id += str(mline.expense_id.id) + ','
                        list_expense_sheet_id += str(mline.expense_id.sheet_id.id) + ','

                move_lines_debit = self.env['account.move.line'].search(
                    [('move_id', 'in', list_move), ('debit', '!=', 0)])
                move_lines_credit = self.env['account.move.line'].search(
                    [('move_id', 'in', list_move), ('credit', '!=', 0)])

                for line in move_lines_debit:
                    list_move_line_debit_id += str(line.id) + ','
                    list_move_id += str(line.move_id.id) + ','

                for line in move_lines_credit:
                    list_move_line_credit_id += str(line.id) + ','
                    list_move_id += str(line.move_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_debit_id = list_move_line_debit_id[0:len(list_move_line_debit_id) - 1]
            list_move_line_credit_id = list_move_line_credit_id[0:len(list_move_line_credit_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]
            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]

            _logger.info("....list_move_id......" + str(list_move_id))
            _logger.info("....list_payment_id......" + str(list_payment_id))
            _logger.info("....list_move_line_debit_id......" + str(list_move_line_debit_id))
            _logger.info("....list_move_line_credit_id......" + str(list_move_line_credit_id))


            query_move = '''update account_move set date = '%s' where id in (%s) ''' % (
            self.date.strftime("%Y-%m-%d"), list_move_id)

            query_move_line_debit = '''update account_move_line set date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_move_line_debit_id)

            query_move_line_credit = '''update account_move_line set date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_move_line_credit_id)

            query_expense = '''update hr_expense set date = '%s', accounting_date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"),self.date.strftime("%Y-%m-%d"), list_expense_id)

            query_expense_sheet = '''update hr_expense_sheet set date_expense = '%s', accounting_date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"),self.date.strftime("%Y-%m-%d"), list_expense_sheet_id)

            self._cr.execute(query_move)
            self._cr.execute(query_move_line_debit)
            self._cr.execute(query_move_line_credit)
            self._cr.execute(query_expense)
            self._cr.execute(query_expense_sheet)




        if self.type == 'picking' and len(self.pickind_ids) != 0:
            if self.fabrique_id:
                self.write({'pickind_ids': [(6,0,[self.fabrique_id.picking_out_id.id, self.fabrique_id.picking_in_id.id])]})

            list_stock_picking_id = ""
            list_stock_move_id = ""
            list_stock_move_line_id = ""
            for pick in self.pickind_ids:
                list_stock_picking_id += str(pick.id)+','
                for pik in pick.move_ids_without_package:#stock.move
                    list_stock_move_id += str(pik.id)+','
                for line in pick.move_line_ids_without_package:
                    list_stock_move_line_id += str(line.id)+','

            list_stock_picking_id = list_stock_picking_id[0:len(list_stock_picking_id) - 1]
            list_stock_move_id = list_stock_move_id[0:len(list_stock_move_id) - 1]
            list_stock_move_line_id = list_stock_move_line_id[0:len(list_stock_move_line_id) - 1]

            if self.fabrique_id:
                query_fabrique = '''update stock_conversion set date_conversion = '%s' where id in (%s) ''' % (self.date.strftime("%Y-%m-%d"), self.fabrique_id.id)

            query_picking = '''update stock_picking set date_done = '%s', scheduled_date = '%s' where id in (%s) ''' % (self.date.strftime("%Y-%m-%d"),self.date.strftime("%Y-%m-%d"), list_stock_picking_id)
            query_st_move = '''update stock_move set date = '%s' where id in (%s) ''' % (self.date.strftime("%Y-%m-%d"), list_stock_move_id)
            query_st_move_line = '''update stock_move_line set date = '%s' where id in (%s) ''' % (self.date.strftime("%Y-%m-%d"), list_stock_move_line_id)

            if self.fabrique_id:
                self._cr.execute(query_fabrique)

            self._cr.execute(query_picking)
            self._cr.execute(query_st_move)
            self._cr.execute(query_st_move_line)

        if self.type == "expense":
            list_payment_id = ""
            list_move_line_id = ""
            list_move_line_debit_id = ""
            list_move_line_credit_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            list_move_id = ""
            for exp in self.hr_expense_ids:
                list_expense_id += str(exp.id) + ','
                list_expense_sheet_id += str(exp.sheet_id.id) + ','
                for mv in exp.sheet_id.account_move_ids:
                    list_move_id += str(mv.id) + ','
                    for line in mv.line_ids:
                        list_move_line_id += str(line.id) + ','

                paiements = self.env['account.payment'].search([('expense_sheet_id', '=', exp.sheet_id.id)])
                for pay in paiements:
                    list_payment_id += str(pay.id) + ','
                    mline = self.env['account.move.line'].search([('payment_id', '=', pay.id)])
                    for ml in mline:
                        list_move_line_id += str(ml.id) + ','
                        list_move_id += str(ml.move_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]
            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]

            # query_pay_user = '''update account_payment set d = '%s' where id in (%s) ''' % (
            #     self.user_id.id, list_payment_id)

            query_move_user = '''update account_move set date = '%s', create_uid = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), self.user_id.id, list_move_id)
            query_move_line_user = '''update account_move_line set date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_move_line_id)

            query_expense_user = '''update hr_expense set date = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_expense_id)

            query_expense_sheet_user = '''update hr_expense_sheet set date_expense = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_expense_sheet_id)

            if self.date:
                self._cr.execute(query_move_user)
                self._cr.execute(query_move_line_user)
                self._cr.execute(query_expense_user)
                self._cr.execute(query_expense_sheet_user)



    def validate_journal(self):
        if not self.journal_id:
            raise ValidationError("Vous devriez choisir une caisse/banque !!!")

        if len(self.payment_ids) == 0:
            raise ValidationError("Vous devriez selectionner au moins un paiement !!!")

        if self.type == 'payment' and len(self.payment_ids) != 0:
            list_payment_id = ""
            list_move_id = ""
            list_move_line_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            for mv in self.payment_ids:
                list_payment_id += str(mv.id) + ','
                compte_journal = mv.journal_id.default_account_id
                move_lines = []
                if mv.payment_type == "inbound":
                    move_lines = self.env['account.move.line'].search([('payment_id', '=', mv.id), ('debit', '!=', 0)])
                if mv.payment_type == "outbound":
                    move_lines = self.env['account.move.line'].search([('payment_id', '=', mv.id), ('credit', '!=', 0)])
                for line in move_lines:
                    list_move_line_id += str(line.id) + ','
                    list_move_id += str(line.move_id.id) + ','
                    if line.expense_id:
                        list_expense_id += str(line.expense_id.id) + ','
                        list_expense_sheet_id += str(line.expense_id.sheet_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]

            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]

            _logger.info("....list_payment_id......" + str(list_payment_id))
            _logger.info("....list_move_id......" + str(list_move_id))
            _logger.info("....list_move_line_id......" + str(list_move_line_id))
            _logger.info("....list_expense_id......" + str(list_expense_id))
            _logger.info("....list_expense_sheet_id......" + str(list_expense_sheet_id))

            query_move = '''update account_move set journal_id = '%s' where id in (%s) ''' % (
                self.journal_id.id, list_move_id)

            query_move_line = '''update account_move_line set account_id = '%s' where id in (%s) ''' % (
                self.journal_id.default_account_id.id, list_move_line_id)

            query_expense = '''update hr_expense set bank_journal_id = '%s' where id in (%s) ''' % (
                self.journal_id.id, list_expense_id)

            query_expense_sheet = '''update hr_expense_sheet set bank_journal_id = '%s' where id in (%s) ''' % (
                self.journal_id.id, list_expense_sheet_id)

            if len(list_payment_id) != 0:
                self._cr.execute(query_move)
            if len(list_move_line_id) != 0:
                self._cr.execute(query_move_line)

            if len(list_expense_id) != 0:
                self._cr.execute(query_expense)

            if len(list_expense_sheet_id) != 0:
                self._cr.execute(query_expense_sheet)

        if self.type == "expense":
            list_payment_id = ""
            list_move_line_id = ""
            list_move_line_debit_id = ""
            list_move_line_credit_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            list_move_id = ""
            for exp in self.hr_expense_ids:
                list_expense_id += str(exp.id) + ','
                list_expense_sheet_id += str(exp.sheet_id.id) + ','

                paiements = self.env['account.payment'].search([('expense_sheet_id', '=', exp.sheet_id.id)])
                for mv in paiements:
                    list_payment_id += str(mv.id) + ','
                    compte_journal = mv.journal_id.default_account_id
                    move_lines = []
                    if mv.payment_type == "inbound":
                        move_lines = self.env['account.move.line'].search(
                            [('payment_id', '=', mv.id), ('debit', '!=', 0)])
                    if mv.payment_type == "outbound":
                        move_lines = self.env['account.move.line'].search(
                            [('payment_id', '=', mv.id), ('credit', '!=', 0)])
                    for line in move_lines:
                        list_move_line_id += str(line.id) + ','
                        list_move_id += str(line.move_id.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]
            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]

            # query_pay_user = '''update account_payment set d = '%s' where id in (%s) ''' % (
            #     self.user_id.id, list_payment_id)

            query_move = '''update account_move set journal_id = '%s', create_uid = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), self.user_id.id, list_move_id)
            query_move_line = '''update account_move_line set account_id = '%s' where id in (%s) ''' % (
                self.journal_id.default_account_id.id, list_move_line_id)

            query_expense = '''update hr_expense set bank_journal_id = '%s' where id in (%s) ''' % (
                self.date.strftime("%Y-%m-%d"), list_expense_id)

            # query_expense_sheet_user = '''update hr_expense_sheet set date_expense = '%s' where id in (%s) ''' % (
            #     self.date.strftime("%Y-%m-%d"), list_expense_sheet_id)

            if self.journal_id:
                self._cr.execute(query_move)
                self._cr.execute(query_move_line)
                self._cr.execute(query_expense)


    def validate_compte_analytique_operation(self):
        if not self.analytic_account_id:
            raise ValidationError("Vous devriez choisir un compte analytique !!!")


        if self.type == 'move' and len(self.account_move_ids) != 0:
            list_move_id = ""
            list_invoice_id = ""
            list_move_line_id = ""
            list_invoice_line_id = ""
            for mv in self.account_move_ids:
                list_invoice_id += str(mv.id) + ','
                list_move_id += str(mv.move_id.id) + ','

                for line in mv.invoice_line_ids:
                    list_invoice_line_id += str(line.id) + ','

                for line in mv.move_id.line_ids:
                    list_move_line_id += str(line.id) + ','

            project = False
            project_s = self.env['project.project'].search([('analytic_account_id','=',self.analytic_account_id.id)],limit=1)
            if project_s:
                project = project_s

            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_invoice_id = list_invoice_id[0:len(list_invoice_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]
            list_invoice_line_id = list_invoice_line_id[0:len(list_invoice_line_id) - 1]

            if project:
                query_move = '''update account_invoice set project_id = '%s' where id in (%s) ''' % (
                    project.id, list_invoice_id)

            query_invoice_line = '''update account_invoice_line set account_analytic_id = '%s' where id in (%s) ''' % (
                self.analytic_account_id.id, list_invoice_line_id)

            query_move_line = '''update account_move_line set analytic_account_id = '%s' where id in (%s) ''' % (
                self.analytic_account_id.id, list_move_line_id)

            if project:
                self._cr.execute(query_move)
            self._cr.execute(query_invoice_line)
            self._cr.execute(query_move_line)


        if self.type == "expense"  and len(self.hr_expense_ids) != 0:
            list_expense_id = ""
            list_move_id = ""
            list_move_line_id = ""
            for exp in self.hr_expense_ids:
                list_expense_id += str(exp.id) + ','
                list_move_id += str(exp.sheet_id.account_move_id.id) + ','
                for line in exp.sheet_id.account_move_id.line_ids:
                    if line.debit != 0:
                        list_move_line_id += str(line.id) + ','

            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_move_id = list_move_id[0:len(list_move_id) - 1]
            list_move_line_id = list_move_line_id[0:len(list_move_line_id) - 1]

            query_expense = '''update hr_expense set analytic_account_id = '%s' where id in (%s) ''' % (
                self.analytic_account_id.id, list_expense_id)

            query_move_line = '''update account_move_line set analytic_account_id = '%s' where id in (%s) ''' % (
                self.analytic_account_id.id, list_move_line_id)

            _logger.info("query_expense.........."+str(query_expense))
            _logger.info("query_move_line.........."+str(query_move_line))
            self._cr.execute(query_expense)
            self._cr.execute(query_move_line)

    def validate_amount(self):
        if self.amount < 0:
            raise ValidationError("Vous devriez renseigner un montant non négatif !!!")

        if self.type == 'payment' and len(self.payment_ids) != 0:
            list_payment_id = ""
            list_expense_id = ""
            list_expense_sheet_id = ""
            list_move_line_debit_id = ""
            list_move_line_credit_id = ""
            list_move = []
            for mv in self.payment_ids:
                list_payment_id += str(mv.id) + ','
                compte_journal = mv.journal_id.default_account_id
                move_lines_debit = []
                move_lines_credit = []

                move = False
                move = False
                move_lines = self.env['account.move.line'].search([('payment_id', '=', mv.id)])
                for mline in move_lines:
                    move = mline.move_id
                    list_move.append(mline.move_id.id)
                    if mline.expense_id:
                        list_expense_id += str(mline.expense_id.id) + ','
                        list_expense_sheet_id += str(mline.expense_id.sheet_id.id) + ','



                move_lines_debit = self.env['account.move.line'].search(
                    [('move_id', 'in', list_move), ('debit', '!=', 0)])
                move_lines_credit = self.env['account.move.line'].search(
                    [('move_id', 'in', list_move), ('credit', '!=', 0)])

                for line in move_lines_debit:
                    list_move_line_debit_id += str(line.id) + ','

                for line in move_lines_credit:
                    list_move_line_credit_id += str(line.id) + ','

            list_payment_id = list_payment_id[0:len(list_payment_id) - 1]
            list_move_line_debit_id = list_move_line_debit_id[0:len(list_move_line_debit_id) - 1]
            list_move_line_credit_id = list_move_line_credit_id[0:len(list_move_line_credit_id) - 1]

            list_expense_id = list_expense_id[0:len(list_expense_id) - 1]
            list_expense_sheet_id = list_expense_sheet_id[0:len(list_expense_sheet_id) - 1]

            _logger.info("....list_payment_id......" + str(list_payment_id))
            _logger.info("....list_move_line_debit_id......" + str(list_move_line_debit_id))
            _logger.info("....list_move_line_credit_id......" + str(list_move_line_credit_id))
            _logger.info("....list_expense_id......" + str(list_expense_id))
            _logger.info("....list_expense_sheet_id......" + str(list_expense_sheet_id))

            query_move = '''update account_payment set amount = '%s' where id in (%s) ''' % (
                self.amount, list_payment_id)

            query_move_line_debit = '''update account_move_line set debit = '%s' where id in (%s) ''' % (
                self.amount, list_move_line_debit_id)

            query_move_line_credit = '''update account_move_line set credit = '%s' where id in (%s) ''' % (
                self.amount, list_move_line_credit_id)

            query_payment = '''update account_move set amount_total = '%s' where id in (%s) ''' % (
                self.amount, list_move)

            query_expense = '''update hr_expense set total_amount_currency = '%s', total_amount = '%s' where id in (%s) ''' % (
                self.amount,self.amount, list_expense_id)

            query_expense_sheet = '''update hr_expense_sheet set total_amount = '%s' where id in (%s) ''' % (
                self.amount, list_expense_sheet_id)

            if len(list_payment_id) != 0:
                self._cr.execute(query_move)

            if len(list_move_line_debit_id) != 0:
                self._cr.execute(query_move_line_debit)

            if len(list_move_line_credit_id) != 0:
                self._cr.execute(query_move_line_credit)

            if len(list_expense_id) != 0:
                self._cr.execute(query_expense)

            if len(list_expense_sheet_id) != 0:
                self._cr.execute(query_expense_sheet)

            # if move:
            #     self._cr.execute(query_move)