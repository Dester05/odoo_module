# -*- coding: utf-8 -*-

'''
Created on 20 Mars. 2021

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import uuid
import logging
_logger = logging.getLogger(__name__)

class ProjectFinancialRepartition(models.Model):

    _name = "project.finance.repartition"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Projet finance.repartition"


    name = fields.Char(string=_("Nom"), help="")
    date = fields.Date(string=_("Date"), tracking=True, help="")
    business_followup_id = fields.Many2one("crm.business.followup", string=_("Affaire"), help="")
    project_src_id = fields.Many2one("project.project", tracking=True, string=_("Projet Source"), help="")

    line_ids = fields.One2many("project.finance.repartition.line", "project_finance_repartition_id", string=_("Ligne Repartition"), tracking=True )

    state = fields.Selection([('draft','Brouillon'),('done','Validé')], default='draft', string=_("Etat"), tracking=True, help="")



    @api.onchange("project_src_id")
    def onchange_project_src_id(self):
        if self.project_src_id or self.business_followup_id:
            self.name = "Repartition " + str(self.project_src_id.name or self.business_followup_id.name)


    def set_done(self):
        for rec in self:
            rec.write({'state':'done'})

    def set_draft(self):
        for rec in self:
            rec.write({'state':'draft'})




class ProjectFinancialRepartitionLine(models.Model):

    _name = "project.finance.repartition.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Projet finance.repartition.line"

    name = fields.Char(string=_("nom"), default="New Repartition finance", help="")
    employee_id = fields.Many2one("hr.employee", string=_("Employé"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), help="")
    project_finance_repartition_id = fields.Many2one("project.finance.repartition", string=_("Projet Repartition"))
    project_src_id = fields.Many2one("project.project", related="project_finance_repartition_id.project_src_id", store=True, tracking=True, string=_("Projet Source"), help="")
    project_execution_rate = fields.Float(string=_("Taux sur execution projet"), default=0, help="")
    project_contributor_rate = fields.Float(string=_("Taux apporteur projet"), default=0, help="")


    @api.onchange("project_src_id")
    def onchange_project_src_id(self):
        if self.project_src_id:
            self.name = "Repartition "+str(self.project_src_id.name)


    @api.onchange("employee_id")
    def onchange_employee_id(self):
        for rec in self:
            if rec.employee_id.address_home_id:
                rec.partner_id = rec.employee_id.address_home_id.id

            contract = self.env['hr.contract'].search([('employee_id','=',rec.employee_id.id),('state','in',['open'])])
            for c in contract:
                rec.project_execution_rate = c.project_execution_rate
                rec.project_contributor_rate = c.project_contributor_rate