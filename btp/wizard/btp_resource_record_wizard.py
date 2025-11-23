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

class BTPResourceRecordWizard(models.TransientModel):

    _name = "btp.resource.record.wizard"
    _description = "Ressource Record"

    @api.model
    def _default_task_id(self):
        context = dict(self._context or {})
        return context.get('task_id', False)

    @api.model
    def _default_task_resource_id(self):
        context = dict(self._context or {})
        return  context.get('task_resource_id',False)

    @api.model
    def _default_uom(self):
        context = dict(self._context or {})
        res_id =  context.get('task_resource_id', False)
        res = self.env['btp.task.resource'].browse(res_id)
        return res.uom_id.id


    name = fields.Char(string=_("Name"), default="Enregistrement Ressource", index=True)
    task_resource_id = fields.Many2one("btp.task.resource", default=_default_task_resource_id, string=_("Tâche Ressource"), )
    task_id = fields.Many2one("project.task", default=_default_task_id, string=_("Tâche"), )

    date = fields.Date(string=_("Date"), default=date.today(), help="")
    res_employee_id = fields.Many2one("btp.task.resource.employee", string=_("Ressource Employé"), help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), default=_default_uom, help="")
    price_unit = fields.Float(string=_("Coût Unitaire"), help="")
    duration = fields.Float(string=_("Durée (h)"), help="")
    quantity = fields.Float(string=_("Quantité consommé"), help="")
    description = fields.Text(string=_("Description Travail effectué"), help="")
    cumul_duration = fields.Float(string=_("Cumul Heure passé"), compute="_compute_cumul_duration" )
    cumul_quantity = fields.Float(string=_("Cumul Consommation"), compute="_compute_cumul_quantity" )
    # product_id = fields.Many2one("product.product", string=_("Article"), required=True, help="")

    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("Projet"),
                                 related="task_id.project_id", store=True, index=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)


    @api.depends("res_employee_id","task_resource_id","task_id")
    def _compute_cumul_duration(self):
        for rec in self:
            time_sheet = self.env['account.analytic.line'].search([('employee_id','=',rec.res_employee_id.employee_id.id),
                                                                   ('task_resource_id','=',rec.task_resource_id.id),
                                                                   ('task_id','=',rec.task_id.id)])
            som = 0
            for line in time_sheet:
                som += line.unit_amount
            rec.cumul_duration = som


    @api.depends("task_resource_id", "task_id")
    def _compute_cumul_quantity(self):
        for rec in self:
            st_cons = self.env['btp.resource.stock.consumed'].search([('btp_resource_id','=',rec.task_resource_id.id),
                                                                   ('task_id','=',rec.task_id.id)])
            som = 0
            for line in st_cons:
                som += line.quantity_consumed
            rec.cumul_quantity = som


    def validated_human_resource(self):
        for rec in self:
            if rec.res_employee_id:
                time_sheet = self.env['account.analytic.line'].create({'btp_resource_employee_id':rec.res_employee_id.id,
                                                                       'resource_id':rec.task_resource_id.resource_id.id,
                                                                       'employee_id':rec.res_employee_id.employee_id.id,
                                                                       'task_resource_id':rec.task_resource_id.id,
                                                                       'name': rec.description,
                                                                       'unit_amount':rec.price_unit,
                                                                       'task_id': rec.task_id.id,
                                                                       'project_id': rec.project_id.id,
                                                                       'date': rec.date,
                                                                       })
            else:
                raise ValidationError(_("Attention, vous devriez attacher au moins un employé à la ligne ressource"))

        return {}

    def validated_other_resource(self):
        for rec in self:
            prod = False
            if rec.task_resource_id.resource_id.product_id:
                prod = rec.task_resource_id.resource_id.product_id.id
            else:
                p_prod = self.env['product.product'].search([('name','ilike',rec.task_resource_id.resource_id.name)])
                if p_prod:
                    for p in p_prod:
                        prod = p.id
                        break
                else:
                    p = self.env['product.product'].create({'name': rec.task_resource_id.resource_id.name,
                                                            'type':'product',
                                                            'categ_id': self.env.ref('product.product_category_all').id,
                                                            })
                    prod = p.id
                    rec.task_resource_id.resource_id.product_id = p.id
            st_cons = self.env['btp.resource.stock.consumed'].create({'task_id':rec.task_id.id,
                                                                      'activity_id': (rec.task_id.activity_id.id or False),
                                                                      'project_id': rec.project_id.id,
                                                                      'product_id': prod,
                                                                      'quantity_consumed': rec.quantity,
                                                                      'btp_resource_id': rec.task_resource_id.id,
                                                                      'location_source_id': rec.project_id.stock_location_id.id,
                                                                      'date': rec.date,
                                                                      })
            st_cons._onchange_product_id()
            st_cons.compute_quantity_actual()
            st_cons._compute_quantity_rest()
            # st_cons.consumed_stock_validated()

        return {}