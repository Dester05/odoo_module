# -*- coding: utf-8 -*-

'''
Created on 23 Nov. 2019

@author: DESTER
'''

import json
import logging
import pprint
import urllib
import werkzeug
import requests
import uuid
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from odoo import models, fields, api
from odoo import http
from odoo.http import Response
from odoo.exceptions import UserError, AccessError, ValidationError, MissingError
from odoo.http import request
from odoo.tools.translate import _
_logger = logging.getLogger(__name__)

class BtpMonotoring(http.Controller):
    """

    """

    # clé token d'authentification
    AUTH_TOKEN_KEY = "8f1aa6bd8b6b42949ed088fc99b213@1574494304"


    #Obtenir la clé token d'identification d'un projet de façon unique
    def get_token_new_synchronized(self):
        return uuid.uuid4().hex +'@'+str(time.time())[0:10]


    def create_object(self, model_name, vals_list):
        objet = False
        vals_list = json.loads(vals_list)[0]
        if vals_list != {}:
            if model_name in ['project.nature']:
                objet_search = request.env[model_name].sudo().search([('code','=',vals_list.get('code'))], limit=1)
            else:
                objet_search = request.env[model_name].sudo().search([('name','ilike',vals_list.get('name'))], limit=1)
            if len(objet_search) != 0:
                return objet_search.id
            else:
                objet = request.env[model_name].sudo().create(vals_list)
                return objet.id
        return objet

    def get_boolean_value(self, value):
        if value == 'True':
            return True
        if value == 'False':
            return False
        return value


    #fonction de première synchronisation
    @http.route(["/project_monotoring/synchronized"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def project_monotoring_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:

            project_monot_exit =  request.env['project.project.monotoring'].sudo().search([('project_token_identify','=', request.httprequest.headers['Project_token_identify'])])
            project_token_identify = self.get_token_new_synchronized()

            project_json = dict()
            val_data = post

            vals_list = {'name': self.get_boolean_value(val_data.get('name', False)),
                        'partner_id': self.create_object("res.partner",val_data.get('partner', {})),
                        'partner_locator_id': self.create_object("res.partner",val_data.get('partner_locator_id', {})),
                        'id_project': self.get_boolean_value(val_data.get('id_project', False)),
                        'project_number': self.get_boolean_value(val_data.get('project_number', False)),
                        'project_code': self.get_boolean_value(val_data.get('project_code', False)),
                        'date_synchronization': self.get_boolean_value(val_data.get('date_synchronization', False)),
                        'market_number': self.get_boolean_value(val_data.get('market_number', False)),
                        'sale_order_number': self.get_boolean_value(val_data.get('sale_order_number', False)),
                        'dao_number': self.get_boolean_value(val_data.get('dao_number', False)),
                        'active': self.get_boolean_value(val_data.get('active', False)),
                        'date_open': self.get_boolean_value(val_data.get('date_open', False)),
                        'date_previsional_close': self.get_boolean_value(val_data.get('date_previsional_close', False)),
                        'date_close': self.get_boolean_value(val_data.get('date_close', False)),
                        'date_blocking': self.get_boolean_value(val_data.get('date_blocking', False)),
                        'previsional_duration': self.get_boolean_value(val_data.get('previsional_duration', False)),
                        'real_duration': self.get_boolean_value(val_data.get('real_duration', False)),
                        'description': self.get_boolean_value(val_data.get('description', False)),
                        'state': self.get_boolean_value(val_data.get('state', False)),
                        'color': self.get_boolean_value(val_data.get('color', False)),
                        'btp_site_construction_number': self.get_boolean_value(val_data.get('btp_site_construction_number', False)),
                        'project_type': self.get_boolean_value(val_data.get('project_type', False)),
                        'project_nature_id': self.create_object("project.nature",val_data.get('project_nature', {})),
                        'project_programme_id': self.create_object("project.programme",val_data.get('project_programme', {})),
                        'funder_partner_id': self.create_object("res.partner",val_data.get('funder_partner', {})),
                        'ministry_tutel_id': self.create_object("res.partner",val_data.get('ministry_tutel', {})),
                        'financial_type': self.get_boolean_value(val_data.get('financial_type', False)),
                        'object': self.get_boolean_value(val_data.get('object', False)),
                        'reason_blocking': self.get_boolean_value(val_data.get('reason_blocking', False)),
                        'amount_decompte_total': self.get_boolean_value(val_data.get('amount_decompte_total', False)),
                        'cumul_res_sale_amount': self.get_boolean_value(val_data.get('cumul_res_sale_amount', False)),
                        'cumult_time_project': self.get_boolean_value(val_data.get('cumult_time_project', False)),
                        'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                        'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                        'architect_id': self.create_object("res.partner",val_data.get('architect', {})),
                        'office_studies_id': self.create_object("res.partner",val_data.get('office_studies', {})),
                        'office_control_id': self.create_object("res.partner",val_data.get('office_control', {})),
                        'master_of_work_id': self.create_object("res.partner",val_data.get('master_of_work', {})),
                        'project_manager_id': self.create_object("res.partner",val_data.get('project_manager', {})),
                        'soumission_deposit': self.get_boolean_value(val_data.get('soumission_deposit', False)),
                        'soumission_deposit_rate': self.get_boolean_value(val_data.get('soumission_deposit_rate', False)),
                        'soumission_deposit_start_date': self.get_boolean_value(val_data.get('soumission_deposit_start_date', False)),
                        'soumission_deposit_end_date': self.get_boolean_value(val_data.get('soumission_deposit_end_date', False)),
                        'soumission_deposit_duration': self.get_boolean_value(val_data.get('soumission_deposit_duration', False)),
                        'advance_deposit': self.get_boolean_value(val_data.get('advance_deposit', False)),
                        'advance_deposit_rate': self.get_boolean_value(val_data.get('advance_deposit_rate', False)),
                        'advance_deposit_start_date': self.get_boolean_value(val_data.get('advance_deposit_start_date', False)),
                        'advance_deposit_end_date': self.get_boolean_value(val_data.get('advance_deposit_end_date', False)),
                        'advance_deposit_duration': self.get_boolean_value(val_data.get('advance_deposit_duration', False)),
                        'guarantee_deposit': self.get_boolean_value(val_data.get('guarantee_deposit', False)),
                        'guarantee_deposit_rate': self.get_boolean_value(val_data.get('guarantee_deposit_rate', False)),
                        'guarantee_deposit_start_date': self.get_boolean_value(val_data.get('guarantee_deposit_start_date', False)),
                        'guarantee_deposit_end_date': self.get_boolean_value(val_data.get('guarantee_deposit_end_date', False)),
                        'guarantee_deposit_duration': self.get_boolean_value(val_data.get('guarantee_deposit_duration', False)),
                        'date_cmd': self.get_boolean_value(val_data.get('date_cmd', False)),
                        'country_id': self.get_boolean_value(val_data.get('country', False)),
                        'city': self.get_boolean_value(val_data.get('city', False)),
                        'region': self.get_boolean_value(val_data.get('region', False)),
                        'departement': self.get_boolean_value(val_data.get('departement', False)),
                        'place_of_execution': self.get_boolean_value(val_data.get('place_of_execution', False)),
                        'latitude': self.get_boolean_value(val_data.get('latitude', False)),
                        'longitude': self.get_boolean_value(val_data.get('longitude', False)),
                        'rate_decompte_advance': self.get_boolean_value(val_data.get('rate_decompte_advance', False)),
                        'rate_decompte_rest': self.get_boolean_value(val_data.get('rate_decompte_rest', False)),
                         'initial_amount_market': self.get_boolean_value(val_data.get('initial_amount_market', False)),
                        }

            if len(project_monot_exit) == 0:
                project = request.env['project.project.monotoring'].sudo().create(vals_list)
                project.write({'project_token_identify': project_token_identify})
                project_json = {'project_token_identify': project_token_identify}
                return json.dumps(project_json)
            else:
                project_token_identify = project_monot_exit.project_token_identify
                project_monot_exit.write(vals_list)
                project_monot_exit.write({'date_last_update':datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                project_json = {'project_token_identify': project_token_identify}
                return json.dumps(project_json)
        else:
            return json.dumps({'application_error': 1})



    # fonction synchronisation activité
    @http.route(["/activity_monotoring/synchronized"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def project_activity_monotoring_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:

            project_monot = request.env['project.project.monotoring'].sudo().search([('project_token_identify', '=', request.httprequest.headers['Project_token_identify'])])
            activity_monot = request.env['project.activity.monotoring'].sudo().search([('activity_token_identify', '=', request.httprequest.headers['Activity_token_identify'])])

            activity_token_identify = self.get_token_new_synchronized()

            if len(project_monot) != 0:

                activity_json = dict()
                val_data = post
                vals_list = {'name': self.get_boolean_value(val_data.get('name', False)),
                             'partner_id': self.create_object("res.partner", val_data.get('partner', {})),
                             'id_project': project_monot.id_project,
                             'project_number': project_monot.project_number,
                             'project_monotoring_id': project_monot.id,
                             'project_code': project_monot.project_code,
                             'project_manager_id': project_monot.project_manager_id.id,
                             'state': self.get_boolean_value(val_data.get('state', False)),
                             'description': self.get_boolean_value(val_data.get('description', False)),
                             'date_open': self.get_boolean_value(val_data.get('date_open', False)),
                             'date_close': self.get_boolean_value(val_data.get('date_close', False)),
                             'amount_decompte_total': self.get_boolean_value(val_data.get('amount_decompte_total', False)),
                             'date_previsional_close': self.get_boolean_value(val_data.get('date_previsional_close', False)),
                             'rate_decompte_advance': self.get_boolean_value(val_data.get('rate_decompte_advance', False)),
                             'rate_decompte_rest': self.get_boolean_value(val_data.get('rate_decompte_rest', False)),
                             'task_planned_hours': self.get_boolean_value(val_data.get('task_planned_hours', False)),
                             'task_planned_days': self.get_boolean_value(val_data.get('task_planned_days', False)),
                             'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                             'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                             'duration': self.get_boolean_value(val_data.get('duration', False)),
                             'previsional_duration': self.get_boolean_value(val_data.get('previsional_duration', False)),
                             'provisional_total_amount': self.get_boolean_value(val_data.get('provisional_total_amount', False)),
                             'is_control_validated': self.get_boolean_value(val_data.get('is_control_validated', False)),
                             }
                if len(activity_monot) == 0:
                    activity = request.env['project.activity.monotoring'].sudo().create(vals_list)
                    activity.write({'activity_token_identify': activity_token_identify})
                    activity_json = {'activity_token_identify': activity_token_identify}
                    return json.dumps(activity_json)
                else:
                    activity_monot.write(vals_list)
                    activity_monot.write({'date_last_update': datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                    activity_token_identify = activity_monot.activity_token_identify
                    activity_json = {'activity_token_identify': activity_token_identify}
                    return json.dumps(activity_json)
            else:
                return json.dumps({'application_error': 1})
        else:
            return json.dumps({'application_error': 2})



    # fonction envoie des donnée historique
    @http.route(["/project_monotoring/push/data"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def project_monotoring_push_data(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:

            project_monot_exit =  request.env['project.project.monotoring'].sudo().search([('project_token_identify','=', request.httprequest.headers['Project_token_identify'])])
            project_token_identify = request.httprequest.headers['Project_token_identify']

            project_json = dict()
            val_data = post

            if len(project_monot_exit) != 0:
                vals_list = {'name': self.get_boolean_value(val_data.get('name', False)),
                             'project_monotoring_id': project_monot_exit.id,
                            'partner_id': self.create_object("res.partner",val_data.get('partner', {})),
                            'partner_locator_id': self.create_object("res.partner",val_data.get('partner_locator_id', {})),
                            'id_project': self.get_boolean_value(val_data.get('id_project', False)),
                            'project_number': self.get_boolean_value(val_data.get('project_number', False)),
                            'project_code': self.get_boolean_value(val_data.get('project_code', False)),
                            'date_synchronization': self.get_boolean_value(val_data.get('date_synchronization', False)),
                            'market_number': self.get_boolean_value(val_data.get('market_number', False)),
                            'sale_order_number': self.get_boolean_value(val_data.get('sale_order_number', False)),
                            'dao_number': self.get_boolean_value(val_data.get('dao_number', False)),
                            'amount_decompte_total': self.get_boolean_value(val_data.get('amount_decompte_total', False)),
                            'amount_decompte_advance': self.get_boolean_value(val_data.get('amount_decompte_advance', False)),
                            'amount_decompte_advance_submit': self.get_boolean_value(val_data.get('amount_decompte_advance_submit', False)),
                            'amount_decompte_advance_payed': self.get_boolean_value(val_data.get('amount_decompte_advance_payed', False)),
                            'date_last_payment_decompte': self.get_boolean_value(val_data.get('date_last_payment_decompte', False)),
                            'initial_amount_market': self.get_boolean_value(val_data.get('initial_amount_market', False)),
                            'color': self.get_boolean_value(val_data.get('color', False)),
                            'active': self.get_boolean_value(val_data.get('active', False)),
                            'date_open': self.get_boolean_value(val_data.get('date_open', False)),
                            'date_previsional_close': self.get_boolean_value(val_data.get('date_previsional_close', False)),
                            'date_close': self.get_boolean_value(val_data.get('date_close', False)),
                            'date_blocking': self.get_boolean_value(val_data.get('date_blocking', False)),
                            'previsional_duration': self.get_boolean_value(val_data.get('previsional_duration', False)),
                            'real_duration': self.get_boolean_value(val_data.get('real_duration', False)),
                            'description': self.get_boolean_value(val_data.get('description', False)),
                            'state': self.get_boolean_value(val_data.get('state', False)),
                            'btp_site_construction_number': self.get_boolean_value(val_data.get('btp_site_construction_number', False)),
                            'project_type': self.get_boolean_value(val_data.get('project_type', False)),
                            'project_nature_id': self.create_object("project.nature",val_data.get('project_nature', {})),
                            'project_programme_id': self.create_object("project.programme",val_data.get('project_programme', {})),
                            'funder_partner_id': self.create_object("res.partner", val_data.get('funder_partner', {})),
                            'ministry_tutel_id': self.create_object("res.partner", val_data.get('ministry_tutel', {})),
                            'financial_type': self.get_boolean_value(val_data.get('financial_type', False)),
                            'object': self.get_boolean_value(val_data.get('object', False)),
                            'reason_blocking': self.get_boolean_value(val_data.get('reason_blocking', False)),
                            'cumul_res_sale_amount': self.get_boolean_value(val_data.get('cumul_res_sale_amount', False)),
                            'cumult_time_project': self.get_boolean_value(val_data.get('cumult_time_project', False)),
                            'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                            'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                            'architect_id': self.create_object("res.partner",val_data.get('architect', {})),
                            'office_studies_id': self.create_object("res.partner",val_data.get('office_studies', {})),
                            'office_control_id': self.create_object("res.partner",val_data.get('office_control', {})),
                            'master_of_work_id': self.create_object("res.partner",val_data.get('master_of_work', {})),
                            'project_manager_id': self.create_object("res.partner",val_data.get('project_manager', {})),
                            'soumission_deposit': self.get_boolean_value(val_data.get('soumission_deposit', False)),
                            'soumission_deposit_rate': self.get_boolean_value(val_data.get('soumission_deposit_rate', False)),
                            'soumission_deposit_start_date': self.get_boolean_value(val_data.get('soumission_deposit_start_date', False)),
                            'soumission_deposit_end_date': self.get_boolean_value(val_data.get('soumission_deposit_end_date', False)),
                            'soumission_deposit_duration': self.get_boolean_value(val_data.get('soumission_deposit_duration', False)),
                            'advance_deposit': self.get_boolean_value(val_data.get('advance_deposit', False)),
                            'advance_deposit_rate': self.get_boolean_value(val_data.get('advance_deposit_rate', False)),
                            'advance_deposit_start_date': self.get_boolean_value(val_data.get('advance_deposit_start_date', False)),
                            'advance_deposit_end_date': self.get_boolean_value(val_data.get('advance_deposit_end_date', False)),
                            'advance_deposit_duration': self.get_boolean_value(val_data.get('advance_deposit_duration', False)),
                            'guarantee_deposit': self.get_boolean_value(val_data.get('guarantee_deposit', False)),
                            'guarantee_deposit_rate': self.get_boolean_value(val_data.get('guarantee_deposit_rate', False)),
                            'guarantee_deposit_start_date': self.get_boolean_value(val_data.get('guarantee_deposit_start_date', False)),
                            'guarantee_deposit_end_date': self.get_boolean_value(val_data.get('guarantee_deposit_end_date', False)),
                            'guarantee_deposit_duration': self.get_boolean_value(val_data.get('guarantee_deposit_duration', False)),
                            'date_cmd': self.get_boolean_value(val_data.get('date_cmd', False)),
                            'country_id': self.get_boolean_value(val_data.get('country', False)),
                            'city': self.get_boolean_value(val_data.get('city', False)),
                            'region': self.get_boolean_value(val_data.get('region', False)),
                            'departement': self.get_boolean_value(val_data.get('departement', False)),
                            'place_of_execution': self.get_boolean_value(val_data.get('place_of_execution', False)),
                            'latitude': self.get_boolean_value(val_data.get('latitude', False)),
                            'longitude': self.get_boolean_value(val_data.get('longitude', False)),
                            'rate_decompte_advance': self.get_boolean_value(val_data.get('rate_decompte_advance', False)),
                            'rate_decompte_rest': self.get_boolean_value(val_data.get('rate_decompte_rest', False)),
                            }

                project = request.env['project.monotoring.historised'].sudo().create(vals_list)
                project.compute_project_is_stop()
                project.write({'project_token_identify': project_token_identify,'date_last_update': datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                project_json = {'result': 'envoie data projet réussie'}
                return json.dumps(project_json)
            else:
                return json.dumps({'application_error': 1})
        else:
            return json.dumps({'application_error': 2})



    # fonction envoie data activité historiques
    @http.route(["/activity_monotoring/push/data"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def activity_monotoring_push_data(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:

            project_monot = request.env['project.project.monotoring'].sudo().search(
                [('project_token_identify', '=', request.httprequest.headers['Project_token_identify'])])
            activity_monot = request.env['project.activity.monotoring'].sudo().search(
                [('activity_token_identify', '=', request.httprequest.headers['Activity_token_identify'])])

            if len(project_monot) != 0 and len(activity_monot) != 0:

                activity_json = dict()
                val_data = post
                vals_list = {'name': self.get_boolean_value(val_data.get('name', False)),
                             'partner_id': self.create_object("res.partner", val_data.get('partner', {})),
                             'id_project': project_monot.id_project,
                             'project_number': project_monot.project_number,
                             'project_monotoring_id': project_monot.id,
                             'activity_monotoring_id': activity_monot.id,
                             'project_code': project_monot.project_code,
                             'project_manager_id': project_monot.project_manager_id.id,
                             'state': self.get_boolean_value(val_data.get('state', False)),
                             'description': self.get_boolean_value(val_data.get('description', False)),
                             'date_open': self.get_boolean_value(val_data.get('date_open', False)),
                             'date_close': self.get_boolean_value(val_data.get('date_close', False)),
                             'amount_decompte_total': self.get_boolean_value(val_data.get('amount_decompte_total', False)),
                             'rate_decompte_advance': self.get_boolean_value(val_data.get('rate_decompte_advance', False)),
                             'rate_decompte_rest': self.get_boolean_value(val_data.get('rate_decompte_rest', False)),
                             'task_planned_hours': self.get_boolean_value(val_data.get('task_planned_hours', False)),
                             'task_planned_days': self.get_boolean_value(val_data.get('task_planned_days', False)),
                             'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                             'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                             'duration': self.get_boolean_value(val_data.get('duration', False)),
                             'provisional_total_amount': self.get_boolean_value(val_data.get('provisional_total_amount', False)),
                             'is_control_validated': self.get_boolean_value(val_data.get('is_control_validated', False)),
                             'amount_decompte_advance': self.get_boolean_value(val_data.get('amount_decompte_advance', False)),
                             'amount_decompte_advance_submit': self.get_boolean_value(val_data.get('amount_decompte_advance_submit', False)),
                             'amount_decompte_advance_payed': self.get_boolean_value(val_data.get('amount_decompte_advance_payed', False)),
                             }

                activity = request.env['project.activity.historised'].sudo().create(vals_list)
                activity_token_identify = activity_monot.activity_token_identify
                activity.write({'activity_token_identify':activity_token_identify,'date_last_update': datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                activity_json = {'result': 'envoie data activité réussie'}
                return json.dumps(activity_json)
            else:
                return json.dumps({'application_error': 1})
        else:
            return json.dumps({'application_error': 2})



    # fonction envoie des donnée historique
    @http.route(["/project/monotoring/periodic/push/data"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def project_monotoring_periodic_push_data(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:
            project_monot = request.env['project.project.monotoring'].sudo().search([('project_token_identify', '=', request.httprequest.headers['Project_token_identify'])])
            if len(project_monot) != 0:
                result_json = dict()
                val_data = post
                vals_list = {'project_monotoring_id': project_monot.id,
                             'project_number':project_monot.project_number,
                             'project_token_identify': request.httprequest.headers['Project_token_identify'],
                             'planned_hours': self.get_boolean_value(val_data.get('planned_hours', False)),
                             'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                             'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                             'amount_decompte_advance_submit': self.get_boolean_value(val_data.get('amount_decompte_advance_submit', False)),
                             'amount_decompte_advance_payed': self.get_boolean_value(val_data.get('amount_decompte_advance_payed', False)),
                             'amount_decompte_advance_percent': self.get_boolean_value(val_data.get('amount_decompte_advance_percent', False)),
                             'date_last_update': self.get_boolean_value(val_data.get('date_last_update', False)),
                             }
                state_project = val_data.get('state', project_monot.state)
                color_project = val_data.get('color', project_monot.color)
                periodic_monotoring = request.env['project.monotoring.periodic.historised'].sudo().create(vals_list)
                periodic_monotoring.compute_project_is_stop()
                project_monot.sudo().write({'color':color_project,'state':state_project})
                result_json = {'result': 'envoie data périodique projet réussie'}
                return json.dumps(result_json)
            else:
                return json.dumps({'application_error': 1})
        else:
            return json.dumps({'application_error': 2})



    # fonction envoie des donnée historique
    @http.route(["/activity/monotoring/periodic/push/data"],
                type='http', auth="public",
                methods=['POST'], csrf=False,
                website=True)
    def activity_monotoring_periodic_push_data(self, **post):
        if request.httprequest.headers["Authorization"] == BtpMonotoring.AUTH_TOKEN_KEY:
            project_monot = request.env['project.project.monotoring'].sudo().search([('project_token_identify', '=', request.httprequest.headers['Project_token_identify'])])
            activity_monot = request.env['project.activity.monotoring'].sudo().search(
                [('activity_token_identify', '=', request.httprequest.headers['Activity_token_identify'])])
            if len(project_monot) != 0 and len(activity_monot) != 0:
                result_json = dict()
                val_data = post
                vals_list = {'project_monotoring_id': project_monot.id,
                             'project_number': project_monot.project_number,
                             'activity_monotoring_id':activity_monot.id,
                             'project_token_identify': request.httprequest.headers['Project_token_identify'],
                             'planned_hours': self.get_boolean_value(val_data.get('planned_hours', False)),
                             'effective_hours': self.get_boolean_value(val_data.get('effective_hours', False)),
                             'effective_hours_percent': self.get_boolean_value(val_data.get('effective_hours_percent', False)),
                             'amount_decompte_advance_submit': self.get_boolean_value(val_data.get('amount_decompte_advance_submit', False)),
                             'amount_decompte_advance_payed': self.get_boolean_value(val_data.get('amount_decompte_advance_payed', False)),
                             'amount_decompte_advance_percent': self.get_boolean_value(val_data.get('amount_decompte_advance_percent', False)),
                             'date_last_update': self.get_boolean_value(val_data.get('date_last_update', False)),
                             }
                activity_monotoring = request.env['activity.monotoring.periodic.historised'].sudo().create(vals_list)
                result_json = {'result': 'envoie data périodique activité réussie'}
                return json.dumps(result_json)
            else:
                return json.dumps({'application_error': 1})
        else:
            return json.dumps({'application_error': 2})


