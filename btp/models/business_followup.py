# -*- coding: utf-8 -*-
'''
Created on 11 Fev. 2021

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)

class BusinessFollowup(models.Model):
    """ Class Business Follow up """

    _inherit = "crm.business.followup"

    # lien projet
    btp_sale_sheet_ids = fields.Many2many("btp.sale.sheet.margin", string=_("Frais Généraux/Marge"), help="")
    fix_cost = fields.Float(string=_("Charge Commune projet"),  help="") #related="project_id.fix_cost",
    cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente HT"),
                                         help="Coût vente projet sans la marge") #related="project_id.cumul_res_sale_amount",
    cumul_res_prev_amount = fields.Float(string=_("Total Prix prévu "),
                                         help="Coût vente projet sans la marge") # related="project_id.cumul_res_prev_amount",
    gross_margin = fields.Float(string=_("Marge Brute"),
                                help="")  # compute="_compute_gross_margin",  related="project_id.gross_margin",
    effective_hours_percent = fields.Float(string=_("Avancement travaux"),
                                           tracking=True, help="") # related="project_id.effective_hours_percent",
    is_btp = fields.Boolean(default=True, string=_("Is BTP"))


    def action_create_project(self):
        project = self.env['project.project'].create({'name': self.name,
                                                      'partner_id': self.partner_id.id,
                                                      'region': self.region,
                                                      'city': self.city,
                                                      'country_id': self.country_id.id,
                                                      'place_of_execution': self.place_of_execution,
                                                      'latitude': self.latitude,
                                                      'longitude': self.longitude,
                                                      'date_open': self.date_start,
                                                      'date_close': self.date_end,
                                                      'user_id': self.user_id.id,
                                                      'object': self.description,
                                                      'is_btp': self.is_btp,
                                                      })
        self.project_id = project.id
        self.write({'project_ids':[(4,project.id)]})
        repartions = self.env['project.finance.repartition'].search([('business_followup_id','=',self.id)])
        for rep in repartions:
            repartition_new = self.env['btp.finance.repartition'].create({'project_src_id':project.id,
                                                                          'name':rep.name,
                                                                          'date':rep.date,
                                                                          'business_followup_id': self.id,
                                                                          'state': rep.state,
                                                                          'line_ids':[(6,0,rep.line_ids.ids)]})

        return {}