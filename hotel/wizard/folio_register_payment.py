# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from datetime import datetime, timedelta, date

# -*- coding: utf-8 -*-
from collections import defaultdict

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools import frozendict

class PaymentRegisterPaymentWizard(models.TransientModel):
    """

    """
    _name = "hotel.folio.register.payment.wizard"
    _description = "Hotel Folio Register Payment wizard"

    @api.model
    def _default_partner_id(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        if folio.is_partner_company:
            return folio.partner_company_id.id
        return folio.partner_invoice_id.id

    @api.model
    def _default_amount(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        return folio.solde_folio

    @api.model
    def _default_invoice(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        invoices = self.env['account.move'].search([('id','in',folio.invoice_ids.ids)])
        inv = False
        for invoice in invoices:
            return invoice.id
        return False

    # def _default_journal(self):
    #     journal = self.env['account.journal'].search([('id','=',19)])
    #     for j in journal:
    #         return j.id
    #     return False

    def _default_journal(self):
        journal = self.env['account.journal'].search([('work_place_id','=',self.env.user.work_place_id.id),('type','in',['cash', 'bank'])])

        if self.env.user.work_place_id.id == 1:
            return 15
        if self.env.user.work_place_id.id == 2:
            return 37
        for j in journal:
            return j.id

    @api.model
    def _default_communication(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return "Paiement  "+(folio.name or " ")+" du "+ folio.checkin_date.strftime('%d-%m-%Y')

    @api.model
    def _default_date(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return date.today() #folio.checkin_date.strftime('%Y-%m-%d') or date.today()

    @api.model
    def _default_folio_id(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return (folio.id or False)

    partner_id = fields.Many2one('res.partner', string=_("Partenaire"), required=True, default=_default_partner_id)
    journal_id = fields.Many2one('account.journal', string=_("Journal paiement"), required=True,
                                 domain=[('type', 'in', ('bank', 'cash'))], default=_default_journal)
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string=_("Société"), readonly=True,
                                 required=True)
    payment_method_id = fields.Many2one('account.payment.method', string=_('Type de paiement'))
    amount = fields.Monetary(string=_("Montant Paiement"), default=_default_amount, required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=_default_date, required=True)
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
    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), default=_default_folio_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    
    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))

    @api.onchange("payment_date", "amount", "partner_id", "company_id", "communication")
    def onchange_amount(self):
        # journal = self.env['account.journal'].search(
        #     [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash', 'bank'])])
        # for j in journal:
        #     self.journal_id = j.id
        res_journal = self.env['account.journal'].search(
            [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash', 'bank'])])
        return {'domain': {'journal_id': [('id', 'in', res_journal.ids)]}}


    @api.depends('journal_id')
    def _compute_payment_method_line_fields(self):
        for wizard in self:
            if wizard.journal_id:
                wizard.available_payment_method_line_ids = wizard.journal_id._get_available_payment_method_lines("outbound")
            else:
                wizard.available_payment_method_line_ids = False

    @api.depends('journal_id')
    def _compute_payment_method_line_id(self):
        for wizard in self:
            if wizard.journal_id:
                available_payment_method_lines = wizard.journal_id._get_available_payment_method_lines('outbound')
            else:
                available_payment_method_lines = False

            # Select the first available one by default.
            if available_payment_method_lines:
                wizard.payment_method_line_id = available_payment_method_lines[0]._origin
            else:
                wizard.payment_method_line_id = False

    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            list_id = []
            payment_methods = self.journal_id.inbound_payment_method_line_ids
            for p_m in payment_methods:
                self.payment_method_id = p_m.payment_method_id.id
                list_id.append(p_m.payment_method_id.id)

            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_id': [('payment_type', '=', 'outbound'), ('id', 'in', list_id)]}}
        return {}

    def get_folio_id(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        return (folio.id or False)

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

    
    def hotel_folio_post_payment(self):
        # if self.account_move_id and self.account_move_id.state == "draft":
        #     self.account_move_id.action_post()
        self.ensure_one()
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        folio = self.env['hotel.folio'].browse(active_ids)

        # Create payment and post it
        payments = self.env['account.payment'].create(self._get_payment_vals())

        if self.account_move_id:
            payments.write({
            'invoice_ids':[(4,self.account_move_id.id )]
            })

        payments.action_post()

        if payments.folio_id:
            payments.folio_id._compute_amount()

        action_vals = {
            'name': _('Payments'),
            'domain': [('id', 'in', payments.ids), ('state', '=', 'posted')],
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(payments) == 1:
            action_vals.update({'res_id': payments[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals
        # return {}


class PaymentRegisterPaymentReturnWizard(models.TransientModel):
    """

    """
    _name = "hotel.folio.register.payment.return.wizard"
    _description = "Hotel Folio Register Payment Return wizard"

    @api.model
    def _default_partner_id(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        if folio.is_partner_company:
            return folio.partner_company_id.id
        return folio.partner_invoice_id.id

    @api.model
    def _default_amount(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        return abs(folio.solde_folio)

    @api.model
    def _default_invoice(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        invoices = self.env['account.move'].search([('id', 'in', folio.invoice_ids.ids)])
        inv = False
        for invoice in invoices:
            return invoice.id
        return False

    # def _default_journal(self):
    #     journal = self.env['account.journal'].search([('id', '=', 19)])
    #     for j in journal:
    #         return j.id
    #     return False

    def _default_journal(self):
        journal = self.env['account.journal'].search([('work_place_id','=',self.env.user.work_place_id.id),('type','in',['cash', 'bank'])])

        res_journal = self.env['account.journal'].search(
            [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash', 'bank'])])
        if self.env.user.work_place_id.id == 1:
            return 15
        if self.env.user.work_place_id.id == 2:
            return 37
        # return {'domain': {'journal_id': [('id', 'in', res_journal.ids)]}}
        for j in journal:
            return j.id

    @api.model
    def _default_communication(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return "Paiement  " + (folio.name or " ") + " du " + folio.checkin_date.strftime('%d-%m-%Y')

    @api.model
    def _default_folio_id(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return (folio.id or False)

    @api.model
    def _default_date(self):
        context = dict(self._context or {})
        folio = self.env['hotel.folio'].browse(context.get('folio', []))
        return date.today() #folio.checkin_date.strftime('%Y-%m-%d') or date.today()

    partner_id = fields.Many2one('res.partner', string=_("Partenaire"), required=True, default=_default_partner_id)
    journal_id = fields.Many2one('account.journal', string=_("Journal paiement"), required=True,
                                 domain=[('type', 'in', ('bank', 'cash'))], default=_default_journal)
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string=_("Société"), readonly=True,
                                 required=True)
    payment_method_id = fields.Many2one('account.payment.method', string=_('Type de paiement'))
    amount = fields.Monetary(string=_("Montant Paiement"), default=_default_amount, required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=_default_date, required=True)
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



    account_move_id = fields.Many2one("account.move", default=_default_invoice, help="Facture")
    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), default=_default_folio_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)


    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))


    @api.onchange("payment_date","amount","partner_id","company_id","communication")
    def onchange_amount(self):
        # journal = self.env['account.journal'].search([('work_place_id','=',self.env.user.work_place_id.id),('type','in',['cash', 'bank'])])
        # for j in journal:
        #     self.journal_id = j.id
        res_journal = self.env['account.journal'].search(
            [('work_place_id', '=', self.env.user.work_place_id.id), ('type', 'in', ['cash', 'bank'])])
        return {'domain': {'journal_id': [('id', 'in', res_journal.ids)]}}

    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            payment_methods = self.journal_id.outbound_payment_method_line_ids
            list_id = []
            for p_m in payment_methods:
                self.payment_method_id = p_m.payment_method_id.id
                list_id.append(p_m.payment_method_id.id)
            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_id': [('payment_type', '=', 'outbound'), ('id', 'in', list_id)]}}
        return {}

    def get_folio_id(self):
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)
        return (folio.id or False)

    @api.depends('journal_id')
    def _compute_payment_method_line_fields(self):
        for wizard in self:
            if wizard.journal_id:
                wizard.available_payment_method_line_ids = wizard.journal_id._get_available_payment_method_lines("outbound")
            else:
                wizard.available_payment_method_line_ids = False

    @api.depends('journal_id')
    def _compute_payment_method_line_id(self):
        for wizard in self:
            if wizard.journal_id:
                available_payment_method_lines = wizard.journal_id._get_available_payment_method_lines('outbound')
            else:
                available_payment_method_lines = False

            # Select the first available one by default.
            if available_payment_method_lines:
                wizard.payment_method_line_id = available_payment_method_lines[0]._origin
            else:
                wizard.payment_method_line_id = False

    def _get_payment_vals(self):
        """ Hook for extension """

        return {
            'partner_type': 'customer',
            'payment_type': 'outbound',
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

    def hotel_folio_post_payment(self):
        # if self.account_move_id and self.account_move_id.state == "draft":
        #     self.account_move_id.action_post()
        self.ensure_one()
        context = dict(self._context or {})
        active_ids = context.get('folio', [])
        folio = self.env['hotel.folio'].browse(active_ids)

        # Create payment and post it
        payments = self.env['account.payment'].create(self._get_payment_vals())

        # if self.account_move_id:
        #     payments.write({
        #         'invoice_ids': [(4, self.account_move_id.id)]
        #     })

        payments.action_post()

        if payments.folio_id:
            payments.folio_id._compute_amount()

        action_vals = {
            'name': _('Payments'),
            'domain': [('id', 'in', payments.ids), ('state', '=', 'posted')],
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(payments) == 1:
            action_vals.update({'res_id': payments[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals
        # return {}

