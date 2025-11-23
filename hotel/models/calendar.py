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


class Calendar(models.Model):

    _inherit = "calendar.event"

    folio_id = fields.Many2one("hotel.folio",string=_("Folio"))
    folio_line_id = fields.Many2one("hotel.folio.line",string=_("Ligne folio"))