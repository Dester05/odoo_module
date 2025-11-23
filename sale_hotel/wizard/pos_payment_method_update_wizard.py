# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *

from datetime import datetime, timedelta, date
import time
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)


class PosPaymentMethodUpdatedWizard(models.TransientModel):
    """"""
    _name = "pos.payment.methode.update.wizard"
    _description = "POS Payment Method Update"

    @api.model
    def _default_pos_order_id(self):
        return  self.env.context.get('pos_order_id', False)


    @api.model
    def _default_pos_payment_ids(self):
        pos_id =  self.env.context.get('pos_order_id', False)
        pos = self.env['pos.order'].browse(pos_id)
        value = []
        list_id = []
        for line in pos.payment_ids:
            list_id.append(line.id)
        value.append((6, 0, list_id))
        return value

    pos_order_id = fields.Many2one("pos.order", string=_("Commande"), default=_default_pos_order_id)
    pos_payment_ids = fields.Many2many("pos.payment", string=_("Ligne Paiement"), default=_default_pos_payment_ids)
    payment_method_id = fields.Many2one("pos.payment.method", string=_("Moyen Paiement"))


    def validate(self):
        if self.pos_order_id:
            self.pos_order_id.write({'payment_ids':[(6, 0, self.pos_payment_ids.ids)]})
        return {}








