# -*- coding: utf-8 -*-

'''
Created on 28 Mai. 2020
@author: DESTER
'''


from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)


class BTPStockResourceConsumed(models.Model):
    """

    """

    _name = "btp.resource.stock.consumed"
    _description = "BTP Resource Consumed"

    STATES = [('draft' ,'brouillon'),
              ('run' ,'En Attente'),
              ('done' ,'Validé')]



    def _default_location_src_id(self):
        return self.env.ref('stock.stock_location_stock').id

    def _default_location_dest_id(self):
        return self.env.ref("stock.stock_location_customers").id



    name = fields.Char(string=_("Consomation"), default="New", help="")
    product_id = fields.Many2one("product.product", string=_("Article"), required=True, help="")
    btp_resource_id = fields.Many2one("btp.task.resource",  ondelete='cascade', string=_("Ressource"), domain=[('resource_type', 'not in', ['user'])], help="")
    date = fields.Date(string=_("Date Consommation"), default=date.today())
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), related="task_id.activity_id", help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), help="")
    quantity_actual_global = fields.Float(string=_("Quantité initiale Global"), default=0,
                                          compute="compute_quantity_actual", store=True, help="")
    quantity_actual = fields.Float(string=_("Quantité Actuelle Magasin Projet"), default=0,
                                   compute="compute_quantity_actual", store=True, help="")

    quantity_init = fields.Float(string=_("Quantité initiale"), default=0, help="")
    quantity_deliver = fields.Float(string=_("Quantité livré"), default=0, help="")
    quantity_consumed = fields.Float(string=_("Quantité consommée") ,default=0, required=True, help="")
    quantity_rest = fields.Float(string=_("Quantité restante") ,default=0, compute="_compute_quantity_rest", store=True, help="")
    quantity_rest_project = fields.Float(string=_("Quantité restante Project"), default=0,
                                         compute="_compute_quantity_rest", store=True,
                                         help="")  # compute="_compute_quantity_rest", store=True,
    quantity_transferer = fields.Float(string=_("Quantité transféré (sortant)"), default=0, help="")
    quantity_lost = fields.Float(string=_("Quantité perdue"), default=0, help="")
    motif_qty_lost = fields.Char(string=_("Motif Perte"), help="")

    location_source_id = fields.Many2one('stock.location', string=_('Emplacement Source'), required=True,
                                         domain="[('usage', '=', 'internal')]") # default=_default_location_src_id,
    location_dest_id = fields.Many2one('stock.location', string=_('Emplacement Destination'), required=True,
                                       domain="[('usage', '=', 'internal')]" , default=_default_location_dest_id)
    state = fields.Selection(STATES, string=_("Etat"), default="draft", help="")
    stock_picking_id = fields.Many2one("stock.picking", string=_("Stock"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    stock_synchro_token = fields.Char(string=_("Token de synchronisation"), help="")



    @api.depends("project_id", "product_id")
    def compute_quantity_actual(self):
        for rec in self:
            qty = 0
            stock_quant = self.env['stock.quant'].search(
                [('location_id', '=', rec.project_id.stock_location_id.id), ('product_id', '=', rec.product_id.id)])
            for s in stock_quant:
                qty = s.quantity
            rec.quantity_actual = qty
            rec.quantity_actual_global = rec.product_id.product_tmpl_id.qty_available

    @api.onchange("task_id")
    def onchange_task_id(self):
        btp_res_lines = None
        self.project_id = self.task_id.project_id.id
        btp_res_lines = self.env['btp.task.resource'].search([('task_id', '=', self.task_id.id)])
        return {'domain': {'btp_resource_id': [('id', 'in', btp_res_lines.ids)]}}


    @api.onchange("btp_resource_id")
    def onchange_btp_resource_id(self):
        self.product_id = self.btp_resource_id.resource_id.product_id.id
        self.activity_id = self.btp_resource_id.task_id.activity_id.id
        self.project_id = self.btp_resource_id.task_id.activity_id.project_id.id


    @api.onchange("project_id")
    def onchange_project_id(self):
        self.location_source_id = self.project_id.stock_location_id.id
        activity_res_lines = None
        activity_res_lines = self.env['project.activity'].search([('project_id', '=', self.project_id.id)])
        return {'domain': {'activity_id': [('id', 'in', activity_res_lines.ids)]}}


    @api.onchange("activity_id")
    def onchange_activity_id(self):
        task_res_lines = None
        task_res_lines = self.env['project.task'].search \
            (['|', ('project_id', '=', self.project_id.id), ('activity_id', '=', self.activity_id.id)])
        return {'domain': {'task_id': [('id', 'in', task_res_lines.ids)]}}


    @api.depends("product_id")
    def _compute_quantity_rest(self):
        for rec in self:
            rec.quantity_rest_project = rec.quantity_init - rec.quantity_consumed + rec.quantity_deliver

    @api.onchange("product_id", "quantity_actual")
    def _onchange_product_id(self):
        self.quantity_init = self.quantity_actual

    @api.onchange("quantity_init", "quantity_deliver", "quantity_consumed", "quantity_lost", "quantity_transferer")
    def onchange_qty(self):
        for rec in self:
            rec.quantity_rest = rec.quantity_init + rec.quantity_deliver - rec.quantity_consumed - rec.quantity_lost - rec.quantity_transferer

    def update_quantity_rest(self):
        for rec in self:
            rec.quantity_rest = rec.quantity_init + rec.quantity_deliver - rec.quantity_consumed - rec.quantity_lost - rec.quantity_transferer

    def consumed_stock_run(self):
        self.write({'state' :'run'})

    def get_default_picking_type_deliver_id(self):
        p = self.project_id.stock_picking_type_deliver_id
        if len(p) != 0:
            return p.id
        return False

    def get_default_picking_type_receved_id(self):
        p = self.project_id.stock_picking_type_receip_id
        if len(p) != 0:
            return p.id
        return False

    def consumed_stock_validated(self):
        if self.quantity_consumed <= self.product_id.product_tmpl_id.qty_available:
            code = self.env['ir.sequence'].next_by_code('consum.stock.res')
            self.write({'name': code})
            stock_picking = self.env['stock.picking'].create({'partner_id' :self.project_id.partner_id.id,
                                                              'location_id' :self.location_source_id.id,
                                                              'location_dest_id' :self.location_dest_id.id,
                                                              'scheduled_date' :self.date.strftime('%Y-%m-%d'),
                                                              'origin' :code,
                                                              'picking_type_id' :self.get_default_picking_type_deliver_id(),
                                                              })
            stock_move = self.env['stock.move'].create({'product_id' :self.product_id.id,
                                                        'picking_id' :stock_picking.id,
                                                        'product_uom_qty' :self.quantity_consumed,
                                                        'name' :self.product_id.name,
                                                        'location_id' :self.location_source_id.id,
                                                        'location_dest_id' :self.location_dest_id.id,
                                                        'quantity_done' :self.quantity_consumed,
                                                        'picking_type_id' :self.get_default_picking_type_deliver_id(),
                                                        'product_uom' :self.product_id.product_tmpl_id.uom_id.id})
            stock_picking.button_validate()
            self.write({'state' :'done' ,'stock_picking_id' :stock_picking.id})
        else:
            raise ValidationError("Quantité insuffisante !!")
        return {}


    def get_list_consummed_data(self):
        list_all = []
        ligne = []
        cons = self.env[self._name].search([('project_id','=',self.project_id.id)])
        for c in cons:
            ligne.append({'date':c.date.strftime('%d-%m-%Y'),
                          'product':c.product_id.name,
                          'init_qty':c.quantity_init,
                          'deliver_qty':c.quantity_deliver,
                          'consumed_qty':c.quantity_consumed,
                          'rest_qty':c.quantity_rest,
                          })
        list_all.append({'ligne':ligne})
        return list_all

    def button_print_suivi(self):
        return self.env.ref('btp.project_prod_consumed_report').report_action(self.id)
