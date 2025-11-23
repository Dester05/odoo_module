# -*- coding: utf-8 -*-

'''
Created on 07 Juin. 2021

@author: DESTER
'''

from odoo import models, fields, api,exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import uuid
import logging
from ..models import integerToWord
_logger = logging.getLogger(__name__)

class BtpExportImportPurchaseOrderWizard(models.TransientModel):

    _name = "btp.export.import.purchase.wizard"
    _description = "Btp Export Import Purchase Excel"

    def _default_project(self):
        context = dict(self._context or {})
        project_id = context.get('project_id', False)
        return project_id

    def _default_purchase(self):
        context = dict(self._context or {})
        purchase_id = context.get('purchase_id', False)
        return purchase_id

    user_id = fields.Many2one('res.users', string='Utilisateur', default=lambda self: self.env.user.id)
    project_id = fields.Many2one("project.project", string=("Projet"), default=_default_project)
    purchase_id = fields.Many2one("purchase.order", string=("Achat"), default=_default_purchase)