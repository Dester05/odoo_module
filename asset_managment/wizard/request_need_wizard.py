# -*- coding: utf-8 -*-

'''
Created on 15 Nov. 2022

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *

class RequestNeedWizard(models.TransientModel):
    """This wizard can be launched from an he.expense (an expense line)
    or from an hr.expense.sheet (En expense report)
    'hr_expense_refuse_model' must be passed in the context to differentiate
    the right model to use.
    """

    _name = "request.need.asset.wizard"
    _description = "Request Asset Refus Wizard"

    @api.model
    def _default_request_id(self):
        return self.env.context.get('id_request', False)

    reason = fields.Text(string='Raison',  required=True)
    request_id = fields.Many2one('request.need.asset', default=_default_request_id, string=_("besoin"), required=True)


    def validate(self):
        for rec in self:
            rec.request_id.write({'motif_refus': rec.reason})
            rec.request_id.action_refused()

