# -*- coding: utf-8 -*-

'''
Created on 17 Dec. 2020

@author: DESTER
'''

from odoo import models, fields, api, _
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
    state = fields.Selection(
        [('draft', 'Brouillon'), ('open', 'Validé'), ('in_verif', 'En verification'), ('close', 'Terminé')],
        default='draft', readonly=True, string=_("Etat"))
    date_inventory = fields.Date(string=_("Date Inventaire réel"), default=date.today())
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, required=True,
                              readonly=True, help="")
    line_ids = fields.One2many("stock.inventory.set.line", "stock_inventory_id", help="")
    stock_location_id = fields.Many2one("stock.location", string=_("Magasin"), required=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    @api.depends("date", "user_id")
    def _compute_name(self):
        for rec in self:
            if rec.date and self.user_id and rec.stock_location_id:
                rec.name = "Inventaire du " + rec.date.strftime(
                    '%d-%m-%Y') + " de " + rec.user_id.partner_id.name + " " + rec.stock_location_id.name

    def validated(self):
        cpt = 1
        for rec in self:
            for line in rec.line_ids:
                if line.product_id and rec.stock_location_id:
                    self.env['stock.quant'].sudo().create({
                            'product_id': line.product_id.id,
                            'product_tmpl_id': line.product_id.product_tmpl_id.id,
                            'quantity': line.qty_to_set * line.uom_id.factor_inv,
                            'location_id': rec.stock_location_id.id,
                            'in_date': rec.date,
                        })
                    # _logger.info("...........inv...set....line."+str(cpt))
                    # print("...........inv...set....line."+str(cpt)+"....."+str(rec.stock_location_id.name))
                    cpt = cpt + 1
                    self.env.cr.commit()
            rec.write({'state': 'close'})
            self.env.cr.commit()

    def validate_with_odoo_inventory(self):

        location = self.stock_location_id
        for line in self.line_ids:
            _logger.info("............."+str(line.product_id.name))
            inventory_line_seach = self.env['stock.quant'].search([('product_id', '=', line.product_id.id),
                                                                            ('location_id', '=', location.id),
                                                                            ],
                                                                           limit=1)

            factor_inv = 1
            if line.uom_id.factor_inv != 0:
                factor_inv = line.uom_id.factor_inv
            if inventory_line_seach:
                inventory_line_seach.write({
                    'inventory_quantity': line.qty_to_set * factor_inv + line.qty_moved,
                }) #+ line.qty_moved
                self.env.cr.commit()
                inventory_line_seach.action_apply_inventory()

            else:
                inventory_line = self.env['stock.quant'].create({
                    'inventory_date': self.date_inventory,
                    'product_id': line.product_id.id,
                    'product_uom_id': self.env.ref('uom.product_uom_unit').id,
                    'inventory_quantity': line.qty_to_set * factor_inv + line.qty_moved,
                    'location_id': location.id,
                })
                inventory_line.action_apply_inventory() #+ line.qty_moved

        self.write({'state': 'close'})


    def validated_update(self):
        cpt = 1
        for rec in self:
            for line in rec.line_ids:
                if line.product_id and rec.stock_location_id:
                    stock_quant = self.env['stock.quant'].search([('product_id', '=', line.product_id.id),
                                                                  ('location_id', '=', rec.stock_location_id.id)])
                    if stock_quant:
                        stock_quant.write({'quantity': line.qty_to_set * line.uom_id.factor_inv})

                    else:
                        self.env['stock.quant'].sudo().create({
                            'product_id': line.product_id.id,
                            'product_tmpl_id': line.product_id.product_tmpl_id.id,
                            'quantity': line.qty_to_set * line.uom_id.factor_inv,
                            'location_id': rec.stock_location_id.id,
                            'in_date': rec.date,
                        })
                    # _logger.info("...........inv...set....line."+str(cpt))
                    # print("...........inv...set....line."+str(cpt)+"....."+str(rec.stock_location_id.name))
                    cpt = cpt + 1
                    self.env.cr.commit()
            rec.write({'state': 'close'})
            self.env.cr.commit()

    def verifiy_duplicate(self):
        for rec in self:
            products = self.env['product.product'].search([])
            test_in = False
            total = 0
            total_move = 0
            for p in products:
                stock_inventories = self.env['stock.inventory.set'].search([('state', 'in', ['draft']),
                                                                            ('stock_location_id','=',rec.stock_location_id.id)])
                for s in stock_inventories:
                    stock_line = self.env['stock.inventory.set.line'].search([('product_id', '=', p.id),
                                                                              ('stock_location_id', '=',s.stock_location_id.id),
                                                                              ('user_id', '=', s.user_id.id),
                                                                              ('stock_inventory_id','in',stock_inventories.ids)
                                                                              ])
                    if len(stock_line) >= 2:
                        test_in = True
                        for stock in stock_line:
                            total += stock.qty_to_set
                            total_move += stock.qty_moved
                if test_in:
                    raise UserError(_("Le produit " + p.name + " existe en doublon. Quantité total cumulé " + str(
                        total) + " Cumul Quantité Mouvementé " + str(
                        total_move) + " Vérifier l'inventaire " + s.name + " de " + s.user_id.partner_id.name))

                total = 0
                test_in = False
            rec.write({'state': 'open'})

    def verifiy_duplicate_after(self):
        for rec in self:
            products = self.env['product.product'].search([])
            test_in = False
            total = 0
            total_move = 0
            for p in products:
                stock_inventories = self.env['stock.inventory.set'].search([('state', 'in', ['draft']),
                                                                            ('stock_location_id','=',rec.stock_location_id.id)])
                for s in stock_inventories:
                    stock_line = self.env['stock.inventory.set.line'].search([('product_id', '=', p.id),
                                                                              ('stock_location_id', '=', self.stock_location_id.id),
                                                                              ('user_id', '=', s.user_id.id),
                                                                              ('stock_inventory_id', 'in',stock_inventories.ids)
                                                                              ])
                    if len(stock_line) >= 2:
                        test_in = True
                        for stock in stock_line:
                            total += stock.qty_to_set
                            total_move += stock.qty_moved
                if test_in:
                    raise UserError(_("Le produit " + p.name + " existe en doublon. Quantité total cumulé " + str(
                        total) + " Cumul Quantité Mouvementé " + str(
                        total_move) + " Vérifier l'inventaire " + s.name + " de " + s.user_id.partner_id.name))

                total = 0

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
            stock_inventories = self.env['stock.inventory.set'].search(
                [('state', 'in', ['draft', 'in_verif']), ('stock_location_id', '=', rec.stock_location_id.id)])
            for s in stock_inventories:
                s.update_all()
                for s_line in s.line_ids:
                    _logger.info("s_line.product_id........"+str(s_line.product_id.product_tmpl_id.name)+"..."+str(s.name))
                    if s_line.product_id.product_tmpl_id.type not in ['product']:
                        raise UserError(_("L'article " + (s_line.product_id.name or str(
                            s_line.product_id.id)) + " n'est pas un stockable, veuillez modifier"))

                    if s_line.product_id.id in list_id_prod:
                        for item in list_new_data:
                            if s_line.product_id.id in item:
                                old_qty = item.get(s_line.product_id.id).get('qty_to_set')
                                item.get(s_line.product_id.id).update({'qty_to_set': old_qty + s_line.qty_to_set,
                                                                       'qty_moved': s_line.qty_moved, })

                    else:
                        list_id_prod.append(s_line.product_id.id)
                        list_new_data.append({s_line.product_id.id: {'product_id': s_line.product_id.id,
                                                                     'qty_to_set': s_line.qty_to_set,
                                                                     'uom_id': s_line.uom_id.id,
                                                                     'stock_location_id': s_line.stock_location_id.id,
                                                                     'stock_inventory_id': s_line.stock_inventory_id.id,
                                                                     'qty_moved': s_line.qty_moved,
                                                                     }})
                s.write({'state': 'in_verif'})

            stock_new_invento = self.env['stock.inventory.set'].create({'name': 'new list with excluse doublon',
                                                                        'date': date.today(),
                                                                        'date_inventory': rec.date_inventory,
                                                                        'user_id': self.env.user.id,
                                                                        'stock_location_id': rec.stock_location_id.id,
                                                                        })
            for line in list_new_data:
                for i in line:
                    stock_new_invento.write({'line_ids': [(0, 0, line.get(i))]})
            stock_new_invento.write({'state': 'open'})
            return {}

    def set_uom_inventor(self):
        for rec in self:
            for line in rec.line_ids:
                line.product_id.product_tmpl_id.write({'uom_inventory_id': line.uom_id.id})

    def update_all(self):
        for rec in self:
            for line in rec.line_ids:
                line._compute_move()

    def set_open(self):
        for rec in self:
            rec.state = 'open'


    def set_draft(self):
        for rec in self:
            rec.state = 'draft'

    def get_product_not_in_list(self):
        list_all = []
        list_prod_in_list = []
        for line in self.line_ids:
            list_prod_in_list.append(line.product_id.id)
        products = self.env['product.product'].search([('id', 'not in', list_prod_in_list), ('type', '=', 'product')])
        for p in products:
            list_all.append({'code': p.product_tmpl_id.default_code,
                             'id': p.id,
                             'name': p.product_tmpl_id.name,
                             'qty': p.product_tmpl_id.qty_available
                             })
        _logger.info("List....all......" + str(list_all))
        return list_all

    def set_ch_fr_eng(self, a):
        a = str(a)
        a = a.replace('é', 'e')
        a = a.replace('É', 'E')
        a = a.replace('è', 'e')
        a = a.replace('È', 'E')
        a = a.replace('ê', 'e')
        a = a.replace('Ê', 'E')

        a = a.replace('â', 'a')
        a = a.replace('Â', 'A')
        a = a.replace('à', 'a')
        a = a.replace('À', 'A')
        a = a.replace('Ã', 'A')
        a = a.replace('aÂ', 'A')

        a = a.replace('ù', 'u')
        a = a.replace('Ù', 'U')
        a = a.replace('û', 'u')
        a = a.replace('Û', 'U')

        a = a.replace('î', 'i')
        a = a.replace('Î', 'I')
        a = a.replace('ï', 'i')
        a = a.replace('Ï', 'I')
        a = a.replace('ô', 'o')
        a = a.replace('Ô', 'O')
        a = a.replace('°', 'o')
        a = a.replace('ç', 'c')
        a = a.replace('Ç', 'C')
        a = a.replace(u'\xa0', u'')
        return a

    def get_product_not_in_list_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_product_not_in_list()

        file_name = "_article_absents_inventaire";

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Ref; Designation;Qty' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            _logger.info("Inta check........." + str(line))
            file_line = (
                    str(self.set_ch_fr_eng(line['code'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['qty'] or "")).replace('.', ',') + ";" + "\n"

            )
            _logger.info("Inta check....out....." + str(str(self.set_ch_fr_eng(line['name'] or ""))))
            full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'article_absents_inventaire',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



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
    stock_location_id = fields.Many2one("stock.location", string=_("Magasin"),
                                        related="stock_inventory_id.stock_location_id", store=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    type = fields.Selection([('product','Article Stockable'),
                             ('consu','Article Consommable'),
                             ('service','Service')], related="product_id.product_tmpl_id.type", store=True, )
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), related="stock_inventory_id.user_id", store=True,
                              help="")

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search(
            [('location_id', '=', id_stock_location), ('product_id', '=', id_product)])
        for st in stock_quant:
            total += st.quantity
        return total

    @api.depends("product_id", "stock_location_id")
    def _compute_actual_qty(self):
        for rec in self:
            total = 0
            stock_quant = self.env['stock.quant'].search(
                [('location_id', '=', rec.stock_location_id.id), ('product_id', '=', rec.product_id.id)])
            for st in stock_quant:
                total += st.quantity
            rec.actual_qty = total

    @api.depends("product_id", "stock_location_id")
    def _compute_move(self):
        for rec in self:
            qty_moved_out = 0
            if self.stock_inventory_id and self.stock_inventory_id.date_inventory:
                j = parser.parse(rec.stock_inventory_id.date_inventory.strftime('%Y-%m-%d'))
                day = parser.parse(date.today().strftime('%Y-%m-%d'))
                j_v_in = j.strftime('%Y-%m-%d') + str(" 07:00:00")
                j_v_out = day.strftime('%Y-%m-%d') + str(" 23:59:00")
                stock_line_prod = self.env['stock.move'].search(
                    [('date', '>=', j_v_in), ('date', '<=', j_v_out),
                     ('product_id', '=', rec.product_id.id), ('state', 'in', ['done']),
                     '|', ('location_id', '=', self.stock_location_id.id),
                     ('location_dest_id', '=', self.stock_location_id.id)
                     ])
                _logger.info("stock_line_prod............."+str(stock_line_prod))
                for line in stock_line_prod:
                    # _logger.info("XXXXXX.......prod....."+str(line.product_id.product_tmpl_id.default_code))

                    stock_move = self.env['stock.picking'].search([('name', '=', line.reference)])

                    # _logger.info("XXXXXX.......stock_move.picking_type_id.code....." + str(stock_move.picking_type_id.code))

                    # _logger.info("XXXXXX......line.quantity.QTY....." + str(line.quantity))
                    if stock_move.picking_type_id.code == "outgoing":
                        qty_moved_out -= line.quantity
                    if stock_move.picking_type_id.code in ["incoming", "mrp_operation"]:
                        qty_moved_out += line.quantity
                    if stock_move.picking_type_id.code == "internal":
                        if stock_move.location_id.id == self.stock_location_id.id:
                            qty_moved_out -= line.quantity
                        if stock_move.location_dest_id.id == self.stock_location_id.id:
                            qty_moved_out += line.quantity

                rec.qty_moved = qty_moved_out

    def get_company_by_token(self, token):
        return request.env['res.company'].sudo().search([('company_token', '=', token)])

    def get_res_users_by_token(self, token):
        return request.env['res.users'].sudo().search([('user_token', '=', token)])

    def get_product_by_code(self, code):
        return request.env['product.template'].sudo().search([('default_code', '=', code)])

    def get_partner_by_token(self, token):
        res = request.env['res.partner'].sudo().search([('partner_token', '=', token)])
        if res:
            if res.id == 84:  # Cas softbati uniquement
                partner = request.env['res.partner'].sudo().search([('id', '=', 14)])
                return partner
            return res
        return False



