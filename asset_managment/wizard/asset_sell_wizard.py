# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class AssetSell(models.TransientModel):

    # _inherit = 'account.asset.sell'
    _inherit = 'asset.modify'

    # @api.depends('asset_id', 'invoice_id', 'invoice_line_id')
    # def _compute_gain_or_loss(self):
    #     res = super(AssetSell, self)._compute_gain_or_loss()
    #
    #     for rec in self:
    #         if rec.invoice_id:
    #             rec.asset_id.write({'invoice_cession_id': rec.invoice_id.id})
    #
    #     return res
    #
    #
    # def do_action(self):
    #     if self.asset_id and self.asset_id.asset_managment_id:
    #         self.asset_id.asset_managment_id.write({'status':'to_sell'})
    #         if self.action == "sell":
    #             self.asset_id.write({'status':'sell'})
    #             if self.invoice_id:
    #                 self.asset_id.write({'invoice_cession_id':self.invoice_id.id})
    #         else:
    #             self.asset_id.write({'status': 'dispose'})
    #             if self.invoice_id:
    #                 self.asset_id.write({'invoice_cession_id':self.invoice_id.id})
    #     return super(AssetSell, self).do_action()