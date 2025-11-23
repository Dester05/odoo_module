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
        states={'done': [('readonly', True)], 'post': [('readonly', True)], 'submitted': [('readonly', True)]},
        string="Paid By")

    @api.onchange("project_id")
    def onchange_project(self):
        self.budget_id = self.project_id.budget_id.id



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

