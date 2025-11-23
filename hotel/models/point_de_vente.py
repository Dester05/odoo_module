# -*- coding: utf-8 -*-

'''
Created on 02 Dec. 2021

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . import function
import logging
import json
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp

class PosOrder(models.Model):

    _inherit = "pos.order"

    folio_id = fields.Many2one("hotel.folio", string=_("Folio"))

    def create_picking(self):
        res = super(PosOrder, self).create_picking()
        self.set_partner_folio_pos()
        return res

    @api.model
    def _order_fields(self, ui_order):
        order_fields = super(PosOrder, self)._order_fields(ui_order)
        order_fields['agence_name'] = ui_order.get('agence_name', False)
        return order_fields

    def set_partner_folio_pos(self):
        folio = False
        test_in = False
        for rec in self:
            for line in rec.lines:
                if line.product_id.istoken_product:
                    if line.product_id.folio_id != 0 or line.product_id.folio_id != False:
                        folio = self.env['hotel.folio'].browse(line.product_id.folio_id)

            if folio:
                test_in = True
                partner = folio.partner_id.id
                if folio.is_partner_company:
                    partner = folio.partner_company_id.id
                rec.write({'partner_id':partner,'folio_id':folio.id})

            if not test_in:
                folios = self.env['hotel.folio'].search([('partner_id','=',rec.partner_id.id),('state','in',['sent','sale','draft'])]) #,('partner_company_id','=',rec.partner_id.id),
                for fl in folios:
                    rec.write({'folio_id':fl.id})


    def set_partner_folio_pos_session_this(self):
        folio = False
        for rec in self:
            pos_list = self.env["pos.order"].search([('session_id','=',rec.session_id.id),('state','not in',['draft','cancel'])])
            for pos in pos_list:
                folio = False
                for line in pos.lines:
                    if line.product_id.istoken_product:
                        if line.product_id.folio_id != 0 or line.product_id.folio_id != False:
                            folio = self.env['hotel.folio'].browse(line.product_id.folio_id)

                if folio:
                    partner = folio.partner_id.id
                    if folio.is_partner_company:
                        partner = folio.partner_company_id.id
                    pos.write({'partner_id':partner,'folio_id':folio.id})

    def set_partner_folio_pos_session_open(self):
        folio = False
        sessions = self.env['pos.session'].search([('state','in',['new_session','opened'])])
        for session in sessions:
            pos_list = self.env["pos.order"].search([('session_id','=',session.id),('state','not in',['draft','cancel'])])
            for pos in pos_list:
                folio = False
                for line in pos.lines:
                    if line.product_id.istoken_product:
                        if line.product_id.folio_id != 0 or line.product_id.folio_id != False:
                            folio = self.env['hotel.folio'].browse(line.product_id.folio_id)

                if folio:
                    partner = folio.partner_id.id
                    if folio.is_partner_company:
                        partner = folio.partner_company_id.id
                    pos.write({'partner_id':partner,'folio_id':folio.id})


    def write(self, vals):
        for rec in self:
            if 'state' in vals:
                if not rec.folio_id:
                    folios = self.env['hotel.folio'].search([('partner_id', '=', rec.partner_id.id), ('state', 'in', ['sent', 'sale', 'draft'])])
                    for fl in folios:
                        vals.update({'folio_id': fl.id})
        res = super(PosOrder, self).write(vals)
        return res



class PosSession(models.Model):


    _inherit = 'pos.session'


    def _loader_params_res_partner(self):
        result = super()._loader_params_res_partner()
        result['search_params']['fields'].extend(['folio', 'room'])
        return result











