# -*- coding: utf-8 -*-

'''
Created on 18 Nov. 2020

@author: DESTER
'''

import json
import logging
import pprint
import urllib
import werkzeug
import requests
import uuid
import ast
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import models, fields, api
from odoo import http
from odoo.addons.base.models.res_partner import _lang_get
from odoo.http import Response
from odoo.exceptions import UserError, AccessError, ValidationError, MissingError
from odoo.http import request
from odoo.tools.translate import _
_logger = logging.getLogger(__name__)

class HOTELDataSynchronized(http.Controller):
    """
    """
    # clé token d'authentification
    AUTH_TOKEN_KEY = "gt1ld6bd8b6b4@749ed08pfc00b213@502094701"

    def get_boolean_value(self, value):
        if value == 'True':
            return True
        if value == 'False':
            return False
        return value

    def set_boolean_dict(self, value):
        for key in value:
            if value.get(key) == 'True':
                value.update({key:True})
            if value.get(key) == 'False':
                value.update({key:False})
        return value


    def get_model_data_field_dict(self,id_object):

        return {}

    def get_model_data(obj):
        fields_dict = {}
        for key in obj.fields_get():
            fields_dict[key] = obj[key]
        return fields_dict

    def get_company_by_token(self, token):
        return request.env['res.company'].sudo().search([('company_token', '=', token)], limit=1)

    def get_res_users_by_token(self, token):
        return request.env['res.users'].sudo().search([('user_token', '=', token)], limit=1)

    def get_product_by_code(self, code):
        tmplates = request.env['product.template'].sudo().search([('default_code', '=', code)])
        for tmp in tmplates:
            prod = request.env['product.product'].sudo().search([('product_tmpl_id', '=', tmp.id)])
            return prod
        return False

    def get_product_product_by_token(self, product_token):
        tmplates = request.env['product.template'].sudo().search([('product_token', '=', product_token)])
        for tmp in tmplates:
            prod = request.env['product.product'].sudo().search([('product_tmpl_id', '=', tmp.id)], limit=1)
            return prod
        return False



    def get_product_by_token(self, product_token):
        tmplates = request.env['product.template'].sudo().search([('product_token', '=', product_token)])
        for tmp in tmplates:
            return tmp
        return False

    def get_partner_by_token(self, token):
        res = request.env['res.partner'].sudo().search([('partner_token', '=', token)], limit=1)
        if res:
            return res
        return False


    def get_partner_objet(self, id_objet):
        partner_token = str(time.time())
        objet = []
        if id_objet != False:
            p = request.env["res.partner"].sudo().browse(id_objet)
            if p.partner_token == False:
                p.sudo().write({'partner_token': partner_token})
            objet.append({'name': (p.name or " "),
                          'street': (p.street or ""),
                          'city': (p.city or ""),
                          'zip': (p.zip or ""),
                          'country_id': (p.country_id.id or False),
                          'country_name': (p.country_id.name or ""),
                          'phone': (p.phone or ""),
                          'email': (p.email or ""),
                          'partner_token': (p.partner_token or ""),
                          'type':(p.company_type or ""),
                          'website': (p.website or "")})

            return json.dumps(objet)
        return json.dumps([{}])

    def get_company_objet(self, id_objet):
        objet = []
        company_token = str(time.time())
        if id_objet != False:
            p = request.env['res.company'].sudo().browse(id_objet)
            if p.company_token == False or len(p.company_token) == 0:
                p.sudo().write({'company_token': company_token})
            objet.append({'name': (p.name or ""),
                          'street': (p.street or ""),
                          'city': (p.city or ""),
                          'zip': (p.zip or ""),
                          'country_id': (p.country_id.id or False),
                          'country_name': (p.country_id.name or ""),
                          'phone': (p.phone or ""),
                          'email': (p.email or ""),
                          'registre': (p.company_registry or ""),
                          'sigle': (p.company_small_code or ""),
                          'vat': (p.vat or ""),
                          'website': (p.website or ""),
                          'token': (p.company_token or ""),
                          'website': (p.website or "")})
            return json.dumps(objet)
        return json.dumps([{}])


    def get_branch_objet(self, id_objet):
        objet = []
        branch_token = str(time.time())
        if id_objet != False:
            p = request.env['company.branches'].sudo().browse(id_objet)
            if p.branch_token == False or len(p.branch_token) == 0:
                p.sudo().write({'branch_token': branch_token})
            objet.append({'name': (p.name or ""),
                          'street': (p.street or ""),
                          'city': (p.city or ""),
                          'zip': (p.zip or ""),
                          'country_id': (p.country_id.id or False),
                          'country_name': (p.country_id.name or ""),
                          'phone': (p.phone or ""),
                          'email': (p.email or ""),
                          'registre': (p.company_registry or ""),
                          'sigle': (p.company_small_code or ""),
                          'vat': (p.vat or ""),
                          'website': (p.website or ""),
                          'branch_code': (p.branch_code or ""),
                          'token': (p.branch_token or ""),
                          'website': (p.website or "")})
            return json.dumps(objet)
        return json.dumps([{}])


    def get_branch_objet_by_Code(self, code):
        objet = []
        p = request.env['company.branches'].sudo().search([('branch_code','=',code)])
        if p:
            objet.append({'name': (p.name or ""),
                          'street': (p.street or ""),
                          'city': (p.city or ""),
                          'zip': (p.zip or ""),
                          'country_id': (p.country_id.id or False),
                          'country_name': (p.country_id.name or ""),
                          'phone': (p.phone or ""),
                          'email': (p.email or ""),
                          'registre': (p.company_registry or ""),
                          'sigle': (p.company_small_code or ""),
                          'vat': (p.vat or ""),
                          'website': (p.website or ""),
                          'branch_code': (p.branch_code or ""),
                          'token': (p.branch_token or ""),
                          'website': (p.website or "")})
            return json.dumps(objet)
        return json.dumps([{}])

    def get_workplace_objet(self, id_objet):
        objet = []
        workplace_token = str(time.time())
        if id_objet != False:
            p = request.env['company.branches.work.place'].sudo().browse(id_objet)
            if p.workplace_token == False or len(p.workplace_token) == 0:
                p.sudo().write({'workplace_token': workplace_token})
            objet.append({'name': (p.name or "")
                          })
            return json.dumps(objet)
        return json.dumps([{}])

    def get_partner_by_name(self, name):
        res = request.env['res.partner'].sudo().search([('name', '=', name)])
        for rs in res:
            return rs
        return False

    def get_partner_by_email(self, email):
        res = request.env['res.partner'].sudo().search([('email', '=', email)])
        for rs in res:
            return rs
        return False

    def get_partner_by_token(self, partner_token):
        obj = request.env['res.partner'].sudo().search([('partner_token', '=', partner_token)])
        for ob in obj:
            return ob
        return False

    def get_partner_by_email_name_identification(self, email, name, identification):
        res = request.env['res.partner'].sudo().search(['|','|',('email', '=', email),('name', '=', name),('identification','=',identification)])
        for rs in res:
            return rs
        return False

    def get_room_by_name(self, name):
        hotel_room = request.env['hotel.room'].sudo().search([('name', '=', name)])
        for res in hotel_room:
            return res
        return False


    def get_room_by_id(self, id_room):
        hotel_room = request.env['hotel.room'].sudo().browse(id_room)
        return hotel_room

    def get_room_by_token(self, room_token):
        hotel_room = request.env['hotel.room'].sudo().search([('room_token', '=', room_token)])
        for r in hotel_room:
            return r
        return False

    def get_folio_by_token(self, folio_token):
        obj = request.env['hotel.folio'].sudo().search([('folio_token', '=', folio_token)])
        for ob in obj:
            return ob
        return False

    def get_folio_line_by_token(self, folio_line_token):
        obj = request.env['hotel.folio.line'].sudo().search([('folio_line_token', '=', folio_line_token)])
        for ob in obj:
            return ob
        return False

    def get_folio_line_by_id(self, id):
        obj = request.env['hotel.folio.line'].sudo().search([('id', '=', id)])
        for ob in obj:
            return ob
        return False

    def get_folio_line_service_by_token(self, line_service_token):
        obj = request.env['hotel.service.line'].sudo().search([('line_service_token', '=', line_service_token)])
        for ob in obj:
            return ob
        return False

    def get_folio_line_service_by_id(self, id):
        obj = request.env['hotel.service.line'].sudo().search([('id', '=', id)])
        for ob in obj:
            return ob
        return False

    def get_pos_order_by_token(self, pos_token):
        obj = request.env['pos.order'].sudo().search([('pos_token', '=', pos_token)])
        for ob in obj:
            return ob
        return False

    def get_pos_config_by_token(self,config_token):
        obj = request.env['pos.config'].sudo().search([('config_token', '=', config_token)])
        for ob in obj:
            return ob
        return False

    def get_pos_session_by_token(self,session_token):
        obj = request.env['pos.session'].sudo().search([('session_token', '=', session_token)])
        for ob in obj:
            return ob
        return False

    def get_pos_resto_table_by_token(self,resto_table_token):
        obj = request.env['restaurant.table'].sudo().search([('resto_table_token', '=', resto_table_token)])
        for ob in obj:
            return ob
        return False

    def get_pos_payment_by_token(self,pos_payment_token):
        obj = request.env['pos.payment'].sudo().search([('pos_payment_token', '=', pos_payment_token)])
        for ob in obj:
            return ob
        return False

    def get_pos_payment_method_by_token(self,pos_payment_token):
        obj = request.env['pos.payment.method'].sudo().search([('pos_payment_method_token', '=', pos_payment_token)])
        for ob in obj:
            return ob
        return False

    def get_move_by_token(self,move_token):
        obj = request.env['account.move'].sudo().search([('move_token', '=', move_token)])
        for ob in obj:
            return ob

    def get_move_by_token(self,move_token):
        obj = request.env['account.move'].sudo().search([('move_token', '=', move_token)])
        for ob in obj:
            return ob

    def get_move_line_by_token(self,move_line_token):
        obj = request.env['account.move.line'].sudo().search([('move_line_token', '=', move_line_token)])
        for ob in obj:
            return ob

    def get_payment_by_token(self,paiement_token):
        obj = request.env['account.payment'].sudo().search([('paiement_token', '=', paiement_token)])
        for ob in obj:
            return ob

    def get_journal_by_id(self,id):
        obj = request.env['account.journal'].sudo().search([('id', '=', int(id))])
        for ob in obj:
            return ob
        return False

    def get_journal_by_token(self,journal_token):
        obj = request.env['account.journal'].sudo().search([('journal_token', '=', journal_token)])
        for ob in obj:
            return ob
        return False


    def get_country_by_id(self,id):
        if id == '0' or id == 0:
            return False
        obj = request.env['res.country'].sudo().search([('id', '=', int(id))])
        for ob in obj:
            return ob.id
        return False

    def get_account_payment_method_by_id(self,id):
        obj = request.env['account.payment.method'].sudo().search([('id', '=', int(id))])
        for ob in obj:
            return ob
        return False

    def get_sale_order_by_token(self,sale_token):
        obj = request.env['sale.order'].sudo().search([('sale_token', '=', sale_token)])
        for ob in obj:
            return ob
        return False


    def get_purchase_order_by_token(self,sale_token):
        obj = request.env['purchase.order'].sudo().search([('purchase_token', '=', sale_token)])
        for ob in obj:
            return ob
        return False

    def get_stock_picking_by_token(self,picking_token):
        obj = request.env['stock.picking'].sudo().search([('picking_token', '=', picking_token)])
        for ob in obj:
            return ob
        return False


    def get_pos_order_line_by_token(self, pos_line_token):
        obj = request.env['pos.order.line'].sudo().search([('pos_line_token', '=', pos_line_token)])
        for ob in obj:
            return ob
        return False


    def get_room_by_type(self, id_type):
        hotel_room = request.env['hotel.room'].sudo().search([('room_categ_id', '=',id_type ),
                                                              ('status','in',['available','reserved'])])
        for res in hotel_room:
            return res
        return False

    def get_agence_by_name(self, name):
        res = request.env['company.branches'].sudo().search([('name', '=', name)])
        for rs in res:
            return rs.id
        return False

    def get_agence_by_code(self, code):
        res = request.env['company.branches'].sudo().search([('branche_code', '=', code)])
        for rs in res:
            return rs.id
        return False

    def get_agence_by_id(self, id_branch):
        res = request.env['company.branches'].sudo().search([('id', '=', id_branch)])
        for rs in res:
            return rs.id
        return False



    @http.route(["/users/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def users_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            user_data = dict()
            list_users = []
            data = []
            users = request.env['res.users'].sudo().search(['|', ('company_id', '=', company.id), ('company_id', '=', False)])
            value = {}
            user_token = ""
            for r in users:
                if not r.user_token or r.user_token == "":
                    user_token = str(time.time())
                    r.sudo().write({'user_token':user_token})
                value = {'login': (r.login or " "),
                                   'name': (r.name or ""),
                                   'email': (r.email or ""),
                                   'user_token': (r.user_token or ""),
                                    'groups_id': [(6,0,r.groups_id.ids)],
                                    'active':r.active,
                                    'branch_id':r.branch_id.id,
                                    'work_place_id':r.work_place_id.id,
                                    'branch_ids':[(6,0,r.branch_ids.ids)],
                                    'work_place_ids':[(6,0,r.work_place_ids.ids)],
                                    'id':r.id,
                                   }
                list_users.append(value)
            data.append({'users': list_users,'msg':'Synchro Utilisateur Success'})
            user_data = dict(data[0])
            return json.dumps(user_data)
        else:
            return json.dumps({'authorisation_auth': 1})

    @http.route(["/categ/product/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def categ_product_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............"+str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []
            categ = request.env['product.category'].sudo().search([])
            value = {}
            for ob in categ:
                value = {'name': (ob.name or " "),
                         'parent_id': (ob.parent_id.id or False),
                         'x_code': (ob.x_code or ""),
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'categ': list_obj, 'msg': 'Synchro Product categ Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})


    @http.route(["/categ/stat/product/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def categ_stat_product_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []
            categ = request.env['product.category.statistique'].sudo().search(
                ['|', ('company_id', '=', company.id), ('company_id', '=', False)])
            value = {}
            for ob in categ:
                value = {'name': (ob.name or " "),
                         'sequence': (ob.sequence or 0),
                         'is_totalisable': ob.is_totalisable,
                         'is_display': ob.is_display,
                         'objective_mensuel': ob.objective_mensuel,
                         'active': ob.active,
                         'agence_id': ob.agence_id.id or False,
                         'company_id': ob.company_id.id or False,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'categ': list_obj, 'msg': 'Synchro Product Categ Stat Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})

    @http.route(["/hotel/room/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_room_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []
            _logger.info("Syn ROOM all............................" + str(val_data))
            rooms = request.env['hotel.room'].sudo().search(['|', ('company_id', '=', company.id), ('company_id', '=', False)])
            value = {}
            for ob in rooms:
                if not ob.room_token or len(ob.room_token):
                    ob.sudo().write({'room_token': str(time.time())})
                value = {'name': (ob.name or " "),
                         'sequence': (ob.sequence or 0),
                         'is_surplus_product': ob.is_surplus_product,
                         'max_adult': ob.max_adult,
                         'max_child': ob.max_child,
                         'room_categ_id': ob.room_categ_id.id,
                         'room_amenities': [(6,0,ob.room_amenities.ids)],
                         'status':ob.status,
                         'state':ob.state,
                         'capacity':ob.capacity,
                         'reason':ob.reason,
                         'product_token_id':ob.product_token_id.id,
                         'token_id':ob.token_id,
                         'barcode':ob.barcode,
                         'room_token':ob.room_token,
                         'list_price':ob.list_price,
                         'agence_id': ob.agence_id.id or False,
                         'company_id': ob.company_id.id or False,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'rooms': list_obj, 'msg': 'Synchro chambres Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})



    @http.route(["/pos/config/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_config_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            config = request.env['pos.config'].sudo().search([])
            value = {}
            for ob in config:
                if not ob.config_token or len(ob.config_token) == 0:
                    ob.sudo().write({'config_token':str(time.time())})
                value = {'name': ob.name,
                         'is_installed_account_accountant': ob.is_installed_account_accountant,
                         'picking_type_id': ob.picking_type_id.id,
                         'use_existing_lots': ob.use_existing_lots,
                         'journal_id': ob.journal_id.id,
                         'invoice_journal_id': ob.invoice_journal_id.id,
                         'sequence_id': ob.sequence_id.id,
                         'sequence_line_id': ob.sequence_line_id.id,
                         'tip_product_id': ob.tip_product_id.id,
                         'config_token':ob.config_token,
                         'id': ob.id,
                         }
                list_obj.append(value)

            data.append({'config': list_obj, 'msg': 'Synchro pos config Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})


    @http.route(["/pos/restaurant/floor/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_restaurant_floor_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            resto_fl = request.env['restaurant.floor'].sudo().search([])
            value = {}
            for ob in resto_fl:
                if not ob.pos_config_id.config_token or len(ob.pos_config_id.config_token) == 0:
                    ob.pos_config_id.sudo().write({'config_token':str(time.time())})

                if not ob.resto_floor_token or len(ob.resto_floor_token) == 0:
                    ob.sudo().write({'resto_floor_token': str(time.time())})
                value = {'name': ob.name,
                         'pos_config_id': ob.pos_config_id.id,
                         'background_color': ob.background_color,
                         'sequence': ob.sequence,
                         'resto_floor_token': ob.resto_floor_token,
                         'config_token': ob.pos_config_id.config_token,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'resto_floor': list_obj, 'msg': 'Synchro pos resto floor Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})


    @http.route(["/pos/restaurant/table/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_restaurant_table_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            resto_tb = request.env['restaurant.table'].sudo().search([])
            value = {}
            for ob in resto_tb:
                if not ob.resto_table_token or len(ob.resto_table_token) == 0:
                    ob.sudo().write({'resto_table_token': str(time.time())})
                value = {'name': ob.name,
                         'floor_id': ob.floor_id.id,
                         'resto_floor_token': ob.floor_id.resto_floor_token,
                         'shape': ob.shape,
                         'position_h': ob.position_h,
                         'position_v': ob.position_v,
                         'width': ob.width,
                         'height': ob.height,
                         'seats': ob.seats,
                         'color': ob.color,
                         'active': ob.active,
                         'resto_table_token': ob.resto_table_token,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'resto_table': list_obj, 'msg': 'Synchro pos resto floor Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})


    @http.route(["/pos/method/payment/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_method_payment_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            pos_method = request.env['pos.payment.method'].sudo().search([])
            value = {}
            for ob in pos_method:
                if not ob.pos_payment_method_token or len(ob.pos_payment_method_token) == 0:
                    ob.sudo().write({'pos_payment_method_token': str(time.time())})
                value = {'name': ob.name,
                         'cash_journal_id': ob.cash_journal_id.id,
                         'journal_token': ob.cash_journal_id.journal_token,
                         'pos_payment_method_token': ob.pos_payment_method_token,
                         'receivable_account_id':ob.receivable_account_id.id,
                         'is_cash_count':ob.is_cash_count,
                         'agence_id':ob.agence_id.id,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'pos_method': list_obj, 'msg': 'Synchro pos resto floor Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})

    @http.route(["/account/journal/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def account_journal_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            journals = request.env['account.journal'].sudo().search([])
            value = {}
            for ob in journals:
                if not ob.journal_token or len(ob.journal_token) == 0:
                    ob.sudo().write({'journal_token': str(time.time())})
                value = {'name': ob.name,
                         'type': ob.type,
                         'journal_token': ob.journal_token,
                         'code': ob.code,
                         'sequence_number_next': ob.sequence_number_next,
                         'default_debit_account_id': ob.default_debit_account_id.id,
                         'default_credit_account_id': ob.default_credit_account_id.id,
                         'post_at':ob.post_at,
                         'is_treso_reel':ob.is_treso_reel,
                         'sequence_id':ob.sequence_id.id,
                         'agence_id': ob.agence_id.id,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'journals': list_obj, 'msg': 'Synchro Journal Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})

    @http.route(["/sequence/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def ir_sequence_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:

            val_data = post
            _logger.info("VAL............" + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []

            sequences = request.env['ir.sequence'].sudo().search([])
            value = {}
            for ob in sequences:
                value = {'name': ob.name,
                         'implementation': ob.implementation,
                         'code': ob.code,
                         'prefix': ob.prefix,
                         'suffix': ob.suffix,
                         'use_date_range': ob.use_date_range,
                         'padding': ob.padding,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'sequence': list_obj, 'msg': 'Synchro Sequence Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})



    @http.route(["/hotel/service/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_services_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            obj_data = dict()
            list_obj = []
            data = []
            _logger.info("Syn SERVICE all............................" + str(val_data))
            services = request.env['hotel.services'].sudo().search(
                ['|', ('company_id', '=', company.id), ('company_id', '=', False)])
            value = {}
            for ob in services:
                value = {'name': (ob.name or " "),
                         'is_surplus_product': ob.is_surplus_product,
                         'service_categ_id': ob.service_categ_id.id,
                         'list_price': ob.list_price,
                         'agence_id': ob.agence_id.id or False,
                         'company_id': ob.company_id.id or False,
                         'id': ob.id,
                         }
                list_obj.append(value)
            data.append({'services': list_obj, 'msg': 'Synchro services Success'})
            obj_data = dict(data[0])
            return json.dumps(obj_data)
        else:
            return json.dumps({'authorisation_auth': 1})


    @http.route(["/product/single/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def product_single_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            data = []
            prod_data = dict()

            line = self.set_boolean_dict(val_data)

            _logger.info("PROD.......DATA.........LINE.................." + str(val_data))

            p_temp = request.env['product.template'].sudo().search([('product_token', '=', line.get('product_token'))])

            if not p_temp:
                ptemp = request.env['product.template'].sudo().create(line)
            else:
                ptemp = self.get_product_by_token(line.get('product_token'))
                del line['id']
                if ptemp:
                    ptemp.sudo().write(line)


            data.append({'msg': 'Synchro Single Product Success','status':'success'})
            prod_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(prod_data)
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/product/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def product_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            _logger.info("SYN........PRODUCT....ALL........." + str(val_data))

            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            prod_data = dict()
            list_prod = []
            data = []
            products = request.env['product.template'].sudo().search(
                ['|', ('company_id', '=', company.id), ('company_id', '=', False)])

            product_qty = 0
            for p in products:
                product_token = False
                if not p.product_token or len(p.product_token) == 0:
                    p.write({'product_token': str(time.time())})
                list_prod.append({'name': (p.name or ""),
                                  'default_code': (p.default_code or ""),
                                  'list_price': int((p.list_price or 0)),
                                  'type': p.type,
                                  'categ_id': p.categ_id.id,
                                  'categ_stat_id': p.categ_stat_id.id,
                                  'available_in_pos': p.available_in_pos,
                                  'sale_ok': p.sale_ok,
                                  'purchase_ok': p.purchase_ok,
                                  'product_token':p.product_token,
                                  'id': p.id,
                                  })
                # _logger.info("prod.....................line.........."+str(p.name))

            data.append({'product': list_prod, 'msg': 'Synchro Product Success'})
            prod_data = dict(data[0])
            return json.dumps(prod_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/hotel/partner/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_partner_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])
            _logger.info("Syn Partner all............................"+str(val_data))
            partner_data = dict()
            list_part = []
            data = []
            partners = request.env['res.partner'].sudo().search( ['|', ('company_id', '=', company.id), ('company_id', '=', False)])

            for p in partners:
                birthday = False
                date_deliver = False
                if not p.partner_token or len(p.partner_token) == 0:
                    p.sudo().write({'partner_token': str(time.time())})
                    request.env.cr.commit()
                if p.birthday:
                    birthday = p.birthday.strftime('%Y-%m-%d')
                if p.date_deliver:
                    date_deliver = p.birthday.strftime('%Y-%m-%d')
                list_part.append({'name': p.name ,
                                     'city': p.city ,
                                     'company_type': p.company_type,
                                     'type': p.type,
                                     'street': p.street,
                                     'street2': p.street2,
                                     'state_id': p.state_id.id,
                                     'zip': p.zip,
                                     'country_id': p.country_id.id,
                                     'vat': p.vat,
                                     'phone': p.phone,
                                     'partner_token': p.partner_token,
                                     'email': p.email,
                                     'mobile': p.mobile,
                                     'website': p.website,
                                     'maiden_name': p.maiden_name,
                                     'birthday': birthday,
                                     'place_birthday': p.place_birthday,
                                     'country_resident_id': p.country_resident_id.id,
                                     'identification': p.identification or str(time.time()*10000),
                                     'date_deliver': date_deliver,
                                     'identification_place_deliver': p.identification_place_deliver,
                                     'folio': p.folio,
                                     'room': p.room,
                                     'agence_id': p.agence_id.id,
                                     'partner_ref': p.partner_ref,
                                     'id': p.id,
                                     })
            data.append({'partners': list_part, 'msg': 'Synchro Partenaires Success'})
            partner_data = dict(data[0])
            return json.dumps(partner_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/hotel/partner/single/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_partner_single_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            data = []
            line = self.set_boolean_dict(val_data)

            _logger.info("...PARTNER...... DATA....LINE......." + str(line))

            # obj = request.env['res.partner'].sudo().search([('name', '=', line.get('name'))])

            obj = request.env['res.partner'].sudo().search([('identification', '=', line.get('identification'))])
            obj2 = request.env['res.partner'].sudo().search([('partner_token', '=', line.get('partner_token'))])
            obj3 = request.env['res.partner'].sudo().search([('name', '=', line.get('name'))])

            # _logger.info("............OBJ............"+str(obj))
            # _logger.info("............OBJ............"+str(obj2))

            if not obj and not obj2 and not obj3:
                country_id = self.get_country_by_id(line.get('country_id'))
                country_resident_id = self.get_country_by_id(line.get('country_resident_id'))
                line.update({'country_id': country_id,
                             'country_resident_id': country_resident_id,
                             })

                _logger.info("...PARTNER...... DATA....LINE....CREATE..." + str(line))

                if 'id' in line:
                    del line['id']

                ob = request.env['res.partner'].sudo().create(line)

            else:
                # ob = request.env['res.partner'].browse(int(line.get('id')))
                objs = self.get_partner_by_token(line.get('partner_token'))
                if objs:
                    for ob in objs:

                        country_id = self.get_country_by_id(line.get('country_id'))
                        country_resident_id = self.get_country_by_id(line.get('country_resident_id'))
                        line.update({'country_id': country_id,
                                     'country_resident_id': country_resident_id})

                        _logger.info("...PARTNER...... DATA....LINE....UPDATE..." + str(line))

                        if 'id' in line:
                            del line['id']
                        ob.sudo().write(line)

            data.append({'msg': 'Synchro Partenaires Success','status':'success'})
            partner_data = dict(data[0])

            request.env.cr.commit()
            return json.dumps(partner_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/hotel/folio/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)
            _logger.info("FOLIO.....LINE.......DATA..." + str(line))

            obj = request.env['hotel.folio'].sudo().search([('folio_token', '=', line.get('folio_token'))])
            if not obj:
                partner = self.get_partner_by_token(line.get('partner_token'))
                user = self.get_res_users_by_token(line.get('user_token'))
                partner_company = self.get_partner_by_token(line.get('partner_company_token'))
                line.update({'partner_id':partner.id})
                line.update({'user_id':user.id})

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id':agence })

                if partner_company:
                    line.update({'partner_company_id': partner_company.id})

                del line['partner_token']
                del line['partner_company_token']
                del line['user_token']
                if 'id' in line:
                    del line['id']
                _logger.info("FOLIO.....LINE.......DATA......CREATE.." + str(line))

                ob = request.env['hotel.folio'].sudo().create(line)
            else:
                ob = self.get_folio_by_token(line.get('folio_token'))
                user = self.get_res_users_by_token(line.get('user_token'))
                partner = self.get_partner_by_token(line.get('partner_token'))
                partner_company = self.get_partner_by_token(line.get('partner_company_token'))

                line.update({'partner_id': partner.id})
                line.update({'user_id': user.id})

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id': agence})

                if 'id' in line:
                    del line['id']
                del line['partner_token']
                del line['partner_company_token']
                del line['user_token']

                _logger.info("FOLIO.....LINE.......DATA......UPDATE....OB." + str(ob.id))
                _logger.info("FOLIO.....LINE.......DATA......UPDATE.." + str(line))

                if partner_company:
                    line.update({'partner_company_id': partner_company.id})

                ob.sudo().write(line)

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Folio Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/hotel/folio/line/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_line_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)
            tax_id = []
            _logger.info("...FOLIO.....LINE..... DATA....LINE......." + str(line))
            obj = request.env['hotel.folio.line'].sudo().search([('folio_line_token', '=', line.get('folio_line_token'))])
            if not obj:
                folio = self.get_folio_by_token(line.get('folio_token'))
                product = self.get_product_product_by_token(line.get('product_token'))
                room = self.get_room_by_token(line.get('room_token'))

                list_tax = line.get('list_tax').split(";")
                for tx in list_tax:
                    if len(tx) != 0:
                        tax_id.append(int(tx))
                line.update({'tax_id': [(6, 0, tax_id)]})

                line.update({'product_id': room.product_id.id})
                line.update({'product_uom': room.product_id.uom_id.id})
                line.update({'room_id': room.id})


                del line['folio_token']
                del line['product_token']
                del line['list_tax']
                del line['room_token']
                if 'id' in line:
                    del line['id']

                _logger.info("...FOLIO.....LINE..... DATA....LINE.....CREATE.." + str(line))
                folio.sudo().write({'room_line_ids':[(0,0,line)]})
                folio.sudo().update_compute()
            else:
                ob = self.get_folio_line_by_token(line.get('folio_line_token'))
                product = self.get_product_product_by_token(line.get('product_token'))
                room = self.get_room_by_token(line.get('room_token'))
                list_tax = line.get('list_tax').split(";")
                for tx in list_tax:
                    if len(tx) != 0:
                        tax_id.append(int(tx))
                line.update({'tax_id': [(6, 0, tax_id)]})

                line.update({'product_id': room.product_id.id})
                line.update({'product_uom': room.product_id.uom_id.id})
                line.update({'room_id': room.id})

                del line['folio_token']
                del line['product_token']
                del line['list_tax']
                del line['room_token']

                if 'id' in line:
                    del line['id']
                ob.sudo().write(line)

                folio = self.get_folio_by_token(line.get('folio_token'))
                if folio:
                    folio.sudo().update_compute()

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Folio Line Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/folio/line/service/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_line_service_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)
            # _logger.info("LIST_________PARTNER........" + str(list_partner))
            tax_id = []

            _logger.info("...FOLIO.....LINE..SERVICE... DATA....LINE......." + str(line))
            obj = request.env['hotel.service.line'].sudo().search([('line_service_token', '=', line.get('line_service_token'))])
            if not obj:
                folio = self.get_folio_by_token(line.get('folio_token'))
                product = self.get_product_product_by_token(line.get('product_token'))

                list_tax = line.get('list_tax').split(";")
                for tx in list_tax:
                    if len(tx) != 0:
                        tax_id.append(int(tx))
                line.update({'tax_id': [(6, 0, tax_id)]})

                line.update({'product_id': product.id})

                if 'id' in line:
                    del line['id']
                del line['folio_token']
                del line['product_token']
                del line['list_tax']
                folio.sudo().write({'service_line_ids': [(0, 0, line)]})
            else:
                ob = self.get_folio_line_service_by_token(line.get('line_service_token'))
                product = self.get_product_product_by_token(line.get('product_token'))

                list_tax = line.get('list_tax').split(";")
                for tx in list_tax:
                    if len(tx) != 0:
                        tax_id.append(int(tx))
                line.update({'tax_id': [(6, 0, tax_id)]})

                line.update({'product_id': product.id})
                del line['folio_token']
                del line['product_token']
                del line['list_tax']
                if 'id' in ob:
                    del line['id']
                del line['folio_token']
                ob.sudo().write(line)

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Folio Line Service Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/folio/payment/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_payment_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)

            _logger.info("...FOLIO.....LINE..PAYMENT... DATA....LINE......." + str(line))

            obj = request.env['account.payment'].sudo().search( [('paiement_token', '=', line.get('paiement_token'))])
            if not obj:

                folio = self.get_folio_by_token(line.get('folio_token'))
                partner = self.get_partner_by_token(line.get('partner_token'))
                journal = self.get_journal_by_id(line.get('journal_id'))
                journal = self.get_journal_by_token(line.get('journal_token'))
                ac_pay_method = self.get_account_payment_method_by_id(line.get('payment_method_id'))

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id': agence})

                line.update({'partner_id':partner.id,
                             'journal_id':journal.id,
                             'payment_method_id':ac_pay_method.id,
                             'company_id':company.id,
                             'currency_id':company.currency_id.id,
                             'state': 'draft',
                             })
                if folio:
                    line.update({'folio_id': folio.id,
                                 })
                del line['partner_token']
                del line['folio_token']
                del line['journal_token']

                _logger.info("...FOLIO.....LINE..PAYMENT... DATA....LINE...CREATE...." + str(line))
                ob = request.env['account.payment'].sudo().create(line)
                ob.post()
                if folio:
                    folio.sudo().update_compute()
            else:
                ob = self.get_payment_by_token(line.get('paiement_token'))

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id': agence})


                if line.get('state') in ['draft']:
                    ob.sudo().action_draft()
                if line.get('state') in ['cancelled']:
                    ob.sudo().action_draft()
                    ob.sudo().cancel()
                if line.get('state') not in ['draft', 'cancelled'] and ob.amount != int(float(line.get('amount'))):
                    ob.sudo().action_draft()
                    folio = self.get_folio_by_token(line.get('folio_token'))
                    partner = self.get_partner_by_token(line.get('partner_token'))
                    journal = self.get_journal_by_id(line.get('journal_id'))
                    ac_pay_method = self.get_account_payment_method_by_id(line.get('payment_method_id'))

                    line.update({'partner_id': partner.id,
                                 'journal_id': journal.id,
                                 'payment_method_id': ac_pay_method.id,
                                 'company_id': company.id,
                                 'currency_id': company.currency_id.id,
                                 })
                    if folio:
                        line.update({'folio_id': folio.id,
                                     })

                    del line['partner_token']
                    del line['folio_token']
                    del line['journal_token']
                    if 'id' in line:
                        del line['id']

                    _logger.info("...FOLIO.....LINE..PAYMENT... DATA....LINE....UPDATE..." + str(line))
                    ob.sudo().write(line)
                    ob.post()

                    if folio:
                        folio.sudo().update_compute()

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Payment Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/folio/move/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_move_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)

            _logger.info("...FOLIO...MOVE.. DATA....LINE......." + str(line))

            obj = request.env['account.move'].sudo().search([('move_token', '=', line.get('move_token'))])

            if not obj:
                folio = self.get_folio_by_token(line.get('folio_token'))
                partner = self.get_partner_by_token(line.get('partner_token'))
                journal = self.get_journal_by_id(line.get('journal_id'))

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id': agence})

                line_moves_line = line.get('list_move_lines')
                line_moves_line = line_moves_line.split(";")
                line_move_line_value = []
                for dd in line_moves_line:
                    if len(dd) != 0:
                        line_move_line_value.append( ast.literal_eval (dd))

                _logger.info("LINE.MOVE.....DD........"+str(line_move_line_value))

                for m_line in line_move_line_value:
                    tax_id = []
                    product = self.get_product_product_by_token(m_line.get('product_token'))
                    list_tax = m_line.get('list_tax').split(";")
                    for tx in list_tax:
                        if len(tx) != 0:
                            tax_id.append(int(tx))

                    if len(tax_id) != 0:
                        m_line.update({'tax_ids': [(6, 0, tax_id )]})

                    if product:
                        m_line.update({'product_id':product.id})
                        m_line.update({'account_id': product.categ_id.property_account_income_categ_id.id })
                    if not product:
                        m_line.update({'product_id': False})
                        m_line.update({'account_id': False})
                        m_line.update({'price_unit': False})
                        del m_line['discount']

                    del m_line['list_tax']
                    del m_line['move_token']
                    del m_line['product_token']

                    _logger.info("LINE.MOVE.....DD.....DICT .....UPDATE..." + str(line_move_line_value))

                line.update({'partner_id': partner.id,
                              'journal_id': journal.id,
                              'currency_id': company.currency_id.id,
                              'invoice_payment_term_id': int(float(line.get('invoice_payment_term_id'))),
                              'company_id': company.id,
                              })

                if line.get('invoice_payment_term_id') == 0:
                    line.update({'invoice_payment_term_id': False})

                if folio:
                    line.update({'folio_id':folio.id,
                                 'invoice_origin':folio.order_id.name})

                else:
                    sale = self.get_sale_order_by_token(line.get('invoice_origin_token'))
                    pur = self.get_purchase_order_by_token(line.get('invoice_origin_token'))
                    if sale:
                        line.update({'invoice_origin': sale.name})
                    if pur:
                        line.update({'invoice_origin': pur.name})


                del line['list_move_lines']
                del line['partner_token']
                del line['folio_token']

                _logger.info("......FOLIO........MOVE......DATA........LINE...CREATE..........."+str(line))

                ob = request.env['account.move'].sudo().create(line)
                ob.sudo().write({'narration': "Les modes de paiement sont :\n"
                                                "- les chèques de banque certifiés,  - Orange Money, \n "
                                                "- les virements bancaires, - MTN Mobile Money, \n "
                                                "- les espèces à la réception de l'hôtel.\n"})
                for m_line in line_move_line_value:
                    ob.sudo().write({'invoice_line_ids': [(0,0, m_line )],})

                # Add Paiment POS Partner In Invoice
                for pos in ob.pos_order_folio:
                    if not pos.is_surplus_folio:
                        for payment in pos.payment_ids:
                            if payment.payment_method_id.id in [
                                request.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,
                                request.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id]:
                                pos_order_folio = request.env['hotel.folio.pos.order'].search(
                                    [('pos_order_id', '=', pos.id), ('move_id', '=', ob.id)])
                                if pos_order_folio:
                                    pos_order_folio.write({'amount': payment.amount})
                                else:
                                    invoice.write({'hotel_folio_pos_ids': [(0, 0, {'pos_order_id': pos.id,
                                                                                   'partner_id': pos.partner_id.id,
                                                                                   'amount': payment.amount,
                                                                                   'folio_id': folio.id,
                                                                                   'date': pos.date_order,
                                                                                   'move_id': invoice.id
                                                                                   })]})

                ob.sudo().update_amount_total_folio()
                ob.sudo().action_post()
                if folio:
                    folio.sudo().update_compute()

            else:

                if 'id' in line:
                    del line['id']
                # ob.sudo().write(line)

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Folio Move Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/pos/session/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_session_synchronized(self, **post):

        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)

            _logger.info("...POS.....SESSION... DATA....LINE......." + str(line))

            obj = request.env['pos.session'].sudo().search([('session_token', '=', line.get('session_token'))])
            if not obj:

                config = self.get_pos_config_by_token(line.get('config_token'))
                user = self.get_res_users_by_token(line.get('user_token'))

                line.update({'config_id': config.id,
                             'user_id':user.id,
                             })

                del line['config_token']
                del line['user_token']
                if 'id' in line:
                    del line['id']
                _logger.info("...FOLIO.....LINE..POS ..CONFIG... DATA....LINE...CREATE...." + str(line))

                ob = request.env['pos.session'].sudo().create(line)

            else:
                ob = self.get_pos_session_by_token(line.get('session_token'))
                config = self.get_pos_config_by_token(line.get('config_token'))
                user = self.get_res_users_by_token(line.get('user_token'))

                line.update({'config_id': config.id,
                             'user_id': user.id,
                             })

                del line['config_token']
                del line['user_token']

                if 'id' in line:
                    del line['id']

                _logger.info("...FOLIO.....LINE..POS.SESSIION... DATA....LINE....UPDATE..." + str(line))
                ob.sudo().write(line)


            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Pos Session Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)
        else:
            return json.dumps({'authorisation_error': 1})

    @http.route(["/pos/order/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def pos_order_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == HOTELDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            company = self.get_company_by_token(request.httprequest.headers["company_token"])

            line = self.set_boolean_dict(val_data)

            _logger.info("...POS.. DATA....LINE......." + str(line))

            obj = request.env['pos.order'].sudo().search([('pos_token', '=', line.get('pos_token'))])

            if not obj:
                folio = self.get_folio_by_token(line.get('folio_token'))
                partner = self.get_partner_by_token(line.get('partner_token'))
                s_sessions = self.get_pos_session_by_token(line.get('session_token'))
                table = self.get_pos_resto_table_by_token(line.get('resto_table_token'))
                user = self.get_res_users_by_token(line.get('user_token'))

                agence = False
                if line.get('agence_id'):
                    agence = int(line.get('agence_id'))
                line.update({'agence_id': agence})

                list_pos_lines = line.get('list_pos_lines')
                list_pos_lines = list_pos_lines.split(";")
                line_pos_line_value = []
                for dd in list_pos_lines:
                    if len(dd) != 0:
                        line_pos_line_value.append(ast.literal_eval(dd))

                _logger.info("LINE.POS.....DD........" + str(line_pos_line_value))

                for m_line in line_pos_line_value:
                    tax_id = []
                    product = self.get_product_product_by_token(m_line.get('product_token'))
                    list_tax = m_line.get('list_tax').split(";")
                    for tx in list_tax:
                        if len(tx) != 0:
                            tax_id.append(int(tx))

                    if len(tax_id) != 0:
                        m_line.update({'tax_ids_after_fiscal_position': [(6, 0, tax_id)]})

                    if product:
                        m_line.update({'product_id': product.id})
                        # m_line.update({'account_id': product.categ_id.property_account_income_categ_id.id})

                    del m_line['list_tax']
                    del m_line['pos_token']
                    del m_line['product_token']

                    _logger.info("LINE.POS.....DD.....DICT .....UPDATE..." + str(line_pos_line_value))

                #pool Payment

                list_payment_lines = line.get('list_pos_payment_lines')
                list_payment_lines = list_payment_lines.split(";")
                line_payment_line_value = []
                for dd in list_payment_lines:
                    if len(dd) != 0:
                        line_payment_line_value.append(ast.literal_eval(dd))

                _logger.info("LINE.POS..PAYMENT...DD........" + str(line_payment_line_value))

                for m_line in line_payment_line_value:

                    method = self.get_pos_payment_method_by_token(m_line.get('pos_payment_method_token'))
                    session = self.get_pos_session_by_token(m_line.get('session_token'))
                    if method:
                        m_line.update({'payment_method_id': method.id})

                    del m_line['session_token']
                    del m_line['pos_payment_method_token']


                    _logger.info("LINE.POS...PAYMENT..DD.....DICT .....UPDATE..." + str(line_payment_line_value))

                line.update({'partner_id': partner.id,
                             'session_id': s_sessions.id,
                             'table_id':table.id,
                             'user_id': user.id,
                             })
                if folio:
                    line.update({'folio_id': folio.id,
                                 })

                del line['partner_token']
                del line['folio_token']
                del line['resto_table_token']
                del line['session_token']
                del line['user_token']
                del line['list_pos_lines']
                del line['list_pos_payment_lines']

                _logger.info("......LINE........POS......DATA........LINE...CREATE..........." + str(line))

                ob = request.env['pos.order'].sudo().create(line)

                for line in line_pos_line_value:
                    ob.sudo().write({'lines': [(0, 0, line)], })


                for p_line in line_payment_line_value:
                    ob.sudo().write({'payment_ids': [(0, 0, p_line)], })

                for l_line in ob.lines:
                    l_line.sudo()._compute_amount_line_all()

                ob.sudo()._onchange_amount_all()
                ob.sudo().action_pos_order_paid()
                if folio:
                    folio.sudo().update_compute()

            else:

                if 'id' in line:
                    del line['id']
                # ob.sudo().write(line)

            folio_data = dict()
            list_part = []
            data = []
            data.append({'msg': 'Synchro Folio POS ORDER Success'})
            folio_data = dict(data[0])
            request.env.cr.commit()
            return json.dumps(folio_data)

        else:
            return json.dumps({'authorisation_error': 1})