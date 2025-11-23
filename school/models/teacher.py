# See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api,_
import json
import qrcode
import base64
from io import BytesIO

import json
import logging

_logger = logging.getLogger(__name__)

class SchoolTeacher(models.Model):
    ''' Defining a Teacher information '''
    _name = 'school.teacher'
    _description = 'Teacher Information'

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    employee_id = fields.Many2one('hr.employee', 'ID Employee ',
                                  ondelete="cascade",
                                  delegate=True, required=True)
    standard_id = fields.Many2one('school.standard',
                                  "Responsabilité de la classe académique",
                                  help="Standard for which the teacher\
                                  responsible for.")
    stand_id = fields.Many2one('standard.standard', "Cours",
                               related="standard_id.standard_id", store=True)
    subject_id = fields.Many2many('subject.subject', 'subject_teacher_rel',
                                  'teacher_id', 'subject_id',
                                  'Sujets de cours')
    subject_standard_id = fields.Many2many('subject.standard', 'subject_standard_teacher_rel',
                                  'teacher_id', 'subject_id',
                                  'Matières année')

    school_id = fields.Many2one('school.school', "Campus/Ecole", default=_default_school_env, help="")
    category_ids = fields.Many2many('hr.employee.category',
                                    'school_teacher_category_rel', 'emp_id',
                                    'category_id', 'Tags')
    department_id = fields.Many2one('hr.department', 'Départment')
    is_parent = fields.Boolean('Is Parent')
    stu_parent_id = fields.Many2one('school.parent', 'Parent apparenté')
    student_id = fields.Many2many('student.student',
                                  'students_teachers_parent_rel',
                                  'teacher_id', 'student_id',
                                  'Enfant')
    phone_numbers = fields.Char("Télephone")
    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code", attachment=True, store=True)


    def get_current_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.name
        return False

    def generate_qr_code(self):
        # self.get_solde_student()
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )

        standard_id = ""
        if self.standard_id:
            standard_id = self.standard_id.name

        chn = "Nom Enseignant : " + (self.employee_id.name or "")+ "\n" +"Classe : " + (standard_id or "") +"\n" + "Ecole: "+(self.school_id.name or "") + "\n"  + "Sexe : "+(self.employee_id.gender or "")+ "\n"  +"Matricule : "+(self.employee_id.registration_number or "")+ "\n" + "Telephone : "+(self.phone_numbers or "")+ "\n" + "Année Academique : "+(self.get_current_acedemic_year() or "")+ "\n" + "#school.teacher#"+str(self.id)+"\n"

        qr.add_data(chn)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    @api.onchange("standard_id")
    def onchange_standard(self):
        self.school_id = self.standard_id.school_id.id

    @api.onchange('is_parent')
    def _onchange_isparent(self):
        if self.is_parent:
            self.stu_parent_id = False
            self.student_id = [(6, 0, [])]

    @api.onchange('stu_parent_id')
    def _onchangestudent_parent(self):
        stud_list = []
        if self.stu_parent_id and self.stu_parent_id.student_id:
            for student in self.stu_parent_id.student_id:
                stud_list.append(student.id)
            self.student_id = [(6, 0, stud_list)]

    @api.model
    def create(self, vals):
        teacher_id = super(SchoolTeacher, self).create(vals)
        user_obj = self.env['res.users']
        user_vals = {'name': teacher_id.name,
                     'login': teacher_id.work_email,
                     'email': teacher_id.work_email,
                     }
        ctx_vals = {'teacher_create': True,
                    'school_id': teacher_id.school_id.company_id.id}
        user_id = user_obj.with_context(ctx_vals).sudo().create(user_vals)
        teacher_id.employee_id.write({'user_id': user_id.id})
        if vals.get('is_parent'):
            self.parent_crt(teacher_id)
        return teacher_id

    
    def parent_crt(self, manager_id):
        stu_parent = []
        if manager_id.stu_parent_id:
            stu_parent = manager_id.stu_parent_id
        if not stu_parent:
            emp_user = manager_id.employee_id
            students = [stu.id for stu in manager_id.student_id]
            parent_vals = {'name': manager_id.name,
                           'email': emp_user.work_email,
                           'parent_create_mng': 'parent',
                           'user_ids': [(6, 0, [emp_user.user_id.id])],
                           'partner_id': emp_user.user_id.partner_id.id,
                           'student_id': [(6, 0, students)]}
            stu_parent = self.env['school.parent'].create(parent_vals)
            manager_id.write({'stu_parent_id': stu_parent.id})
        user = stu_parent.user_ids
        user_rec = user[0]
        parent_grp_id = self.env.ref('school.group_school_parent')
        groups = parent_grp_id
        if user_rec.groups_id:
            groups = user_rec.groups_id
            groups += parent_grp_id
        group_ids = [group.id for group in groups]
        user_rec.write({'groups_id': [(6, 0, group_ids)]})

    
    def write(self, vals):
        if vals.get('is_parent'):
            self.parent_crt(self)
        if vals.get('student_id'):
            self.stu_parent_id.write({'student_id': vals.get('student_id')})
        if not vals.get('is_parent'):
            user_rec = self.employee_id.user_id
            ir_obj = self.env['ir.model.data']
            parent_grp_id = ir_obj.get_object('school', 'group_school_parent')
            groups = parent_grp_id
            if user_rec.groups_id:
                groups = user_rec.groups_id
                groups -= parent_grp_id
            group_ids = [group.id for group in groups]
            user_rec.write({'groups_id': [(6, 0, group_ids)]})
        return super(SchoolTeacher, self).write(vals)

    @api.onchange('address_id')
    def onchange_address_id(self):
        self.work_phone = False
        self.mobile_phone = False
        if self.address_id:
            self.work_phone = self.address_id.phone,
            self.mobile_phone = self.address_id.mobile

    @api.onchange('department_id')
    def onchange_department_id(self):
        if self.department_id:
            self.parent_id = (self.department_id and
                              self.department_id.manager_id and
                              self.department_id.manager_id.id) or False

    @api.onchange('user_id')
    def onchange_user(self):
        if self.user_id:
            self.name = self.name or self.user_id.name
            self.work_email = self.user_id.email

    @api.onchange('school_id')
    def onchange_school(self):
        self.address_id = False
        self.mobile_phone = False
        self.work_location = False
        self.work_email = False
        self.work_phone = False
        if self.school_id:
            self.address_id = self.school_id.company_id.partner_id.id
            self.mobile_phone = self.school_id.company_id.partner_id.mobile
            self.work_location = self.school_id.company_id.partner_id.city
            self.work_email = self.school_id.company_id.partner_id.email
            phone = self.school_id.company_id.partner_id.phone
            self.work_phone = phone
            self.phone_numbers = phone
            phone = self.school_id.company_id.partner_id.phone


class SchoolTeacherStandard(models.Model):
    ''' Defining a Teacher information '''
    _name = 'school.teacher.standard'
    _description = 'Teacher Information Standard'

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    standard_id = fields.Many2one('school.standard',
                                  "classe académique",
                                  help="Standard for which the teacher\
                                  responsible for.")
    school_id = fields.Many2one('school.school', "Campus/Ecole", related="standard_id.school_id", store=True, help="")
    subject_standard_id = fields.Many2one('subject.standard', 'Matière année')
    teacher_id = fields.Many2one('school.teacher', 'Professeur')
    acedemic_year_id = fields.Many2one('academic.year', 'Année Académique', readonly=True,
                           default=_default_acedemic_year)
    hourly_cost = fields.Float(string=_("Coût Horaire"), )
    is_teacher_actif = fields.Boolean(string=_("Professeur actif"))
    subject_standard_grouping_id = fields.Many2one("subject.standard.grouping",string=_("Groupage"))

    _sql_constraints = [
        ('school_teacher_standard_uniq',
         'UNIQUE (standard_id,teacher_id,subject_standard_id)',
         " Un professeur ne peut pas enseigner la même matière plusieurs fois la meme année")]


    @api.onchange("subject_standard_id","teacher_id")
    def onchange_subject_standard_id(self):
        school_standard_data = []
        standard_id = self.subject_standard_id.standard_id.id
        school_standards = self.env['school.standard'].search([])
        for ss in school_standards:
            if ss.standard_id.id == standard_id:
                school_standard_data.append(ss.id)
        return {'domain': {'standard_id': [('id', 'in', school_standard_data)]}}


    @api.onchange("school_id")
    def onchange_school(self):
        for rec in self:
            rec.hourly_cost = rec.school_id.hourly_cost





