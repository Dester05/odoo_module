# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from datetime import datetime, timedelta, date
import logging
import json
_logger = logging.getLogger(__name__)


class PaymentRegisterPaymentWizard(models.TransientModel):
    """

    """
    _name = "hotel.invoice.register.payment.wizard"
    _description = "Hotel Invoice Register Payment wizard"

    @api.model
    def _default_partner_id(self):
        context = dict(self._context or {})
        partner = context.get('partner', False)
        return partner

    @api.model
    def _default_amount(self):
        context = dict(self._context or {})
        amount = context.get('amount', [])
        return amount

    @api.model
    def _default_invoice(self):
        context = dict(self._context or {})
        active_ids = context.get('move_id', [])
        invoices = self.env['account.move'].browse(active_ids)
        for invoice in invoices:
            return invoice.id
        return False


    def _default_folio(self):
        context = dict(self._context or {})
        active_ids = context.get('move_id', [])
        invoices = self.env['account.move'].browse(active_ids)
        if invoices.folio_id:
            return invoices.folio_id.id
        return False


    # def _default_journal(self):
    #     journal = self.env['account.journal'].search([('name','ilike','CAISSE DEPENSES'),('type','in',['cash'])])
    #     for j in journal:
    #         return j.id
    #     return False

    def _default_journal(self):
        journal = self.env['account.journal'].search(
            [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash', 'bank'])])

        if self.env.user.work_place_id.id == 1:
            return 15
        if self.env.user.work_place_id.id == 2:
            return 37
        for j in journal:
            return j.id

    @api.model
    def _default_communication(self):
        context = dict(self._context or {})
        active_ids = context.get('move_id', [])
        invoices = self.env['account.move'].browse(active_ids)
        folio_name = ""
        if invoices.folio_id:
            folio_name = invoices.folio_id.name
        return "Paiement  "+(invoices.name+"-"+str(folio_name) or " ")+" du "+ date.today().strftime('%d-%m-%Y')


    partner_id = fields.Many2one('res.partner', string=_("Partenaire"), required=True, default=_default_partner_id)
    journal_id = fields.Many2one('account.journal', string=_("Journal paiement"), required=True,
                                 domain=[('type', 'in', ('bank', 'cash'))], default=_default_journal) # default=_default_journal
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string=_("Société"), readonly=True,
                                 required=True)
    payment_method_id = fields.Many2one('account.payment.method', string=_('Type de paiement'))
    amount = fields.Monetary(string=_("Montant Paiement"), default=_default_amount, required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=fields.Date.context_today, required=True)
    communication = fields.Char(string='Memo', default=_default_communication, help=u"Indique le mémo paiement")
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
    account_move_id = fields.Many2one("account.move", default=_default_invoice,  help="Facture")
    folio_id = fields.Many2one("hotel.folio", default=_default_folio,  help="Folio")

    @api.depends('journal_id')
    def _compute_payment_method_line_fields(self):
        for wizard in self:
            if wizard.journal_id:
                wizard.available_payment_method_line_ids = wizard.journal_id._get_available_payment_method_lines("inbound")
            else:
                wizard.available_payment_method_line_ids = False

    @api.depends('journal_id')
    def _compute_payment_method_line_id(self):
        for wizard in self:
            if wizard.journal_id:
                available_payment_method_lines = wizard.journal_id._get_available_payment_method_lines("inbound")
            else:
                available_payment_method_lines = False

            # Select the first available one by default.
            if available_payment_method_lines:
                wizard.payment_method_line_id = available_payment_method_lines[0]._origin
            else:
                wizard.payment_method_line_id = False

    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))

    
    # @api.depends('journal_id')
    # def _compute_hide_payment_method(self):
    #     for rec in self:
    #         if not rec.journal_id:
    #             rec.hide_payment_method = True
    #             return
    #         journal_payment_methods = rec.journal_id.inbound_payment_method_line_ids
    #         rec.hide_payment_method = len(journal_payment_methods) == 1 and journal_payment_methods[0].code == 'manual'

    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            list_method=[]
            payment_methods = self.journal_id.inbound_payment_method_line_ids
            for p_m in payment_methods:
                self.payment_method_id = p_m.payment_method_id.id
                list_method.append(p_m.payment_method_id.id)

            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_id': [('payment_type', '=', 'inbound'), ('id', 'in', list_method)]}}
        return {}

    def _get_payment_vals(self):
        """ Hook for extension """

        return {
            'partner_type': 'customer',
            'payment_type': 'inbound',
            'partner_id': self.partner_id.id,
            'journal_id': self.journal_id.id,
            'company_id': self.company_id.id,
            'payment_method_line_id': self.payment_method_line_id.id,
            'payment_method_id': self.payment_method_line_id.payment_method_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'date': self.payment_date,
            'ref': self.communication,
            'folio_id': self.folio_id.id,
        }

    
    def invoice_post_payment(self):
        # if self.account_move_id and self.account_move_id.state == "draft":
        #     self.account_move_id.action_post()
        self.ensure_one()

        # Create payment and post it




        if self.account_move_id:
            context = self.env.context.copy()
            context.update({'active_model': 'account.move',
                            'active_id': self.account_move_id.id,
                            'active_ids': [self.account_move_id.id],
                            'dont_redirect_to_payments': True})
            wizard_payment = self.env['account.payment.register'].sudo().create({'journal_id': self.journal_id.id,
                                                                                 'amount': self.amount,
                                                                                 'payment_date': self.payment_date,
                                                                                 'communication': self.communication,
                                                                                 'partner_type': 'customer',
                                                                                 'payment_type': 'inbound',
                                                                                 'partner_id': self.partner_id.id,
                                                                                 'payment_method_line_id': self.payment_method_line_id.id,
                                                                                 })

            wizard_payment.action_create_payments()
        else:
            payments = self.env['account.payment'].create(self._get_payment_vals())
            payments.action_post()

        # action_vals = {
        #     'name': _('Payments'),
        #     'domain': [('id', 'in', payments.ids), ('state', '=', 'posted')],
        #     'res_model': 'account.payment',
        #     'view_id': False,
        #     'type': 'ir.actions.act_window',
        # }
        # if len(payments) == 1:
        #     action_vals.update({'res_id': payments[0].id, 'view_mode': 'form'})
        # else:
        #     action_vals['view_mode'] = 'tree,form'
        return {}


