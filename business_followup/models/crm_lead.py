# -*- coding: utf-8 -*-
'''
Created on 13 Fev. 2021

@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)

class CrmLead(models.Model):

    _inherit = "crm.lead"


    def action_set_won_rainbowman(self):
        res = super(CrmLead, self).action_set_won_rainbowman()
        business_crm = self.env['crm.business.followup'].create({'name':self.name,
                                                                 'crm_id': self.id,
                                                                 'partner_id': self.partner_id.id,
                                                                 'user_id': self.user_id.id,
                                                                 'priority': self.priority,
                                                                 'team_id': self.team_id.id,
                                                                 'date_start': date.today(),
                                                                 'description': self.description,
                                                                 'state': 'draft'})
        return res

    def crm_business_action(self):
        crm_action = self.env.ref('business_followup.crm_business_followup_action')
        action = crm_action.read()[0]
        action['context'] = {'default_name': self.name,'default_crm_id': self.id}
        action['domain'] = str([('business_crm_id', '=', self.id)])
        return action
