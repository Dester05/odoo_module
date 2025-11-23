# -*- coding: utf-8 -*-

'''
Created on 13 Fev. 2020
@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, Command, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import logging
from . import integerToWord

from odoo.tools.misc import clean_context

_logger = logging.getLogger(__name__)


class ProjectHrExpense(models.Model):
    """

    """
    _inherit = "hr.expense"

    @api.model
    def _default_bank_journal_id(self):
        if self.env.user.branch_id.id == 1:  # Yaoundé
            return 36
        if self.env.user.branch_id.id == 2:  # Banjoun
            return 38

    # task_id = fields.Many2one("project.task", string=_("Tâche"), index=True, help=u"")
    # project_id = fields.Many2one("project.project", string=_("Projet"), index=True,help=u"")  # compute="_compute_transit_folder_id",

    reason = fields.Char(string=_("Raison refus"))

    payment_mode = fields.Selection([
        ("own_account", "Employee (to reimburse)"),
        ("company_account", "Company")
    ], default='company_account',
        states={'done': [('readonly', True)], 'post': [('readonly', True)], 'submitted': [('readonly', True)]},
        string="Paid By")

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    beneficiary = fields.Char(string=_("Béneficiaire"))
    bank_journal_id = fields.Many2one('account.journal', string='Journal Caisse',
                                      states={'done': [('readonly', True)], 'post': [('readonly', True)]},
                                      check_company=True,
                                      domain="[('type', 'in', ['cash', 'bank']), ('company_id', '=', company_id)]",
                                      default=_default_bank_journal_id,
                                      help="The payment method used when the expense is paid by the company.")

    expense_type_id = fields.Many2one("hr.expense.type", string=_("Nature/Type Dépense"), help="")
    is_cancel = fields.Boolean(default=False)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")

    payment_ref = fields.Char(string=_("N° Payment"), help="")
    payment_id = fields.Char(string=_("ID Payment"), help="")
    code = fields.Char(string=_("Code"), related="sheet_id.code", store=True, help="")
    ref_expense = fields.Char(string=_("Reférence Piece"))


    def _prepare_move_lines_vals(self):
        self.ensure_one()
        account = self.account_id
        if not account:
            # We need to do this as the installation process may delete the original account, and it doesn't recompute properly after.
            # This forces the default values if none is found
            if self.product_id:
                account = self.product_id.product_tmpl_id._get_product_accounts()['expense']
            else:
                account = self.env['ir.property']._get('property_account_expense_categ_id', 'product.category')
        expense_name = self.name.split('\n')[0][:64]
        return {
            'name': f'{self.employee_id.name}: {expense_name}',
            'account_id': account.id,
            'quantity': self.quantity or 1,
            'price_unit': self.price_unit,
            'product_id': self.product_id.id,
            'product_uom_id': self.product_uom_id.id,
            'analytic_distribution': self.analytic_distribution,
            'expense_id': self.id,
            'partner_id': False if self.payment_mode == 'company_account' else self.employee_id.sudo().work_contact_id.id,
            'tax_ids': [Command.set(self.tax_ids.ids)],
        }

    def _prepare_payments_vals(self):
        self.ensure_one()

        journal = self.sheet_id.bank_journal_id #journal_id
        payment_method_line = self.sheet_id.payment_method_line_id
        if not payment_method_line:
            raise UserError(_("You need to add a manual payment method on the journal (%s)", journal.name))
        move_lines = []
        tax_data = self.env['account.tax']._compute_taxes([
            self._convert_to_tax_base_line_dict(price_unit=self.total_amount, currency=self.currency_id)
        ])
        rate = abs(self.total_amount / self.total_amount) if self.total_amount else 1.0
        base_line_data, to_update = tax_data['base_lines_to_update'][0]  # Add base line
        amount_currency = to_update['price_subtotal']
        expense_name = self.name.split("\n")[0][:64]
        base_move_line = {
            'name': f'{self.employee_id.name}: {expense_name}',
            'account_id': base_line_data['account'].id,
            'product_id': base_line_data['product'].id,
            'analytic_distribution': base_line_data['analytic_distribution'],
            'expense_id': self.id,
            'tax_ids': [Command.set(self.tax_ids.ids)],
            'tax_tag_ids': to_update['tax_tag_ids'],
            'amount_currency': amount_currency,
            'currency_id': self.currency_id.id,
        }
        move_lines.append(base_move_line)
        total_tax_line_balance = 0.0
        for tax_line_data in tax_data['tax_lines_to_add']:  # Add tax lines
            tax_line_balance = self.company_currency_id.round(tax_line_data['tax_amount'] / rate)
            total_tax_line_balance += tax_line_balance
            tax_line = {
                'name': self.env['account.tax'].browse(tax_line_data['tax_id']).name,
                'account_id': tax_line_data['account_id'],
                'analytic_distribution': tax_line_data['analytic_distribution'],
                'expense_id': self.id,
                'tax_tag_ids': tax_line_data['tax_tag_ids'],
                'balance': tax_line_balance,
                'amount_currency': tax_line_data['tax_amount'],
                'tax_base_amount': self.company_currency_id.round(tax_line_data['base_amount'] / rate),
                'currency_id': self.currency_id.id,
                'tax_repartition_line_id': tax_line_data['tax_repartition_line_id'],
            }
            move_lines.append(tax_line)
        base_move_line['balance'] = self.total_amount - total_tax_line_balance
        expense_name = self.name.split("\n")[0][:64]
        move_lines.append({  # Add outstanding payment line
            'name': f'{self.employee_id.name}: {expense_name}',
            'account_id': self.sheet_id._get_expense_account_destination(),
            'balance': -self.total_amount,
            'amount_currency': self.currency_id.round(-self.total_amount),
            'currency_id': self.currency_id.id,
        })
        _logger.info("VAL.....PAY.....Return....."+str({
            **self.sheet_id._prepare_move_vals(),
            'ref': self.name,
            'journal_id': journal.id,
            'move_type': 'entry',
            'amount': self.total_amount,
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'payment_method_line_id': payment_method_line.id,
            'payment_method_id': payment_method_line.payment_method_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [Command.create(line) for line in move_lines],
            'attachment_ids': [
                Command.create(attachment.copy_data({'res_model': 'account.move', 'res_id': False, 'raw': attachment.raw})[0])
                for attachment in self.message_main_attachment_id]
        }))
        return {
            **self.sheet_id._prepare_move_vals(),
            'ref': self.name,
            'journal_id': journal.id,
            'move_type': 'entry',
            'amount': self.total_amount,
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'payment_method_line_id': payment_method_line.id,
            'payment_method_id': payment_method_line.payment_method_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [Command.create(line) for line in move_lines],
            'attachment_ids': [
                Command.create(attachment.copy_data({'res_model': 'account.move', 'res_id': False, 'raw': attachment.raw})[0])
                for attachment in self.message_main_attachment_id]
        }


    def compute_payment_ref(self):
        payments = self.env['account.payment'].search([('expense_sheet_id','=',self.sheet_id.id)])
        for pay in payments:
            self.payment_ref = pay.name
            self.payment_id = str(pay.id)
            break
        moveline_pay = self.env['account.move.line'].search([('expense_id','=',self.id)])
        pay = False
        for m_line in moveline_pay:
            if m_line.payment_id:
                pay = m_line.payment_id
                self.payment_ref = pay.name
                self.payment_id = str(pay.id)
                break

    def compute_payment_ref_all(self):
        expenses = self.env['hr.expense'].search([('state','in',['done'])])
        for exp in expenses:
            exp.compute_payment_ref()
            # print("Exp........."+str(exp.id))
            # print("Exp........."+str(exp.payment_ref))
            # self.env.cr.commit()

    def set_compute_payment_ref_all(self):
        expenses = self.env['hr.expense'].search([('state','in',['done']),('payment_ref','=',False)])
        for exp in expenses:
            exp.compute_payment_ref()

    @api.onchange("product_id", "name")
    def onchange_product_expense(self):
        for rec in self:
            if rec.product_id.analytic_account_id:
                rec.analytic_account_id = rec.product_id.analytic_account_id.id

            if rec.product_id.property_account_expense_id:
                rec.account_id = rec.product_id.property_account_expense_id.id

    def validte_direct_all(self):
        self.payment_mode == 'company_account'
        if self.payment_mode == 'company_account' and not self.sheet_id and self.total_amount != 0:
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
                     'beneficiary': self.beneficiary,
                     'payment_method_line_id': payment_method_line_id,
                     'expense_type_id': self.expense_type_id.id,
                     'bank_journal_id': journal.id,
                     'journal_id': journal.id,
                     'agence_id': self.agence_id.id,
                     'work_place_id': self.work_place_id.id,
                     'date_expense': self.date,
                     'expense_line_ids': [(6, 0, [self.id])]}
            _logger.info("VALUE......EXPENSE DIRECT CREATE.........." + str(value))

            root_user = self.env.ref('base.user_root')
            expense_sheet = self.env['hr.expense.sheet'].with_user(root_user).sudo().create(value)
            expense_sheet.sudo().with_user(root_user).action_submit_sheet()
            expense_sheet.sudo().action_approve_expense_sheets()
            expense_sheet.sudo().write({'state':'approve'})
            expense_sheet.sudo().action_sheet_move_create_inhirit()
            expense_sheet.sudo().write({'create_uid': self.env.user.id,'write_uid': self.env.user.id})
            for mv in expense_sheet.account_move_ids:
                mv.write({'branch_id': self.agence_id.id,
                          'agence_id': self.agence_id.id,
                          'work_place_id': self.work_place_id.id,
                          'create_uid': self.env.user.id,
                          'write_uid': self.env.user.id})
                for mline in mv.line_ids:
                    mline.write({'branch_id': self.agence_id.id,
                                 'work_place_id': self.work_place_id.id,
                                 'create_uid': self.env.user.id,
                                 'write_uid': self.env.user.id
                                 })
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
            rec.write({'state': 'refused', 'is_cancel': True, })

    def action_submit_expenses(self):
        result = super(ProjectHrExpense, self).action_submit_expenses()
        journal = self.bank_journal_id
        self.write({'payment_mode':'company_account' })
        method  =False
        for met in journal.outbound_payment_method_line_ids:
            method = met.id

        sheet = self.env[result.get('res_model')].browse(result.get('res_id'))
        sheet.write({'beneficiary': self.beneficiary,
                       'payment_method_line_id': method,
                     'date_expense': self.date,
                       'expense_type_id': self.expense_type_id.id})
        return result


class ProjectHrExpenseSheet(models.Model):
    """
    Class Pour valider les depenses
    """
    _inherit = "hr.expense.sheet"

    @api.model
    def _default_bank_journal_id(self):
        return False

    # project_id = fields.Many2one("project.project", string=_("Projet"), index=True,
    #                                     help=u"")  # compute="_compute_transit_folder_id",
    dg_justificatory = fields.Boolean(string=_("Justificatif par DG"), default=False)
    code = fields.Char(string=_("Code"), help="")
    payment_mode = fields.Selection([("own_account", "Employee (to reimburse)"), ("company_account", "Company")],
                                    related='expense_line_ids.payment_mode', default='company_account', readonly=True,
                                    string="Paid By")
    date_expense = fields.Date(string=_("Date Dépense"), default=date.today(), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    reason = fields.Char(string=_("Raison refus"))
    bank_journal_id = fields.Many2one('account.journal', string='Bank Journal',
                                      states={'done': [('readonly', True)], 'post': [('readonly', True)]},
                                      check_company=True,
                                      domain="[('type', 'in', ['cash', 'bank']), ('company_id', '=', company_id)]",
                                      default=_default_bank_journal_id,
                                      help="The payment method used when the expense is paid by the company.")

    selectable_payment_method_line_ids = fields.Many2many(
        comodel_name='account.payment.method.line',
        compute='_compute_selectable_payment_method_line_ids',
    )
    payment_method_line_id = fields.Many2one(
        comodel_name='account.payment.method.line',
        string="Payment Method",
        compute='_compute_payment_method_line_id', store=True, readonly=False,
        domain="[('id', 'in', selectable_payment_method_line_ids)]",
        help="The payment method used when the expense is paid by the company.",
    )
    account_move_ids = fields.One2many(
        string="Journal Entries",
        comodel_name='account.move', inverse_name='expense_sheet_id', readonly=True,
    )
    nb_account_move = fields.Integer(string="Number of Journal Entries", compute='_compute_nb_account_move')

    beneficiary = fields.Char(string=_("Béneficiaire"))
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")
    expense_type_id = fields.Many2one("hr.expense.type", string=_("Nature/Type Dépense"), help="")
    is_cancel = fields.Boolean(default=False)

    @api.depends('account_move_ids')
    def _compute_nb_account_move(self):
        for sheet in self:
            sheet.nb_account_move = len(sheet.account_move_ids)


    @api.depends('account_move_ids.payment_state', 'account_move_ids.amount_residual')
    def _compute_payment_state(self):
        res = super(ProjectHrExpenseSheet, self)._compute_payment_state()
        for sheet in self:
            if sheet.payment_mode == 'company_account':
                if sheet.account_move_ids:
                    # when the sheet is paid by the company, the state/amount of the related account_move_ids are not relevant
                    # unless all moves have been reversed
                    sheet.amount_residual = 0.
                    if sheet.account_move_ids - sheet.account_move_ids.filtered('reversal_move_id'):
                        sheet.payment_state = 'paid'
                    else:
                        sheet.payment_state = 'reversed'
                else:
                    sheet.amount_residual = sum(sheet.account_move_ids.mapped('amount_residual'))
                    payment_states = set(sheet.account_move_ids.mapped('payment_state'))
                    if len(payment_states) <= 1:  # If only 1 move or only one state
                        sheet.payment_state = payment_states.pop() if payment_states else 'not_paid'
                    elif 'partial' in payment_states or 'paid' in payment_states:  # else if any are (partially) paid
                        sheet.payment_state = 'partial'
                    else:
                        sheet.payment_state = 'not_paid'
            else:
                # Only one move is created when the expenses are paid by the employee
                if sheet.account_move_ids:
                    sheet.amount_residual = sum(sheet.account_move_ids.mapped('amount_residual'))
                    sheet.payment_state = sheet.account_move_ids[:1].payment_state
                else:
                    sheet.amount_residual = 0.0
                    sheet.payment_state = 'not_paid'

    @api.depends('company_id')
    def _compute_selectable_payment_method_line_ids(self):
        for sheet in self:
            allowed_method_line_ids = sheet.company_id.company_expense_allowed_payment_method_line_ids
            if allowed_method_line_ids:
                sheet.selectable_payment_method_line_ids = allowed_method_line_ids
            else:
                sheet.selectable_payment_method_line_ids = self.env['account.payment.method.line'].search([
                    ('payment_type', '=', 'outbound'),
                    ('company_id', '=', sheet.company_id.id),
                    ('journal_id','=',sheet.bank_journal_id.id)
                ])

    @api.depends('selectable_payment_method_line_ids','bank_journal_id')
    def _compute_payment_method_line_id(self):
        for sheet in self:
            if sheet.bank_journal_id:
                sheet.payment_method_line_id = sheet.bank_journal_id._get_available_payment_method_lines('outbound')
            else:
                sheet.payment_method_line_id = sheet.selectable_payment_method_line_ids[:1]


    def set_submit(self):
        for rec in self:
            rec.write({'state': 'submit'})

    @api.onchange("name", "employee_id", "expense_line_ids")
    def onchange_name(self):
        for rec in self:
            for line in rec.expense_line_ids:
                if line.beneficiary:
                    rec.beneficiary = line.beneficiary
                if line.expense_type_id:
                    rec.expense_type_id = line.expense_type_id.id
                if line.bank_journal_id:
                    rec.bank_journal_id = line.bank_journal_id.id

    @api.depends("total_amount")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            if rec.total_amount != None:
                chn = ""
                symbol = ""
                # if self.currency_id.symbol:
                #     symbol = self.currency_id.symbol
                chn = integerToWord.printer(int(rec.total_amount))
                chn = chn + " " + symbol
                rec.amount_ttc_letter = chn



    def action_approve_expense_sheets(self):
        res = super(ProjectHrExpenseSheet, self).action_approve_expense_sheets()
        sequence_expense_number = self.env['ir.sequence'].next_by_code('expense.sheet.number')
        self.write({'code': sequence_expense_number})
        return res

    #ajout by Dester adpating with v17 version
    #=========================================================================

    def _get_expense_account_destination(self):
        self.ensure_one()
        if self.payment_mode == 'company_account':
            journal = self.payment_method_line_id.journal_id
            account_dest = (
                journal.outbound_payment_method_line_ids[:1].payment_account_id
                or journal.company_id.account_journal_payment_credit_account_id
            )
        else:
            if not self.employee_id.sudo().work_contact_id:
                raise UserError(_("No work contact found for the employee %s, please configure one.", self.employee_id.name))
            partner = self.employee_id.sudo().work_contact_id.with_company(self.company_id)
            account_dest = partner.property_account_payable_id or partner.parent_id.property_account_payable_id
        return account_dest.id



    def _check_can_create_move(self):
        if any(sheet.state != 'approve' for sheet in self):
            raise UserError(_("You can only generate accounting entry for approved expense(s)."))

        if any(not sheet.journal_id for sheet in self):
            raise UserError(_("Specify expense journal to generate accounting entries."))

        missing_email_employees = self.filtered(lambda sheet: not sheet.employee_id.work_email).employee_id
        if missing_email_employees:
            action = self.env['ir.actions.actions']._for_xml_id('hr.open_view_employee_tree')
            action['domain'] = [('id', 'in', missing_email_employees.ids)]
            raise RedirectWarning(_("The work email of some employees is missing. Please add it on the employee form"), action, _("Show missing work email employees"))

    def _prepare_bills_vals(self):
        self.ensure_one()
        return {
            **self._prepare_move_vals(),
            'invoice_date': self.accounting_date or fields.Date.context_today(self),
            'journal_id': self.journal_id.id,
            'ref': self.name,
            'move_type': 'in_invoice',
            'partner_id': self.employee_id.sudo().work_contact_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [Command.create(expense._prepare_move_lines_vals()) for expense in self.expense_line_ids],
            'attachment_ids': [
                Command.create(attachment.copy_data({'res_model': 'account.move', 'res_id': False, 'raw': attachment.raw})[0])
                for attachment in self.expense_line_ids.message_main_attachment_id
            ],
        }

    def _prepare_move_vals(self):
        self.ensure_one()
        return {
            # force the name to the default value, to avoid an eventual 'default_name' in the context
            # to set it to '' which cause no number to be given to the account.move when posted.
            'name': '/',
            'date': self.accounting_date or max(self.expense_line_ids.mapped('date')) or fields.Date.context_today(self),
            'expense_sheet_id': self.id,
        }


    def _do_create_moves(self):
        self = self.with_context(clean_context(self.env.context))  # remove default_*
        skip_context = {
            'skip_invoice_sync': True,
            'skip_invoice_line_sync': True,
            'skip_account_move_synchronization': True,
        }
        own_account_sheets = self.filtered(lambda sheet: sheet.payment_mode == 'own_account')
        company_account_sheets = self - own_account_sheets

        moves = self.env['account.move'].create([sheet._prepare_bills_vals() for sheet in own_account_sheets])
        # Set the main attachment on the moves directly to avoid recomputing the
        # `register_as_main_attachment` on the moves which triggers the OCR again
        for move in moves:
            move.message_main_attachment_id = move.attachment_ids[0] if move.attachment_ids else None

        payments = self.env['account.payment'].with_context(**skip_context).create([
            expense._prepare_payments_vals() for expense in company_account_sheets.expense_line_ids
        ])


        moves |= payments.move_id
        moves.action_post()
        if self.payment_mode == 'company_account':
            self.write({'state': 'post'})
        else:
            self.write({'state': 'done'})
        self.activity_update()
        for expense in company_account_sheets.expense_line_ids:
            expense.write({'state':'done'})

        return moves

    def action_sheet_move_create_inhirit(self):
        if not self.payment_method_line_id:
            journal = self.bank_journal_id
            method = False
            for met in journal.outbound_payment_method_line_ids:
                method = met.id
            self.payment_method_line_id = method

        self._check_can_create_move()
        self._do_create_moves()

    def action_open_account_moves(self):
        self.ensure_one()
        if self.payment_mode == 'own_account':
            res_model = 'account.move'
            record_ids = self.account_move_ids
        else:
            res_model = 'account.payment'
            record_ids = self.account_move_ids.mapped('payment_id')

        action = {'type': 'ir.actions.act_window', 'res_model': res_model}
        if len(self.account_move_ids) == 1:
            action.update({
                'name': record_ids.name,
                'view_mode': 'form',
                'res_id': record_ids.id,
                'views': [(False, 'form')],
            })
        else:
            action.update({
                'name': _("Journal entries"),
                'view_mode': 'list',
                'domain': [('id', 'in', record_ids.ids)],
                'views': [(False, 'list'), (False, 'form')],
            })
        return action

    #=====================================================

    @api.model  # fonction pour rappel popup des doc justificatifs
    def cron_task_justificatif_doc(self):
        expenses = self.env['hr.expense.sheet'].search([('state', 'in', ['done', 'post'])])
        message = "Les documents justificatif de certaines dépenses ne sont pas encore fournir: \n <br/>"
        title = "ATTENTION - JUSTIFICATIF DEPENSE"
        test_expense = False
        for ex in expenses:
            file = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', ex.id)])
            if len(file) == 0 and ex.dg_justificatory == False:
                message = message + "- " + ex.name + " de " + ex.employee_id.name + "\n<br/>"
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

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def print_account_payment(self):
        return self.env.ref('sale_hotel.sale_hotel_expense_sheet__report').report_action(self.id)


class HrExpenseNature(models.Model):
    _name = "hr.expense.type"
    _description = "Nature/Type depense"

    name = fields.Char(string=_("Nature Dépense"), help="")


class ResCompany(models.Model):
    _inherit = "res.company"

    company_expense_allowed_payment_method_line_ids = fields.Many2many(
        "account.payment.method.line",
        string="Payment methods available for expenses paid by company",
        check_company=True,
        domain="[('payment_type', '=', 'outbound'), ('journal_id', '!=', False)]",
    )
