# -*- coding: utf-8 -*-

'''
Created on 02 Dec. 2020

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from .function import *

import json
import logging

_logger = logging.getLogger(__name__)


class OrdreAchat(models.Model):
    """"""

    _name = "hotel.purchase.order"
    _description = "Hotel Ordre Achat"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    name = fields.Char(string=_("Ordre d'Achat"), default="Ordre Achat", tracking=True, help="")
    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), help="")
    checkin_date = fields.Date(string=_("Date début"), tracking=True,)
    checkout_date = fields.Date(string=_("Date fin"), tracking=True,)
    partner_id = fields.Many2one("res.partner", string=_("Client"), help="")
    partner_company_id = fields.Many2one("res.partner", string=_("Société client"),
                                         domain=[('company_type', '=', 'company')], help="")
    amount_total = fields.Float(string=_("Montant Total"), compute="_compute_amount", tracking=True, store=True)
    line_ids = fields.One2many("hotel.purchase.order.line", "order_id", tracking=True, string=_("Lignes"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)


    @api.depends("line_ids")
    def _compute_amount(self):
        total = 0
        for rec in self:
            for line in rec.line_ids:
                total += line.price_unit * line.quantity
            rec.amount_total = total

    @api.onchange("partner_id")
    def onchange_partner(self):
        self.name = "Ordre Achat de "+ (self.partner_id.name or "")


class OrdreAchatLine(models.Model):
    """"""

    _name = "hotel.purchase.order.line"
    _description = "Hotel Ordre Achat Ligne"

    name = fields.Char(string=_("Description"))
    product_id = fields.Many2one("product.product", help="")
    price_unit = fields.Float(string=_("Prix Unitaire"))
    quantity = fields.Float(string=_("Quantité"), help="")
    subtotal = fields.Float(string=_("Total") , compute="_compute_amount", store=True, help="")
    order_id = fields.Many2one("hotel.purchase.order", string=_("Ordre d'achat"))

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)


    @api.onchange("product_id")
    def onchange_product_id(self):
        self.name = self.product_id.name


    @api.depends("quantity","price_unit")
    def _compute_amount(self):
        for rec in self:
            rec.subtotal = rec.price_unit * rec.quantity




