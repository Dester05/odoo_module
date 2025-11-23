# See LICENSE file for full copyright and licensing details.

import time
from odoo import models, fields, api, _
from odoo.exceptions import Warning as UserError
from datetime import datetime, date
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
from dateutil.relativedelta import relativedelta as rd
from odoo.exceptions import ValidationError
from lxml import etree
import json
from dateutil import parser


class AttendanceSheet(models.Model):
    ''' Defining Monthly Attendance sheet Information '''
    _description = 'Attendance Sheet'
    _name = 'attendance.sheet'

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    name = fields.Char('Description', readonly=True)
    standard_id = fields.Many2one('school.standard', 'Classe Année',required=True, help="Select Standard")
    month_id = fields.Many2one('academic.month', 'Mois', required=True, help="Select Academic Month")
    year_id = fields.Many2one('academic.year', 'Année Académique',default=_default_acedemic_year, required=True)
    attendance_ids = fields.One2many('attendance.sheet.line', 'standard_id','Presence',help="Academic Year")
    user_id = fields.Many2one('school.teacher', 'Enseignant',help="Select Teacher")
    attendance_type = fields.Selection([('daily', 'FullDay'),
                                        ('lecture', 'Lecture Wise')], 'Type')

    @api.onchange('standard_id')
    def onchange_class_info(self):
        '''Method to get student roll no'''
        stud_list = []
        stud_obj = self.env['student.student']
        for rec in self:
            if rec.standard_id:
                stud_list = [{'roll_no': stu.roll_no, 'name': stu.name}
                             for stu in stud_obj.search([('standard_id', '=',
                                                          rec.standard_id),
                                                         ('state', '=',
                                                          'done')])]
            rec.attendance_ids = stud_list

    @api.model
    def fields_view_get(self, view_id=None,
                        view_type='form',
                        toolbar=False, submenu=False):
        res = super(AttendanceSheet, self).fields_view_get(view_id=view_id,
                                                           view_type=view_type,
                                                           toolbar=toolbar,
                                                           submenu=submenu)
        start = self._context.get('start_date')
        end = self._context.get('end_date')
        st_dates = datetime.strptime(start,
                                     DEFAULT_SERVER_DATE_FORMAT)
        end_dates = datetime.strptime(end,
                                      DEFAULT_SERVER_DATE_FORMAT)
        if view_type == 'form':
            digits_temp_dict = {1: 'one', 2: 'two', 3: 'three', 4: 'four',
                                5: 'five', 6: 'six', 7: 'seven', 8: 'eight',
                                9: 'nine', 10: 'ten', 11: 'one_1', 12: 'one_2',
                                13: 'one_3', 14: 'one_4', 15: 'one_5',
                                16: 'one_6', 17: 'one_7', 18: 'one_8',
                                19: 'one_9', 20: 'one_0',
                                21: 'two_1', 22: 'two_2', 23: 'two_3',
                                24: 'two_4', 25: 'two_5',
                                26: 'two_6', 27: 'two_7', 28: 'two_8',
                                29: 'two_9', 30: 'two_0',
                                31: 'three_1'}
            flag = 1
            while st_dates <= end_dates:
                res['fields']['attendance_ids'
                              ]['views'
                                ]['tree'
                                  ]['fields'
                                    ][digits_temp_dict.get(flag)
                                      ]['string'
                                        ] = st_dates.day
                st_dates += rd(days=1)
                flag += 1
            if flag < 32:
                res['fields']['attendance_ids'
                              ]['views']['tree'
                                         ]['fields'
                                           ][digits_temp_dict.get(flag)
                                             ]['string'] = ''
                doc2 = etree.XML(res['fields']['attendance_ids']['views'
                                                                 ]['tree'
                                                                   ]['arch'])
                nodes = doc2.xpath("//field[@name='" +
                                   digits_temp_dict.get(flag) + "']")
                for node in nodes:
                    node.set('modifiers', json.dumps({'invisible': True}))
                res['fields']['attendance_ids'
                              ]['views']['tree']['arch'] = etree.tostring(doc2)
        return res




    def button_print_attendance_sheet(self):
        return self.env.ref('school_attendance.attendance_sheet_report').report_action(self.id)

    def button_print_attendance_sheet_student(self):
        return {}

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



class StudentleaveRequest(models.Model):
    _name = "studentleave.request"
    _inherit = ["mail.thread", "resource.mixin"]

    @api.model
    def create(self, vals):
        if vals.get('student_id'):
            student = self.env['student.student'].browse(vals.get('student_id')
                                                         )
            vals.update({'roll_no': student.roll_no,
                         'standard_id': student.standard_id.id,
                         'teacher_id': student.standard_id.user_id.id
                         })
        return super(StudentleaveRequest, self).create(vals)

    @api.multi
    def write(self, vals):
        if vals.get('student_id'):
            student = self.env['student.student'].browse(vals.get('student_id')
                                                         )
            vals.update({'roll_no': student.roll_no,
                         'standard_id': student.standard_id.id,
                         'teacher_id': student.standard_id.user_id.id
                         })
        return super(StudentleaveRequest, self).write(vals)

    @api.onchange('student_id')
    def onchange_student(self):
        '''Method to get standard and roll no of student selected'''
        if self.student_id:
            self.standard_id = self.student_id.standard_id.id
            self.roll_no = self.student_id.roll_no
            self.teacher_id = self.student_id.standard_id.user_id.id or False

    @api.multi
    def approve_state(self):
        self.state = 'approve'

    @api.multi
    def draft_state(self):
        self.state = 'draft'

    @api.multi
    def toapprove_state(self):
        self.state = 'toapprove'

    @api.multi
    def reject_state(self):
        self.state = 'reject'

    @api.one
    @api.depends('start_date', 'end_date')
    def _compute_days(self):
        for rec in self:
            if rec.start_date and rec.end_date:
                rec.days = (rec.end_date - rec.start_date).days + 1
            if rec.start_date == rec.end_date:
                rec.days = 1
            if not rec.start_date or not rec.end_date:
                rec.days = 0

    name = fields.Char('Type de congé', required=True)
    student_id = fields.Many2one('student.student', 'Elève', required=True)
    roll_no = fields.Char('Roll Number')
    standard_id = fields.Many2one('school.standard', 'Classs Année',
                                  required=True)
    attachments = fields.Binary('Attachment')
    state = fields.Selection([('draft', 'Brouillon'),
                              ('toapprove', 'A Approuver'),
                              ('reject', 'Rejeter'),
                              ('approve', 'Approuvé')], 'Status',
                             default='draft',
                             track_visibility='onchange',)
    start_date = fields.Date('Date début')
    end_date = fields.Date('Date fin')
    teacher_id = fields.Many2one('school.teacher', 'Professeur de classe')
    days = fields.Integer('Days', compute="_compute_days", store=True)
    reason = fields.Text('Raison du congé')
    message_ids = fields.One2many('mail.message', 'res_id', 'Messages',
                                  domain=lambda self: [('model', '=',
                                                        self._name)],
                                  auto_join=True)
    message_follower_ids = fields.One2many('mail.followers', 'res_id',
                                           'Followers',
                                           domain=lambda self: [('res_model',
                                                                 '=',
                                                                 self._name
                                                                 )])

    @api.constrains('student_id', 'start_date', 'end_date')
    def check_student_request(self):
        leave_request = self.search([('student_id', '=', self.student_id.id),
                                     ('start_date', '=', self.start_date),
                                     ('end_date', '=', self.end_date),
                                     ('id', 'not in', self.ids)])
        if leave_request:
            raise ValidationError(_('''Vous ne pouvez pas prendre de congé à la même date
             pour le même élève!'''))

    @api.constrains('start_date', 'end_date')
    def check_dates(self):
        if self.start_date > self.end_date:
            raise ValidationError(_('''La date de début doit être inférieure à la date de fin!
            '''))
        if self.start_date < date.today():
            raise ValidationError(_("La date de début de votre demande de congé doit être \
             supérieur à la date actuelle!"))


class AttendanceSheetLine(models.Model):
    ''' Defining Attendance Sheet Line Information '''

    @api.multi
    def _compute_percentage(self):
        '''Method to get attendance percent'''
        res = {}
        for attendance_sheet_data in self:
            att_count = 0
            percentage = 0.0
            if attendance_sheet_data.one:
                att_count = att_count + 1
            if attendance_sheet_data.two:
                att_count = att_count + 1
            if attendance_sheet_data.three:
                att_count = att_count + 1
            if attendance_sheet_data.four:
                att_count = att_count + 1
            if attendance_sheet_data.five:
                att_count = att_count + 1
            if attendance_sheet_data.six:
                att_count = att_count + 1
            if attendance_sheet_data.seven:
                att_count = att_count + 1
            if attendance_sheet_data.eight:
                att_count = att_count + 1
            if attendance_sheet_data.nine:
                att_count = att_count + 1
            if attendance_sheet_data.ten:
                att_count = att_count + 1

            if attendance_sheet_data.one_1:
                att_count = att_count + 1
            if attendance_sheet_data.one_2:
                att_count = att_count + 1
            if attendance_sheet_data.one_3:
                att_count = att_count + 1
            if attendance_sheet_data.one_4:
                att_count = att_count + 1
            if attendance_sheet_data.one_5:
                att_count = att_count + 1
            if attendance_sheet_data.one_6:
                att_count = att_count + 1
            if attendance_sheet_data.one_7:
                att_count = att_count + 1
            if attendance_sheet_data.one_8:
                att_count = att_count + 1
            if attendance_sheet_data.one_9:
                att_count = att_count + 1
            if attendance_sheet_data.one_0:
                att_count = att_count + 1

            if attendance_sheet_data.two_1:
                att_count = att_count + 1
            if attendance_sheet_data.two_2:
                att_count = att_count + 1
            if attendance_sheet_data.two_3:
                att_count = att_count + 1
            if attendance_sheet_data.two_4:
                att_count = att_count + 1
            if attendance_sheet_data.two_5:
                att_count = att_count + 1
            if attendance_sheet_data.two_6:
                att_count = att_count + 1
            if attendance_sheet_data.two_7:
                att_count = att_count + 1
            if attendance_sheet_data.two_8:
                att_count = att_count + 1
            if attendance_sheet_data.two_9:
                att_count = att_count + 1
            if attendance_sheet_data.two_0:
                att_count = att_count + 1
            if attendance_sheet_data.three_1:
                att_count = att_count + 1
            percentage = (float(att_count / 31.00)) * 100
            attendance_sheet_data.percentage = percentage
        return res

    _description = 'Attendance Sheet Line'
    _name = 'attendance.sheet.line'
    _order = 'roll_no'

    roll_no = fields.Integer('N° Roll', required=True,
                             help='Roll Number of Student')
    standard_id = fields.Many2one('attendance.sheet', 'Feuille de presence')
    name = fields.Char('Nom Elève', required=True, readonly=True)
    one = fields.Boolean('1')
    two = fields.Boolean('2')
    three = fields.Boolean('3')
    four = fields.Boolean('4')
    five = fields.Boolean('5')
    seven = fields.Boolean('7')
    six = fields.Boolean('6')
    eight = fields.Boolean('8')
    nine = fields.Boolean('9')
    ten = fields.Boolean('10')
    one_1 = fields.Boolean('11')
    one_2 = fields.Boolean('12')
    one_3 = fields.Boolean('13')
    one_4 = fields.Boolean('14')
    one_5 = fields.Boolean('15')
    one_6 = fields.Boolean('16')
    one_7 = fields.Boolean('17')
    one_8 = fields.Boolean('18')
    one_9 = fields.Boolean('19')
    one_0 = fields.Boolean('20')
    two_1 = fields.Boolean('21')
    two_2 = fields.Boolean('22')
    two_3 = fields.Boolean('23')
    two_4 = fields.Boolean('24')
    two_5 = fields.Boolean('25')
    two_6 = fields.Boolean('26')
    two_7 = fields.Boolean('27')
    two_8 = fields.Boolean('28')
    two_9 = fields.Boolean('29')
    two_0 = fields.Boolean('30')
    three_1 = fields.Boolean('31')
    percentage = fields.Float(compute="_compute_percentage", method=True,
                              string='Présence (%)', store=False)

    def check_day_school_one(self):
        dayly = self.env['daily.attendance'].search([('standard_id','=',self.standard_id.standard_id.id),
                                                     ('year_id','=',self.standard_id.academic_year_id.id)])
        for dd in dayly:
            if dd.date.day == 1:
                return True
        return False




class DailyAttendance(models.Model):
    ''' Defining Daily Attendance Information '''
    _description = 'Daily Attendance'
    _name = 'daily.attendance'
    _rec_name = 'complete_name'

    @api.one
    @api.depends('student_ids')
    def _compute_total(self):
        '''Method to compute total student'''
        for rec in self:
            rec.total_student = len(rec.student_ids and
                                    rec.student_ids.ids or [])

    @api.onchange("user_id")
    def onchange_check_faculty_value(self):
        if self.user_id:
            self.standard_id = False

    @api.one
    @api.depends('student_ids')
    def _compute_present(self):
        '''Method to count present students'''
        for rec in self:
            count = 0
            if rec.student_ids:
                for att in rec.student_ids:
                    if att.is_present:
                        count += 1
                rec.total_presence = count

    @api.one
    @api.depends('student_ids')
    def _compute_absent(self):
        '''Method to count absent students'''
        for rec in self:
            count_fail = 0
            if rec.student_ids:
                for att in rec.student_ids:
                    if att.is_absent:
                        count_fail += 1
                rec.total_absent = count_fail

    @api.constrains('date')
    def validate_date(self):
        if self.date > date.today():
            raise ValidationError(_("La date doit être inférieure ou égale à \
             date actuelle!"))


    @api.one
    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    complete_name = fields.Char(string=_("Nom"), compute="_compute_name", store=True)
    date = fields.Date("Date", help="Date courante",
                       default=lambda *a: time.strftime('%Y-%m-%d'))
    standard_id = fields.Many2one('school.standard', 'Classe Année',
                                  required=True, help="Select Standard",
                                  states={'validate': [('readonly', True)]})
    student_ids = fields.One2many('daily.attendance.line', 'standard_id',
                                  'Elève',
                                  states={'validate': [('readonly', True)],
                                          'draft': [('readonly', False)]})
    year_id = fields.Many2one('academic.year', 'Année Académique', default=_default_acedemic_year)

    user_id = fields.Many2one('school.teacher', 'Enseignant',
                              help="Select Teacher", ondelete='restrict',
                              states={'validate': [('readonly', True)]})
    subject_id = fields.Many2one("subject.standard", string=_("Matière"), help="")
    start_time = fields.Float('Heure début', required=True,
                              help="Time according to timeformat of 24 hours")
    end_time = fields.Float('Heure fin', required=True,
                            help="Time according to timeformat of 24 hours")

    state = fields.Selection([('draft', 'Brouillon'), ('validate', 'Valider')],
                             'State', readonly=True, default='draft')
    total_student = fields.Integer(compute="_compute_total",
                                   store=True,
                                   help="Total Students in class",
                                   string='Total Elève')
    total_presence = fields.Integer(compute="_compute_present",
                                    store=True, string='Élève présents',
                                    help="Present Student")
    total_absent = fields.Integer(compute="_compute_absent",
                                  store=True,
                                  string='Elève Absents',
                                  help="Absent Students")

    _sql_constraints = [
        ('attend_unique', 'unique(standard_id,subject_id,user_id,date,start_time,end_date)',
         'La presence doit être unique par jour, par classe par matière!')
    ]

    def button_print_daily_attendance(self):
        return self.env.ref('school_attendance.daily_attendance_report').report_action(self.id)


    @api.one
    @api.depends("subject_id","standard_id","date")
    def _compute_name(self):
        self.complete_name = "Presence Cours de " + (self.subject_id.name or "")+" - classe de "+(self.standard_id.name or "")+ " - du "+self.date.strftime('%d-%m-%Y')

    def get_float_to_time(self, fl_time):
        return '{0:02.0f}:{1:02.0f}'.format(*divmod(float(fl_time) * 60, 60))

    @api.onchange("user_id")
    def onchange_subject_id(self):
        standard = []
        academic_year = self.env['academic.year'].search([('current', '=', True)], limit=1)
        teacher = self.user_id.id
        standard_list = self.env['school.standard'].search([('academic_year_id', 'in',academic_year.ids)])
        for st in standard_list:
            for subject in st.subject_standard_ids:
                if teacher in subject.teacher_ids.ids:
                    standard.append(st.id)
        return {'domain': {'standard_id': [('id', 'in', standard)]}}

    @api.onchange("user_id","standard_id")
    def onchange_user_standard_id(self):
        subjects = []
        academic_year = self.env['academic.year'].search([('current', '=', True)], limit=1)
        teacher = self.user_id.id
        standard_list = self.env['school.standard'].search([('academic_year_id', 'in', academic_year.ids),('id','=',self.standard_id.id)])
        for st in standard_list:
            for subject in st.subject_standard_ids:
                if teacher in subject.teacher_ids.ids and st.standard_id.id == subject.standard_id.id:
                    subjects.append(subject.id)
        return {'domain': {'subject_id': [('id', 'in', subjects)]}}

    @api.onchange('standard_id')
    def onchange_standard_id(self):
        '''Method to get standard of student selected'''
        stud_obj = self.env['student.student']
        student_list = []
        for line in self.student_ids:
            self.write({'student_ids': [(2,line.id)]})

        for rec in self:
            if rec.standard_id:
                stud_ids = stud_obj.search([('standard_id', '=',
                                             rec.standard_id.id),
                                            ('state', '=', 'done')])
                for stud in stud_ids:
                    student_leave = self.env['studentleave.request'
                                             ].search([('state', '=',
                                                        'approve'),
                                                       ('student_id', '=',
                                                        stud.id),
                                                       ('standard_id', '=',
                                                        rec.standard_id.id),
                                                       ('start_date', '<=',
                                                        rec.date),
                                                       ('end_date', '>=',
                                                        rec.date)
                                                       ])
                    if student_leave:
                        student_list.append({'roll_no': stud.roll_no,
                                             'stud_id': stud.id,
                                             'is_absent': True})
                    else:
                        student_list.append({'roll_no': stud.roll_no,
                                             'stud_id': stud.id,
                                             'is_present': True})
            rec.student_ids = student_list

    @api.model
    def create(self, vals):
        student_list = []
        stud_obj = self.env['student.student']
        standard_id = vals.get('student_id')
        date = vals.get('date')
        stud_ids = stud_obj.search([('standard_id', '=',
                                     vals.get('standard_id')),
                                    ('state', '=', 'done')])
        for stud in stud_ids:
            line_vals = {'roll_no': stud.roll_no,
                         'stud_id': stud.id,
                         'is_present': True
                         }
            if vals.get('student_ids') and not vals.get(
                    'student_ids')[0][2].get('present_absentcheck'):
                student_leave = self.env['studentleave.request'
                                         ].search([('state', '=',
                                                    'approve'),
                                                   ('student_id', '=',
                                                    stud.id),
                                                   ('standard_id', '=',
                                                    standard_id),
                                                   ('start_date', '<=',
                                                    date),
                                                   ('end_date', '>=',
                                                    date)
                                                   ])
                if student_leave:
                    line_vals.update({'is_absent': True})
            student_list.append((0, 0, line_vals))
        vals.update({'student_ids': student_list})
        return super(DailyAttendance, self).create(vals)

    @api.multi
    def attendance_draft(self):
        '''Changes the state of attendance to draft'''
        att_sheet_obj = self.env['attendance.sheet']
        academic_year_obj = self.env['academic.year']
        academic_month_obj = self.env['academic.month']

        for rec in self:
            if not rec.date:
                raise UserError(_("Veuillez saisir la date d'aujourd'hui."))
            year_search_ids = academic_year_obj.search([('code', '=',
                                                         rec.date.year)])
            month_search_ids = academic_month_obj.search([('code', '=',
                                                           rec.date.month)])
            sheet_ids = att_sheet_obj.search(
                [('standard_id', '=', rec.standard_id.id),
                 ('month_id', '=', month_search_ids.id),
                 ('year_id', '=', year_search_ids.id)])
            if sheet_ids:
                for data in sheet_ids:
                    for attendance_id in data.attendance_ids:
                        date = rec.date
                        if date.day == 1:
                            dic = {'one': False}
                        elif date.day == 2:
                            dic = {'two': False}
                        elif date.day == 3:
                            dic = {'three': False}
                        elif date.day == 4:
                            dic = {'four': False}
                        elif date.day == 5:
                            dic = {'five': False}
                        elif date.day == 6:
                            dic = {'six': False}
                        elif date.day == 7:
                            dic = {'seven': False}
                        elif date.day == 8:
                            dic = {'eight': False}
                        elif date.day == 9:
                            dic = {'nine': False}
                        elif date.day == 10:
                            dic = {'ten': False}
                        elif date.day == 11:
                            dic = {'one_1': False}
                        elif date.day == 12:
                            dic = {'one_2': False}
                        elif date.day == 13:
                            dic = {'one_3': False}
                        elif date.day == 14:
                            dic = {'one_4': False}
                        elif date.day == 15:
                            dic = {'one_5': False}
                        elif date.day == 16:
                            dic = {'one_6': False}
                        elif date.day == 17:
                            dic = {'one_7': False}
                        elif date.day == 18:
                            dic = {'one_8': False}
                        elif date.day == 19:
                            dic = {'one_9': False}
                        elif date.day == 20:
                            dic = {'one_0': False}
                        elif date.day == 21:
                            dic = {'two_1': False}
                        elif date.day == 22:
                            dic = {'two_2': False}
                        elif date.day == 23:
                            dic = {'two_3': False}
                        elif date.day == 24:
                            dic = {'two_4': False}
                        elif date.day == 25:
                            dic = {'two_5': False}
                        elif date.day == 26:
                            dic = {'two_6': False}
                        elif date.day == 27:
                            dic = {'two_7': False}
                        elif date.day == 28:
                            dic = {'two_8': False}
                        elif date.day == 29:
                            dic = {'two_9': False}
                        elif date.day == 30:
                            dic = {'two_0': False}
                        elif date.day == 31:
                            dic = {'three_1': False}
                        attendance_id.write(dic)
            rec.state = 'draft'
        return True

    @api.multi
    def attendance_validate(self):
        '''Method to validate attendance'''
        sheet_line_obj = self.env['attendance.sheet.line']
        acadmic_year_obj = self.env['academic.year']
        acadmic_month_obj = self.env['academic.month']
        attendance_sheet_obj = self.env['attendance.sheet']

        for line in self:
            year_ids = acadmic_year_obj.search(
                [('date_start', '<=', line.date),
                 ('date_stop', '>=', line.date)])
            month_ids = acadmic_month_obj.search(
                [('date_start', '<=', line.date),
                 ('date_stop', '>=', line.date),
                 ('year_id', 'in', year_ids.ids)])
            if month_ids:
                month_data = month_ids
                att_sheet_ids = attendance_sheet_obj.search([('month_id', 'in',
                                                              month_ids.ids),
                                                             ('year_id', 'in',
                                                              year_ids.ids)])
                attendance_sheet_id = (att_sheet_ids and att_sheet_ids[0] or
                                       False)
                date = line.date
                if not attendance_sheet_id:
                    sheet = {'name':  (month_data.name + '-' +
                                       str(line.date.year)),
                             'standard_id': line.standard_id.id,
                             'user_id': line.user_id.id,
                             'month_id': month_data.id,
                             'year_id': year_ids and year_ids.id or False}
                    attendance_sheet_id = attendance_sheet_obj.create(sheet)
                    for student_id in line.student_ids:
                        line_dict = {'roll_no': student_id.roll_no,
                                     'standard_id': attendance_sheet_id.id,
                                     'name': student_id.stud_id.student_name}
                        sheet_line_obj.create(line_dict)
                        for student_id in line.student_ids:
                            search_id = sheet_line_obj.\
                                search([('roll_no', '=', student_id.roll_no)])
                            # compute attendance of each day
                            if date.day == 1 and student_id.is_absent:
                                val = {'one': False}

                            elif date.day == 1 and not student_id.is_absent:
                                val = {'one': True}

                            elif date.day == 2 and student_id.is_absent:
                                val = {'two': False}

                            elif date.day == 2 and not student_id.is_absent:
                                val = {'two': True}

                            elif date.day == 3 and student_id.is_absent:
                                val = {'three': False}

                            elif date.day == 3 and not student_id.is_absent:
                                val = {'three': True}

                            elif date.day == 4 and student_id.is_absent:
                                val = {'four': False}

                            elif date.day == 4 and not student_id.is_absent:
                                val = {'four': True}

                            elif date.day == 5 and student_id.is_absent:
                                val = {'five': False}

                            elif date.day == 5 and not student_id.is_absent:
                                val = {'five': True}

                            elif date.day == 6 and student_id.is_absent:
                                val = {'six': False}

                            elif date.day == 6 and not student_id.is_absent:
                                val = {'six': True}

                            elif date.day == 7 and student_id.is_absent:
                                val = {'seven': False}

                            elif date.day == 7 and not student_id.is_absent:
                                val = {'seven': True}

                            elif date.day == 8 and student_id.is_absent:
                                val = {'eight': False}

                            elif date.day == 8 and not student_id.is_absent:
                                val = {'eight': True}

                            elif date.day == 9 and student_id.is_absent:
                                val = {'nine': False}

                            elif date.day == 9 and not student_id.is_absent:
                                val = {'nine': True}

                            elif date.day == 10 and student_id.is_absent:
                                val = {'ten': False}

                            elif date.day == 10 and not student_id.is_absent:
                                val = {'ten': True}

                            elif date.day == 11 and student_id.is_absent:
                                val = {'one_1': False}

                            elif date.day == 11 and not student_id.is_absent:
                                val = {'one_1': True}

                            elif date.day == 12 and student_id.is_absent:
                                val = {'one_2': False}

                            elif date.day == 12 and not student_id.is_absent:
                                val = {'one_2': True}

                            elif date.day == 13 and student_id.is_absent:
                                val = {'one_3': False}

                            elif date.day == 13 and not student_id.is_absent:
                                val = {'one_3': True}

                            elif date.day == 14 and student_id.is_absent:
                                val = {'one_4': False}

                            elif date.day == 14 and not student_id.is_absent:
                                val = {'one_4': True}

                            elif date.day == 15 and student_id.is_absent:
                                val = {'one_5': False}

                            elif date.day == 15 and not student_id.is_absent:
                                val = {'one_5': True}

                            elif date.day == 16 and student_id.is_absent:
                                val = {'one_6': False}

                            elif date.day == 16 and not student_id.is_absent:
                                val = {'one_6': True}

                            elif date.day == 17 and student_id.is_absent:
                                val = {'one_7': False}

                            elif date.day == 17 and not student_id.is_absent:
                                val = {'one_7': True}

                            elif date.day == 18 and student_id.is_absent:
                                val = {'one_8': False}

                            elif date.day == 18 and not student_id.is_absent:
                                val = {'one_8': True}

                            elif date.day == 19 and student_id.is_absent:
                                val = {'one_9': False}

                            elif date.day == 19 and not student_id.is_absent:
                                val = {'one_9': True}

                            elif date.day == 20 and student_id.is_absent:
                                val = {'one_0': False}

                            elif date.day == 20 and not student_id.is_absent:
                                val = {'one_0': True}

                            elif date.day == 21 and student_id.is_absent:
                                val = {'two_1': False}

                            elif date.day == 21 and not student_id.is_absent:
                                val = {'two_1': True}

                            elif date.day == 22 and student_id.is_absent:
                                val = {'two_2': False}

                            elif date.day == 22 and not student_id.is_absent:
                                val = {'two_2': True}

                            elif date.day == 23 and student_id.is_absent:
                                val = {'two_3': False}

                            elif date.day == 23 and not student_id.is_absent:
                                val = {'two_3': True}

                            elif date.day == 24 and student_id.is_absent:
                                val = {'two_4': False}

                            elif date.day == 24 and not student_id.is_absent:
                                val = {'two_4': True}

                            elif date.day == 25 and student_id.is_absent:
                                val = {'two_5': False}

                            elif date.day == 25 and not student_id.is_absent:
                                val = {'two_5': True}

                            elif date.day == 26 and student_id.is_absent:
                                val = {'two_6': False}

                            elif date.day == 26 and not student_id.is_absent:
                                val = {'two_6': True}

                            elif date.day == 27 and student_id.is_absent:
                                val = {'two_7': False}

                            elif date.day == 27 and not student_id.is_absent:
                                val = {'two_7': True}

                            elif date.day == 28 and student_id.is_absent:
                                val = {'two_8': False}

                            elif date.day == 28 and not student_id.is_absent:
                                val = {'two_8': True}

                            elif date.day == 29 and student_id.is_absent:
                                val = {'two_9': False}

                            elif date.day == 29 and not student_id.is_absent:
                                val = {'two_9': True}

                            elif date.day == 30 and student_id.is_absent:
                                val = {'two_0': False}

                            elif date.day == 30 and not student_id.is_absent:
                                val = {'two_0': True}

                            elif date.day == 31 and student_id.is_absent:
                                val = {'three_1': False}

                            elif date.day == 31 and not student_id.is_absent:
                                val = {'three_1': True}
                            else:
                                val = {}
                            if search_id:
                                search_id.write(val)
                else:
                    for student_id in line.student_ids:
                        search_id = sheet_line_obj.\
                            search([('roll_no', '=', student_id.roll_no),
                                    ('standard_id', '=',
                                     attendance_sheet_id.id)])

                        if date.day == 1 and student_id.is_absent:
                            val = {'one': False}

                        elif date.day == 1 and not student_id.is_absent:
                            val = {'one': True}

                        elif date.day == 2 and student_id.is_absent:
                            val = {'two': False}

                        elif date.day == 2 and not student_id.is_absent:
                            val = {'two': True}

                        elif date.day == 3 and student_id.is_absent:
                            val = {'three': False}

                        elif date.day == 3 and not student_id.is_absent:
                            val = {'three': True}

                        elif date.day == 4 and student_id.is_absent:
                            val = {'four': False}

                        elif date.day == 4 and not student_id.is_absent:
                            val = {'four': True}

                        elif date.day == 5 and student_id.is_absent:
                            val = {'five': False}

                        elif date.day == 5 and not student_id.is_absent:
                            val = {'five': True}

                        elif date.day == 6 and student_id.is_absent:
                            val = {'six': False}

                        elif date.day == 6 and not student_id.is_absent:
                            val = {'six': True}

                        elif date.day == 7 and student_id.is_absent:
                            val = {'seven': False}

                        elif date.day == 7 and not student_id.is_absent:
                            val = {'seven': True}

                        elif date.day == 8 and student_id.is_absent:
                            val = {'eight': False}

                        elif date.day == 8 and not student_id.is_absent:
                            val = {'eight': True}

                        elif date.day == 9 and student_id.is_absent:
                            val = {'nine': False}

                        elif date.day == 9 and not student_id.is_absent:
                            val = {'nine': True}

                        elif date.day == 10 and student_id.is_absent:
                            val = {'ten': False}

                        elif date.day == 10 and not student_id.is_absent:
                            val = {'ten': True}

                        elif date.day == 11 and student_id.is_absent:
                            val = {'one_1': False}

                        elif date.day == 11 and not student_id.is_absent:
                            val = {'one_1': True}

                        elif date.day == 12 and student_id.is_absent:
                            val = {'one_2': False}

                        elif date.day == 12 and not student_id.is_absent:
                            val = {'one_2': True}

                        elif date.day == 13 and student_id.is_absent:
                            val = {'one_3': False}

                        elif date.day == 13 and not student_id.is_absent:
                            val = {'one_3': True}

                        elif date.day == 14 and student_id.is_absent:
                            val = {'one_4': False}

                        elif date.day == 14 and not student_id.is_absent:
                            val = {'one_4': True}

                        elif date.day == 15 and student_id.is_absent:
                            val = {'one_5': False}

                        elif date.day == 15 and not student_id.is_absent:
                            val = {'one_5': True}

                        elif date.day == 16 and student_id.is_absent:
                            val = {'one_6': False}

                        elif date.day == 16 and not student_id.is_absent:
                            val = {'one_6': True}

                        elif date.day == 17 and student_id.is_absent:
                            val = {'one_7': False}

                        elif date.day == 17 and not student_id.is_absent:
                            val = {'one_7': True}

                        elif date.day == 18 and student_id.is_absent:
                            val = {'one_8': False}

                        elif date.day == 18 and not student_id.is_absent:
                            val = {'one_8': True}

                        elif date.day == 19 and student_id.is_absent:
                            val = {'one_9': False}

                        elif date.day == 19 and not student_id.is_absent:
                            val = {'one_9': True}

                        elif date.day == 20 and student_id.is_absent:
                            val = {'one_0': False}

                        elif date.day == 20 and not student_id.is_absent:
                            val = {'one_0': True}

                        elif date.day == 21 and student_id.is_absent:
                            val = {'two_1': False}

                        elif date.day == 21 and not student_id.is_absent:
                            val = {'two_1': True}

                        elif date.day == 22 and student_id.is_absent:
                            val = {'two_2': False}

                        elif date.day == 22 and not student_id.is_absent:
                            val = {'two_2': True}

                        elif date.day == 23 and student_id.is_absent:
                            val = {'two_3': False}

                        elif date.day == 23 and not student_id.is_absent:
                            val = {'two_3': True}

                        elif date.day == 24 and student_id.is_absent:
                            val = {'two_4': False}

                        elif date.day == 24 and not student_id.is_absent:
                            val = {'two_4': True}

                        elif date.day == 25 and student_id.is_absent:
                            val = {'two_5': False}

                        elif date.day == 25 and not student_id.is_absent:
                            val = {'two_5': True}

                        elif date.day == 26 and student_id.is_absent:
                            val = {'two_6': False}

                        elif date.day == 26 and not student_id.is_absent:
                            val = {'two_6': True}

                        elif date.day == 27 and student_id.is_absent:
                            val = {'two_7': False}

                        elif date.day == 27 and not student_id.is_absent:
                            val = {'two_7': True}

                        elif date.day == 28 and student_id.is_absent:
                            val = {'two_8': False}

                        elif date.day == 28 and not student_id.is_absent:
                            val = {'two_8': True}

                        elif date.day == 29 and student_id.is_absent:
                            val = {'two_9': False}

                        elif date.day == 29 and not student_id.is_absent:
                            val = {'two_9': True}

                        elif date.day == 30 and student_id.is_absent:
                            val = {'two_0': False}

                        elif date.day == 30 and not student_id.is_absent:
                            val = {'two_0': True}

                        elif date.day == 31 and student_id.is_absent:
                            val = {'three_1': False}

                        elif date.day == 31 and not student_id.is_absent:
                            val = {'three_1': True}
                        else:
                            val = {}
                        if search_id:
                            search_id.write(val)
        self.state = 'validate'
        return True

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

class DailyAttendanceLine(models.Model):
    ''' Defining Daily Attendance Sheet Line Information '''
    _description = 'Daily Attendance Line'
    _name = 'daily.attendance.line'
    _order = 'roll_no'
    _rec_name = 'roll_no'

    roll_no = fields.Integer('N° Roll.', help='Roll Number')
    standard_id = fields.Many2one('daily.attendance', 'Jour de présence')
    stud_id = fields.Many2one('student.student', 'Nom Elève')
    is_present = fields.Boolean('Présent', help="Check if student is present")
    is_absent = fields.Boolean('Absent', help="Check if student is absent")
    present_absentcheck = fields.Boolean('Present/Absent Boolean')
    start_time = fields.Float('Heure début', related="standard_id.start_time",store=True,
                              help="Time according to timeformat of 24 hours")
    end_time = fields.Float('Heure fin', related="standard_id.end_time",store=True,
                            help="Time according to timeformat of 24 hours")

    @api.onchange('is_present')
    def onchange_attendance(self):
        '''Method to make absent false when student is present'''
        if self.is_present:
            self.is_absent = False
            self.present_absentcheck = True

    @api.onchange('is_absent')
    def onchange_absent(self):
        '''Method to make present false when student is absent'''
        if self.is_absent:
            self.is_present = False
            self.present_absentcheck = True

    @api.constrains('is_present', 'is_absent')
    def check_present_absent(self):
        for rec in self:
            if not rec.is_present and not rec.is_absent:
                raise ValidationError(_('vérification présent ou absent!'))
