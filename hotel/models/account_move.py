# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import api, models, fields, _
from . import integerToWord
from . import function
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class AccountMove(models.Model):

    _inherit = "account.move"

    @api.model
    def create(self, vals):
        res = super(AccountMove, self).create(vals)
        if self._context.get("folio_id"):
            folio = self.env["hotel.folio"].browse(self._context["folio_id"])
            folio.write(
                {"hotel_invoice_id": res.id, "invoice_status": "invoiced"}
            )
        return res

    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), help="")
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    hotel_folio_pos_ids = fields.One2many("hotel.folio.pos.order","move_id", string=_("Hotel Folio Pos"), help="")


    amount_total_folio = fields.Float(string=_("Total Global"), compute="_compute_amount_total_folio", store=True)
    is_import = fields.Boolean(default=False)
    to_delete = fields.Boolean(default=False)




    @api.depends("hotel_folio_pos_ids","write_date")
    def _compute_amount_total_folio(self):
        total = 0
        for rec in self:
            for line in rec.hotel_folio_pos_ids:
                total += line.amount
        rec.amount_total_folio = rec.amount_total + total


    def get_amount_add_pos(self):
        total = 0
        for rec in self:
            for line in rec.hotel_folio_pos_ids:
                total += line.amount
        return total

    def update_amount_total_folio(self):
        total = 0
        for rec in self:
            for line in rec.hotel_folio_pos_ids:
                total += line.amount
        rec.amount_total_folio = rec.amount_total + total
        rec.write({'narration': "Les modes de paiement sont :\n"
                                                "- les chèques de banque certifiés,  - Orange Money, \n "
                                                "- les virements bancaires, - MTN Mobile Money, \n "
                                                "- les espèces à la réception de l'hôtel.\n"})

    def action_create_invoice_pos_regular(self):
        for rec in self:
            if rec.folio_id:
                rec.folio_id.action_create_invoice_pos_regular()


class AccountPayment(models.Model):

    _inherit = "account.payment"


    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), help="")
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    is_payslip = fields.Boolean(default=True)

    def post(self):
        res = super(AccountPayment, self).post()
        if self.folio_id:
            # self.folio_id.update_compute()
            self.folio_id._compute_amount()
        return res


class HotelAccountInvoiceLine(models.Model):
    """

    """

    # _inherit = "account.invoice.line"
    _inherit = "account.move.line"

    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")


class HotelFolioLinePosAdd(models.Model):
    """  """
    _name = "hotel.folio.pos.order"
    _description = "Hotek Folio Pos"

    pos_order_id = fields.Many2one("pos.order", string=_("Pos Order"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Client"), help="")
    amount = fields.Float(string=_("Montant"), help="")
    date = fields.Datetime(string=_("Date"), help="")
    move_id = fields.Many2one("account.move", string=_("Facture"), help="")
    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), help="")