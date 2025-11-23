# -*- coding: utf-8 -*-

'''
Created on 22 Nov. 2019
@author: DESTER
'''

from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.http import request
from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta, datetime
from dateutil import parser
from odoo.exceptions import *
import json
import logging
import requests
import socket
_logger = logging.getLogger(__name__)

class BTPSettingsSynchronized(models.Model):
    """

    """
    _name = "btp.settings.synchronized"
    _description = "BTP Settings Synchronized"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    #clé token d'authentification
    AUTH_TOKEN_KEY = "8f1aa6bd8b6b42949ed088fc99b213@1574202004"

    name = fields.Char("Nom ", translate=True, help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("Project"), help="")
    server_domain = fields.Char(string=_("Domain Serveur"), track_visibility='onchange', help="")
    server_port = fields.Char(string=_("Port Serveur"), help="")
    server_token = fields.Char(string=_("TokenId Serveur"), default="8f1aa6bd8b6b42949ed088fc99b213@1574494304", help="")
    date_synchronized = fields.Date(string=_("Date synchronisation"), track_visibility='onchange', help="")
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    periodic_mode = fields.Selection([('dayly','Journalier'),
                                      ('weekly','Hebdomadaire'),
                                      ('monthly','mensuel'),
                                      ('quarterly','Trimestriel'),
                                      ('halfyearly','Semestriel'),
                                      ('yearly','Annuel'),
                                      ('other','Autre')], string=_("Périodicité"), help="")
    periodic_orther_days_number = fields.Integer(string=_("Nombre Jours périodicité"), help="")
    date_last_update_project_periodic = fields.Datetime(string=_("Projet Périodic Date dernier MAJ"), default= datetime.now(), help="")
    date_last_update_activity_periodic = fields.Datetime(string=_("Activité Périodic Date dernier MAJ"),default= datetime.now(), help="")
    report_send_periodic = fields.Text(string=_("Rapport d'envoi data"), track_visibility='onchange',  help="")
    project_token_identify = fields.Char(string=_("token identify project"),
                                          help="Indique l'identification unique du projet coté MOA monotoring")


    @api.constrains("project_id","server_domain")
    def _check_unique_project_id(self):
        p = self.env['btp.settings.synchronized'].search([('project_id','=',self.project_id.id)])
        if len(p) > 1:
            raise exceptions.ValidationError("une configuration pour ce projet existe déjà")


    def get_partner_objet(self, id_objet):
        objet = []
        if id_objet != False:
            p = self.env["res.partner"].browse(id_objet)
            objet.append({'name':p.name,
                     'street':p.street,
                     'city':p.city,
                     'zip':p.zip,
                     'country_id': p.country_id.id,
                     'phone':p.phone,
                     'email':p.email,
                     'website': p.website})
            return json.dumps(objet)
        return json.dumps([{}])

    def get_country_objet(self, id_objet):
        objet = False
        if id_objet != False:
            country = request.env["res.country"].browse(id_objet)
            objet = country.id
        return objet

    def get_date(self, dat):
        if dat != False:
            return dat.strftime('%Y-%m-%d')
        return False

    def get_nature_projet(self, id_objet):
        objet = []
        if id_objet != False:
            project_nature = self.env['btp.project.nature'].browse(id_objet)
            objet.append({'name':project_nature.name,'code':project_nature.code})
            return json.dumps(objet)
        return json.dumps([{}])

    def get_programme_projet(self, id_objet):
        objet = []
        if id_objet != False:
            project_prog = self.env['btp.project.programme'].browse(id_objet)
            objet.append({'name':project_prog.name,'code':project_prog.code})
            return json.dumps(objet)
        return json.dumps([{}])


    def get_market_number(self):
        code = ""
        for dao_market in self.project_id.dao_market_ids:
            code = dao_market.code
        return code

    # retourne les données decompte et durée effectué sur une période d'un projet
    def get_data_periodic_project(self, date_deb, date_fin):
        decomptes = self.env['account.move'].search([('invoice_date', '>=', date_deb), ('invoice_date', '<', date_fin), ('project_id', '=', self.project_id.id)])
        tasks = self.env['project.task'].search([('project_id','=',self.project_id.id)])
        decomptes_all = self.env['account.move'].search([('project_id', '=', self.project_id.id)])
        data = {'amount_decompte_total': 0,
                'amount_decompte_advance_submit': 0,
                'amount_decompte_advance_payed': 0,
                'amount_decompte_advance_percent': 0,
                'planned_hours': 0,
                'effective_hours': 0,
                'effective_hours_percent': 0,
                'state':"",
                }

        amount_decompte_advance_submit = 0
        amount_decompte_total = 0
        amount_decompte_advance_payed = 0
        effective_hours = 0
        planned_hours = 0
        activity_name = ""
        for dec in decomptes_all:
            amount_decompte_total += dec.amount_total
        for dec in decomptes:
            if dec.state in ['draft', 'open','posted']:
                amount_decompte_advance_submit += dec.amount_total
            if dec.state in ['posted']:
                amount_decompte_advance_payed += dec.amount_total - dec.amount_residual
        planned_hours = self.project_id.cumult_time_project
        state = "open"
        for task in tasks:
            if task.project_id:
                state = task.project_id.state
            for tsh in task.timesheet_ids:
                if datetime.strptime(tsh.date.strftime('%Y-%m-%d'), "%Y-%m-%d") >= datetime.strptime(date_deb, "%Y-%m-%d") and datetime.strptime(tsh.date.strftime('%Y-%m-%d')) < datetime.strptime(date_fin, "%Y-%m-%d"):
                    effective_hours += tsh.unit_amount
        data.update({'amount_decompte_total': amount_decompte_total})
        data.update({'amount_decompte_advance_submit': amount_decompte_advance_submit})
        data.update({'amount_decompte_advance_payed': amount_decompte_advance_payed})
        data.update({'state': state})
        if amount_decompte_total != 0:
            data.update({'amount_decompte_advance_percent': amount_decompte_advance_payed/amount_decompte_total*100})
        data.update({'planned_hours': planned_hours})
        data.update({'effective_hours': effective_hours})
        if planned_hours != 0:
            data.update({'effective_hours_percent': effective_hours/planned_hours*100})
        return data

    # retourne les données decompte et durée effectué sur une période d'un projet
    def get_data_periodic_activity(self, activity, date_deb, date_fin):
        # decomptes = self.env['account.move'].search([('invoice_date', '>=', date_deb), ('invoice_date', '<=', date_fin), ('project_id', '=', self.project_id.id)])
        # tasks = self.env['project.task'].search([('project_id', '=', self.project_id.id)])

        data = {'amount_decompte_advance': 0,
                'amount_decompte_advance_submit': 0,
                'amount_decompte_advance_payed': 0,
                'amount_decompte_advance_percent': 0,
                'planned_hours': 0,
                'effective_hours': 0,
                'effective_hours_percent': 0,
                'total_test':0
                }

        amount_decompte_advance_submit = 0
        amount_decompte_advance_payed = 0
        effective_hours = 0
        planned_hours = 0
        activity_name = activity.name
        total_test = 0
        for task in activity.task_ids:
            planned_hours += task.resource_planned_hours
            for tsh in task.timesheet_ids:
                if datetime.strptime(tsh.date.strftime('%Y-%m-%d'), "%Y-%m-%d") >= datetime.strptime(date_deb, "%Y-%m-%d") and datetime.strptime(tsh.date.strftime('%Y-%m-%d'), "%Y-%m-%d") < datetime.strptime(date_fin, "%Y-%m-%d"):
                    effective_hours += tsh.unit_amount
                    total_test += tsh.unit_amount

        if activity.account_invoice_id and datetime.strptime(
                activity.account_invoice_id.invoice_date.strftime('%Y-%m-%d'), "%Y-%m-%d") >= datetime.strptime(
                date_deb) and datetime.strptime(
                activity.account_invoice_id.invoice_date.strftime('%Y-%m-%d'), "%Y-%m-%d") < datetime.strptime(date_fin, "%Y-%m-%d"):
            if activity.account_invoice_id.state in ['draft', 'open', 'posted']:
                amount_decompte_advance_submit += activity.account_invoice_id.amount_total
                total_test += activity.account_invoice_id.amount_total
            if activity.account_invoice_id.state in ['posted']:
                amount_decompte_advance_payed += activity.account_invoice_id.amount_total - activity.account_invoice_id.amount_residual
                total_test += activity.account_invoice_id.amount_total

        data.update({'amount_decompte_advance_submit': amount_decompte_advance_submit})
        data.update({'amount_decompte_advance_payed': amount_decompte_advance_payed})
        if amount_decompte_advance_submit != 0:
            data.update({'amount_decompte_advance_percent': amount_decompte_advance_payed / amount_decompte_advance_submit * 100})
        data.update({'planned_hours': planned_hours})
        data.update({'effective_hours': effective_hours})
        if planned_hours != 0:
            data.update({'effective_hours_percent': effective_hours / planned_hours * 100})
        data.update({'total_test':total_test})
        return data

    # retourne les données decompte sur un projet
    def get_cumul_decompte_project(self):
        data = {'cumul_amount_decompte': 0,
                'cumul_amount_decompte_advance_submit': 0,
                'cumul_amount_decompte_advance_payed': 0,
                }
        amount_decompte_advance = 0
        amount_decompte_advance_submit = 0
        amount_decompte_advance_payed = 0
        total = 0
        decomptes = self.env['account.move'].search([('project_id', '=', self.project_id.id)])
        for dec in decomptes:
            total += dec.amount_total
            if dec.state in ['draft', 'open','posted']:
                amount_decompte_advance_submit += dec.amount_total
            if dec.state in ['posted']:
                amount_decompte_advance_payed += dec.amount_total
        data.update({'cumul_amount_decompte': total})
        data.update({'cumul_amount_decompte_advance_submit': amount_decompte_advance_submit})
        data.update({'cumul_amount_decompte_advance_payed': amount_decompte_advance_payed})
        return data

    # retourne les données decompte sur un projet
    def get_cumul_decompte_activity(self, activity):
        data = {'cumul_amount_decompte': 0,
                'cumul_amount_decompte_advance_submit': 0,
                'cumul_amount_decompte_advance_payed': 0,
                }
        amount_decompte_advance = 0
        amount_decompte_advance_submit = 0
        amount_decompte_advance_payed = 0
        total = 0
        effective_hours = 0
        if activity.account_invoice_id != False:
            total = activity.account_invoice_id.amount_total
            if activity.account_invoice_id.state in ['draft', 'open','posted']:
                amount_decompte_advance_submit = activity.account_invoice_id.amount_total
            if activity.account_invoice_id.state in ['posted']:
                amount_decompte_advance_payed = activity.account_invoice_id.amount_total


        data.update({'cumul_amount_decompte': total})
        data.update({'cumul_amount_decompte_advance_submit': amount_decompte_advance_submit})
        data.update({'cumul_amount_decompte_advance_payed': amount_decompte_advance_payed})
        return data

    def get_initial_amount_market(self):
        data = {'amount_ttc':0,
                'amount_tax':0,
                'amount_untaxed':0}
        amount_untaxed = 0
        amount_ttc = 0
        amount_tax = 0

        if self.project_id.sale_order_id:
            amount_tax = self.project_id.sale_order_id.amount_tax
            amount_untaxed = self.project_id.sale_order_id.amount_untaxed
            amount_ttc = self.project_id.sale_order_id.amount_total

        # dao_market = self.env['dao.market'].search([('project_id','=',self.project_id.id)], order="id asc")
        # for dao in dao_market:
        #     amount_ttc = dao.amount_ttc
        #     amount_untaxed = dao.amount_untaxed
        #     amount_tax = dao.amount_tax
        #     break
        data.update({'amount_ttc':amount_ttc})
        data.update({'amount_tax':amount_tax})
        data.update({'amount_untaxed':amount_untaxed})
        return data


    def get_avenant_amount_market(self):
        data = {'amount_ttc':0,
                'amount_tax':0,
                'amount_untaxed':0}
        amount_untaxed = 0
        amount_ttc = 0
        amount_tax = 0
        # if len(self.project_id.dao_market_ids) > 1:
        #     dao_market = self.env['dao.market'].search([('project_id','=',self.project_id)], order="id desc")
        #     for dao in dao_market:
        #         amount_ttc = dao.amount_ttc
        #         amount_untaxed = dao.amount_untaxed
        #         amount_tax = dao.amount_tax
        #         break
        #     data.update({'amount_ttc':amount_ttc})
        #     data.update({'amount_tax':amount_tax})
        #     data.update({'amount_untaxed':amount_untaxed})
        return data


    # retourne les données decompte et durée effectué sur une période
    def get_date_last_payment_decompte(self):
        date = False
        decomptes = self.env['account.move'].search([('project_id', '=', self.project_id.id),('state','in',['posted'])], order="id asc")
        for dec in decomptes:
            date = dec.create_date.strftime('%Y-%m-%d')
        return date


    def project_monotoring_synchronized(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/project_monotoring/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'Project_token_identify': (self.project_id.project_token_identify or ""),
            }
            #Get Projet Data
            vals_list = dict()
            vals_data = []
            project = self.env['project.project'].browse(self.project_id.id)
            market_data = self.get_initial_amount_market()
            for p in project:
                vals_data.append({'name': p.name,
                             'partner': self.get_partner_objet(p.partner_id.id),
                             'partner_locator_id': self.get_partner_objet(p.partner_locator_id.id),
                             'id_project': p.id,
                             'project_number':p.btp_site_construction_number,
                             'project_code': p.btp_site_construction_number,
                             'market_number':"", #self.get_market_number(),
                             'sale_order_number': p.sale_order_id.name,
                             'dao_number': "", #p.appeloffre_id.name,
                             'date_synchronization': self.get_date(self.date_synchronized),
                             'color': p.color,
                             'active': p.active,
                             'date_open': self.get_date(p.date_open),
                             'date_previsional_close': self.get_date(p.date_previsional_close),
                             'date_close': self.get_date(p.date_close),
                             'date_blocking': self.get_date(p.date_blocking),
                             'previsional_duration': p.previsional_duration,
                             'real_duration': p.real_duration,
                             'description': p.description,
                             'state': p.state,
                             'is_btp': p.is_btp,
                             'btp_site_construction_number': p.btp_site_construction_number,
                             'project_type': p.project_type,
                             'financial_type': p.financial_type,
                             'project_nature': self.get_nature_projet(p.project_nature_id.id),
                             'project_programme': self.get_programme_projet(p.project_programme_id.id),
                              'initial_amount_market': market_data.get('amount_ttc'),
                             'object': p.object,
                             'reason_blocking': p.reason_blocking,
                             'amount_decompte_total': p.amount_decompte_total,
                             'cumul_res_sale_amount': p.cumul_res_sale_amount,
                             'cumult_time_project': p.cumult_time_project,
                             'effective_hours': p.effective_hours,
                             'effective_hours_percent': p.effective_hours_percent,
                             'architect': self.get_partner_objet(p.architect_id.id),
                             'office_studies': self.get_partner_objet(p.office_studies_id.id),
                             'office_control': self.get_partner_objet(p.office_control_id.id),
                             'master_of_work': self.get_partner_objet(p.master_of_work_id.id),
                             'project_manager': self.get_partner_objet(p.project_manager_id.id),
                             'funder_partner': self.get_partner_objet(p.funder_partner_id.id),
                             'ministry_tutel': self.get_partner_objet(p.ministry_tutel_id.id),
                             'soumission_deposit': p.soumission_deposit,
                             'soumission_deposit_rate': p.soumission_deposit_rate,
                             'soumission_deposit_start_date': self.get_date(p.soumission_deposit_start_date),
                             'soumission_deposit_end_date': self.get_date(p.soumission_deposit_end_date),
                             'soumission_deposit_duration': p.soumission_deposit_duration,
                             'advance_deposit': p.advance_deposit,
                             'advance_deposit_rate': p.advance_deposit_rate,
                             'advance_deposit_start_date': self.get_date(p.advance_deposit_start_date),
                             'advance_deposit_end_date': self.get_date(p.advance_deposit_end_date),
                             'advance_deposit_duration': p.advance_deposit_duration,
                             'guarantee_deposit': p.guarantee_deposit,
                             'guarantee_deposit_rate': p.guarantee_deposit_rate,
                             'guarantee_deposit_start_date': self.get_date(p.guarantee_deposit_start_date),
                             'guarantee_deposit_end_date': self.get_date(p.guarantee_deposit_end_date),
                             'guarantee_deposit_duration': p.guarantee_deposit_duration,
                             'date_cmd': self.get_date(p.date_cmd),
                             'country': self.get_country_objet(p.country_id.id),
                             'city': p.city,
                             'region': p.region,
                             'departement': p.departement,
                             'place_of_execution': p.place_of_execution,
                             'latitude': p.latitude,
                             'longitude': p.longitude,
                             'rate_decompte_advance': p.rate_decompte_advance,
                             'rate_decompte_rest': p.rate_decompte_rest,

                             })

            vals_list = dict(vals_data[0])
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)
            response_data = resp_obj.json()

            if 'application_error' in response_data:
                if response_data['application_error'] == 1:
                    raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
            else:
                token_key = response_data['project_token_identify']
                project.write({'project_token_identify':token_key})
                self.write({'project_token_identify':token_key,'date_synchronized':date.today(),
                            'date_last_update': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            # 'date_last_update_project_periodic': datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                            # 'date_last_update_activity_periodic': datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                            })
                self.env.user.notify_info(message=_(u"Synchronisation projet "+project.name+u" réussie !"), title="INFOS", sticky="red")
        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, socket error: "+str(exp)))



    def project_monotoring_push_data(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/project_monotoring/push/data"
            req_headers = {
                'Authorization': self.server_token,
                'Project_token_identify': (self.project_id.project_token_identify or ""),
            }
            #Get Projet Data
            vals_list = dict()
            vals_data = []
            project = self.env['project.project'].browse(self.project_id.id)
            decompte_data = self.get_cumul_decompte_project()
            market_data = self.get_initial_amount_market()
            for p in project:
                vals_data.append({'name': p.name,
                                 'partner': self.get_partner_objet(p.partner_id.id),
                                 'partner_locator_id': self.get_partner_objet(p.partner_locator_id.id),
                                 'id_project': p.id,
                                 'project_number':p.btp_site_construction_number,
                                 'project_code': p.btp_site_construction_number,
                                 'date_synchronization': self.get_date(self.date_synchronized),
                                  'market_number': "",#self.get_market_number(),
                                  'sale_order_number': p.sale_order_id.name,
                                  'dao_number': "", #p.appeloffre_id.name,
                                  'amount_decompte_advance':decompte_data.get('cumul_amount_decompte'),
                                  'amount_decompte_advance_submit':decompte_data.get('cumul_amount_decompte_advance_submit'),
                                  'amount_decompte_advance_payed':decompte_data.get('cumul_amount_decompte_advance_payed'),
                                  'date_last_payment_decompte':self.get_date_last_payment_decompte(),
                                  'initial_amount_market':market_data.get('amount_ttc'),
                                 'color': p.color,
                                 'active': p.active,
                                 'date_open': self.get_date(p.date_open),
                                 'date_previsional_close': self.get_date(p.date_previsional_close),
                                 'date_close': self.get_date(p.date_close),
                                 'date_blocking': self.get_date(p.date_blocking),
                                 'previsional_duration': p.previsional_duration,
                                 'real_duration': p.real_duration,
                                 'description': p.description,
                                 'state': p.state,
                                 'is_btp': p.is_btp,
                                 'btp_site_construction_number': p.btp_site_construction_number,
                                 'project_type': p.project_type,
                                 'financial_type': p.financial_type,
                                 'project_nature': self.get_nature_projet(p.project_nature_id.id),
                                 'project_programme': self.get_programme_projet(p.project_programme_id.id),
                                 'object': p.object,
                                 'reason_blocking': p.reason_blocking,
                                 'amount_decompte_total': p.amount_decompte_total,
                                 'cumul_res_sale_amount': p.cumul_res_sale_amount,
                                'cumult_time_project': p.cumult_time_project,
                                'effective_hours': p.effective_hours,
                                 'effective_hours_percent': p.effective_hours_percent,
                                 'architect': self.get_partner_objet(p.architect_id.id),
                                 'office_studies': self.get_partner_objet(p.office_studies_id.id),
                                 'office_control': self.get_partner_objet(p.office_control_id.id),
                                 'master_of_work': self.get_partner_objet(p.master_of_work_id.id),
                                 'project_manager': self.get_partner_objet(p.project_manager_id.id),
                                 'funder_partner': self.get_partner_objet(p.funder_partner_id.id),
                                 'ministry_tutel': self.get_partner_objet(p.ministry_tutel_id.id),
                                 'soumission_deposit': p.soumission_deposit,
                                 'soumission_deposit_rate': p.soumission_deposit_rate,
                                 'soumission_deposit_start_date': self.get_date(p.soumission_deposit_start_date),
                                 'soumission_deposit_end_date': self.get_date(p.soumission_deposit_end_date),
                                 'soumission_deposit_duration': p.soumission_deposit_duration,
                                 'advance_deposit': p.advance_deposit,
                                 'advance_deposit_rate': p.advance_deposit_rate,
                                 'advance_deposit_start_date': self.get_date(p.advance_deposit_start_date),
                                 'advance_deposit_end_date': self.get_date(p.advance_deposit_end_date),
                                 'advance_deposit_duration': p.advance_deposit_duration,
                                 'guarantee_deposit': p.guarantee_deposit,
                                 'guarantee_deposit_rate': p.guarantee_deposit_rate,
                                 'guarantee_deposit_start_date': self.get_date(p.guarantee_deposit_start_date),
                                 'guarantee_deposit_end_date': self.get_date(p.guarantee_deposit_end_date),
                                 'guarantee_deposit_duration': p.guarantee_deposit_duration,
                                 'date_cmd': self.get_date(p.date_cmd),
                                 'country': self.get_country_objet(p.country_id.id),
                                 'city': p.city,
                                 'region': p.region,
                                 'departement': p.departement,
                                 'place_of_execution': p.place_of_execution,
                                 'latitude': p.latitude,
                                 'longitude': p.longitude,
                                 'rate_decompte_advance': p.rate_decompte_advance,
                                 'rate_decompte_rest': p.rate_decompte_rest,

                             })

            vals_list = dict(vals_data[0])

            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)

            response_data = resp_obj.json()

            if 'application_error' in response_data:
                if response_data['application_error'] == 1:
                    raise UserError(_("Projet non existant coté serveur central "))
                else:
                    if response_data['application_error'] == 2:
                        raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
            else:
                self.write({'report_send_periodic':response_data['result']})
                self.write({'date_last_update': datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                self.env.user.notify_info(message=_(u"synchro des données projet "+project.name+u" réussie !"), title="INFOS", sticky="red")

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser le projet, socket error: "+str(exp)))




    def activity_monotoring_synchronized(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/activity_monotoring/synchronized"

            #Get Projet Data
            vals_list = dict()
            vals_data = []

            p = self.env['project.project'].browse(self.project_id.id)

            for activity in p.activity_ids:
                if activity.is_synchronized:
                    activity_token_identify = (activity.activity_token_identify or "")
                    vals_data.append({'name': activity.name,
                                      'partner': self.get_partner_objet(p.partner_id.id),
                                      'id_project': p.id,
                                      'project_number': p.btp_site_construction_number,
                                      'project_code': p.btp_site_construction_number,
                                      'date_synchronization': self.get_date(self.date_synchronized),
                                      'state': activity.state,
                                      'description': activity.description,
                                      'date_open': self.get_date(activity.date_open),
                                      'date_close': self.get_date(activity.date_close),
                                      'date_previsional_close': self.get_date(activity.date_previsional_close),
                                      'amount_decompte_total': activity.amount_decompte_total,
                                      'rate_decompte_advance': activity.rate_decompte_advance,
                                      'rate_decompte_rest': activity.rate_decompte_rest,
                                      'task_planned_hours': activity.task_planned_hours,
                                      'task_planned_days': activity.task_planned_days,
                                      'effective_hours': activity.effective_hours,
                                      'effective_hours_percent': activity.effective_hours_percent,
                                      'duration': activity.duration,
                                      'previsional_duration': activity.previsional_duration,
                                      'provisional_total_amount': activity.provisional_total_amount,
                                      'is_control_validated': activity.is_control_validated,
                                      })

                    req_headers = {
                        'Authorization': self.server_token,
                        'Project_token_identify': self.project_id.project_token_identify,
                        'Activity_token_identify': activity_token_identify,
                    }

                    vals_list = dict(vals_data[0])
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)

                    response_data = resp_obj.json()
                    vals_data = []
                    if 'application_error' in response_data:
                        if response_data['application_error'] == 2:
                            raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
                        else:
                            if response_data['application_error'] == 1:
                                raise UserError(_("Projet non existant coté serveur "))
                    else:
                        token_key = response_data['activity_token_identify']
                        activity.write({'activity_token_identify': token_key})
                        self.write({'date_last_update': datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                        self.env.user.notify_info(message=_(u"Synchronisation Activité "+activity.name+u" réussie !"), title="INFOS", sticky="red")

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, validation error: " + str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, connexion error: " + str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, socket error: " + str(exp)))



    def activity_monotoring_push_data(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/activity_monotoring/push/data"

            #Get Projet Data
            vals_list = dict()
            vals_data = []
            p = self.env['project.project'].browse(self.project_id.id)
            for activity in self.project_id.activity_ids:
                if activity.is_synchronized:
                    activity_token_identify = (activity.activity_token_identify or "")
                    decompte_data = self.get_cumul_decompte_activity(activity)
                    vals_data.append({'name': activity.name,
                                      'partner': self.get_partner_objet(p.partner_id.id),
                                      'id_project': p.id,
                                      'project_number': p.btp_site_construction_number,
                                      'project_code': p.btp_site_construction_number,
                                      'date_synchronization': self.get_date(self.date_synchronized),
                                      'state': activity.state,
                                      'description': activity.description,
                                      'date_open': self.get_date(activity.date_open),
                                      'date_close': self.get_date(activity.date_close),
                                      'date_previsional_close': self.get_date(activity.date_previsional_close),
                                      'amount_decompte_total': activity.amount_decompte_total,
                                      'rate_decompte_advance': activity.rate_decompte_advance,
                                      'rate_decompte_rest': activity.rate_decompte_rest,
                                      'task_planned_hours': activity.task_planned_hours,
                                      'task_planned_days': activity.task_planned_days,
                                      'effective_hours': activity.effective_hours,
                                      'effective_hours_percent': activity.effective_hours_percent,
                                      'duration': activity.duration,
                                      'previsional_duration': activity.previsional_duration,
                                      'provisional_total_amount': activity.provisional_total_amount,
                                      'is_control_validated': activity.is_control_validated,
                                      'amount_decompte_advance': decompte_data.get('cumul_amount_decompte'),
                                      'amount_decompte_advance_submit': decompte_data.get('cumul_amount_decompte_advance_submit'),
                                      'amount_decompte_advance_payed': decompte_data.get('cumul_amount_decompte_advance_payed'),
                                      })

                    req_headers = {
                        'Authorization': self.server_token,
                        'Project_token_identify': self.project_id.project_token_identify,
                        'Activity_token_identify': activity_token_identify,
                    }

                    vals_list = dict(vals_data[0])
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)

                    response_data = resp_obj.json()
                    vals_data = []
                    if 'application_error' in response_data:
                        if response_data['application_error'] == 2:
                            raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
                        else:
                            if response_data['application_error'] == 1:
                                raise UserError(_("Projet / Activité non existant coté serveur "))
                    else:
                        self.write({'report_send_periodic': response_data['result']})
                        self.write({'date_last_update': datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                        self.env.user.notify_info(message=_(u"synchro données Activité "+activity.name+u" réussie !"), title="INFOS", sticky="red")

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, validation error: " + str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, connexion error: " + str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, socket error: " + str(exp)))


    def sent_data_server_periodic_project(self, server_url,data,date_fin):
        try:
            vals_list = dict()
            vals_data = []
            vals_data.append({'effective_hours': data.get('effective_hours'),
                              'planned_hours': data.get('planned_hours'),
                              'effective_hours_percent': data.get('effective_hours_percent'),
                              'amount_decompte_advance_submit': data.get('amount_decompte_advance_submit'),
                              'amount_decompte_advance_payed': data.get('amount_decompte_advance_payed'),
                              'amount_decompte_advance_percent': data.get('amount_decompte_advance_percent'),
                              'state': data.get('state'),
                              'date_last_update': date_fin.strftime("%Y-%m-%d %H:%M:%S")
                              })
            req_headers = {
                'Authorization': self.server_token,
                'Project_token_identify': self.project_id.project_token_identify,
            }
            vals_list = dict(vals_data[0])
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)
            response_data = resp_obj.json()

            if 'application_error' in response_data:
                if response_data['application_error'] == 2:
                    raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
                else:
                    if response_data['application_error'] == 1:
                        raise UserError(_("Projet non existant coté serveur "))
            else:
                self.env.user.notify_info(message=_(u"synchro données périodique  réussie !"), title="INFOS", sticky="red")
                self.write({'report_send_periodic':response_data['result']})

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, validation error: " + str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, connexion error: " + str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, socket error: " + str(exp)))


    def sent_data_server_periodic_activity(self, server_url,data,date_fin, activity_token_identify):
        try:
            vals_list = dict()
            vals_data = []
            vals_data.append({'effective_hours': data.get('effective_hours'),
                              'planned_hours': data.get('planned_hours'),
                              'effective_hours_percent': data.get('effective_hours_percent'),
                              'amount_decompte_advance_submit': data.get('amount_decompte_advance_submit'),
                              'amount_decompte_advance_payed': data.get('amount_decompte_advance_payed'),
                              'amount_decompte_advance_percent': data.get('amount_decompte_advance_percent'),
                              'date_last_update': date_fin.strftime("%Y-%m-%d %H:%M:%S")
                              })
            req_headers = {
                'Authorization': self.server_token,
                'Project_token_identify': self.project_id.project_token_identify,
                'Activity_token_identify': activity_token_identify,
            }
            vals_list = dict(vals_data[0])
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=15)
            response_data = resp_obj.json()

            if 'application_error' in response_data:
                if response_data['application_error'] == 2:
                    raise UserError(_("Problème d'authentification, clé d'authentification incorrect "))
                else:
                    if response_data['application_error'] == 1:
                        raise UserError(_("Projet ou Activité non existant coté serveur "))
            else:
                self.env.user.notify_info(message=_(u"synchro données périodique  réussie !"), title="INFOS", sticky="red")
                self.write({'report_send_periodic':response_data['result']})

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, validation error: " + str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, connexion error: " + str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser l'activité, socket error: " + str(exp)))




    def project_monotoring_periodic_push_data(self):
        server_url = self.server_domain+":"+self.server_port+"/project/monotoring/periodic/push/data"

        #Get Projet Data

        vals_data = []
        data = {}
        if self.date_last_update_project_periodic:
            date_count = self.date_last_update_project_periodic
        else:
            date_count = datetime.now()
            self.write({'date_last_update_project_periodic': datetime.now()})
        date_fin = False
        if self.periodic_mode == "dayly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=1) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=1)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        elif self.periodic_mode == "weekly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=7) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=7)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        elif self.periodic_mode == "monthly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=30) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=30)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        elif self.periodic_mode == "quarterly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=90) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=90)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        elif self.periodic_mode == "halfyearly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=180) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=180)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        elif self.periodic_mode == "yearly":
            while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=360) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=360)
                data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                self.sent_data_server_periodic_project(server_url, data, date_fin)
                date_count = date_fin

        else:
            if self.periodic_mode == "other":
                while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=self.periodic_orther_days_number) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                    date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=self.periodic_orther_days_number)
                    data = self.get_data_periodic_project(date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                    self.sent_data_server_periodic_project(server_url, data, date_fin)
                    date_count = date_fin
        if date_fin:
            self.write({'date_last_update_project_periodic':date_fin}) #.strftime("%d-%m-%Y %H:%M:%S")



    def activity_monotoring_periodic_push_data(self):
        server_url = self.server_domain+":"+self.server_port+"/activity/monotoring/periodic/push/data"

        #Get Projet Data

        vals_data = []
        data = {}
        if self.date_last_update_activity_periodic:
            date_count = self.date_last_update_activity_periodic
        else:
            date_count =datetime.now()
            self.write({'date_last_update_activity_periodic': datetime.now()})
        date_fin = False
        for activity in self.project_id.activity_ids:
            if activity.is_synchronized:
                activity_token_identify = (activity.activity_token_identify or "")
                if self.periodic_mode == "dayly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=1) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=1)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin,activity_token_identify)
                        date_count = date_fin

                elif self.periodic_mode == "weekly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=7) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=7)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                        date_count = date_fin

                elif self.periodic_mode == "monthly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=30) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=30)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                        date_count = date_fin

                elif self.periodic_mode == "quarterly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=90) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=90)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                        date_count = date_fin

                elif self.periodic_mode == "halfyearly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=180) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=180)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                        date_count = date_fin

                elif self.periodic_mode == "yearly":
                    while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=360) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                        date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=360)
                        data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                        # if data.get('total_test') != 0:
                        self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                        date_count = date_fin

                else:
                    if self.periodic_mode == "other":
                        while datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=self.periodic_orther_days_number) <= datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d"):
                            date_fin = datetime.strptime(date_count.strftime('%Y-%m-%d'), "%Y-%m-%d") + timedelta(days=self.periodic_orther_days_number)
                            data = self.get_data_periodic_activity(activity, date_count.strftime('%Y-%m-%d'), date_fin.strftime('%Y-%m-%d'))
                            # if data.get('total_test') != 0:
                            self.sent_data_server_periodic_activity(server_url, data, date_fin, activity_token_identify)
                            date_count = date_fin
        if date_fin:
            self.write({'date_last_update_activity_periodic':date_fin}) #strftime("%d-%m-%Y %H:%M:%S")




    def project_activity_push_data(self):
        for rec in self:
            if rec.project_id.state not in ['close','finished']:
                rec.project_monotoring_push_data()
                rec.activity_monotoring_push_data()

    def cron_task_project_activity_push_data(self):
        sync = self.env[self._name].search([])
        for rec in sync:
            if rec.project_id.state not in ['close','finished']:
                rec.activity_monotoring_synchronized()
                rec.project_monotoring_push_data()
                rec.activity_monotoring_push_data()


    def project_activity_push_data_periodic(self):
        for rec in self:
            if rec.project_id.state not in ['close', 'finished']:
                rec.project_monotoring_periodic_push_data()
                rec.activity_monotoring_periodic_push_data()

    def cron_task_project_activity_push_data_periodic(self):
        sync = self.env[self._name].search([])
        for rec in sync:
            if rec.project_id.state not in ['close', 'finished']:
                rec.project_monotoring_periodic_push_data()
                rec.activity_monotoring_periodic_push_data()

