# -*- coding: utf-8 -*-

'''
Created on 07 Dec. 2018

@author: DESTER
'''

from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from odoo.exceptions import *

import logging
import json
_logger = logging.getLogger(__name__)


class ReportDailyAttendanceReport(models.TransientModel):
    """
    """

    _name = "report.daily.attendance.wizard"
    _description = "Report Daily Attendance"


    date_from = fields.Date(string=_("Date Début"),  required=True)
    date_to = fields.Date(string=_("Date Fin"),  required=True)
    year_id = fields.Many2one('academic.year', 'Year', required=True)
    standard_id = fields.Many2one('school.standard', 'Classe Année',
                                  required=True, help="Select Standard",
                                 )
    stud_id = fields.Many2one('student.student', 'Nom Elève')

    def print_daily_attendance_periodic(self):
        list_all = []
        ligne = []
        bloc_daily = []
        dailys = self.env['daily.attendance'].search([('year_id','=',self.year_id.id),
                                                      ('standard_id','=',self.standard_id.id),
                                                      ('date','>=',self.date_from),
                                                      ('date','<=',self.date_to)])
        if not self.stud_id:
            for dd in dailys:
                for line in dd.student_ids:
                    ligne.append({'student': line.stud_id.name,
                                  'roll':line.roll_no,
                                  'is_present':line.is_present,
                                  'is_absent':line.is_absent,
                                  })

                bloc_daily.append({'daily_name':dd.complete_name,
                                   'periode':dd.get_float_to_time(dd.start_time) +" - "+dd.get_float_to_time(dd.end_time) ,
                                   'teacher':dd.user_id.name,
                                   'standard':dd.standard_id.name,
                                   'subject':dd.subject_id.name,
                                   'date':dd.date.strftime('%d-%m-%Y'),
                                   'ligne': ligne})
                ligne = []

        if self.stud_id:
            for dd in dailys:
                for line in dd.student_ids:
                    if line.stud_id.id == self.stud_id.id:
                        ligne.append({'student': line.stud_id.name,
                                      'roll':line.roll_no,
                                      'is_present':line.is_present,
                                      'is_absent':line.is_absent,
                                      })

                bloc_daily.append({'daily_name':dd.complete_name,
                                   'periode':dd.get_float_to_time(dd.start_time) +" - "+dd.get_float_to_time(dd.end_time) ,
                                   'teacher':dd.user_id.name,
                                   'standard':dd.standard_id.name,
                                   'subject': dd.subject_id.name,
                                   'date': dd.date.strftime('%d-%m-%Y'),
                                   'ligne': ligne})
                ligne = []


        list_all.append({'bloc_daily':bloc_daily})
        return bloc_daily

    # reçois une date de type date
    def getNameDate(self, dat):
        dat = parser.parse(dat)
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[dat.month - 1]
        d = dat.day
        y = dat.year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)


    def button_print_daily_attendance_periodic(self):
        return self.env.ref('school_attendance.daily_attendance_month_report').report_action(self.id)
