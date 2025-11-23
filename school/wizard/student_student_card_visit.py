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
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter

import json
import logging

_logger = logging.getLogger(__name__)


class printCardVisiteStudentWizard(models.TransientModel):

    _name = "student.student.card.visit.wizard"

    def _default_student(self):
        value = []
        list_id = self.env.context.get('active_ids', [])
        if self.env.context.get('active_model') == 'student.student':
            list_id = self.env.context.get('active_ids', [])
            return [(6, 0, list_id)]
        return []

    def _default_teacher(self):
        value = []
        _logger.info(self.env.context)
        _logger.info(self.env.context.get('active_model'))
        list_id = self.env.context.get('active_ids', [])
        if self.env.context.get('active_model') == 'school.teacher':
            list_id = self.env.context.get('active_ids', [])
            return [(6, 0, list_id)]
        return []

    name = fields.Char(string=_("Name"), default="Printing student Card Access")
    student_ids = fields.Many2many("student.student", default=_default_student, string=_("Liste Elève"))
    teachers_ids = fields.Many2many("school.teacher", default=_default_teacher, string=_("Liste Enseignant"))


    def get_student_list(self):
        list_student = []
        for st in self.student_ids:
            st.generate_qr_code()
            list_student.append(st)
        return list_student


    def get_teacher_list(self):
        list_teachers = []
        for st in self.teachers_ids:
            st.generate_qr_code()
            list_teachers.append(st)
        return list_teachers


    def button_print_student_card_list(self):
        return self.env.ref('school.student_card_visit_report').report_action(self.id)


    def button_print_teacher_card_list(self):
        return self.env.ref('school.teacher_card_visit_report').report_action(self.id)