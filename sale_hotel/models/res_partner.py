# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _
from odoo.exceptions import *


class ResPartner(models.Model):

    _inherit = "res.partner"

    regime_id = fields.Many2one("partner.regime", string=_("Regime"), help="")




class PartnerRegime(models.Model):
    """ """
    _name = "partner.regime"
    _description = "Partner Regime"

    name = fields.Char(string=_("Régime"), help="")