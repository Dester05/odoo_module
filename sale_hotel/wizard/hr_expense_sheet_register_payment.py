# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError



# class HrExpenseSheetRegisterPaymentWizard(models.TransientModel):
#     _inherit = "hr.expense.sheet.register.payment.wizard"
#
#
#     @api.onchange("expense_sheet_id","payment_date")
#     def onchange_expense_sheet_id(self):
#         # journal = self.env['account.journal'].search(
#         #     [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash','bank'])])
#         # for j in journal:
#         #     self.journal_id = j.id
#         #     if j.id == 6:
#         #         break
#
#         if self.expense_sheet_id:
#             self.communication = "Paiement " + (self.expense_sheet_id.name or "")
#
#
#     def _get_payment_vals(self):
#         res = super(HrExpenseSheetRegisterPaymentWizard, self)._get_payment_vals()
#
#         return {
#             'partner_type': 'supplier',
#             'payment_type': 'outbound',
#             'partner_id': self.partner_id.id,
#             'partner_bank_account_id': self.partner_bank_account_id.id,
#             'journal_id': self.journal_id.id,
#             'company_id': self.company_id.id,
#             'payment_method_id': self.payment_method_id.id,
#             'amount': self.amount,
#             'currency_id': self.currency_id.id,
#             'payment_date': self.payment_date,
#             'communication': self.communication,
#             'expense_sheet_id': self.expense_sheet_id.id,
#         }