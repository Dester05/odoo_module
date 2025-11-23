# -*- coding: utf-8 -*-

'''
Created on 10 April. 2022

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

from odoo.addons.web.controllers.main import Session, DataSet


class SchoolStudentRegister(Session):
    """
    """

    # clé token d'authentification
    AUTH_TOKEN_KEY = "p@1ap6bd8b6b42949ed08pfc00b213@202097085"

    def create_device_synchronized(self, name, device_number):
        request.env['school.device.synchronized'].sudo().create({'name': name,
                                                                  'synchronized_auth': True,
                                                                  'last_date_synch': datetime.now(),
                                                                  'device_number': device_number,
                                                                  })

    def test_device_authorization(self, device_number):
        return request.env['school.device.synchronized'].sudo().search([('device_number', '=', device_number)])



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
                          'token': (p.branch_token or ""),
                          'website': (p.website or "")})
            return json.dumps(objet)
        return json.dumps([{}])

    def get_branch_objet_by_Code(self, code):
        objet = []
        p = request.env['company.branches'].sudo().search([('code', '=', code)])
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
        res = request.env['res.partner'].sudo().search(
            ['|', '|', ('email', '=', email), ('name', '=', name), ('identification', '=', identification)])
        for rs in res:
            return rs
        return False

    def get_student_by_name(self, name):
        res = request.env['student'].sudo().search([('full_name','=',name)])
        for rs in res:
            return rs
        return False

    def get_parent_relation(self, name):
        sr = request.env['parent.relation'].sudo().search([('name','=',name)])
        for r in sr:
            return r
        return False

    def get_parent(self, parent_name,parent_phone):
        parents = request.env['school.parent'].sudo().search([('name','=',parent_name)])
        for p in parents:
            return p.id
        parent = request.env['school.parent'].sudo().create([('name', '=', parent_name)])



    def get_student_by_matricule(self, matricule):
        res = request.env['student'].sudo().search([('pid','=',matricule)])
        for rs in res:
            return rs
        return False

    # Controler function formulaire on local website
    @http.route(['/shool/pre-registration'],
                type='http',
                auth="public", csrf=False,
                methods=['POST'], website=True)
    def school_pre_registration_form(self, **post):
        if request.httprequest.headers["Authorization"] == SchoolStudentRegister.AUTH_TOKEN_KEY:
            val_data = post
            _logger.info("POST........." + str(post))
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                if post:
                    academic_year = self.get_boolean_value(val_data.get("academic_year"))
                    class_standard = self.get_boolean_value(val_data.get("class_standard"))
                    student_name = self.get_boolean_value(val_data.get("student_name"))
                    student_surname = self.get_boolean_value(val_data.get("student_surname"))
                    student_email = self.get_boolean_value(val_data.get("student_email"))
                    student_phone = self.get_boolean_value(val_data.get("student_phone"))
                    student_pid = self.get_boolean_value(val_data.get("student_pid"))
                    student_choice = self.get_boolean_value(val_data.get("student_choice"))
                    school = self.get_boolean_value(val_data.get("school"))
                    father_name = self.get_boolean_value(val_data.get("father_name"))
                    father_phone = self.get_boolean_value(val_data.get("father_name"))
                    mother_name = self.get_boolean_value(val_data.get("mother_name"))
                    mother_phone = self.get_boolean_value(val_data.get("mother_phone"))
                    if student_choice == "new_student":
                        student_obj = {
                            'name': student_name,
                            'last': student_surname,
                        }

            else:
                return json.dumps({'authorisation_auth': "Authaurisation desactivé"})
        else:
            return json.dumps({'authorisation_error': 1})




    @http.route(["/server/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def server_synchronized(self, **post):
        if request.httprequest.headers["Authorization"] == SchoolStudentRegister.AUTH_TOKEN_KEY:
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


    @http.route(["/zion/auth/web/session/authenticate"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def odoo_authenticate(self, **post):
        val_data = post
        value = []
        list_result = []
        _logger.info("Connect send Data............................" + str(val_data))
        if request.httprequest.headers["Authorization"] == SchoolStudentRegister.AUTH_TOKEN_KEY:
            db = val_data.get('db')
            db = "ziondb"
            login = val_data.get('login')
            password = val_data.get('password')
            try:
                data_result = self.authenticate(db, login, password, base_location=None)

                _logger.info("data_result........xxxxxxxxxxxx........." + str(data_result))
                _logger.info("data_result['name']........xxxxxxxxxxxx........." + str(data_result['name']))

                value.append({'nom': data_result['name']})
                partner = request.env['res.partner'].sudo().browse(data_result['partner_id'])
                value_data = {'nom': data_result['name'],
                              'partner_id': data_result['partner_id'],
                              'username': data_result['username'],
                              'street': partner.street or "",
                              'email': partner.email or "",
                              'phone': partner.phone or "",
                              'societe': partner.parent_id.name or "",
                              'id': partner.id,
                              'connect': 'success',
                              'password': password,
                              }
                list_result.append(value_data)
                _logger.info("conect........data........" + str(json.dumps({'result': list_result})))

                return json.dumps({'result': list_result})
            except:
                list_result.append({'connect': 'failled'})
                return json.dumps({'result': list_result})
        else:
            return json.dumps({'authorisation_error': 1})


    def get_school_auth_by_token(self, token):
        res = request.env['school.auth.synchronized'].sudo().search([('auth_token', '=', token)], limit=1)
        if res:
            return res
        return False

    def get_company_by_token(self, token):
        return request.env['res.company'].sudo().search([('company_token', '=', token)], limit=1)

    def get_company_by_name(self, name):
        return request.env['res.company'].sudo().search([('name', '=', name)], limit=1)

    def get_res_users_by_token(self, token):
        return request.env['res.users'].sudo().search([('user_token', '=', token)], limit=1)


    def get_user_by_login(self, login):
        res = request.env['res.users'].sudo().search([('login', '=', login)], limit=1)
        if res:
            return res.id
        return False

    def get_user_by_id(self, id_user):
        res = request.env['res.users'].sudo().search([('id', '=', id_user)])
        if res:
            return res
        return False

    def get_object_user_by_id(self, id_user):
        res = request.env['res.users'].sudo().search([('id', '=', id_user)])
        if res:
            return res
        return False


    def get_student_dayly_attendance(self, dte, standard_id):
        obj = request.env['daily.attendance'].sudo().search([('date', '=', dte),('standard_id','=',standard_id)], limit=1)
        if obj:
            return obj
        return False

    def get_employee_attendance(self, dte):
        emp_attend = request.env['school.employee.attendance'].sudo().search([('date', '=', dte)], limit=1)
        if not emp_attend:
            obj = request.env['school.employee.attendance'].sudo().create({'start_time': 8,
                                                                           'end_time':16,
                                                                           'date': dte,
                                                                           'user_id': 2,
                                                                           })
            return obj
        return emp_attend

    def create_employee_attendance_line(self,type_auth, dte, id_employee,start_time,end_time):
        emp_attend = self.get_employee_attendance(dte)
        if emp_attend:

            for att in emp_attend:
                test_in = False
                for line in att.employee_ids:
                    if line.employee_id.id == id_employee:
                        test_in = True
                        if type_auth == "presence_entree":
                            line.write({'start_time': start_time})
                        if type_auth == "presence_sortie":
                            line.write({'end_time': end_time})
                if not test_in:
                    if type_auth == "presence_entree":
                        att_line = request.env['school.employee.attendance.line'].sudo().create({'employee_id': id_employee,
                                                                                                 'employee_line_id':att.id,
                                                                                                 'is_present': True,
                                                                                                 'present_absentcheck': True,
                                                                                                 'start_time':start_time,
                                                                                                 'end_time':'16',
                                                                                                 })
                    if type_auth == "presence_sortie":
                        att_line = request.env['school.employee.attendance.line'].sudo().create(
                            {'employee_id': id_employee,
                             'employee_line_id': att.id,
                             'is_present': True,
                             'present_absentcheck': True,
                             'start_time': "8",
                             'end_time': end_time,
                             })
        return {}

    def create_dayly_attendance_line(self,type_auth, dte, id_student,id_standard,start_time,end_time):
        student_attend = self.get_student_dayly_attendance(dte, id_standard)
        if student_attend:
            for att in student_attend:
                test_in = False
                for line in att.student_ids:
                    if line.stud_id.id == id_student:
                        test_in = True
                        if type_auth == "presence_entree":
                            line.write({'start_time': start_time})
                        if type_auth == "presence_sortie":
                            line.write({'end_time': end_time})
                        break
                if not test_in:
                    att_line = request.env['daily.attendance.line'].sudo().create({'stud_id': id_student,
                                                                                   'standard_id': att.id,
                                                                                             'is_present': True,
                                                                                             'present_absentcheck': True,
                                                                                             'start_time':start_time,
                                                                                             'end_time':'16',
                                                                                             })
        return {}


    @http.route(["/school/scan/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def scann_create(self, **post):
        if request.httprequest.headers["Authorization"] == SchoolStudentRegister.AUTH_TOKEN_KEY:
            val_data = post
            _logger.info(val_data)
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                _logger.info(val_data)
                result_json = dict()
                list_result = []
                data = []
                activity = False
                company = self.get_company_by_token(val_data.get('company_token', False))
                auth = self.get_school_auth_by_token(self.get_boolean_value(val_data.get("auth_token", False)))
                dte_auth = val_data.get("date", False)
                user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))
                user_obj = self.get_object_user_by_id(user)
                type_auth = self.get_boolean_value(val_data.get("type", "auth"))

                if not company:
                    company = self.get_company_by_name(val_data.get('company_name', False))

                if dte_auth:
                    dte_auth = dte_auth.replace('--', '-').replace('/', '-')
                    dte = dte_auth.split('-')
                    day = dte[0]
                    month = dte[1]
                    year = dte[2]
                    if len(day) != 2:
                        day = '0' + dte[0]
                    if len(month) != 2:
                        month = '0' + dte[1]
                    dte_auth = day + "-" + month + "-" + year
                    dte_auth = datetime.strptime(dte_auth, "%d-%m-%Y").strftime('%Y-%m-%d')

                auth_objet = self.get_school_auth_by_token(self.get_boolean_value(val_data.get("auth_token", False)))
                if self.get_school_auth_by_token(
                        self.get_boolean_value(val_data.get("auth_token", False))) == False or len(
                    self.get_school_auth_by_token(
                        self.get_boolean_value(val_data.get("auth_token", False)))) == 0:

                    res_model_chn = self.get_boolean_value(val_data.get("qr_code"))


                    status = "echec"
                    Status_description = "Objet Non Authentifier"
                    nature = "Non defini"
                    res_model = res_model_chn.split("#")[1]
                    res_id = res_model_chn.split("#")[2]
                    if res_model and res_id:
                        objets = request.env[res_model].sudo().search([('id','=',int(res_id))], limit=1)
                        if objets:
                            status = "success"
                            Status_description = objets.name +" existe belle et bien dans notre base"

                        if res_model == "student.student":
                            nature = "Elève"
                        if res_model == "school.teacher":
                            nature = "Enseignant"
                        if res_model == "hr.employee":
                            nature = "Employée"
                        if res_model == "exam.result.card":
                            nature = "Relevé de Note"


                        vals_auth = {
                            'company_id': company.id,
                            'name': self.get_boolean_value(val_data.get("name")),
                            'heure': self.get_boolean_value(val_data.get("heure")),
                            'date': dte_auth,
                            'qr_barre_code': self.get_boolean_value(val_data.get("qr_code")),
                            'auth_token': self.get_boolean_value(val_data.get("auth_token")),
                            'latitude': self.get_boolean_value(val_data.get("latitude")),
                            'longitude': self.get_boolean_value(val_data.get("longitude")),
                            'nature': nature,
                            'status': status,
                            'description_status': Status_description,
                            'res_model': res_model,
                            'res_id': res_id,
                            'type': type_auth,
                            'user_id': user,
                        }
                        _logger.info("val_auth............"+str(vals_auth))
                        auth_object = request.env['school.auth.synchronized'].sudo().create(vals_auth)

                        list_result.append({'status': "ok",
                                            'statut':status,
                                            'description_status':Status_description,
                                            'nature': nature,
                                            'id_insert': auth_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        _logger.info("val_auth.......result_json 1....." + str(result_json))
                        return json.dumps(result_json)
                    else:
                        list_result.append({'status': 'error_object_exist',
                                            'statut':status,
                                            'description_status': Status_description,
                                            'id_insert': auth_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        _logger.info("val_auth.......result_json 2....." + str(result_json))
                        return json.dumps(result_json)

                else:
                    list_result.append({'status': 'error_auth_exist',
                                        'statut': auth_objet.status,
                                         'description_status': auth_objet.description_status,
                                        'nature':auth_objet.nature
                                         })
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    _logger.info("val_auth.......result_json 3...." + str(result_json))
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})



    @http.route(["/school/attendance/synchronized"], type='http',
                auth="public",
                methods=['POST'],
                csrf=False, website=True)
    def attendance_create(self, **post):
        if request.httprequest.headers["Authorization"] == SchoolStudentRegister.AUTH_TOKEN_KEY:
            val_data = post
            _logger.info(val_data)
            if self.test_device_authorization(self.get_boolean_value(val_data.get("device_number"))):
                _logger.info(val_data)
                result_json = dict()
                list_result = []
                data = []
                activity = False
                company = self.get_company_by_token(val_data.get('company_token', False))
                auth = self.get_school_auth_by_token(self.get_boolean_value(val_data.get("auth_token", False)))
                dte_auth = val_data.get("date", False)
                user = self.get_user_by_login(self.get_boolean_value(val_data.get("user_login", False)))
                type_auth = self.get_boolean_value(val_data.get("type", "auth"))

                time = self.get_boolean_value(val_data.get("heure", False))

                time = time.split(':')

                _logger.info("time_____"+str(time))

                start_time = int(time[0])
                end_time = int(time[0])

                if not company:
                    company = self.get_company_by_name(val_data.get('company_name', False))

                user_obj = self.get_object_user_by_id(user)

                if dte_auth:
                    dte_auth = dte_auth.replace('--', '-').replace('/', '-')
                    dte = dte_auth.split('-')
                    day = dte[0]
                    month = dte[1]
                    year = dte[2]
                    if len(day) != 2:
                        day = '0' + dte[0]
                    if len(month) != 2:
                        month = '0' + dte[1]
                    dte_auth = day + "-" + month + "-" + year
                    dte_auth = datetime.strptime(dte_auth, "%d-%m-%Y").strftime('%Y-%m-%d')

                auth_objet = self.get_school_auth_by_token(self.get_boolean_value(val_data.get("auth_token", False)))
                if self.get_school_auth_by_token(
                        self.get_boolean_value(val_data.get("auth_token", False))) == False or len(
                    self.get_school_auth_by_token(
                        self.get_boolean_value(val_data.get("auth_token", False)))) == 0:

                    res_model_chn = self.get_boolean_value(val_data.get("qr_code"))

                    status = "echec"
                    Status_description = "Objet Non Authentifier"
                    nature = "Non defini"
                    res_model = res_model_chn.split("#")[1]
                    res_id = res_model_chn.split("#")[2]
                    if res_model and res_id:
                        objets = request.env[res_model].sudo().search([('id', '=', int(res_id))], limit=1)
                        if objets:
                            status = "success"
                            Status_description = objets.name + " existe belle et bien dans notre base"

                        if res_model == "student.student":
                            nature = "Elève"

                        if res_model == "school.teacher":
                            nature = "Enseignant"
                        if res_model == "hr.employee":
                            nature = "Employée"
                        if res_model == "exam.result.card":
                            nature = "Relevé de Note"


                        vals_auth = {
                            'company_id': company.id,
                            'name': self.get_boolean_value(val_data.get("name")),
                            'heure': self.get_boolean_value(val_data.get("heure")),
                            'date': dte_auth,
                            'qr_barre_code': self.get_boolean_value(val_data.get("qr_code")),
                            'auth_token': self.get_boolean_value(val_data.get("auth_token")),
                            'latitude': self.get_boolean_value(val_data.get("latitude")),
                            'longitude': self.get_boolean_value(val_data.get("longitude")),
                            'nature': nature,
                            'status': status,
                            'description_status': Status_description,
                            'res_model': res_model,
                            'res_id': res_id,
                            'type': type_auth,
                            'user_id':user,
                        }
                        _logger.info("val_auth............" + str(vals_auth))
                        auth_object = request.env['school.auth.synchronized'].sudo().create(vals_auth)

                        if nature == "Enseignant":
                            id_employee = objets.employee_id.id
                            self.create_employee_attendance_line(type_auth, dte_auth, id_employee, start_time, end_time)

                        if nature == "Elève":
                            id_student= objets.id
                            id_standard = objets.standard_id.id
                            self.create_dayly_attendance_line(type_auth, dte_auth, id_student, id_standard, start_time, end_time)

                        list_result.append({'status': "ok",
                                            'statut': status,
                                            'description_status': Status_description,
                                            'nature': nature,
                                            'id_insert': auth_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        _logger.info("val_auth.......result_json 1....." + str(result_json))
                        return json.dumps(result_json)
                    else:
                        list_result.append({'status': 'error_object_exist',
                                            'statut': status,
                                            'description_status': Status_description,
                                            'id_insert': auth_object.id})
                        data.append({'resultat': list_result})
                        result_json = dict(data[0])
                        _logger.info("val_auth.......result_json 2....." + str(result_json))
                        return json.dumps(result_json)

                else:
                    list_result.append({'status': 'error_auth_exist',
                                        'statut': auth_objet.status,
                                        'description_status': auth_objet.description_status,
                                        'nature': auth_objet.nature
                                        })
                    data.append({'resultat': list_result})
                    result_json = dict(data[0])
                    _logger.info("val_auth.......result_json 3...." + str(result_json))
                    return json.dumps(result_json)
            else:
                return json.dumps({'authorisation_auth': "Authorisation desactivée "})
        else:
            return json.dumps({'authorisation_error': 1})
