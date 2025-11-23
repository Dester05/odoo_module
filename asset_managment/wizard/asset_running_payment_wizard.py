# -*- coding: utf-8 -*-

'''
Created on 15 Nov. 2022

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *

class AssetRunningPaymentWizard(models.TransientModel):
    """This wizard can be launched from an he.expense (an expense line)
    or from an hr.expense.sheet (En expense report)
    'hr_expense_refuse_model' must be passed in the context to differentiate
    the right model to use.
    """

    _name = "asset.running.payment.wizard"
    _description = "Asset Running Payment Wizard"

    @api.model
    def _default_asset_ruuning(self):
        context = dict(self._context or {})
        asset_ruuning = context.get('asset_running', )
        return asset_ruuning

    @api.model
    def _default_communication(self):
        context = dict(self._context or {})
        asset_run = self.env['asset.running'].browse(context.get('asset_running', []))
        return "Paiement " + (asset_run.name or " ") + " du " + (asset_run.date_open or date.today()).strftime('%d-%m-%Y')


    @api.model
    def _default_partner_id(self):
        context = dict(self._context or {})
        id = context.get('partner_id', False)
        return id

    asset_running_id = fields.Many2one("asset.running", string=_("Patrimoine Encours"), default=_default_asset_ruuning,)
    partner_id = fields.Many2one('res.partner', string=_("Partenaire"), required=True, default=_default_partner_id)
    journal_id = fields.Many2one('account.journal', string=_("Journal paiement"), required=True,
                                 domain=[('type', 'in', ('bank', 'cash'))])
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string=_("Société"), readonly=True,
                                 required=True)
    amount = fields.Monetary(string=_("Montant Paiement"), required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=date.today(), required=True)
    communication = fields.Char(string='Memo', default=_default_communication, help=u"Indique le mémo paiement")

    payment_type = fields.Selection([
        ('outbound', 'Send Money'),
        ('inbound', 'Receive Money'),
    ], string='Payment Type', store=True, copy=False,
        compute='_compute_from_lines')
    partner_type = fields.Selection([
        ('customer', 'Customer'),
        ('supplier', 'Vendor'),
    ], store=True, copy=False,
        compute='_compute_from_lines')

    # == Payment methods fields ==
    payment_method_line_id = fields.Many2one('account.payment.method.line', string='Payment Method',
                                             readonly=False, store=True,
                                             compute='_compute_payment_method_line_id',
                                             domain="[('id', 'in', available_payment_method_line_ids)]",
                                             help="Manual: Pay or Get paid by any method outside of Odoo.\n"
                                                  "Payment Providers: Each payment provider has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\n"
                                                  "Check: Pay bills by check and print it from Odoo.\n"
                                                  "Batch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\n"
                                                  "SEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\n"
                                                  "SEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n")
    available_payment_method_line_ids = fields.Many2many('account.payment.method.line',
                                                         compute='_compute_payment_method_line_fields')

    @api.depends('payment_type', 'journal_id')
    def _compute_payment_method_line_id(self):
        for wizard in self:
            if wizard.journal_id:
                available_payment_method_lines = wizard.journal_id._get_available_payment_method_lines(
                    wizard.payment_type)
            else:
                available_payment_method_lines = False

            # Select the first available one by default.
            if available_payment_method_lines:
                wizard.payment_method_line_id = available_payment_method_lines[0]._origin
            else:
                wizard.payment_method_line_id = False

    @api.depends('payment_type', 'journal_id')
    def _compute_payment_method_line_fields(self):
        for wizard in self:
            if wizard.journal_id:
                wizard.available_payment_method_line_ids = wizard.journal_id._get_available_payment_method_lines(
                    wizard.payment_type)
            else:
                wizard.available_payment_method_line_ids = False

    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))


    @api.depends('partner_id')
    def _compute_from_lines(self):
        ''' Load initial values from the account.moves passed through the context. '''
        for wizard in self:
            wizard.payment_type = "outbound"
            wizard.partner_type = "supplier"



    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            payment_method_line_id = False
            for met in self.journal_id.outbound_payment_method_line_ids:
                payment_method_line_id = met.id
            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_line_id': [('id', '=', 'payment_method_line_id')]}}
        return {}


    def _get_payment_vals(self):
        """ Hook for extension """
        return {
            'partner_type': 'supplier',
            'payment_type': 'outbound',
            'partner_id': self.partner_id.id,
            'journal_id': self.journal_id.id,
            'company_id': self.company_id.id,
            'payment_method_line_id': self.payment_method_line_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'date': self.payment_date,
            'ref': self.communication,
            'asset_running_id': self.asset_running_id.id,
        }

    def asset_runnung_post_payment(self):
        self.ensure_one()
        # Create payment and post it
        payment = self.env['account.payment'].create(self._get_payment_vals())
        payment.post()
        self.asset_running_id.write({'payment_ids':[(4, payment.id)]})
        return {'type': 'ir.actions.act_window_close'}