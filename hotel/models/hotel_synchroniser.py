# -*- coding: utf-8 -*-

'''
Created on 22 Nov. 2019
@author: DESTER
'''

from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.http import request
from odoo import models, fields, api, exceptions,  _
from datetime import date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import json
import logging
import requests
import socket
import uuid
_logger = logging.getLogger(__name__)

class HotelDataSynchronized(models.Model):
    """

    """
    _name = "hotel.synchronized"
    _description = "Hotel Data Synchronized"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    AUTH_TOKEN_KEY = "gt1ld6bd8b6b4@749ed08pfc00b213@502094701"

    def _default_server_domain(self):
        return "http://217.76.60.8"

    def _default_port_server(self):
        return ""

    name = fields.Char("Nom ", translate=True, compute="_compute_name", store=True, help="")
    server_domain = fields.Char(string=_("Server Domaine"), default=_default_server_domain, track_visibility='onchange', help="")
    server_port = fields.Char(string=_("Server Port"), default=_default_port_server, track_visibility='onchange',)

    server_token = fields.Char(string=_("TokenId Serveur"), default="gt1ld6bd8b6b4@749ed08pfc00b213@502094701",
                               help="")
    date_synchronized = fields.Date(string=_("Date synchronisation"), track_visibility='onchange', help="")
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    periodic_mode = fields.Selection([('dayly', 'Journalier'),
                                      ('weekly', 'Hebdomadaire'),
                                      ('monthly', 'mensuel'),
                                      ('quarterly', 'Trimestriel'),
                                      ('halfyearly', 'Semestriel'),
                                      ('yearly', 'Annuel'),
                                      ('other', 'Autre')], string=_("Périodicité"), help="")

    user_id = fields.Many2one("res.users", string=_("Utilisateur"), tracking=True,
                              default=lambda self: self.env.user, required=True, readonly=True, )
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends("date_synchronized", "user_id")
    def _compute_name(self):
        for rec in self:
            if rec.date_synchronized and self.user_id:
                rec.name = "Synchronisation du " + rec.date_synchronized.strftime('%d-%m-%Y')


    def synchronized_base(self):
        for rec in self:
            rec.user_create_update_synchronizer()
            rec.category_product_synchronizer()
            rec.category_stat_product_synchronizer()

            rec.ir_sequence_synchronizer()
            rec.account_journal_synchronizer()
            rec.pos_methode_payment_synchronizer()

            rec.pos_config_synchronizer()
            rec.pos_restaurant_floor_synchronizer()
            rec.pos_restaurant_table_synchronizer()

            rec.user_id = self.env.user.id
            rec.date_last_update = datetime.now()

    def synchronized(self):
        for rec in self:
            rec.product_product_synchronizer()
            rec.partner_synchronizer()

            rec.user_id = self.env.user.id
            rec.date_last_update = datetime.now()

    def synchronized_data(self):
        for rec in self:

            rec.hotel_room_synchronizer()
            rec.hotel_service_synchronizer()
            rec.hotel_folio_synchronizer()
            rec.hotel_folio_line_synchronizer()
            rec.hotel_folio_line_service_synchronizer()
            rec.hotel_folio_payment_synchronizer()
            rec.pos_session_synchronizer()
            
            rec.pos_order_synchronizer()
            rec.hotel_folio_move_synchronizer()

            rec.user_id = self.env.user.id
            rec.date_last_update = datetime.now()


    def set_boolean_dict(self, value):
        for key in value:
            if value.get(key) == 'True':
                value.update({key:True})
            if value.get(key) == 'False':
                value.update({key:False})
        return value


    #User update data synchro
    def user_create_update_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/users/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }

            vals_list = dict()

            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()

            list_user = response_data.get('users')

            for line in list_user:


                user = self.env['res.users'].search([('login','=',line.get('login'))])
                if not  user:
                    user = self.env['res.users'].sudo().create(line)
                else:
                    user = self.env['res.users'].sudo().browse(int(line.get('id')))
                    del line['id']
                    user.sudo().write(line)


            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup


        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les utilisateurs, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les utilisateurs, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les utilisateurs connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les utilisateurs, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les utilisateurs, socket error: "+str(exp)))


    def category_product_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/categ/product/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }

            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()

            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_categ = response_data.get('categ')
            for line in list_categ:
                # _logger.info("LINE........"+str(line))

                cat = self.env['product.category'].search([('id','=',line.get('id'))])
                if not  cat:
                    ct = self.env['product.category'].sudo().create(line)
                else:
                    ct = self.env['product.category'].browse(int(line.get('id')))
                    del line['id']
                    ct.sudo().write(line)

            self.env.cr.commit()
            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, socket error: "+str(exp)))


    def category_stat_product_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/categ/stat/product/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_categ = response_data.get('categ')
            for line in list_categ:
                # _logger.info("LINE........"+str(line))

                cat = self.env['product.category.statistique'].search([('id','=',line.get('id'))])
                if not  cat:
                    ct = self.env['product.category.statistique'].sudo().create(line)
                else:
                    ct = self.env['product.category.statistique'].browse(int(line.get('id')))
                    del line['id']
                    ct.sudo().write(line)

            self.env.cr.commit()
            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, socket error: "+str(exp)))



    def product_product_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/product/synchronized"
            server_single_url = self.server_domain+":"+self.server_port+"/product/single/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            list_prod = []
            rooms = self.env['hotel.room'].search([])
            list_product_room = []
            list_product_template = []


            _logger.info("RESPONSE DATA..........." + str(server_url))
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
            response_data = resp_obj.json()

            list_product = response_data.get('product')
            for line in list_product:
                # _logger.info("...PROD...... DATA....LINE......." + str(line))
                p_temp = self.env['product.template'].search([('product_token', '=', line.get('product_token'))])

                if not p_temp:
                    ptemp = self.env['product.template'].sudo().create(line)
                    ptemp.sudo().write({'is_synchronized': True})
                    self.env.cr.commit()
                else:
                    # ptemp = self.env['product.template'].browse(int(line.get('id')))
                    p_temp = self.env['product.template'].search([('product_token', '=', line.get('product_token'))])

                    if p_temp:
                        for ptemp in p_temp:
                            if 'id' in line:
                                del line['id']
                            ptemp.sudo().write(line)
                            ptemp.sudo().write({'is_synchronized': True})
                            self.env.cr.commit()
                            break

            for r in rooms:
                list_product_room.append(r.product_id.id)

            prod_prod = self.env['product.product'].search([('id','not in',list_product_room)])
            for p in prod_prod:
                list_product_template.append(p.product_tmpl_id.id)

            products = request.env['product.template'].sudo().search([('id', 'in', list_product_template),('is_synchronized','=',False)])
            data = []
            for p in products:

                if not p.product_token or len(p.product_token) == 0:
                    p.write({'product_token':str(time.time())})
                list_prod.append({'name': (p.name or ""),
                                  'default_code': (p.default_code or ""),
                                  'list_price': int((p.list_price or 0)),
                                  'type': p.type,
                                  'categ_id': p.categ_id.id,
                                  'categ_stat_id':p.categ_stat_id.id,
                                  'available_in_pos':p.available_in_pos,
                                  'sale_ok':p.sale_ok,
                                  'purchase_ok':p.purchase_ok,
                                  'product_token':p.product_token,
                                  'id':p.id,
                                  })

                vals_list = dict(list_prod[0])

                # _logger.info("VAL____DTA______PROD....................."+str(vals_list))
                resp_obj = requests.post(server_single_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                res_data = resp_obj.json()
                if res_data.get('status') == "success":
                    p.write({'is_synchronized':True})
                list_prod = []


            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les categ, socket error: "+str(exp)))


    def hotel_room_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/hotel/room/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_room = response_data.get('rooms')
            for line in list_room:
                # _logger.info("LINE..ROOM........... DATA......" + str(line))

                r = self.env['hotel.room'].search([('id', '=', line.get('id'))])
                if not r:
                    ob = self.env['hotel.room'].sudo().create(line)
                else:
                    ob = self.env['hotel.room'].browse(int(line.get('id')))
                    del line['id']
                    ob.sudo().write(line)

            self.env.cr.commit()
            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, socket error: " + str(
                    exp)))


    def hotel_service_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/hotel/service/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_obj = response_data.get('services')
            for line in list_obj:
                # _logger.info("LINE...SERVICE....DATA........" + str(line))

                r = self.env['hotel.services'].search([('id', '=', line.get('id'))])
                if not r:
                    ob = self.env['hotel.services'].sudo().create(line)
                else:
                    ob = self.env['hotel.services'].browse(int(line.get('id')))
                    del line['id']
                    ob.sudo().write(line)
            self.env.cr.commit()
            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les chambres, socket error: " + str(
                    exp)))


    def partner_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/hotel/partner/synchronized"
            server_single_url = self.server_domain+":"+self.server_port+"/hotel/partner/single/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }

            vals_list = dict()
            list_partner = []
            _logger.info("...PARTNER...... Url......." + str(server_url))

            partners = self.env['res.partner'].sudo().search([]) #('is_synchronized','=',False)
            data = []
            for p in partners:
                if not p.partner_token or len(p.partner_token) == 0:
                    p.sudo().write({'partner_token': str(time.time())})
                list_partner.append({'name': p.name,
                                  'city': p.city,
                                  'company_type': p.company_type ,
                                  'type': p.type,
                                  'street': p.street,
                                  'street2': p.street2,
                                  'zip':p.zip,
                                  'country_id':p.country_id.id or '0',
                                  'vat':p.vat,
                                  'phone':p.phone,
                                  'partner_token':p.partner_token,
                                  'email':p.email,
                                  'mobile':p.mobile,
                                  'website':p.website,
                                  'maiden_name':p.maiden_name,
                                  'birthday':p.birthday,
                                  'place_birthday':p.place_birthday,
                                  'country_resident_id':p.country_resident_id.id or '0',
                                  'identification':p.identification or str(time.time() * 10000),
                                  'date_deliver':p.date_deliver,
                                  'identification_place_deliver':p.identification_place_deliver,
                                  'folio':p.folio,
                                  'room':p.room,
                                  'agence_id':p.agence_id.id,
                                  'partner_ref':p.partner_ref,
                                  'id':p.id,
                                  })

                vals_list = dict(list_partner[0])
                resp_obj = requests.post(server_single_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                response_data = resp_obj.json()
                if response_data.get('status') == 'success':
                    p.write({'is_synchronized':True})
                list_partner = []

            vals_list = {}
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
            response_data = resp_obj.json()
            list_ob = response_data.get('partners')

            for line in list_ob:
                # _logger.info("...PARTNER...... DATA....LINE......." + str(line))
                obj = self.env['res.partner'].search([('partner_token','=',line.get('partner_token'))])
                if not  obj:
                    ob = self.env['res.partner'].sudo().create(line)
                    self.env.cr.commit()
                else:
                    # ob = self.env['res.partner'].browse(int(line.get('id')))
                    objs = self.env['res.partner'].search([('partner_token','=',line.get('partner_token'))])
                    if objs:
                        for ob in objs:
                            if 'id' in line:
                                del line['id']
                            ob.sudo().write(line)
                            self.env.cr.commit()


            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, socket error: "+str(exp)))


    def hotel_folio_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/hotel/folio/synchronized"
            server_single_partner_url = self.server_domain+":"+self.server_port+"/hotel/partner/single/synchronized"

            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            response_data = {}
            vals_list = dict()
            list_folio = []

            _logger.info("...FOLIO...... Url......." + str(server_url))

            last_day = date.today() - timedelta(days=7)
            folios_1 = self.env['hotel.folio'].sudo().search([('state','not in',['done','cancel']),])
            folios_2 = self.env['hotel.folio'].sudo().search([('state','in',['done','cancel']),('date_from','>=',last_day)])
            data = []
            for ob in folios_1:
                if not ob.folio_token:
                    ob.folio_token = str(time.time())

                if not ob.sale_token:
                    ob.sale_token = str(time.time())
                list_folio.append({'date_from': (ob.date_from or False),
                                  'color': (ob.color or ""),
                                  'partner_token':ob.partner_id.partner_token,
                                  'partner_company_token':ob.partner_company_id.partner_token,
                                  'is_partner_company':ob.is_partner_company,
                                  'is_invoice_extra_customer':ob.is_invoice_extra_customer,
                                  'doc_number':ob.doc_number,
                                  'invoice_number':ob.invoice_number,
                                  'payment_amount':ob.payment_amount,
                                  'amount_total_folio':ob.amount_total_folio,
                                  'solde_folio':ob.solde_folio,
                                  'amount_purchase_order':ob.amount_purchase_order,
                                  'old_solde_folio':ob.old_solde_folio,
                                  'solde_folio_offert':ob.solde_folio_offert,
                                  'state':ob.state,
                                  'partner_origin':ob.partner_origin,
                                  'partner_dest':ob.partner_dest,
                                  'nb_person_male':ob.nb_person_male,
                                  'nb_person_female':ob.nb_person_female,
                                  'nb_person_child':ob.nb_person_child,
                                  'is_pos_order_compute':ob.is_pos_order_compute,
                                  'name':ob.name,
                                  'observation':ob.observation,
                                  'checkin_date':ob.checkin_date.strftime("%Y-%m-%d %H:%M:%S"),
                                  'checkin_date_day':ob.checkin_date_day,
                                  'checkout_date':ob.checkout_date.strftime("%Y-%m-%d %H:%M:%S"),
                                  'checkout_date_probable':ob.checkout_date_probable.strftime("%Y-%m-%d %H:%M:%S"),
                                  'hotel_policy':ob.hotel_policy,
                                  'duration':ob.duration,
                                  'duration_dummy':ob.duration_dummy,
                                  'agence_id':ob.agence_id.id or False,
                                  'pdj_offer':ob.pdj_offer,
                                  'user_token':ob.user_id.user_token,
                                  'folio_token':ob.folio_token,
                                  'sale_token':ob.sale_token,

                                  })#'pos_order_folio':ob.pos_order_folio,

                vals_list = dict(list_folio[0])

                p = ob.partner_id
                list_partner = []
                if not p.partner_token or len(p.partner_token) == 0:
                    p.sudo().write({'partner_token': str(time.time())})
                list_partner.append({'name': p.name,
                                  'city': p.city,
                                  'company_type': p.company_type ,
                                  'type': p.type,
                                  'street': p.street,
                                  'street2': p.street2,
                                  'zip':p.zip,
                                  'country_id':p.country_id.id or '0',
                                  'vat':p.vat,
                                  'phone':p.phone,
                                  'partner_token':p.partner_token,
                                  'email':p.email,
                                  'mobile':p.mobile,
                                  'website':p.website,
                                  'maiden_name':p.maiden_name,
                                  'birthday':p.birthday,
                                  'place_birthday':p.place_birthday,
                                  'country_resident_id':p.country_resident_id.id or '0',
                                  'identification':p.identification or str(time.time() * 10000),
                                  'date_deliver':p.date_deliver,
                                  'identification_place_deliver':p.identification_place_deliver,
                                  'folio':p.folio,
                                  'room':p.room,
                                  'agence_id':p.agence_id.id,
                                  'partner_ref':p.partner_ref,
                                  'id':p.id,
                                  }) #'pos_order_folio':ob.pos_order_folio,

                vals_list_p = dict(list_partner[0])
                resp_obj = requests.post(server_single_partner_url, data=vals_list_p, headers=req_headers, verify=False, timeout=150)

                # _logger.info("VAL........FOLIO......1......"+str(list_folio[0]))
                # _logger.info("VAL........FOLIO......2....."+str(vals_list))
                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                list_folio = []
                response_data = resp_obj.json()

            for ob in folios_2:
                if not ob.folio_token:
                    ob.folio_token = str(time.time())
                if not ob.sale_token:
                    ob.sale_token = str(time.time())
                list_folio.append({'date_from': (ob.date_from or False),
                                  'color': (ob.color or ""),
                                  'partner_token':ob.partner_id.partner_token,
                                  'partner_company_token':ob.partner_company_id.partner_token,
                                  'is_partner_company':ob.is_partner_company,
                                  'is_invoice_extra_customer':ob.is_invoice_extra_customer,
                                  'doc_number':ob.doc_number,
                                  'invoice_number':ob.invoice_number,
                                  'payment_amount':ob.payment_amount,
                                  'amount_total_folio':ob.amount_total_folio,
                                  'solde_folio':ob.solde_folio,
                                  'amount_purchase_order':ob.amount_purchase_order,
                                  'old_solde_folio':ob.old_solde_folio,
                                  'solde_folio_offert':ob.solde_folio_offert,
                                  'state':ob.state,
                                  'partner_origin':ob.partner_origin,
                                  'partner_dest':ob.partner_dest,
                                  'nb_person_male':ob.nb_person_male,
                                  'nb_person_female':ob.nb_person_female,
                                  'nb_person_child':ob.nb_person_child,

                                  'is_pos_order_compute':ob.is_pos_order_compute,
                                  'name':ob.name,
                                  'observation':ob.observation,
                                  'checkin_date':ob.checkin_date.strftime("%Y-%m-%d %H:%M:%S"),
                                  'checkin_date_day':ob.checkin_date_day,
                                  'checkout_date':ob.checkout_date.strftime("%Y-%m-%d %H:%M:%S"),
                                  'checkout_date_probable':ob.checkout_date_probable.strftime("%Y-%m-%d %H:%M:%S"),
                                  'hotel_policy':ob.hotel_policy,
                                  'duration':ob.duration,
                                  'duration_dummy':ob.duration_dummy,
                                  'agence_id':ob.agence_id.id or False,
                                  'pdj_offer':ob.pdj_offer,
                                  'user_token':ob.user_id.user_token,
                                  'folio_token':ob.folio_token,
                                  'sale_token':ob.sale_token,

                                  })

                vals_list = dict(list_folio[0])

                p = ob.partner_id
                list_partner = []
                if not p.partner_token or len(p.partner_token) == 0:
                    p.sudo().write({'partner_token': str(time.time())})
                list_partner.append({'name': p.name,
                                     'city': p.city,
                                     'company_type': p.company_type,
                                     'type': p.type,
                                     'street': p.street,
                                     'street2': p.street2,
                                     'zip': p.zip,
                                     'country_id': p.country_id.id or '0',
                                     'vat': p.vat,
                                     'phone': p.phone,
                                     'partner_token': p.partner_token,
                                     'email': p.email,
                                     'mobile': p.mobile,
                                     'website': p.website,
                                     'maiden_name': p.maiden_name,
                                     'birthday': p.birthday,
                                     'place_birthday': p.place_birthday,
                                     'country_resident_id': p.country_resident_id.id or '0',
                                     'identification': p.identification or str(time.time()*10000),
                                     'date_deliver': p.date_deliver,
                                     'identification_place_deliver': p.identification_place_deliver,
                                     'folio': p.folio,
                                     'room': p.room,
                                     'agence_id': p.agence_id.id,
                                     'partner_ref': p.partner_ref,
                                     'id': p.id,
                                     })

                vals_list_p = dict(list_partner[0])
                resp_obj = requests.post(server_single_partner_url, data=vals_list_p, headers=req_headers, verify=False,timeout=150)

                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                list_folio = []

                response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, socket error: "+str(exp)))


    def hotel_folio_line_synchronizer(self):
        try:
            server_url = self.server_domain+":"+self.server_port+"/hotel/folio/line/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            response_data = {}
            vals_list = dict()
            list_line_folio = []

            _logger.info("...FOLIO LINE...... Url......." + str(server_url))

            last_day = date.today() - timedelta(days=7)
            folios_1 = self.env['hotel.folio'].sudo().search([('state','not in',['done','cancel']),])
            folios_2 = self.env['hotel.folio'].sudo().search([('state','in',['done','cancel']),('date_from','>=',last_day)])
            data = []
            list_tax = ""
            for folio in folios_1:
                list_tax = ""
                for ob in folio.room_line_ids:
                    if not ob.folio_line_token:
                        ob.folio_line_token = str(time.time())
                    for tx in ob.tax_id.ids:
                        list_tax += str(tx)+";"
                    list_line_folio.append({'folio_token': (ob.folio_id.folio_token or ""),
                                      'room_token': (ob.room_id.room_token or False),
                                      'product_token': (ob.product_id.product_tmpl_id.product_token or False),
                                      'name':ob.name,
                                      'checkin_date':ob.checkin_date,
                                      'checkout_date':ob.checkout_date,
                                      'is_reserved':ob.is_reserved,
                                      'agence_id':ob.agence_id.id or False,
                                      'price_unit':ob.price_unit,
                                      'product_uom_qty':ob.product_uom_qty,
                                      'discount':ob.discount,
                                      'list_tax': list_tax,
                                      'folio_line_token':ob.folio_line_token,
                                      }) #'product_uom':ob.product_uom.id or False,


                    vals_list = dict(list_line_folio[0])
                    _logger.info("FOLIO.......LINE........D_SEND..1......"+str(list_line_folio[0]))
                    _logger.info("FOLIO.......LINE........D_SEND..2......."+str(vals_list))
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                    list_line_folio = []
                    response_data = resp_obj.json()

            for folio in folios_2:
                list_tax = ""
                for ob in folio.room_line_ids:
                    if not ob.folio_line_token:
                        ob.folio_line_token = str(time.time())
                    for tx in ob.tax_id.ids:
                        list_tax += str(tx)+";"
                    list_line_folio.append({'folio_token': (ob.folio_id.folio_token or ""),
                                      'room_token': (ob.room_id.room_token or False),
                                      'product_token': (ob.product_id.product_tmpl_id.product_token or False),
                                      'name':ob.name,
                                      'checkin_date':ob.checkin_date,
                                      'checkout_date':ob.checkout_date,
                                      'is_reserved':ob.is_reserved,
                                      'agence_id':ob.agence_id.id or False,
                                      'price_unit':ob.price_unit,
                                      'product_uom_qty':ob.product_uom_qty,
                                      'discount':ob.discount,
                                      'list_tax': list_tax,
                                      'folio_line_token':ob.folio_line_token,

                                      }) #'product_uom':ob.product_uom.id or False,

                    vals_list = dict(list_line_folio[0])
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                    list_line_folio = []

                    response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(message="Problem d'identification serveur, vérifier le token serveur fournir", title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, Timeout over: "+str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, validation error: "+str(exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners connexion error: "+str(exp)))
        except requests.RequestException as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, request error: "+str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les partners, socket error: "+str(exp)))


    def hotel_folio_line_service_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/folio/line/service/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            response_data = {}
            vals_list = dict()
            list_line_folio = []

            _logger.info("...FOLIO LINE....SERVICE.. Url......." + str(server_url))

            last_day = date.today() - timedelta(days=7)
            folios_1 = self.env['hotel.folio'].sudo().search([('state', 'not in', ['done', 'cancel']), ])
            folios_2 = self.env['hotel.folio'].sudo().search(
                [('state', 'in', ['done', 'cancel']), ('date_from', '>=', last_day)])
            data = []
            for folio in folios_1:
                list_tax = ""
                for ob in folio.service_line_ids:
                    if not ob.line_service_token:
                        ob.line_service_token = str(time.time())

                    for tx in ob.tax_id.ids:
                        list_tax += str(tx)+";"

                    list_line_folio.append({'folio_token': (ob.folio_id.folio_token or ""),
                                            'product_token': (ob.product_id.product_tmpl_id.product_token or False),
                                            'name': ob.name,
                                            'ser_checkin_date': ob.ser_checkin_date,
                                            'ser_checkout_date': ob.ser_checkout_date,
                                            'agence_id': ob.agence_id.id or False,
                                            'price_unit': ob.price_unit,
                                            'product_uom_qty': ob.product_uom_qty,
                                            'product_uom': ob.product_uom.id or False,
                                            'list_tax':list_tax,
                                            'line_service_token': ob.line_service_token,

                                            })
                    vals_list = dict(list_line_folio[0])
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                    list_line_folio = []
                    response_data = resp_obj.json()

            for folio in folios_2:
                list_tax = ""
                for ob in folio.service_line_ids:
                    if not ob.line_service_token:
                        ob.line_service_token = str(time.time())

                    for tx in ob.tax_id.ids:
                        list_tax += str(tx)+";"

                    list_line_folio.append({'folio_token': (ob.folio_id.folio_token or ""),
                                            'product_token': (ob.product_id.product_tmpl_id.product_token or False),
                                            'name': ob.name,
                                            'ser_checkin_date': ob.ser_checkin_date,
                                            'ser_checkout_date': ob.ser_checkout_date,
                                            'agence_id': ob.agence_id.id or False,
                                            'price_unit': ob.price_unit,
                                            'product_uom_qty': ob.product_uom_qty,
                                            'product_uom': ob.product_uom.id or False,
                                            'tax_id': list_tax,
                                            'line_service_token': ob.line_service_token,

                                            })

                    vals_list = dict(list_line_folio[0])
                    resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                    list_line_folio = []

                    response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les partners, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les partners, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les partners connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les partners, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les partners, socket error: " + str(
                    exp)))


    def hotel_folio_payment_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/folio/payment/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            response_data = {}
            vals_list = dict()
            list_payment = []
            last_day = date.today() - timedelta(days=7)
            payments = self.env['account.payment'].sudo().search([('state', 'not in', ['draft','cancelled']),('payment_date','>=',last_day) ])
            data = []
            _logger.info("PAYMENT......payments.............." + str(payments))
            for ob in  payments:
                folio_token = False
                if not ob.paiement_token or len(ob.paiement_token) == 0:
                    ob.paiement_token = str(time.time())
                if ob.folio_id:
                    folio_token = ob.folio_id.folio_token
                list_payment.append({'paiement_token': (ob.paiement_token or ""),
                                        'partner_token': (ob.partner_id.partner_token or False),
                                        'name': ob.name,
                                        'partner_type': ob.partner_type,
                                        'journal_id': ob.journal_id.id,
                                        'journal_token': ob.journal_id.journal_token,
                                        'payment_method_id': ob.payment_method_id.id,
                                        'amount': ob.amount,
                                        'currency_id': ob.currency_id.id,
                                        'payment_date': ob.payment_date,
                                        'communication': ob.communication,
                                        'folio_token': folio_token,
                                        'state':ob.state,
                                        'name_origin_server':ob.name,
                                        })
                vals_list = dict(list_payment[0])

                _logger.info("PAYMENT......XXXXXXXXXX.............."+str(vals_list))

                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                response_data = resp_obj.json()
                list_payment = []

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les paiements, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les paiements, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les paiements connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les paiements, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les paiements, socket error: " + str(
                    exp)))


    def hotel_folio_move_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/folio/move/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            response_data = {}
            list_move = []
            last_day = date.today() - timedelta(days=7)
            moves = self.env['account.move'].sudo().search([('state', 'not in', ['draft','cancelled']), ('invoice_date', '>=', last_day)])
            data = []
            list_move_lines = ""
            list_tax = ""
            _logger.info("MOVE..............VAL........" + str(moves))
            for ob in moves:
                folio_token = False
                if not ob.move_token or len(ob.move_token) == 0:
                    ob.move_token = str(time.time())
                if ob.folio_id:
                    folio_token = ob.folio_id.folio_token

                for line in ob.invoice_line_ids:

                    if not line.move_line_token or len(line.move_line_token) == 0:
                        line.move_line_token = str(time.time())

                    list_tax = ""
                    for tx in line.tax_ids.ids:
                        list_tax += str(tx) + ";"

                    value_line = {'product_id': line.product_id.id or False,
                                  'move_token': line.move_id.move_token,
                                  'product_token': line.product_id.product_tmpl_id.product_token,
                                  'quantity': line.quantity,
                                  'price_unit': line.price_unit,
                                  'discount': line.discount,
                                  'display_type': line.display_type,
                                  'item': line.item,
                                  'list_tax': list_tax,
                                  'move_line_token': line.move_line_token,
                                  'name':line.name,
                                  }
                    list_move_lines += str(value_line) + ";"
                sale = self.env['sale.order'].search([('name','=',ob.invoice_origin)],limit=1)
                pur = self.env['purchase.order'].search([('name','=',ob.invoice_origin)],limit=1)
                invoice_origin_token = False
                if sale:
                    invoice_origin_token = sale.sale_token
                if pur:
                    invoice_origin_token = pur.purchase_token
                list_move.append({'move_token': (ob.move_token or ""),
                                   'partner_token': (ob.partner_id.partner_token or False),
                                   'name': ob.name,
                                   'invoice_date': ob.invoice_date,
                                   'invoice_date_due': ob.invoice_date_due,
                                   'type': ob.type,
                                   'currency_id': ob.currency_id.id,
                                   'invoice_origin': ob.invoice_origin,
                                   'invoice_origin_token': invoice_origin_token,
                                   'folio_token': folio_token,
                                   'ref': ob.ref,
                                   'invoice_payment_term_id': ob.invoice_payment_term_id.id,
                                   'journal_id': ob.journal_id.id,
                                   'name_origin_server': ob.name,
                                  'list_move_lines': list_move_lines
                                     })


                vals_list = dict(list_move[0])
                _logger.info("MOVE..............VAL........"+str(vals_list))
                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                list_move = []
                response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les moves, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les moves, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les moves connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les moves, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les moves, socket error: " + str(
                    exp)))


    def pos_config_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/config/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_config = response_data.get('config')
            for line in list_config:
                _logger.info("LINE..POS....CONFIG........... DATA......" + str(line))

                r = self.env['pos.config'].search([('id', '=', line.get('id'))])
                r2 = self.env['pos.config'].search([('config_token', '=', line.get('config_token'))])
                if not r and not r2:
                    if 'id' in line:
                        del line['id']
                    ob = self.env['pos.session'].sudo().create(line)
                else:
                    if r:
                        if 'id' in line:
                            del line['id']
                        r.sudo().write(line)
                    if r2:
                        if 'id' in line:
                            del line['id']
                        r2.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les config pos, socket error: " + str(exp)))




    def pos_restaurant_floor_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/restaurant/floor/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........." + str(server_url))

            list_resto = response_data.get('resto_floor')
            for line in list_resto:
                # _logger.info("LINE..RESTO.....FLOOR........... DATA......" + str(line))
                r = self.env['restaurant.floor'].search([('id', '=', line.get('id'))])
                r2 = self.env['restaurant.floor'].search([('resto_floor_token', '=', line.get('resto_floor_token'))])

                config = self.env['pos.config'].search([('config_token', '=', line.get('config_token'))], limit=1)

                if not r and not r2:
                    line.update({'pos_config_id':config.id})
                    del line['config_token']
                    del line['id']
                    ob = self.env['restaurant.floor'].sudo().create(line)
                else:
                    if r:
                        line.update({'pos_config_id': config.id})
                        if 'config_token' in line:
                            del line['config_token']
                        if 'id' in line:
                            del line['id']
                        r.sudo().write(line)
                    if r2:
                        line.update({'pos_config_id': config.id})
                        if 'config_token' in line:
                            del line['config_token']
                        if 'id' in line:
                            del line['id']
                        r2.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les config pos, socket error: " + str(
                    exp)))

    def pos_restaurant_table_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/restaurant/table/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_table = response_data.get('resto_table')
            for line in list_table:
                # _logger.info("LINE..RESTO.....TABLE........... DATA......" + str(line))
                r = self.env['restaurant.table'].search([('id', '=', line.get('id'))])
                r2 = self.env['restaurant.table'].search([('resto_table_token', '=', line.get('resto_table_token'))])
                floor = self.env['restaurant.floor'].search([('resto_floor_token','=',line.get('resto_floor_token'))], limit=1)
                if not r and not r2:
                    del line['resto_floor_token']
                    del line['id']
                    line.update({'floor_id':floor.id})
                    ob = self.env['restaurant.table'].sudo().create(line)
                else:
                    if r:
                        line.update({'floor_id': floor.id})
                        if 'resto_floor_token' in line:
                            del line['resto_floor_token']
                        if 'id' in line:
                            del line['id']
                        r.sudo().write(line)
                    if r2:
                        line.update({'floor_id': floor.id})
                        if 'resto_floor_token' in line:
                            del line['resto_floor_token']
                        if 'id' in line:
                            del line['id']
                        r2.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les resto table pos, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les resto table pos, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les resto table pos connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les resto table pos, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les resto table pos, socket error: " + str(exp)))



    def pos_methode_payment_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/method/payment/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_method = response_data.get('pos_method')
            for line in list_method:

                r = self.env['pos.payment.method'].search([('id', '=', line.get('id'))])
                r2 = self.env['pos.payment.method'].search([('pos_payment_method_token', '=', line.get('pos_payment_method_token'))])
                journal = self.env['account.journal'].search([('journal_token','=', line.get('journal_token') )])
                if not r and not r2:
                    del line['journal_token']
                    del line['id']
                    line.update({'cash_journal_id':journal.id})

                    ob = self.env['pos.payment.method'].sudo().create(line)
                else:
                    if r:
                        line.update({'cash_journal_id': journal.id})
                        if 'journal_token' in line:
                            del line['journal_token']
                        if 'id' in line:
                            del line['id']
                        r.sudo().write(line)
                    if r2:
                        line.update({'cash_journal_id': journal.id})
                        if 'journal_token' in line:
                            del line['journal_token']
                        if 'id' in line:
                            del line['id']
                        r2.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les method payment, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les method payment, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les resto table pos connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les method payment, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les resto table pos, socket error: " + str(exp)))


    def account_journal_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/account/journal/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........."+str(server_url))

            list_journal = response_data.get('journals')
            for line in list_journal:

                r = self.env['account.journal'].search([('id', '=', line.get('id'))])
                r2 = self.env['account.journal'].search([('journal_token', '=', line.get('journal_token'))])
                if not r and not r2:
                    del line['id']
                    _logger.info(" DATA....JOURNAL....LINE....CREATE..." + str(line))
                    ob = self.env['account.journal'].sudo().create(line)
                # else:
                #     if r:
                #         if 'id' in line:
                #             del line['id']
                #         r.sudo().write(line)
                #     if r2:
                #         if 'id' in line:
                #             del line['id']
                #
                #         _logger.info(" DATA....JOURNAL....LINE....UPDATE..." + str(line))
                #         r2.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les journaux, Timeout over: " + str(exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les journaux payment, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les journaux connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les journaux payment, request error: " + str(exp)))
        except socket.error as exp:
            raise ValidationError(_("Impossible de contacter l'instance principale pour synchroniser les resto table pos, socket error: " + str(exp)))


    def ir_sequence_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/sequence/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)

            response_data = resp_obj.json()
            _logger.info("RESPONSE DATA..........." + str(server_url))

            list_sequence = response_data.get('sequence')
            for line in list_sequence:

                r = self.env['ir.sequence'].search([('id', '=', int(line.get('id')))], limit=1)
                if not r:
                    del line['id']
                    _logger.info(" DATA....SEQ....LINE....CREATE..." + str(line))
                    ob = self.env['ir.sequence'].sudo().create(line)
                else:
                    if r:
                        if 'id' in line:
                            del line['id']
                        _logger.info(" DATA....SEQ....LINE...UPDATE...." + str(line))
                        r.sudo().write(line)

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les sequence, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les sequence, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les sequence connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les sequence, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les sequence, socket error: " + str(
                    exp)))

    def pos_session_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/session/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            response_data = {}
            vals_list = dict()
            list_session = []
            last_day = date.today() - timedelta(days=7)
            sessions = self.env['pos.session'].sudo().search([ '|', ('state','in',['opened']),('start_at','>=',last_day) ])
            data = []
            _logger.info("PAYMENT......POS SESSION.............." + str(sessions))
            for ob in  sessions:
                if not ob.session_token or len(ob.session_token) == 0:
                    ob.session_token = str(time.time())

                list_session.append({'session_token': ob.session_token or "",
                                        'config_id': ob.config_id.id,
                                        'config_token': ob.config_id.config_token,
                                        'name': ob.name,
                                        'user_id': ob.user_id.id,
                                        'user_token': ob.user_id.user_token,
                                        'start_at':ob.start_at,
                                        'stop_at':ob.stop_at,
                                        'state': ob.state,
                                        'sequence_number':ob.sequence_number,
                                        'login_number':ob.login_number,
                                        'id':ob.id,
                                        })
                vals_list = dict(list_session[0])

                _logger.info("SESSION......XXXXXXXXXX.............."+str(vals_list))

                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                response_data = resp_obj.json()
                list_payment = []

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos session, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos session, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos session connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos session, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos session, socket error: " + str(
                    exp)))


    def pos_order_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/pos/order/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            response_data = {}
            list_pos = []
            last_day = date.today() - timedelta(days=7)
            pos_order = self.env['pos.order'].sudo().search([('state', 'not in', ['draft','cancel']), ('date_order', '>=', last_day)])
            data = []
            list_pos_lines = ""
            list_pos_payment_lines = ""
            list_tax = ""
            _logger.info("POS........ORDER......VAL........" + str(pos_order))
            for ob in pos_order:
                folio_token = False
                if not ob.pos_token or len(ob.pos_token) == 0:
                    ob.pos_token = str(time.time())
                if ob.folio_id:
                    folio_token = ob.folio_id.folio_token

                for line in ob.lines:

                    if not line.pos_line_token or len(line.pos_line_token) == 0:
                        line.pos_line_token = str(time.time())

                    list_tax = ""
                    for tx in line.tax_ids_after_fiscal_position.ids:
                        list_tax += str(tx) + ";"

                    value_line = {'product_id': line.product_id.id or False,
                                  'pos_token': line.order_id.pos_token,
                                  'product_token': line.product_id.product_tmpl_id.product_token,
                                  'qty': line.qty,
                                  'price_unit': line.price_unit,
                                  'discount': line.discount,
                                  'product_uom_id': line.product_uom_id.id,
                                  'list_tax': list_tax,
                                  'pos_line_token': line.pos_line_token,
                                  'price_subtotal':line.price_subtotal,
                                  'price_subtotal_incl':line.price_subtotal_incl,
                                  }
                    list_pos_lines += str(value_line) + ";"

                for pay in ob.payment_ids:
                    if not pay.pos_payment_token or len(pay.pos_payment_token) == 0:
                        pay.pos_payment_token = str(time.time())

                    value_pay_line = {
                        'payment_method_id':pay.payment_method_id.id,
                        'pos_payment_method_token':pay.payment_method_id.pos_payment_method_token,
                        'amount':pay.amount,
                        'name': pay.name,
                        'session_token':pay.session_id.session_token,
                        'pos_payment_token':pay.pos_payment_token,
                    }
                    list_pos_payment_lines += str(value_pay_line) + ";"

                list_pos.append({'pos_token': (ob.pos_token or ""),
                                   'partner_token': (ob.partner_id.partner_token or False),
                                   'name': ob.name,
                                   'date_order': ob.date_order.strftime("%Y-%m-%d %H:%M:%S"),
                                   'folio_token': folio_token,
                                   'table_id': ob.table_id.id,
                                   'resto_table_token': ob.table_id.resto_table_token,
                                   'session_id': ob.session_id.id,
                                   'session_token': ob.session_id.session_token,
                                   'user_id': ob.user_id.id,
                                   'user_token': ob.user_id.user_token,
                                   'customer_count':ob.customer_count,
                                   'name_origin_server': ob.name,
                                   'pos_reference': ob.pos_reference,
                                   'cashier': ob.cashier,
                                   'amount_tax': ob.amount_tax,
                                   'amount_total': ob.amount_total,
                                   'amount_paid': ob.amount_paid,
                                   'amount_return': ob.amount_return,
                                   'paiement_method_name': ob.paiement_method_name,
                                   'list_pos_lines': list_pos_lines,
                                    'list_pos_payment_lines':list_pos_payment_lines,
                                     })


                vals_list = dict(list_pos[0])
                _logger.info("MOVE..............VAL........"+str(vals_list))
                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                list_pos = []
                response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, socket error: " + str(
                    exp)))


    def sale_order_synchronizer(self):
        try:
            server_url = self.server_domain + ":" + self.server_port + "/sale/order/synchronized"
            req_headers = {
                'Authorization': self.server_token,
                'company_token': self.env.user.company_id.company_token,
            }
            vals_list = dict()
            response_data = {}
            list_pos = []
            last_day = date.today() - timedelta(days=7)
            sale_order = self.env['sale.order'].sudo().search([('state', 'not in', ['draft','cancel']), ('date_order', '>=', last_day),('is_folio','=',False)])
            data = []
            list_sale_lines = ""
            list_tax = ""
            _logger.info("SALE........ORDER......VAL........" + str(sale_order))
            for ob in pos_order:
                folio_token = False
                if not ob.pos_token or len(ob.pos_token) == 0:
                    ob.pos_token = str(time.time())
                if ob.folio_id:
                    folio_token = ob.folio_id.folio_token

                for line in ob.lines:

                    if not line.pos_line_token or len(line.pos_line_token) == 0:
                        line.pos_line_token = str(time.time())

                    list_tax = ""
                    for tx in line.tax_ids_after_fiscal_position.ids:
                        list_tax += str(tx) + ";"

                    value_line = {'product_id': line.product_id.id or False,
                                  'pos_token': line.order_id.pos_token,
                                  'product_token': line.product_id.product_tmpl_id.product_token,
                                  'qty': line.qty,
                                  'price_unit': line.price_unit,
                                  'discount': line.discount,
                                  'product_uom_id': line.product_uom_id.id,
                                  'list_tax': list_tax,
                                  'pos_line_token': line.pos_line_token,
                                  'price_subtotal':line.price_subtotal,
                                  'price_subtotal_incl':line.price_subtotal_incl,
                                  }
                    list_pos_lines += str(value_line) + ";"

                for pay in ob.payment_ids:
                    if not pay.pos_payment_token or len(pay.pos_payment_token) == 0:
                        pay.pos_payment_token = str(time.time())

                    value_pay_line = {
                        'payment_method_id':pay.payment_method_id.id,
                        'pos_payment_method_token':pay.payment_method_id.pos_payment_method_token,
                        'amount':pay.amount,
                        'name': pay.name,
                        'session_token':pay.session_id.session_token,
                        'pos_payment_token':pay.pos_payment_token,
                    }
                    list_pos_payment_lines += str(value_pay_line) + ";"

                list_pos.append({'pos_token': (ob.pos_token or ""),
                                   'partner_token': (ob.partner_id.partner_token or False),
                                   'name': ob.name,
                                   'date_order': ob.date_order.strftime("%Y-%m-%d %H:%M:%S"),
                                   'folio_token': folio_token,
                                   'table_id': ob.table_id.id,
                                   'resto_table_token': ob.table_id.resto_table_token,
                                   'session_id': ob.session_id.id,
                                   'session_token': ob.session_id.session_token,
                                   'user_id': ob.user_id.id,
                                   'user_token': ob.user_id.user_token,
                                   'customer_count':ob.customer_count,
                                   'name_origin_server': ob.name,
                                   'pos_reference': ob.pos_reference,
                                   'cashier': ob.cashier,
                                   'amount_tax': ob.amount_tax,
                                   'amount_total': ob.amount_total,
                                   'amount_paid': ob.amount_paid,
                                   'amount_return': ob.amount_return,
                                   'paiement_method_name': ob.paiement_method_name,
                                   'list_pos_lines': list_pos_lines,
                                    'list_pos_payment_lines':list_pos_payment_lines,
                                     })


                vals_list = dict(list_pos[0])
                _logger.info("MOVE..............VAL........"+str(vals_list))
                resp_obj = requests.post(server_url, data=vals_list, headers=req_headers, verify=False, timeout=150)
                list_pos = []
                response_data = resp_obj.json()

            if 'authorisation_auth' in response_data:
                self.env.user.notify_warning(
                    message="Problem d'identification serveur, vérifier le token serveur fournir",
                    title="SYNCHRO MESSAGE", sticky="red")  # Envoie notification popup
            else:
                self.env.user.notify_warning(message=response_data.get('msg'), title="SYNCHRO MESSAGE",
                                             sticky="red")  # Envoie notification popup

        except requests.Timeout as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, Timeout over: " + str(
                    exp)))
        except requests.HTTPError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, validation error: " + str(
                    exp)))
        except requests.ConnectionError as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order connexion error: " + str(
                    exp)))
        except requests.RequestException as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, request error: " + str(
                    exp)))
        except socket.error as exp:
            raise ValidationError(
                _("Impossible de contacter l'instance principale pour synchroniser les pos order, socket error: " + str(
                    exp)))
