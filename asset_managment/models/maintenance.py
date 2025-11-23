# -*- coding: utf-8 -*-

'''
Created on 13 Mars. 2023

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)

class MaintenanceRequest(models.Model):
    _inherit = "maintenance.request"

    amount_maintenance = fields.Float(string=_("Montant TTC"), help="Indique le montant total de la maintenance")
    prestataire_id = fields.Many2one("res.partner", string=_("Prestataire"), help="")
    mode = fields.Char(string=_("Mode d'Achat"), help="")
    batiment_city = fields.Char(string=_("Cité"), help="")
    logement = fields.Char(string=_("Logement"), help="")
    nature_entretien = fields.Char(string=_("Nature des travaux"), help="")
    ref_bc = fields.Char(string=_("Ref BC"), help="")
    solution_proposed = fields.Text(string=_("Solution Proposé"))
    categ_asset_id = fields.Many2one("asset.managment.category", string=_("Famille/Rubrique"))
