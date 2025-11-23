# -*- coding: utf-8 -*-

'''
Created on 23 Juiellet. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
from odoo.http import request

_logger = logging.getLogger(__name__)

class BTPHrTimeSheet(models.Model):
    """

    """
    _inherit = 'account.analytic.line'

    def _get_task(self):
        return self.env.context.get('id_task',None)


    btp_resource_employee_id = fields.Many2one("btp.task.resource.employee",  string=_("Ressource") )
    price_unit = fields.Float(string=_("Coût Unitaire"), help="")
    resource_id = fields.Many2one("resource.resource",string=_("Nature")) #
    employee_id = fields.Many2one('hr.employee', compute="_compute_employee_id", store=True, string=_("Employee") )
    task_resource_id = fields.Many2one("btp.task.resource", string=_("Tâche Ressource"), related="btp_resource_employee_id.btp_resource_id", store=True,  help="") #
    quantity_realise = fields.Float(string=_("Qté Réalisée"), default=0.0)

    @api.onchange('project_id')
    def onchange_project_id(self):
        tasks_lines = None
        tasks_lines = self.env['project.task'].search(
            [('project_id', '=', self.project_id.id)])  # ,('subtask_count','=',0)
        return {'domain': {'task_id': [('id', 'in', tasks_lines.ids)]}}


    @api.onchange("task_id","date")
    def onchange_task_id(self):
        btp_res_lines = None
        id_task = self.env.context.get("id_task",False)
        self.name = self.task_id.name
        btp_res_lines = self.env['btp.task.resource.employee'].search([('task_id', '=', id_task)])
        return {'domain': {'btp_resource_employee_id': [('id', 'in', btp_res_lines.ids)]}}

    @api.onchange("btp_resource_employee_id")
    def onchange_btp_resource_employee_id(self):
        self.employee_id = self.btp_resource_employee_id.employee_id.id
        self.resource_id = self.btp_resource_employee_id.btp_resource_id.resource_id.id
        self.price_unit = self.btp_resource_employee_id.price_unit


    
    @api.depends("btp_resource_employee_id")
    def _compute_employee_id(self):
        for rec in self:
            rec.employee_id = rec.btp_resource_employee_id.employee_id.id


    def set_quantity_realise_task(self):
        for rec in self:
            som = 0
            time_sheets = self.env['account.analytic.line'].search([('task_id','=',rec.task_id.id)])
            for tms in time_sheets:
                som += tms.quantity_realise
            rec.task_id.write({'quantity_realise': som})