# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from datetime import datetime, timedelta, date
import time
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)


class AccountPaymentReconciledWizard(models.TransientModel):
    """"""
    _name = "account.payment.reconciled.wizard"
    _description = "Account Payment Reconciled"

    @api.model
    def _default_account_payment_id(self):
        return  self.env.context.get('paiement_id', False)

    @api.model
    def _default_account_move_id(self):
        return self.env.context.get('move_id', False)

    @api.model
    def _default_partner_id(self):
        return self.env.context.get('partner', False)

    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), default=_default_partner_id, help="")
    account_payment_id = fields.Many2one("account.payment", string=_("Paiement"), default=_default_account_payment_id, help="")
    account_move_id = fields.Many2one("account.move", string=_("Factures"),default=_default_account_move_id, help="")

    def validate(self):
        # invoice_payment_state
        if self.account_move_id.type in ["out_invoice"] and self.account_move_id.amount_residual > 0 and self.account_payment_id.is_paiement_client_circulation():
            self.account_payment_id.action_reconciled_invoice(self.account_move_id.id)
            return {}
        else:
            UserWarning(_("La facture "+(self.account_move_id.name or "")+" est déjà payé ou le paiement "+(self.account_payment_id.name or "")+ " n'est plus en circulation"  ))
