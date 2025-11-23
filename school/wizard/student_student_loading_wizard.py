# -*- coding: utf-8 -*-

'''
Created on 01 Mars. 2021

@author: DESTER
'''
# See LICENSE file for full copyright and licensing details.
import base64
from odoo import fields, models, api, _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
from fpdf import FPDF
import os
import xlrd
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter

import json
import logging

_logger = logging.getLogger(__name__)


class StudentStudentLoadingWizard(models.TransientModel):

    _name = "student.student.loading.wizard"
    _description = "Product Mercurial wizard"


    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False


    name = fields.Char(string=_("Nom"), default="Chargment inscription", tracking=True, help="")
    standard_id = fields.Many2one("school.standard", string=_("Classe Année/Filiaire"), help="")
    school_fee_id = fields.Many2one("school.fee", string=_("Modèle de frais"), track_visibility="onchange", help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year)
    doc_attachment_id = fields.Many2one("ir.attachment", string=_("Document File (Excel)"), domain=[('res_model','=','student.student.loading.wizard')], tracking=True, )
    doc_count = fields.Integer(string=_("Nb Documents"), compute="_get_attachment_number", store=True)
    message = fields.Text(string=_("Observation"))
    state = fields.Selection([('draft','Brouillon'),('done','Validé')],readonly=True,  default='draft', string=_("Status"))

    @api.depends("doc_attachment_id")
    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_count = attach_data.get(record.id, 0)

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name + self.standard_id.name or "",}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def convert_chn_float(self, nb):
        if nb == '' or nb == '-':
            return 0
        return float(nb)

    def get_region(self, nom):
        ct = self.env['res.country.state'].search(['|',('name','=',nom),('code','=',nom[0:3])])
        if not ct:
            ct_new = self.env['res.country.state'].create({'name': nom,
                                                                'code': nom[0:3],
                                                                'country_id': self.env.ref('base.cm').id,
                                                                })
            return ct_new.id
        for c in ct:
            return c.id

    def get_country(self, nom):
        if nom == "CAMEROUNAISE":
            return self.env.ref('base.cm').id
        if nom == "TCHADIENNE":
            return self.env.ref('base.td').id
        return self.env.ref('base.cm').id

    def set_draft(self):
        for rec in self:
            rec.state = 'draft'

    def set_done(self):
        for rec in self:
            rec.state = 'done'

    def validate_loading_file(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        cpt = 1
        _logger.info("INTA............1")
        if not self.doc_attachment_id:
            raise ValidationError("Attention, vous devriez attacher votre fichier excel")

        if self.doc_attachment_id:
            file_name, file_full_path = ir_attachment_model._get_path_(None, self.doc_attachment_id.checksum)
            message = ""
            message_bad = ""
            nb_success = 0
            nb_update = 0
            nb_echec = 0
            nb_exist = 0
            _logger.info("INTA............2...." + str(file_full_path) + ".........." + str(file_name))
            try:
                book = xlrd.open_workbook(filename=file_full_path)
            except FileNotFoundError:
                raise UserError('No such file or directory found. \n%s.' % file_full_path)
            except xlrd.biffh.XLRDError:
                raise UserError('Only excel files are supported.')
            for sheet in book.sheets():  # BASE DE DONNEE
                try:
                    if len(sheet.name) != 0: # 'BASE DE DONNEE' or sheet.name == 'Feuil1' or sheet.name == 'sheet' or sheet.name == 'data':
                        _logger.info("sheet.nrows..........." + str(sheet.nrows))
                        for row in range(sheet.nrows):
                            _logger.info("row..........." + str(row))
                            if row >= 1:
                                row_values = sheet.row_values(row)
                                _logger.info("ROW VALUE......" + str(row_values))
                                tab_ligne = row_values
                                if len(str(tab_ligne[0])) != 0:
                                    matricule = tab_ligne[1].strip()
                                    nom = tab_ligne[2].strip()
                                    dte_birth = tab_ligne[3]
                                    place_birth = tab_ligne[4].strip()
                                    sexe = tab_ligne[5].strip()
                                    region = tab_ligne[6].strip()
                                    nationalite = tab_ligne[7].strip()
                                    diplome = tab_ligne[8].strip()
                                    diplome_type = tab_ligne[9].strip()
                                    diplome_mention = tab_ligne[10].strip()
                                    diplome_place = tab_ligne[11].strip()
                                    phone = tab_ligne[13].strip()
                                    observation = tab_ligne[14]

                                    if sexe == 'F':
                                        sexe = 'female'
                                    if sexe == 'M':
                                        sexe = 'male'

                                    year, month, day, hour, minute, sec = xlrd.xldate_as_tuple(int(tab_ligne[3]),
                                                                                               book.datemode)

                                    stud_name = nom
                                    sur_name = False
                                    first_name = stud_name
                                    last_name = False
                                    if len(stud_name.split(' ')) != 0:
                                        first_name = stud_name.split(' ')[0]
                                        name_list = stud_name.split(' ')

                                        print("len.........stud_name..." + str(name_list))

                                        if len(name_list) == 2:
                                            last_name = stud_name.split(' ')[1]

                                        if len(name_list) == 3:
                                            sur_name = stud_name.split(' ')[1]
                                            last_name = stud_name.split(' ')[2]

                                        if len(name_list) == 4:
                                            sur_name = stud_name.split(' ')[1]
                                            last_name = stud_name.split(' ')[2] + " " + stud_name.split(' ')[3]

                                    student = self.env['student'].search([('pid', '=', matricule)])

                                    if len(str(tab_ligne[3])) >= 6:
                                        dte_birth = str(year) + "-" + str(month) + "-" + str(day)

                                    if not student:
                                        print("Inta................" + str(stud_name))
                                        student_new = self.env['student'].create({'name': first_name,
                                                                                  'middle': (sur_name or last_name),
                                                                                  'last': last_name,
                                                                                  'stu_name': stud_name,
                                                                                  'student_name': stud_name,
                                                                                  'pid': matricule,
                                                                                  'student_name': nom,
                                                                                  'student_code': matricule,
                                                                                  'contact_phone': phone,
                                                                                  'street': 'GAROUA',
                                                                                  'city': 'GAROUA',
                                                                                  'phone': phone,
                                                                                  'gender': sexe,
                                                                                  'date_of_birth': dte_birth,
                                                                                  'place_of_birth': place_birth,
                                                                                  'maritual_status': 'unmarried',
                                                                                  'state': 'alumni',
                                                                                  'state_id': self.get_region(region),
                                                                                  'country_id': self.get_country(
                                                                                      nationalite),
                                                                                  'school_id': self.standard_id.school_id.id,
                                                                                  'company_id': self.standard_id.school_id.company_id.id,
                                                                                  'diplomes_ids': [(0, 0, {
                                                                                      'name': (diplome or "") + (
                                                                                                  diplome_type or ""),
                                                                                      'mention': 'passable',
                                                                                      'lieu_obtention': diplome_place})]
                                                                                  })
                                        student = student_new
                                        print("Inta...........student_new....." + str(student_new.name))
                                    else:
                                        student.write({'name': first_name,
                                                       'middle': (sur_name or last_name),
                                                       'last': last_name,
                                                       'stu_name': stud_name,
                                                       'student_name': stud_name,
                                                       'pid': matricule,
                                                       'student_name': nom,
                                                       'student_code': matricule,
                                                       'contact_phone': phone,
                                                       'street': 'GAROUA',
                                                       'city': 'GAROUA',
                                                       'phone': phone,
                                                       'gender': sexe,
                                                       'date_of_birth': dte_birth,
                                                       'place_of_birth': place_birth,
                                                       'maritual_status': 'unmarried',
                                                       'state_id': self.get_region(region),
                                                       'school_id': self.standard_id.school_id.id,
                                                                                  'company_id': self.standard_id.school_id.company_id.id,
                                                       'country_id': self.get_country(nationalite),
                                                       'diplomes_ids': [
                                                           (0, 0, {'name': (diplome or "") + (diplome_type or ""),
                                                                   'mention': 'passable',
                                                                   'lieu_obtention': diplome_place})]
                                                       })

                                    if student:
                                        print("Inta......student..student........" + str(student.name))
                                        stud_stud = self.env['student.student'].search([('student_id', '=', student.id),
                                                                                        ('year','=',self.academic_year_id.id)], limit=1)
                                        class_standard = self.env['school.standard'].browse(self.standard_id.id)
                                        if not stud_stud and class_standard:
                                            stud_stud_new = self.env['student.student'].create(
                                                {'student_id': student.id,
                                                 'middle': (sur_name or last_name),
                                                 'last': last_name,
                                                 'stu_name': stud_name,
                                                 'student_name': stud_name,
                                                 'name': student.name,
                                                 'city': 'GAROUA',
                                                 'year': 1,
                                                 'standard_id': class_standard.id,
                                                 'division_id': class_standard.division_id.id,
                                                 'medium_id': class_standard.medium_id.id,
                                                 'state': 'draft',
                                                 'gender': sexe,
                                                 'date_of_birth': dte_birth,
                                                 'place_of_birth': place_birth,
                                                 'school_id': self.standard_id.school_id.id,
                                                                                  'company_id': self.standard_id.school_id.company_id.id,
                                                 'school_fee_id': self.school_fee_id.id,
                                                 'school_fee_ids': [(6, 0,[self.school_fee_id.id])],
                                                 })
                                            stud_stud_new.onchange_student_id()

                                            print("Inscription create......." + str(cpt))
                                            cpt = cpt + 1
                                            nb_success = nb_success + 1
                                        else:
                                            if stud_stud:
                                                stud_stud.write({'student_id': student.id,
                                                                 'middle': (sur_name or last_name),
                                                                 'last': last_name,
                                                                 'stu_name': stud_name,
                                                                 'student_name': stud_name,
                                                                 'city': 'GAROUA',
                                                                 'year': 1,
                                                                 'standard_id': class_standard.id,
                                                                 'division_id': class_standard.division_id.id,
                                                                 'medium_id': class_standard.medium_id.id,
                                                                 'state': 'done',
                                                                 'gender': sexe,
                                                                 'date_of_birth': dte_birth,
                                                                 'place_of_birth': place_birth,
                                                                 'school_id': self.standard_id.school_id.company_id.id,
                                                                                  'company_id': self.env.user.company_id.id,
                                                                 'school_fee_id': self.school_fee_id.id,
                                                                 'school_fee_ids': [(6, 0,[self.school_fee_id.id])],
                                                                 })
                                                stud_stud.onchange_student_id()
                                                print("Inscription update......." + str(cpt))
                                                cpt = cpt + 1
                                                nb_update = nb_update + 1


                        message += "Importation " + str(nb_success) + " Ligne Réussie(s) \n"
                        message += "Mise à jour " + str(nb_update) + " Ligne déjà existante \n"
                        self.write({'message':message})
                    _logger.warning("Importation reussie")

                except IndexError:
                    self.env.user.notify_info(
                        message="Error Reading File Excel imported", title="ATTENTION",
                        sticky="red")
                    pass
        self.env.cr.commit()
        return {}



class StudentStudentLoadingAttachement(models.Model):
    """
    """

    _inherit = 'ir.attachment'

    @api.model
    def create(self, vals):
        res = super(StudentStudentLoadingAttachement, self).create(vals)
        if res.res_model and res.res_model == "student.student.loading.wizard":
            if res.res_model and res.res_id:
                obj = self.env[res.res_model].sudo().search([('id', '=', res.res_id)])
                if obj:
                    obj.sudo().write({'doc_attachment_id': res.id})
        return res

