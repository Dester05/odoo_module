# -*- coding: utf-8 -*-

'''
Created on 17 Dec. 2020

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

class StockInventorySet(models.Model):
    """
    """
    _name = "stock.inventory.set"
    _description = "Set Quantity Product"

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, default="New")
    date = fields.Date(string=_("Date"), default=date.today())
    state = fields.Selection([('draft','Brouillon'),('in_verif','En Vérificaion'),('open','Validé'),('close','Terminé')], default='draft', readonly=True, string=_("Etat"))
    date_inventory = fields.Date(string=_("Date Inventaire réel"), default=date.today())
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, required=True, readonly=True, help="")
    line_ids = fields.One2many("stock.inventory.set.line", "stock_inventory_id", help="")
    stock_location_id = fields.Many2one("stock.location", string=_("Magasin"), required=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    
    @api.depends("date","user_id")
    def _compute_name(self):
        for rec in self:
            if rec.date and self.user_id and rec.stock_location_id:
                rec.name = "Inventaire du "+rec.date.strftime('%d-%m-%Y')+" de "+rec.user_id.partner_id.name+" "+rec.stock_location_id.name


    def validated(self):
        for rec in self:
            for line in rec.line_ids:
                if line.product_id and rec.stock_location_id:
                    if line.product_id.product_tmpl_id.type not in ['product']:
                        UserWarning(_("L'article " + (line.product_id.name or "") + " n'est pas un stockable, veuillez modifier"))
                    quant = self.env['stock.quant'].search([('product_id','=',line.product_id.id),('location_id','=',rec.stock_location_id.id)])
                    if quant:
                        quant.sudo().write({'quantity': line.qty_to_set * line.uom_id.factor_inv,})
                    else:
                        self.env['stock.quant'].sudo().create({
                             'product_id': line.product_id.id,
                             'product_tmpl_id': line.product_id.product_tmpl_id.id,
                             'quantity': line.qty_to_set * line.uom_id.factor_inv,
                             'location_id': rec.stock_location_id.id,
                            'in_date':rec.date,
                        })

            rec.write({'state':'close'})


    def verifiy_duplicate(self):
        for rec in self:
            products = self.env['product.product'].search([])
            test_in = False
            total = 0
            total_move = 0
            cpt = 0
            for p in products:
                if p.product_tmpl_id.type not in ['product']:
                    UserWarning(_("L'article "+p.name+" n'est pas un stockable, veuillez modifier"))
                stock_inventories = self.env['stock.inventory.set'].search([('state','in',['draft']),('stock_location_id','=',rec.stock_location_id.id)])
                for s in stock_inventories:
                    # stock_line = self.env['stock.inventory.set.line'].search([('product_id', '=', p.id),('stock_location_id','=',s.stock_location_id.id) ])#('stock_inventory_id','=',s.id)
                    # _logger.info("LEN........"+str(len(stock_line)))
                    for s_line in s.line_ids:
                        if s_line.product_id.id == p.id:
                            cpt = cpt + 1
                            total += s_line.qty_to_set
                            total_move += s_line.qty_moved
                    if cpt >= 2:
                        test_in = True
                cpt = 0

                if test_in:
                    raise UserWarning(_("Le produit "+p.name+" existe en doublon. Quantité total cumulé "+str(total)+" Cumul Quantité Mouvementé "+str(total_move)+" Vérifier l'inventaire "+s.name+" de "+s.user_id.partner_id.name))

                total = 0
                total_move = 0
                test_in = False
            rec.write({'state':'open'})

    def verifiy_duplicate_with_exclude_doublon(self):
        for rec in self:
            # products = self.env['product.product'].search([])
            test_in = False
            total = 0
            total_move = 0
            cpt = 0
            old_qty = 0
            list_id_prod = []
            list_new_data = []
            stock_inventories = self.env['stock.inventory.set'].search([('state','in',['draft','in_verif']),('stock_location_id','=',rec.stock_location_id.id)])
            for s in stock_inventories:
                for s_line in s.line_ids:
                    if s_line.product_id.product_tmpl_id.type not in ['product']:
                        UserWarning(_("L'article " + (s_line.product_id.name or str(s_line.product_id.id) )+ " n'est pas un stockable, veuillez modifier"))

                    if s_line.product_id.id in list_id_prod:
                        for item in list_new_data:
                            if s_line.product_id.id in item:

                                old_qty = item.get(s_line.product_id.id).get('qty_to_set')
                                item.get(s_line.product_id.id).update({'qty_to_set': old_qty + s_line.qty_to_set})

                    else:
                        list_id_prod.append(s_line.product_id.id)
                        list_new_data.append({s_line.product_id.id: {'product_id': s_line.product_id.id,
                                                     'qty_to_set':s_line.qty_to_set,
                                                      'uom_id':s_line.uom_id.id,
                                                     'stock_location_id':s_line.stock_location_id.id,
                                                     'stock_inventory_id':s_line.stock_inventory_id.id,

                                                     }})
                s.write({'state':'in_verif'})

            stock_new_invento = self.env['stock.inventory.set'].create({'name':'new list with excluse doublon',
                                                                    'date': date.today(),
                                                                    'date_inventory':rec.date_inventory,
                                                                    'user_id': self.env.user.id,
                                                                    'stock_location_id': rec.stock_location_id.id,
                                                                    })
            for line in list_new_data:
                for i in line:
                    stock_new_invento.write({'line_ids': [(0, 0, line.get(i))] })
            stock_new_invento.write({'state':'open'})
            return {}


    def set_uom_inventor(self):
        for rec in self:
            for line in rec.line_ids:
                line.product_id.product_tmpl_id.write({'uom_inventory_id': line.uom_id.id})


    def update_all(self):
        for rec in self:
            for line in rec.line_ids:
                line._compute_move()

    def set_draft(self):
        for rec in self:
            rec.write({'state':'draft'})


class StockInventorySetLine(models.Model):

    _name = "stock.inventory.set.line"
    _description = "Set Quantity Product"

    def _default_uom(self):
        return self.env.ref('uom.product_uom_unit').id,

    stock_inventory_id = fields.Many2one("stock.inventory.set", string=_("Inventaire"), help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help="")
    qty_to_set = fields.Float(string=_("Qté nouvelle"))
    uom_id = fields.Many2one("uom.uom", string=_("Unité"), default=_default_uom)
    actual_qty = fields.Float(string=_("Qté actuelle "), compute="_compute_actual_qty", store=True)
    qty_moved = fields.Float(string=_("Qté mouvementé "), compute="_compute_move", store=True)
    stock_location_id = fields.Many2one("stock.location", string=_("Magasin"), related="stock_inventory_id.stock_location_id", store=True,  help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)


    
    @api.depends("product_id","stock_location_id")
    def _compute_actual_qty(self):
        for rec in self:
            total = 0
            stock_quant = self.env['stock.quant'].search(
                [('location_id', '=', rec.stock_location_id.id), ('product_id', '=', rec.product_id.id)])
            for st in stock_quant:
                total += st.quantity
            rec.actual_qty = total

    
    @api.depends("product_id","stock_location_id","qty_to_set")
    def _compute_move(self):
        for rec in self:
            qty_moved_out = 0
            if self.stock_inventory_id and self.stock_inventory_id.date_inventory:
                j = parser.parse(rec.stock_inventory_id.date_inventory.strftime('%Y-%m-%d'))
                day = parser.parse(date.today().strftime('%Y-%m-%d'))
                j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
                j_v_out = day.strftime('%Y-%m-%d') + str(" 23:59:00")
                stock_line_prod = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out), ('product_id', '=', rec.product_id.id)])
                for line in stock_line_prod:
                    stock_move = self.env['stock.picking'].search([('name', '=', line.reference),('state','in',['done'])])
                    if stock_move.picking_type_id.code == "outgoing" and stock_move.location_id.id == rec.stock_location_id.id:
                        qty_moved_out += line.qty_done
                rec.qty_moved = qty_moved_out


    def get_company_by_token(self, token):
        return request.env['res.company'].sudo().search([('company_token','=',token)])

    def get_res_users_by_token(self, token):
        return request.env['res.users'].sudo().search([('user_token','=',token)])

    def get_product_by_code(self, code):
        return request.env['product.template'].sudo().search([('default_code', '=', code)])


    def get_partner_by_token(self, token):
        res = request.env['res.partner'].sudo().search([('partner_token', '=', token)])
        if res:
            if res.id == 84:# Cas softbati uniquement
                partner = request.env['res.partner'].sudo().search([('id', '=', 14)])
                return partner
            return res
        return False



