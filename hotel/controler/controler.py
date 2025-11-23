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

class HOTELMPushDataSynchronized(http.Controller):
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
                          'type':(p.company_type or ""),
                          'website': (p.website or "")})

            return json.dumps(objet)
        return json.dumps([{}])

    def get_company_objet(self, id_objet):
        objet = []
        company_token = uuid.uuid4().hex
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
        branch_token = uuid.uuid4().hex
        if id_objet != False:
            p = request.env['res.branch'].sudo().browse(id_objet)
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
                          'token': (p.branch_token or ""),
                          'website': (p.website or "")})
            return json.dumps(objet)
        return json.dumps([{}])

    def get_branch_objet_by_Code(self, code):
        objet = []
        p = request.env['res.branch'].sudo().search([('code','=',code)])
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
                          'token': (p.branch_token or ""),
                          'website': (p.website or "")})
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

    def get_partner_by_email_name_identification(self, email, name, identification):
        res = request.env['res.partner'].sudo().search(['|','|',('email', 'ilike', email),
                                                        ('name', 'ilike', name),
                                                        ('identification','ilike',identification)])
        for rs in res:
            return rs
        return False

    def get_room_by_name(self, name):
        hotel_room = request.env['hotel.room'].sudo().search([('name', '=', name)])
        for res in hotel_room:
            return res
        return False

    def get_room_by_type(self, id_type):
        hotel_room = request.env['hotel.room'].sudo().search([('room_categ_id', '=',id_type ),
                                                              ('status','in',['available','reserved'])])
        for res in hotel_room:
            return res
        return False

    def get_room_by_type_by_agence(self, id_type, agence):
        hotel_room = request.env['hotel.room'].sudo().search([('room_categ_id', '=', int(id_type) ),
                                                              ('agence_id','=', int(agence)),
                                                              ])
        for res in hotel_room:
            return res
        return False

    def get_agence_by_name(self, name):
        res = request.env['res.branch'].sudo().search([('name', 'ilike', name)])
        for rs in res:
            return rs.id
        return False

    def get_agence_by_id(self, id):
        res = request.env['res.branch'].sudo().search([('id', '=', id)])
        for rs in res:
            return rs.id
        return False


    def _get_agency_related_render_values(self,values):
        branch_id = request.env['res.branch']
        value = []
        branch = 'branch_id' in values and values['branch_id'] != '' and request.env['res.branch'].browse(
            int(values['branch_id']))

        values.update({'branches': branch_id.get_hotel_branches(),
                    'branch': branch})
        return values

    def _get_room_type_related_render_values(self,values):
        room_type_id = request.env['hotel.room.type']
        value = []
        room_type = 'room_type_id' in values and values['room_type_id'] != '' and request.env['hotel.room.type'].browse(
            int(values['room_type_id']))

        values.update({'room_types': room_type_id.get_hotel_room_type(),
                    'room_type': room_type})
        return values


    @http.route(["/hotel/folio"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def hotel_folio_synchronized(self, **post):

        _logger.info("RESQUEST...VALUE......"+str(request.httprequest.headers))

        _logger.info("POST........."+str(post))

        val_data = post

        if self.get_boolean_value(val_data.get("auth_token")) == HOTELMPushDataSynchronized.AUTH_TOKEN_KEY:

            result_json = dict()
            list_result = []
            data = []

            partner_email = self.get_boolean_value(val_data.get("email"))
            id_type = self.get_boolean_value(val_data.get("room_type_id"))
            adults = self.get_boolean_value(val_data.get("adults"))
            children = self.get_boolean_value(val_data.get("children"))
            code_promo = self.get_boolean_value(val_data.get("code_promo"))
            date_arrive = self.get_boolean_value(val_data.get("checkin"))
            date_arrive = datetime.strptime(date_arrive, "%m/%d/%Y").strftime('%Y-%m-%d')
            date_depart = self.get_boolean_value(val_data.get("checkout"))
            date_depart = datetime.strptime(date_depart, "%m/%d/%Y").strftime('%Y-%m-%d')

            type = ""

            room = self.get_room_by_type(id_type)

            partner = self.get_partner_by_email(partner_email)
            if  not partner:
                vals_list = {'name': partner_email.split('@')[0],
                          'street': False,
                          'city': False,
                          'zip': False,
                          'country_id': False,
                          'phone': False,
                          'email': partner_email,
                          'company_type':'person',
                          'website': False}
                partner = request.env['res.partner'].sudo().create(vals_list)


            if partner and room:
                folio_val_list = {
                    'date_from':date_arrive,
                    'nb_person_male':adults,
                    'nb_person_child':children,
                    'partner_id': partner.id,
                    'checkin_date':date_arrive,
                    'checkout_date':date_depart,
                    'code_promo':code_promo,
                }
                folio_object = request.env['hotel.folio'].sudo().create(folio_val_list)
                folio_line_val_list = {
                    'folio_id': folio_object.id,
                    'product_id':room.product_id.id,
                    'name':room.name,
                    'product_uom_qty':1,
                    'price_unit':room.list_price,
                    'checkin_date': date_arrive,
                    'checkout_date': date_depart,
                    'is_reserved':True,
                }

                folio_line_object = request.env['hotel.folio.line'].sudo().create(folio_line_val_list)

                #Notify block
                res_users = request.env['res.users'].sudo().search([])
                try:
                    partner_to_subscribe = set()
                    for rs in res_users:
                        if request.env.ref("hotel.group_dex").id in rs.groups_id.ids or request.env.ref(
                                "hotel.group_hotel_manager").id in rs.groups_id.ids or request.env.ref(
                            "hotel.group_hotel_user").id in rs.groups_id.ids:
                            partner_to_subscribe.add(rs.partner_id.id)

                    folio_object.message_subscribe(partner_ids=list(partner_to_subscribe))

                    folio_object.message_post_with_view('hotel.hotel_folio_reserved_template',
                                                values={'partner': folio_object.partner_id.name,
                                                        'room_type': type,
                                                        'date': folio_object.checkin_date.strftime('%d-%m-%Y')})

                except:
                    request.env.user.notify_warning(_("Impossible d'envoyer la notification aus responsables DEX !"))


                list_result.append({'status': 'ok', 'id_insert': folio_object.id})
                data.append({'resultat': list_result})
                result_json = dict(data[0])
                return json.dumps(result_json)

            else:
                list_result.append({'status': 'error_create_folio'})
                data.append({'resultat': list_result})
                result_json = dict(data[0])
                return json.dumps(result_json)

        else:
            return json.dumps({'authorisation_key_error': 1})

    # Controler function formulaire on local website
    @http.route(['/hotel_reservation'],
                type='http',
                auth="public", csrf=False,
                methods=['GET'], website=True)
    def hotel_reservation_form(self, **post):
        _logger.info("POST........." + str(post))
        check_room = "check"
        post.update({'msg_welcome':''})
        render_values = {'checkout': post}
        render_values.update(self._get_agency_related_render_values(post))
        render_values.update(self._get_room_type_related_render_values(post))
        _logger.info("render_values........GET......." + str(render_values))
        return request.render("website.reservation", render_values)



    #Controler function formulaire on local website
    @http.route(['/hotel/reservation'],
                type='http',
                auth="public", csrf=False,
                methods=['POST','GET'], website=True)
    def reservation_form(self, **post):
        _logger.info("POST........." + str(post))
        check_room = "check"
        render_values = {'checkout':post}
        if post:
            val_data = post
            _logger.info("POST.....Check Inta...." + str(post))
            partner_name = self.get_boolean_value(val_data.get("name"))
            partner_phone = self.get_boolean_value(val_data.get("phone"))
            partner_email = self.get_boolean_value(val_data.get("email"))
            partner_identification = self.get_boolean_value(val_data.get("identification"))
            id_type = self.get_boolean_value(val_data.get("room_type_id"))
            agence = self.get_boolean_value(val_data.get("branch_id"))
            place_birthday = self.get_boolean_value(val_data.get("place_birthday"))
            male = self.get_boolean_value(val_data.get("male"))
            female = self.get_boolean_value(val_data.get("female"))
            children = self.get_boolean_value(val_data.get("children"))
            code_promo = self.get_boolean_value(val_data.get("code_promo"))
            origin = self.get_boolean_value(val_data.get("origin"))
            destination = self.get_boolean_value(val_data.get("destination"))
            company_name = self.get_boolean_value(val_data.get("company_name"))
            date_arrive = self.get_boolean_value(val_data.get("checkin"))
            date_arrive = datetime.strptime(date_arrive, "%Y-%m-%d").strftime('%Y-%m-%d')
            date_depart = self.get_boolean_value(val_data.get("checkout"))
            date_depart = datetime.strptime(date_depart, "%Y-%m-%d").strftime('%Y-%m-%d')
            birthday = self.get_boolean_value(val_data.get("birthday"))
            birthday = datetime.strptime(birthday, "%Y-%m-%d").strftime('%Y-%m-%d')


            agence = self.get_agence_by_id(id=agence)

            room = self.get_room_by_type_by_agence(id_type, agence)

            partner = self.get_partner_by_email_name_identification(partner_email,partner_name,partner_identification)
            company = self.get_partner_by_name(name=company_name)

            duree = (datetime.strptime(date_depart, "%Y-%m-%d") - datetime.strptime(date_arrive, "%Y-%m-%d")).days

            _logger.info("room......" + str(room))

            if duree > 0:
                duree = 0
                if company:
                    company = company.id
                if not partner:
                    vals_list = {'name': partner_name,
                                 'street': False,
                                 'city': False,
                                 'zip': False,
                                 'country_id': False,
                                 'phone': partner_phone,
                                 'email': partner_email,
                                 'birthday': birthday,
                                 'place_birthday': place_birthday,
                                 'identification': partner_identification,
                                 'company_type': 'person',
                                 'parent_id': company,
                                 'agence_id': agence,
                                 'website': False}

                    _logger.info("vals_list......"+str(vals_list))
                    partner = request.env['res.partner'].sudo().create(vals_list)

                if partner and room:
                    folio_val_list = {
                        'date_from': date_arrive,
                        'nb_person_male': male,
                        'nb_person_female': female,
                        'nb_person_child': children,
                        'code_promo': code_promo,
                        'partner_id': partner.id,
                        'checkin_date': date_arrive,
                        'checkout_date': date_depart,
                        'partner_origin':origin,
                        'partner_dest':destination,
                        'agence_id': agence,
                        'is_reservation': True,
                    }

                    _logger.info("folio_val_list......" + str(folio_val_list))
                    folio_object = request.env['hotel.folio'].sudo().create(folio_val_list)
                    folio_line_val_list = {
                        'folio_id': folio_object.id,
                        'product_id': room.product_id.id,
                        'name': room.name,
                        'product_uom_qty': duree,
                        'price_unit': room.list_price,
                        'checkin_date': date_arrive,
                        'checkout_date': date_depart,
                    }

                    _logger.info("folio_line_val_list......" + str(folio_line_val_list))

                    folio_line_object = request.env['hotel.folio.line'].sudo().create(folio_line_val_list)
                    return werkzeug.utils.redirect('/contactus-thank-you')

                else:
                    dd = {'error':"Les types de Chambres selectionnés sont Occupés"}
                    post.update(dd)
                    render_values = {'checkout': post}
                    render_values.update(self._get_agency_related_render_values(post))
                    render_values.update(self._get_room_type_related_render_values(post))
                    _logger.info("POST....Chambres selectionnés sont Occupés..." + str(post))
                    # return request.render("website.reservation", render_values)
                    return werkzeug.utils.redirect('/hotel/reservation')
            else:
                dd = {'error': "Jour d'arrivée et jour de départ non compatibles, rassurez vous de renseigner la selon le format indiqué à savoir MM/JJ/AAAA (Mois/Jour/Année)  "}
                post.update(dd)
                render_values = {'checkout': post}
                render_values.update(self._get_agency_related_render_values(post))
                _logger.info("POST....Jour d'arrivée et jour de départ non compatibles.." + str(post))
                return request.render("website.reservation", render_values)

        render_values.update(self._get_agency_related_render_values(post))
        return request.render("website.reservation", render_values)