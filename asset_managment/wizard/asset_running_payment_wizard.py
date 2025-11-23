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
    payment_method_id = fields.Many2one('account.payment.method', string=_('Type de paiement'), required=True)
    amount = fields.Monetary(string=_("Montant Paiement"), required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=date.today(), required=True)
    communication = fields.Char(string='Memo', default=_default_communication, help=u"Indique le mémo paiement")
    hide_payment_method = fields.Boolean(compute='_compute_hide_payment_method',
                                         help="Champ technique utilisé pour masquer le mode de paiement si le journal sélectionné n'en a qu'un seul, manuel")

    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))

    @api.depends('journal_id')
    def _compute_hide_payment_method(self):
        if not self.journal_id:
            self.hide_payment_method = True
            return
        journal_payment_methods = self.journal_id.outbound_payment_method_ids
        self.hide_payment_method = len(journal_payment_methods) == 1 and journal_payment_methods[0].code == 'manual'

    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            payment_methods = self.journal_id.outbound_payment_method_ids
            self.payment_method_id = payment_methods and payment_methods[0] or False
            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_id': [('payment_type', '=', 'outbound')]}}
        return {}

    def _get_payment_vals(self):
        """ Hook for extension """
        return {
            'partner_type': 'supplier',
            'payment_type': 'outbound',
            'partner_id': self.partner_id.id,
            'journal_id': self.journal_id.id,
            'company_id': self.company_id.id,
            'payment_method_id': self.payment_method_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'payment_date': self.payment_date,
            'communication': self.communication,
            'asset_running_id': self.asset_running_id.id,
        }

    def asset_runnung_post_payment(self):
        self.ensure_one()
        # Create payment and post it
        payment = self.env['account.payment'].create(self._get_payment_vals())
        payment.post()
        self.asset_running_id.write({'payment_ids':[(4, payment.id)]})
        return {'type': 'ir.actions.act_window_close'}