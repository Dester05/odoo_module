# -*- coding: utf-8 -*-

'''
Created on 15 Juil. 2019
@author: DESTER
'''


from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)


class InitSaleOrderPorject(models.TransientModel):
    """

    """
    _name = "init.sale.order.wizard"
    _description = "Init Sale Order Wizard"

    # @api.model
    # def _default_sale_order(self):
    #     context = dict(self._context or {})
    #     id_sle = context.get('sale', False)
    #     sale = self.env['sale.order'].browse(id_sle)
    #     return id_sle

    @api.model
    def _default_project(self):
        context = dict(self._context or {})
        id_project = context.get('project', False)
        return id_project

    sale_order_id = fields.Many2one("sale.order", string=_("Devis"))
    project_id = fields.Many2one("project.project",default=_default_project, string=_("Projet"),help="")

    @api.onchange("project_id")
    def onchange_project_id(self):
        sale_orders = None
        context = dict(self._context or {})
        type = context.get('type', False)
        is_avenant = False
        if type == "sale_normal":
            is_avenant = False
        if type == "sale_avenant":
            is_avenant = True
        sale_orders = self.env['sale.order'].search([('project_id', '=', self.project_id.id),('is_avenant','=',is_avenant)])
        return {'domain': {'sale_order_id': [('id', 'in', sale_orders.ids)]}}

    def validated(self):
        context = dict(self._context or {})
        type = context.get('type', False)

        if type == "sale_normal":
            if not self.sale_order_id.is_avenant:
                self.project_id.init_sale_order_project(sale_order = self.sale_order_id)
            else:
                raise exceptions.ValidationError("Attention, le devis selectionné ne doit pas être un devis avenant !")

        if type == "sale_avenant":
            if self.sale_order_id.is_avenant:
                self.project_id.init_sale_order_avenant_project(sale_order = self.sale_order_id)
            else:
                raise exceptions.ValidationError("Attention, le devis selectionné doit être un devis avenant !")




