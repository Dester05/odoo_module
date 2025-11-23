# -*- coding: utf-8 -*-

'''
Created on 06 April. 2018

@author: DESTER
'''

from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions

class HrGrhReports(models.TransientModel):
    """
    GRH reporting doc
    """
    _name = "hr.grh.reports"
    _description = "Grh Report"

    @api.model
    def _default_company_dg(self):
        return self.env.user.company_id.x_company_dg.id

    name = fields.Char(string=_("Document pour impression"), default="Document pour impression" , readonly=True, help=u"")
    company_dg = fields.Many2one("hr.employee", string=_("Répresentant Société dans les rapports"), default=_default_company_dg, help=u"")
    company_dg_substitute = fields.Many2one("hr.employee", string=_("Subtituant Dirigeant pour P.O"), help=u"")
    is_company_dg_substitute_apply = fields.Boolean(string=_("Appliquer P.O dans les rapports"), default=False)


    def apply(self):
        cmp = self.sudo().env["res.company"].browse(self.env.user.company_id.id)
        cmp.sudo().write({'is_company_dg_substitute_apply':self.is_company_dg_substitute_apply,'x_company_dg_substitute':self.company_dg_substitute.id,'x_company_dg':self.company_dg.id})
        return {'type': 'ir.actions.act_window_close'}