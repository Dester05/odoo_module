# -*- coding: utf-8 -*-

'''
Created on 21 Juil. 2019
@author: DESTER
'''


from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
from . import integerToWord

_logger = logging.getLogger(__name__)


class BTPHrExpense(models.Model):
    """

    """
    _inherit = "hr.expense"

    @api.model
    def _default_bank_journal_id(self):
        return False

    task_id = fields.Many2one("project.task", string=_("Tâche"), index=True, help=u"")
    project_id = fields.Many2one("project.project", string=_("Projet"), index=True,help=u"")  # compute="_compute_transit_folder_id",
    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),
                                store=True, help="Indique le budget lié au projet")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la position budgetaire de depense")
    reason = fields.Char(string=_("Raison refus"))

    payment_mode = fields.Selection([
        ("own_account", "Employee (to reimburse)"),
        ("company_account", "Company")
    ], default='company_account',
        string="Paid By")
    bank_journal_id = fields.Many2one('account.journal', string='Journal Caisse',
                                      check_company=True,
                                      domain="[('type', 'in', ['cash', 'bank']), ('company_id', '=', company_id)]",
                                      default=_default_bank_journal_id,
                                      help="The payment method used when the expense is paid by the company.")

    analytic_account_id = fields.Many2one("account.analytic.account",
                                          string=_("Compte analytique"), index=True,
                                          help="")

    @api.onchange("project_id")
    def onchange_project(self):
        self.budget_id = self.project_id.budget_id.id

    def get_status(self):
        if self.state == "done":
            return "payé"
        if self.state == "refused" and self.is_cancel:
            return "annulé"
        if self.state == "refused" and not self.is_cancel:
            return "refusé"
        if self.state == "reported":
            return "soumis"
        if self.state == "draft":
            return "brouillon"
        if self.state == "approved":
            return "approuvé"
    def cancel_expense(self):
        for rec in self:
            paiement = False
            for move in rec.sheet_id.account_move_ids:
                move.button_draft()
                move.sudo().button_cancel()

            paiements = self.env['account.payment'].search([('expense_sheet_id', '=', rec.sheet_id.id)])
            for pay in paiements:
                pay.action_draft()
                pay.sudo().action_cancel()

            moveline_pay = self.env['account.move.line'].search([('expense_id', '=', rec.id)])
            for m_line in moveline_pay:
                if m_line.payment_id:
                    paiement = m_line.payment_id
            if paiement:
                for pay in paiement:
                    pay.action_draft()
                    pay.sudo().action_cancel()

            rec.sheet_id.write({'state': 'cancel', 'is_cancel': True})
            rec.write({'state': 'refused', 'is_cancel': True,})


    def validte_direct_all(self):
        if self.payment_mode == 'company_account' and not self.sheet_id  and self.total_amount_currency != 0:
            journal = self.bank_journal_id
            if self.product_id and self.product_id.property_account_expense_id:
                self.account_id = self.product_id.property_account_expense_id.id

            payment_method_line_id = False
            for met in journal.outbound_payment_method_line_ids:
                payment_method_line_id = met.id
            value = {'name': self.name,
                     'employee_id': self.employee_id.id,
                     'user_id': self.env.user.id,
                     'state': 'draft',
                     'project_id': self.project_id.id,
                     'payment_method_line_id': payment_method_line_id,
                     'expense_type_id':self.expense_type_id.id,
                        'journal_id': journal.id,
                     'expense_line_ids': [(6, 0, [self.id])]}

            expense_sheet = self.env['hr.expense.sheet'].create(value)
            expense_sheet.sudo().action_submit_sheet()
            expense_sheet.sudo().action_approve_expense_sheets()
            expense_sheet.sudo().action_sheet_move_create()

            action_vals = {
                'name': _('Expense sheet'),
                'domain': [('id', 'in', expense_sheet.ids)],
                'res_model': 'hr.expense.sheet',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(expense_sheet) == 1:
                action_vals.update({'res_id': expense_sheet[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals

    def action_submit_expenses(self):
        result = super(BTPHrExpense, self).action_submit_expenses()
        journal = self.bank_journal_id

        method = False
        for met in journal.outbound_payment_method_line_ids:
            method = met.id

        sheet = self.env[result.get('res_model')].browse(result.get('res_id'))
        sheet.write({'beneficiary': self.beneficiary,
                     'payment_method_line_id': method,
                     'journal_id': journal.id,
                     'project_id': self.project_id.id,
                     'expense_type_id': self.expense_type_id.id})
        return result



class BTPHrExpenseSheet(models.Model):
    """
    Class Pour valider les depenses
    """
    _inherit = "hr.expense.sheet"

    project_id = fields.Many2one("project.project", string=_("Projet"), index=True,
                                        help=u"")  # compute="_compute_transit_folder_id",
    dg_justificatory = fields.Boolean(string=_("Justificatif par DG"), default=False)
    code = fields.Char(string=_("Code"), help="")
    payment_mode = fields.Selection([("own_account", "Employee (to reimburse)"), ("company_account", "Company")],
                                    related='expense_line_ids.payment_mode', default='company_account', readonly=True,
                                    string="Paid By")
    date_expense = fields.Date(string=_("Date Dépense"), default=date.today(), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    reason = fields.Char(string=_("Raison refus"))

    
    @api.depends("total_amount")
    def _compute_amount_ttc_letter(self):
        if self.total_amount != None:
            chn = ""
            symbol = ""
            # if self.currency_id.symbol:
            #     symbol = self.currency_id.symbol
            chn = integerToWord.printer(int(self.total_amount))
            chn = chn + " " + symbol
            self.amount_ttc_letter = chn

    # 
    # def action_sheet_move_create(self):
    #     res = super(BTPHrExpenseSheet, self).action_sheet_move_create()
    #     for expense in self.expense_line_ids:
    #         if expense.request_fund_id:
    #             expense.request_fund_id.set_request_fund_to_pay()
    #     return res

    
    def action_submit_sheet(self):
        res = super(BTPHrExpenseSheet, self).action_submit_sheet()
        template = self.env.ref('btp.email_template_expense_sheet_submit')
        mail_template = self.env['mail.template'].sudo().browse(template.id)
        mail_template.send_mail(self.id, force_send=True)
        return res


    
    def approve_expense_sheets(self):
        res = super(BTPHrExpenseSheet, self).approve_expense_sheets()
        sequence_expense_number = self.env['ir.sequence'].next_by_code('expense.sheet.number')
        self.write({'code': sequence_expense_number})
        template = self.env.ref('btp.email_template_expense_sheet_approve')
        mail_template = self.env['mail.template'].sudo().browse(template.id)
        mail_template.send_mail(self.id, force_send=True)

        return res





    @api.model  # fonction pour rappel popup des doc justificatifs
    def cron_task_justificatif_doc(self):
        expenses = self.env['hr.expense.sheet'].search([('state','in',['done','post'])])
        message = "Les documents justificatif de certaines dépenses ne sont pas encore fournir: \n <br/>"
        title = "ATTENTION - JUSTIFICATIF DEPENSE"
        test_expense = False
        for ex in expenses:
            file = self.env['ir.attachment'].search([('res_model','=',self._name),('res_id','=',ex.id)])
            if len(file) == 0 and ex.dg_justificatory == False:
                message = message+ "- "+ex.name+" de "+ex.employee_id.name+ "\n<br/>"
                test_expense = True

        if test_expense == True:
            self.env.user.notify_info(message=message, title=title, sticky="red")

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

    def separateur_millier(self, n, sep = "."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def print_account_payment(self):
        return self.env.ref('btp.btp_expense_sheet_report').report_action(self.id)

