# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *

class HrDownPaymentRegisterPaymentWizard(models.TransientModel):
    """

    """
    _name = "btp.caution.register.payment.wizard"
    _description = "BTP Caution Register Payment wizard"

    @api.model
    def _default_partner_id(self):
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        caution = self.env['btp.caution'].browse(active_ids)
        return caution.project_id.partner_id.id

    @api.model
    def _default_amount(self):
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        caution = self.env['btp.caution'].browse(active_ids)
        return caution.amount

    @api.model
    def _default_invoice(self):
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        caution = self.env['btp.caution'].browse(active_ids)
        return (caution.account_move_id.id or False)

    @api.model
    def _default_communication(self):
        context = dict(self._context or {})
        caution = self.env['btp.caution'].browse(context.get('active_ids', []))
        return "Paiement  "+(caution.name or " ")+" du "+ caution.date_caution.strftime('%d-%m-%Y')

    partner_id = fields.Many2one('res.partner', string=_("Partenaire"), required=True, default=_default_partner_id)
    journal_id = fields.Many2one('account.journal', string=_("Journal paiement"), required=True,
                                 domain=[('type', 'in', ('bank', 'cash'))])
    company_id = fields.Many2one('res.company', related='journal_id.company_id', string=_("Société"), readonly=True,
                                 required=True)
    payment_method_id = fields.Many2one('account.payment.method', string=_('Type de paiement'), required=True)
    amount = fields.Monetary(string=_("Montant Paiement"), default=_default_amount, required=True)
    currency_id = fields.Many2one('res.currency', string=_('Devise'), required=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    payment_date = fields.Date(string=_('Date de paiement'), default=fields.Date.context_today, required=True)
    communication = fields.Char(string='Memo', default=_default_communication, help=u"Indique le mémo paiement")
    hide_payment_method = fields.Boolean(compute='_compute_hide_payment_method',
                                         help="Champ technique utilisé pour masquer le mode de paiement si le journal sélectionné n'en a qu'un seul, manuel")
    account_move_id = fields.Many2one("account.move", default=_default_invoice,  help="Facture")
    
    @api.constrains('amount')
    def _check_amount(self):
        if not self.amount > 0.0:
            raise ValidationError(_('Le montant du paiement doit être strictement positif.'))

    
    @api.depends('journal_id')
    def _compute_hide_payment_method(self):
        for rec in self:
            if not rec.journal_id:
                rec.hide_payment_method = True
                return
            journal_payment_methods = rec.journal_id.outbound_payment_method_ids
            rec.hide_payment_method = len(journal_payment_methods) == 1 and journal_payment_methods[0].code == 'manual'

    @api.onchange('journal_id')
    def _onchange_journal(self):
        if self.journal_id:
            # Set default payment method (we consider the first to be the default one)
            payment_methods = self.journal_id.outbound_payment_method_ids
            self.payment_method_id = payment_methods and payment_methods[0] or False
            # Set payment method domain (restrict to methods enabled for the journal and to selected payment type)
            return {
                'domain': {'payment_method_id': [('payment_type', '=', 'outbound'), ('id', 'in', payment_methods.ids)]}}
        return {}

    def _get_payment_vals(self):
        """ Hook for extension """
        return {
            'partner_type': 'customer',
            'payment_type': 'inbound',
            'partner_id': self.partner_id.id,
            'journal_id': self.journal_id.id,
            'company_id': self.company_id.id,
            'payment_method_id': self.payment_method_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'payment_date': self.payment_date,
            'communication': self.communication,
            # 'invoice_ids':[(4,self.account_move_id.id )]
            # 'reconciled_invoice_ids':[(4,self.account_move_id.id )],
        }

    
    def caution_post_payment(self):
        if self.account_move_id and self.account_move_id.state == "draft":
            self.account_move_id.action_post()
        self.ensure_one()
        context = dict(self._context or {})
        active_ids = context.get('active_ids', [])
        caution = self.env['btp.caution'].browse(active_ids)

        # Create payment and post it
        payments = self.env['account.payment'].create(self._get_payment_vals())
        payments.action_post()
        caution.write({'account_payment_id':payments.id})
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

        # return {'type': 'ir.actions.act_window_close'}
