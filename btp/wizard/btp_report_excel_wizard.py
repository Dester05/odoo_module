# -*- coding: utf-8 -*-

'''
Created on 07 Juin. 2021

@author: DESTER
'''

from odoo import models, fields, api,exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import uuid
import logging
from ..models import integerToWord
_logger = logging.getLogger(__name__)

class BtpExportExcelWizard(models.TransientModel):

    _name = "btp.export.excel.wizard"
    _description = "Btp Export Excel Export"

    def _default_project(self):
        context = dict(self._context or {})
        project_id = context.get('project_id', False)
        return project_id

    def _default_purchase(self):
        context = dict(self._context or {})
        purchase_id = context.get('purchase_id', False)
        return purchase_id

    def _default_decompte(self):
        context = dict(self._context or {})
        decompte_id = context.get('decompte_id', False)
        return decompte_id

    def _default_categ(self):
        cat = self.env.ref('btp.btp_resource_cat_fo').id
        return [(4,cat)]


    user_id = fields.Many2one('res.users', string='Utilisateur', default=lambda self: self.env.user.id)
    start_date = fields.Date("Date début", default=date.today())
    end_date = fields.Date("Date", default=date.today())
    partner_ids = fields.Many2many("res.partner", string=("Fournisseurs"))
    project_id = fields.Many2one("project.project", string=("Projet"), default=_default_project)
    decompte_id = fields.Many2one("decompte.invoice", string=("Decompte"), default=_default_decompte)
    category_ids = fields.Many2many("resource.category", string=_("Catégories resource"), default=_default_categ, help="")
    task_resource_ids = fields.Many2many("btp.task.resource", string=_("Task Resource"), help="")
    purchase_id = fields.Many2one("purchase.order", string=_("Achat"),default=_default_purchase, help="")


    @api.onchange("project_id")
    def onchange_project(self):
        for rec in self:
            if rec.project_id:
                rec.start_date = rec.project_id.date_open
                rec.end_date = rec.project_id.date_previsional_close

    @api.onchange("project_id")
    def onchange_categ_ids(self):
        btp_cat_lines = []
        btp_res_lines = self.env['btp.task.resource'].search([('project_id', '=', self.project_id.id)])
        for line in btp_res_lines:
            btp_cat_lines.append(line.category_id.id)
        return {'domain': {'category_ids': [('id', 'in', btp_cat_lines)]}}


    @api.onchange("category_ids","project_id")
    def onchange_task_resource_ids(self):
        cat = self.env.ref('btp.btp_resource_cat_fo').id
        btp_res_lines = self.env['btp.task.resource'].search([('category_id', '=', cat),
                                                              ('project_id', '=', self.project_id.id)])

        _logger.info("btp_res_lines.............."+str(btp_res_lines))
        if self.category_ids:
            btp_res_lines = self.env['btp.task.resource'].search([('category_id', 'in', self.category_ids.ids),
                                                              ('project_id', '=', self.project_id.id)])
            _logger.info("btp_res_lines..........2...." + str(btp_res_lines))

        _logger.info("btp_prod_lines..........3...." + str(btp_res_lines))
        return {'domain': {'task_resource_ids': [('id', 'in', btp_res_lines)]}}


    def get_sale_excel_report(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/btp/sale/excel_report/%s' % (self.id),
            'target': 'new',
        }

    def get_sdpu_excel_report(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/btp/sdpu/excel_report/%s' % (self.id),
            'target': 'new',
        }

    def get_decompte_excel_report(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/btp/decompte/excel_report/%s' % (self.id),
            'target': 'new',
        }


    def get_purchase_excel_report(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/btp/purchase/excel_report/%s' % (self.id),
            'target': 'new',
        }


    def get_data_task_ressource_project(self):
        list_all = []
        ligne_categ = []
        ligne_detail = []
        check_purchase = False
        task_res = self.env['btp.task.resource'].search([('id','in',self.task_resource_ids.ids)])
        if len(task_res) != 0:

            som_qty_cat = 0
            check_purchase = True
            for cat in self.category_ids:
                for task in task_res:
                    if cat.id == task.category_id.id:
                        check_in = False
                        for vals in ligne_detail:
                            if vals.get('resource_id') == task.resource_id.id:
                                vals.update({'qty': vals.get('qty') + task.quantity})
                                som_qty_cat += task.quantity
                                check_in = True

                        if not check_in:
                            ligne_detail.append({'resource_id': task.resource_id.id,
                                                 'resource': task.resource_id.name,
                                                 'categ': cat.name,
                                                 'product_id': task.resource_id.product_id.id,
                                                 'product': task.resource_id.product_id.name,
                                                 'qty': task.quantity,
                                                 'task_id': task.task_id.id or False,
                                                 'task': task.task_id.name or "",
                                                 'activity_id': task.activity_id.id or False,
                                                 'activity': task.activity_id.name or "",
                                                 'uom_id':task.uom_id.id,
                                                 'uom': task.uom_id.name,
                                                 'uom_prod_id': task.resource_id.product_id.uom_id.id,
                                                 })
                            som_qty_cat += task.quantity

                ligne_categ.append({'categ': cat.name,
                                    'categ_id': cat.id,
                                    'total_qty': som_qty_cat,
                                    'ligne_detail': ligne_detail})
                ligne_detail = []
                som_qty_cat = 0

        list_all.append({'ligne_categ': ligne_categ,'check_purchase': check_purchase})

        return list_all


    def generate_purchase_by_task_resource(self):
        if not self.partner_ids:
            raise ValidationError("Attention, vous devriez selectionner au moins un fournisseur")
        data = self.get_data_task_ressource_project()
        list_purchase = []
        if data[0].get('check_purchase'):
            for partner in self.partner_ids:
                purchase = self.env['purchase.order'].create({'partner_id': partner.id,
                                                              'date_order': datetime.now(),
                                                              'date_planned': datetime.now(),
                                                              'project_id': self.project_id.id,
                                                              'analytic_account_id': self.project_id.analytic_account_id.id,
                                                              'picking_type_id': self.project_id.stock_picking_type_receip_id.id
                                                              })
                list_purchase.append(purchase.id)
                for cat in data[0].get('ligne_categ'):
                    purchase_order_line = self.env['purchase.order.line'].create({'name': cat.get('categ').upper(),
                                                                          'display_type': 'line_section',
                                                                          'order_id': purchase.id,
                                                                          'product_qty':0
                                                                        })
                    for line in cat.get('ligne_detail'):
                        val_ligne = {'name': line.get('product'),
                                      'product_id': line.get('product_id'),
                                      'product_qty': line.get('qty'),
                                        'price_unit': 0,
                                      'date_planned': purchase.date_order,
                                      'product_uom': line.get('uom_prod_id'),
                                      'order_id': purchase.id,
                                      }
                        _logger.info("cat......val..XXXXXXXXXXXXXXXXXXXXXXXXXXXXX....." + str(val_ligne))
                        purchase_order_line = self.env['purchase.order.line'].create(val_ligne)
                        purchase_order_line._compute_product_uom_qty()

            action_vals = {
                'name': _('Achat'),
                'domain': [('id', 'in', list_purchase)],
                'res_model': 'purchase.order',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(list_purchase) == 1:
                action_vals.update({'res_id':list_purchase, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        return {}

    def get_data_task_ressource_project_excel(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/btp/task/resource/excel_report/%s' % (self.id),
            'target': 'new',
        }