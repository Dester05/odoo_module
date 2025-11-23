# -*- coding: utf-8 -*-

'''
Created on 22 Juillet. 2021

@author: DESTER
'''

from odoo import models, fields, api, modules, _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import exceptions
from odoo.addons import decimal_precision as dp
import logging
_logger = logging.getLogger(__name__)


class AssetManagmentStageHistorik(models.Model):
    """"""
    _name = "asset.managment.stage.historik"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Asset Stage Historik"

    name = fields.Char(string=_("Description"), help="")
    asset_id = fields.Many2one("asset.managment", string=_("Patrimoine"), tracking=True, help="")
    date = fields.Date(string=_("Date"), default=date.today(), index=True, tracking=True)
    date_maj = fields.Datetime(string=_("Date Maj"), default=datetime.now(), index=True, tracking=True)
    last_state = fields.Char(string=_("Ancien Status"), tracking=True)
    last_state_name = fields.Char(string=_("Ancien Status Name"), tracking=True)
    current_state = fields.Char(string=_("Status Actuel"), tracking=True)
    current_state_name = fields.Char(string=_("Status Actuel Name"), tracking=True)
    cumul_time_since_last_stage = fields.Float(string=_("Durée dépuis le dernier Status(min)"), default=0)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


    def _get_cumul_time_since_last_stage(self):

        return 0