# -*- coding: utf-8 -*-

'''
Created on 08 Mai. 2020

@author: DESTER
'''

import json
import logging
import pprint
import urllib
import werkzeug
import requests
import uuid
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import models, fields, api
from odoo import http
from odoo.http import Response
from odoo.exceptions import UserError, AccessError, ValidationError, MissingError
from odoo.http import request
from odoo.tools.translate import _
_logger = logging.getLogger(__name__)

class BtpMPushDataSynchronized(http.Controller):
    """
    """
    AUTH_TOKEN_KEY = "9pmaa6bd8b6b42949ed088fc99b213@2020587511"

    def get_boolean_value(self, value):
        if value == 'True':
            return True
        if value == 'False':
            return False
        return value

    def get_partner_objet(self, id_objet):
        partner_token = uuid.uuid4().hex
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
                          'type': (p.company_type or ""),
                          'website': (p.website or "")})

            return json.dumps(objet)
        return json.dumps([{}])

    def get_company_objet(self, id_objet):
        objet = []
        company_token = uuid.uuid4().hex
        if id_objet != False:
            p = request.env['res.company'].sudo().browse(id_objet)
            if p.company_token == False:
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

    def get_project_objet_by_token(self, token):
        objet = []

        if token != False:
            project = request.env['project.project'].sudo().search([('project_token_identify', '=', token),('is_synchronized','=',True)])
            objet.append({'project_name': (project.name or ""),
                          'project_number': (project.btp_site_construction_number or ""),
                          'project_partner': self.get_partner_objet(project.partner_id.id),
                          'project_object': (project.object or ""),
                          'project_description': (project.description or ""),
                          'project_token': (project.project_token_identify or ""),
                          'project_company': (project.company_id.name or ""),
                          })
            return json.dumps(objet)
        return json.dumps([{}])


    def get_project_objet_by_code(self, code):
        objet = []
        if code != False:
            project = request.env['project.project'].sudo().search([('btp_site_construction_number', '=', code),('is_synchronized','=',True)])
            objet.append({'project_name': (project.name or ""),
                          'project_number': (project.btp_site_construction_number or ""),
                          'project_partner': self.get_partner_objet(project.partner_id.id),
                          'project_object': (project.object or ""),
                          'project_description': (project.description or ""),
                          'project_token': (project.project_token_identify or ""),
                          'project_company': (project.company_id.name or ""),
                          })
            return json.dumps(objet)
        return json.dumps([{}])

    def get_company_by_token(self, token):
        return request.env['res.company'].sudo().search([('company_token','=',token)])

    def get_res_users_by_token(self, token):
        return request.env['res.users'].sudo().search([('user_token','=',token)])

    def get_product_by_code(self, code):
        prod = request.env['product.template'].sudo().search([('default_code', '=', code)])
        for p in prod:
            pp = request.env['product.product'].sudo().search([('product_tmpl_id', '=', p.id)], limit=1)
            return pp
        return False

    def get_partner_by_token(self, token):
        res = request.env['res.partner'].sudo().search([('partner_token', '=', token)])
        if res:
            return res
        return False

    def get_project_by_token(self, token):
        res = request.env['project.project'].sudo().search([('project_token_identify', '=', token)])
        if res:
            return res
        return False

    def get_expense_by_token(self, token):
        res = request.env['hr.expense'].sudo().search([('expense_token', '=', token)])
        if res:
            return res
        return False

    def get_user_by_login(self, login):
        res = request.env['res.users'].sudo().search([('login', '=', login)])
        if res:
            return res.id
        return False

    def get_user_by_id(self, id_user):
        res = request.env['res.users'].sudo().search([('id', '=', id_user)])
        if res:
            return res
        return False

    def get_employee_by_user_id(self, user_id):
        res = request.env['hr.employee'].sudo().search([('user_id', '=', user_id)])
        if res:
            return res
        return False

    def get_stockconsumed_by_token(self, token):
        res = request.env['btp.resource.stock.consumed'].sudo().search([('stock_synchro_token', '=', token)])
        if res:
            return res
        return False

    def get_material_tracking_by_token(self, token):
        res = request.env['material.tracking'].sudo().search([('material_token', '=', token)])
        if res:
            return res
        return False

    def get_employee_by_token(self, token):
        res = request.env['hr.employee'].sudo().search([('employee_token', '=', token)])
        if res:
            return res
        return False

    def get_hackpaiement_by_token(self, token):
        res = request.env['hr.hack.payment'].sudo().search([('hackpaiement_token', '=', token)])
        if res:
            return res
        return False

    def get_activity_by_token(self, token):
        res = request.env['project.activity'].sudo().search([('activity_token_identify', '=', token)])
        if res:
            return res
        return False

    def get_activity_by_id(self, id_activity):
        res = request.env['project.activity'].sudo().search([('id', '=', id_activity)])
        if res:
            return res
        return False


    def create_device_synchronized(self, name, device_number):
        request.env['project.device.synchronized'].sudo().create({'name': name,
                                                                  'synchronized_auth': True,
                                                                  'last_date_synch': datetime.datetime.now(),
                                                                  'device_number': device_number,
                                                                  })

    def test_device_authorization(self, device_number):
        return request.env['project.device.synchronized'].sudo().search([('device_number', '=', device_number)])


    @http.route(["/server/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def server_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if not self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                self.create_device_synchronized(self.get_boolean_value(val_data.get("name")),
                                            self.get_boolean_value(val_data.get("device_number")))
            server_data = dict()
            id_comp = self.get_boolean_value(val_data.get("id_company"))
            server_data = {
                'company': self.get_company_objet(int(id_comp))
            }
            return json.dumps(server_data)
        else:
            return json.dumps({'authorisation_error': 1})


    # fonction de première synchronisation
    @http.route(["/project/synchronized"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def project_pushdata_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                code = self.get_boolean_value(val_data.get("project_code"))
                project = request.env['project.project'].sudo().search([('btp_site_construction_number', '=', code),('is_synchronized','=',True)])
                if len(project) != 0:
                    project_json = dict()
                    project_json = {
                        'project': self.get_project_objet_by_code(code),
                        'partner': self.get_partner_objet(project.partner_id.id),
                        'company': self.get_company_objet(project.company_id.id),
                    }
                    return json.dumps(project_json)
                else:
                    return json.dumps({'application_error': 'Code projet incorrect'})
            else:
                return json.dumps({'authorisation_auth': 1})
        else:
            return json.dumps({'authorisation_error': 1})

    # fonction de première synchronisation
    @http.route(["/activity/synchronized"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def activity_pushdata_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):

                company = self.get_company_by_token(val_data.get('company_token', False))
                project = request.env['project.project'].sudo().search(
                    ['|', ('company_id', '=', company.id), ('company_id', '=', False), ('is_synchronized', '=', True)])
                activities = None
                for p in project:
                    activities = request.env['project.activity'].sudo().search([('project_id', 'in', project.ids) ])
                act_data = dict()
                list_act = []
                data = []
                for a in activities:
                    list_act.append({'activity_name': (a.name or ""),
                                     'activity_token': (a.activity_token_identify or ""),
                                     'project_code': (a.project_id.btp_site_construction_number),
                                     'project_token': (a.project_id.project_token_identify),
                                     })
                data.append({'activity': list_act})
                act_data = dict(data[0])
                return json.dumps(act_data)
            else:
                return json.dumps({'authorisation_auth': "Authaurisation desactivé"})
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/product/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def product_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                company = self.get_company_by_token(val_data.get('company_token', False))
                prod_data = dict()
                list_prod = []
                data = []
                products = request.env['product.template'].sudo().search(['|',('company_id', '=', company.id),('company_id','=',False),('is_synchronized','=',True)])
                for p in products:
                    list_prod.append({'product_name': (p.name or ""),
                                      'product_code': (p.default_code or ""),
                                      'product_price_unit': int((p.list_price or 0)),
                                      'product_cost': int((p.standard_price or 0)),
                                      })
                data.append({'product': list_prod})
                prod_data = dict(data[0])
                return json.dumps(prod_data)
            else:
                return json.dumps({'authorisation_auth': 1})
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/employee/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def employee_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                company = self.get_company_by_token(val_data.get('company_token', False))
                emp_data = dict()
                list_emp = []
                data = []
                employees = request.env['hr.employee'].sudo().search(
                    ['|', ('company_id', '=', company.id), ('company_id', '=', False), ('is_synchronized', '=', True)])
                for emp in employees:
                    employee_token = uuid.uuid4().hex
                    if emp.employee_token == False:
                        emp.write({'employee_token': employee_token})
                    list_emp.append({'employee_name': (emp.name or ""),
                                     'employee_token': (emp.employee_token or ""),
                                     })
                data.append({'employee': list_emp})
                emp_data = dict(data[0])
                return json.dumps(emp_data)
            else:
                return json.dumps({'authorisation_auth': "Authaurisation desactivé"})
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/partner/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def partner_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                company = self.get_company_by_token(val_data.get('company_token', False))
                partner_data = dict()
                list_partner = []
                data = []
                partners = request.env['res.partner'].sudo().search(['|',('company_id', '=', company.id),('company_id','=',False),('is_synchronized','=',True)])
                for p in partners:
                    partner_token = uuid.uuid4().hex
                    if p.partner_token == False:
                        p.sudo().write({'partner_token': (partner_token or "")})
                    list_partner.append({'name': (p.name or " "),
                                         'street': (p.street or ""),
                                         'city': (p.city or ""),
                                         'zip': (p.zip or ""),
                                         'country_id': (p.country_id.id or False),
                                         'country_name': (p.country_id.name or ""),
                                         'phone': (p.phone or ""),
                                         'email': (p.email or ""),
                                         'partner_token': (p.partner_token or ""),
                                         'type': (p.company_type or ""),
                                         'website': (p.website or "")})
                data.append({'partner': list_partner})
                partner_data = dict(data[0])
                return json.dumps(partner_data)
            else:
                return json.dumps({'authorisation_auth': 1})
        else:
            return json.dumps({'authorisation_error': 1})

    @http.route(["/users/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def users_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                company = self.get_company_by_token(val_data.get('company_token', False))
                login = val_data.get('user_login', False)
                user_data = dict()
                list_users = []
                data = []
                users = request.env['res.users'].sudo().search(['|',('company_id', '=', company.id),('company_id','=',False),('login','=',login)])

                for r in users:
                    user_token = r.id
                    # if r.user_token == False:
                    #     r.sudo().write({'user_token': (user_token or "")})
                    list_users.append({'login': (r.login or " "),
                                       'name': (r.name or ""),
                                       'email': (r.email or ""),
                                       'user_token': (user_token or "")
                                       })
                data.append({'users': list_users})
                user_data = dict(data[0])
                return json.dumps(user_data)
            else:
                return json.dumps({'authorisation_auth': 1})
        else:
            return json.dumps({'authorisation_error': 1})



    @http.route(["/stock/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def stock_consummed_create(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                result_json = dict()
                list_result = []
                data = []
                company = self.get_company_by_token(val_data.get('company_token', False))
                product = self.get_product_by_code(self.get_boolean_value(val_data.get("product_ref", False)))
                project = self.get_project_by_token(self.get_boolean_value(val_data.get("project_token", False)))
                user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))

                date_stock = self.get_boolean_value(val_data.get("date_stock", False))
                if date_stock:
                    # date_stock = parser.parse(date_stock).strftime('%Y-%m-%d')
                    date_stock = datetime.strptime(date_stock, "%d-%m-%Y").strftime('%Y-%m-%d')

                if self.get_stockconsumed_by_token(
                        self.get_boolean_value(val_data.get("stock_token", False))) == False or len(
                        self.get_stockconsumed_by_token(
                                self.get_boolean_value(val_data.get("stock_token", False)))) == 0:
                    if project and product:
                        vals_list = {
                            'product_id': product.id,
                            'project_id': project.id,
                            'company_id': company.id,
                            'user_id':user,
                            'date': date_stock,
                            'quantity_init': self.get_boolean_value(val_data.get("qty_init")),
                            'quantity_deliver': self.get_boolean_value(val_data.get("qty_deliver")),
                            'quantity_consumed': self.get_boolean_value(val_data.get("qty_consumed")),
                            'quantity_rest': self.get_boolean_value(val_data.get("qty_rest")),
                            'stock_synchro_token': self.get_boolean_value(val_data.get("stock_token")),
                            'location_source_id': project.stock_location_id.id,
                            'location_dest_id': request.env.ref("stock.stock_location_customers").id,

                        }
                        stock_object = request.env['btp.resource.stock.consumed'].sudo().create(vals_list)

                        list_result.append({'status': 'ok', 'id_insert': stock_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if project == False:
                            list_result.append({'status': 'error_project_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        if product == False:
                            list_result.append({'status': 'error_product_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_stock_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/expense/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def expense_create(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                result_json = dict()
                list_result = []
                data = []
                company = self.get_company_by_token(val_data.get('company_token', False))
                project = self.get_project_by_token(self.get_boolean_value(val_data.get("project_token", False)))
                date_expense = self.get_boolean_value(val_data.get("date_expense", False))
                activity = False
                activitie = self.get_activity_by_token(self.get_boolean_value(val_data.get("activity_token", False)))
                if activitie:
                    activity = activitie.id

                if date_expense:
                    date_expense = datetime.strptime(date_expense, "%d-%m-%Y").strftime('%Y-%m-%d')
                if self.get_expense_by_token(
                        self.get_boolean_value(val_data.get("expense_token", False))) == False or len(
                        self.get_expense_by_token(
                                self.get_boolean_value(val_data.get("expense_token", False)))) == 0:
                    user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))
                    employee = False
                    if user:
                        employee = self.get_employee_by_user_id(user)
                    if project and employee:
                        vals_expense = {
                            'product_id': request.env.ref("project_managment.product_product_fixed_cost").id,
                            'project_id': project.id,
                            'activity_id': activity,
                            'company_id': company.id,
                            'name': self.get_boolean_value(val_data.get("name", "")),
                            'date': date_expense,
                            'unit_amount': self.get_boolean_value(val_data.get("unit_amount", 0)),
                            'quantity': 1,
                            'employee_id': employee.id,
                            'partner_id': company.partner_id.id,
                            'payment_mode': 'company_account',
                            'expense_token':self.get_boolean_value(val_data.get("expense_token", "")),
                        }
                        expense_object = request.env['hr.expense'].sudo().create(vals_expense)
                        vals_expense_sheet = {
                            'expense_line_ids':[(4, expense_object.id)],
                            'employee_id':employee.id,
                            'payment_mode':'company_account',
                            'user_id': self.get_user_by_id(6).id,
                            'name': self.get_boolean_value(val_data.get("name", "")),
                        }
                        expense_sheet_object = request.env['hr.expense.sheet'].sudo().create(vals_expense_sheet)
                        expense_sheet_object.sudo().action_submit_sheet()
                        list_result.append({'status': 'ok', 'id_insert': expense_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if project == False:
                            list_result.append({'status': 'error_project_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        if employee == False:
                            list_result.append({'status': 'error_employee_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_expense_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})


    @http.route(["/purchase/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def purchase_create(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                result_json = dict()
                list_result = []
                data = []
                company = self.get_company_by_token(val_data.get('company_token', False))
                project = self.get_project_by_token(self.get_boolean_value(val_data.get("project_token", False)))

                if self.get_purchase_by_token(
                        self.get_boolean_value(val_data.get("purchase_token", False))) == False or len(
                        self.get_purchase_by_token(self.get_boolean_value(val_data.get("purchase_token", False)))) == 0:
                    partner = self.get_partner_by_token(self.get_boolean_value(val_data.get("partner_token", False)))
                    user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))

                    purchase_line_data = self.get_boolean_value(val_data.get("purchase_line", False))

                    _logger.info("Purchase line before" + str(purchase_line_data))
                    t_purchase_line_data = purchase_line_data.split(';')

                    date_order = self.get_boolean_value(val_data.get("date_order", False))
                    if date_order:
                        date_order = datetime.strptime(date_order, "%d-%m-%Y").strftime('%Y-%m-%d'),
                    if project and partner:
                        vals_purchase = {
                            'partner_id': partner.id,
                            'project_id': project.id,
                            'company_id': company.id,
                            'date_order': date_order,
                            'user_id': user,
                            'purchase_token': self.get_boolean_value(val_data.get("purchase_token", False)),
                        }
                        purchase_object = request.env['purchase.order'].sudo().create(vals_purchase)
                        if len(purchase_line_data) > 0:
                            for line in t_purchase_line_data:
                                if len(line) > 0:
                                    val_line = eval(line)
                                    product = self.get_product_by_code(val_line.get('product_ref'))
                                    vals_purchase_lines = {
                                        'order_id': purchase_object.id,
                                        'name': product.name,
                                        'date_planned': date_order,
                                        'product_id': product.id,
                                        'name': product.name,
                                        'product_uom': product.uom_po_id.id,
                                        'product_qty': val_line.get('quantity'),
                                        'price_unit': val_line.get('price_unit'),
                                    }
                                    purchase_line_object = request.env['purchase.order.line'].sudo().create(
                                        vals_purchase_lines)

                        list_result.append({'status': 'ok', 'id_insert': purchase_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if project == False:
                            list_result.append({'status': 'error_project_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        if partner == False:
                            list_result.append({'status': 'error_partner_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_purchase_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})



    @http.route(["/material/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def material_tracking_create(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post

            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):

                _logger.info(val_data)
                result_json = dict()
                list_result = []
                data = []
                company = self.get_company_by_token(val_data.get('company_token', False))
                product = self.get_product_by_code(self.get_boolean_value(val_data.get("product_ref", False)))
                project = self.get_project_by_token(self.get_boolean_value(val_data.get("project_token", False)))
                user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))

                date_mat = self.get_boolean_value(val_data.get("date", False))
                if date_mat:
                    date_mat = datetime.strptime(date_mat, "%d-%m-%Y").strftime('%Y-%m-%d')

                if self.get_material_tracking_by_token(
                        self.get_boolean_value(val_data.get("material_token", False))) == False or len(
                    self.get_material_tracking_by_token(
                        self.get_boolean_value(val_data.get("material_token", False)))) == 0:
                    if project and product:
                        mouvment_val = "inplace"
                        mouvment = self.get_boolean_value(val_data.get("mouvement"))
                        if mouvment == "entrée":
                            mouvment_val = "in"
                        if mouvment == "sortie":
                            mouvment_val = "out"
                        etat_vall = ""
                        etat = self.get_boolean_value(val_data.get("etat"))
                        if etat == "en marche":
                            etat_vall = "good"
                        if etat == "en panne":
                            etat_vall = "bad"

                        vals_list = {
                            'product_id': product.id,
                            'project_id': project.id,
                            'company_id': company.id,
                            'user_id': user,
                            'date_mouvement': date_mat,
                            'quantity': self.get_boolean_value(val_data.get("quantity")),
                            'mouvement': mouvment_val,
                            'origin': self.get_boolean_value(val_data.get("origin")),
                            'destination': self.get_boolean_value(val_data.get("destination")),
                            'material_token': self.get_boolean_value(val_data.get("material_token")),
                            'place_now': self.get_boolean_value(val_data.get("place_now")),
                            'status': etat_vall,
                            'latitude': self.get_boolean_value(val_data.get("latitude")),
                            'longitude': self.get_boolean_value(val_data.get("longitude")),
                        }
                        mat_object = request.env['material.tracking'].sudo().create(vals_list)

                        list_result.append({'status': 'ok', 'id_insert': mat_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if project == False:
                            list_result.append({'status': 'error_project_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        if product == False:
                            list_result.append({'status': 'error_product_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_mat_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})



    @http.route(["/expense/get/status"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def expense_get_status(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                _logger.info(val_data)
                result_json = dict()
                list_result = []
                data = []

                if self.get_expense_by_token(self.get_boolean_value(val_data.get("expense_token", False))):
                    expense = self.get_expense_by_token(self.get_boolean_value(val_data.get("expense_token", False)))
                    if expense.state in ['approved', 'done']:
                        list_result.append({'status': "approuvé"})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if expense.state in ['refused', 'cancel']:
                            list_result.append({'status': "refusé"})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_expense_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})



    @http.route(["/purchase/get/status"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def purchase_get_status(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                _logger.info(val_data)
                result_json = dict()
                list_result = []
                data = []
                if self.get_purchase_by_token(self.get_boolean_value(val_data.get("purchase_token", False))):
                    purchase = self.get_purchase_by_token(self.get_boolean_value(val_data.get("purchase_token", False)))

                    if purchase.state in ['purchase', 'deliver', 'deliver_not_paid', 'sent']:
                        list_result.append({'status': 'approuvé', })
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if purchase.state in ['done', 'cancel']:
                            list_result.append({'status': 'refusé', })
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)

                else:
                    list_result.append({'status': 'error_purchase_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})




    @http.route(["/hackpaiement/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hackpaiement_create(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMPushDataSynchronized.AUTH_TOKEN_KEY:
            val_data = post
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                _logger.info(val_data)
                result_json = dict()

                list_result = []
                data = []
                company = self.get_company_by_token(val_data.get('company_token', False))
                project = self.get_project_by_token(self.get_boolean_value(val_data.get("project_token", False)))
                employee = self.get_employee_by_token(self.get_boolean_value(val_data.get("employee", False)))
                user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))

                activity = False
                activitie = self.get_activity_by_token(self.get_boolean_value(val_data.get("activity_token", False)))
                if activitie:
                    activity = activitie.id

                date_hack = self.get_boolean_value(val_data.get("date_hackpaiement", False))
                if date_hack:
                    date_hack = datetime.strptime(date_hack, "%d-%m-%Y").strftime('%Y-%m-%d')

                if self.get_hackpaiement_by_token(
                        self.get_boolean_value(val_data.get("hackpaiement_token", False))) == False or len(
                    self.get_hackpaiement_by_token(
                        self.get_boolean_value(val_data.get("hackpaiement_token", False)))) == 0:
                    if project and employee:
                        vals_list = {
                            'employee_id': employee.id,
                            'project_id': project.id,
                            'activity_id': activity,
                            'company_id': company.id,
                            'date_paiement': date_hack,
                            'user_id':user,
                            'hourly_cost': employee.timesheet_cost,
                            'timesheet_to_payed': self.get_boolean_value(val_data.get("quantity")),

                        }
                        hack_object = request.env['hr.hack.payment'].sudo().create(vals_list)

                        list_result.append({'status': 'ok', 'id_insert': hack_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        return json.dumps(result_json)
                    else:
                        if project == False:
                            list_result.append({'status': 'error_project_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        if employee == False:
                            list_result.append({'status': 'error_employee_get'})
                            data.append({'resultat': list_result})
                            result_json = dict(data[0])
                            return json.dumps(result_json)
                        return json.dumps(result_json)
                else:
                    list_result.append({'status': 'error_hack_exist'})
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})
