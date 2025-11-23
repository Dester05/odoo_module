# -*- coding: utf-8 -*-

'''
Created on 05 August. 2019

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import UserError
from . import integerToWord
from odoo import exceptions

import logging
_logger = logging.getLogger(__name__)

class DAO(models.Model):
    """
    Appel d'Offres
    """

    _inherit = 'dao.appeloffre'

    def btp_site_construction_action(self):
        btp_action = self.env.ref('btp.btp_site_construction_action')
        action = btp_action.read()[0]
        action['context'] = {'default_appeloffre_id':self.id,'default_dao_cmd_number':self.code,'default_is_btp':True,'default_partner_id':self.partner_id.id}
        action['domain'] = str([('appeloffre_id', '=', self.id)])
        return action


class DAOSimulationCost(models.Model):
    """

    """
    _inherit = "dao.simulationcost"

    btp_resource_id = fields.Many2one("btp.task.resource", string=_("Ressource Tâche"), help="")


    def button_confirm(self):
        res = super(DAOSimulationCost, self).button_confirm()
        self.btp_resource_id.write({'price_unit_prev':self.final_price_unit})
        self.resource_id.write({'price_unit':self.final_price_unit})
        return res


    @api.onchange("btp_resource_id")
    def onchange_btp_resource_id(self):
        self.resource_id = self.btp_resource_id.resource_id.id




