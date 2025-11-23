# -*- coding: utf-8 -*-

'''
Created on 07 Juin. 2021

@author: DESTER
'''

from odoo import models, fields, api,exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import uuid
import logging
from ..models import integerToWord
_logger = logging.getLogger(__name__)

class BTPProjectListingWizard(models.TransientModel):

    _name = "btp.project.listing.wizard"
    _description = "Liste des projets deja réalisés"


    name = fields.Char(string=_("Nom"), default="Liste projet réalisé", help="")
    lines_ids = fields.One2many("btp.project.listing.line.wizard", "btp_listing_id", string=_("Liste Projet"), help="")
    dao_id = fields.Many2one("dao.appeloffre", string=_("Appel d'offre"), help="")

    def print_listing_project(self):
        return self.env.ref('btp.btp_project_listing_wizard_report').report_action(self.id)


    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def generate(self):

        return {}


class DAOMarketListingLineWizard(models.TransientModel):

    _name = "btp.project.listing.line.wizard"
    _description = "Liste des projets deja réalisés"

    btp_listing_id = fields.Many2one("btp.project.listing.wizard", string=_("Listing"))
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    item = fields.Integer(string=_("N°/Ordre"), help="")

