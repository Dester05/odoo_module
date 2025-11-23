# -*- coding: utf-8 -*-

'''
Created on 10 Jan. 2021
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

class PosOrderSynchronized(models.Model):

    _name = "pos.order.synchronizer"
    _description = "Pos Synchronizer"

    AUTH_TOKEN_KEY = "9hfeaa6bd8b6b42949ed088fc99b213@2021587987"

    def _default_server_domain(self):
        return "http://5.189.153.85"

    def _default_port_server(self):
        return "8013"

    name = fields.Char(string=_("Nom Synchro"), compute="_compute_name", store=True, help="")
    date = fields.Date(default=date.today(), string=_("Date"))

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True,
                                default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, required=True,
                              readonly=True, help="")
    server_domain = fields.Char(string=_("Server Domaine"), default=_default_server_domain, help="")
    server_port = fields.Char(string=_("Server Port"), default=_default_port_server)
    server_token = fields.Char(string=_("Token Id"), default="9hfeaa6bd8b6b42949ed088fc99b213@2021587987")
    state = fields.Selection([('draft','Brouillon'),('open','Encours'),('done','Terminé')], default='draft' ,string=_("Etat"), )
    pos_order_ids = fields.Many2many("pos.order", string=_("Commande POS"), help="")

    @api.depends("date", "user_id")
    def _compute_name(self):
        for rec in self:
            if rec.date and self.user_id:
                rec.name = "Synchronisation du " + rec.date.strftime('%d-%m-%Y') + " de " + rec.user_id.partner_id.name

    def synchroniser(self):
        self.user_synchronizer()


    def user_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/user/synchronized"
            req_headers = {
                'Authorization': self.server_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            list_user = response_data.get('users')
            for line in list_user:
                user = self.env['res.users'].search([('login','=',line.get('login'))])
                if not  user:
                    user = self.env['res.users'].sudo().create({'login':line.get('login'),
                                                                'name': line.get('name'),
                                                                'email': line.get('email'),
                                                                })

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, socket error: "+str(exp)))

    # self.env.ref("product.product_category_all").id

    def partner_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/partner/synchronized"
            req_headers = {
                'Authorization': self.server_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
            response_data = resp_obj.json()
            list_partner = response_data.get('partner')
            for line in list_partner:
                partner = self.env['res.partner'].search([('name','=',line.get('name'))])
                if not partner:
                    partner = self.env['res.partner'].sudo().create(line)

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, socket error: "+str(exp)))


    def product_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/product/synchronized"
            req_headers = {
                'Authorization': self.server_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
            response_data = resp_obj.json()
            list_objet = response_data.get('product')
            for line in list_objet:
                object = self.env['product.product'].search([('name','=',line.get('name'))])
                if not object:
                    ob = self.env['product.product'].sudo().create(line)

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, socket error: "+str(exp)))


    def employee_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/employee/synchronized"
            req_headers = {
                'Authorization': self.server_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
            response_data = resp_obj.json()
            list_objet = response_data.get('employee')
            for line in list_objet:
                object = self.env['hr.employee'].search([('name','=',line.get('name'))])
                if not object:
                    ob = self.env['hr.employee'].sudo().create(line)

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les ventes, socket error: "+str(exp)))
