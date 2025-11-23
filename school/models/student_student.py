# See LICENSE file for full copyright and licensing details.

import time
import base64
from datetime import date
from odoo import models, fields, api, tools, _
from odoo.modules import get_module_resource
from odoo.exceptions import except_orm
from odoo.exceptions import ValidationError
from .import school
from dateutil import parser
import json
import logging

_logger = logging.getLogger(__name__)
# from lxml import etree
# added import statement in try-except because when server runs on
# windows operating system issue arise because this library is not in Windows.
try:
    from odoo.tools import image_colorize, image_resize_image_big
except:
    image_colorize = False
    image_resize_image_big = False


class StudentStudent(models.Model):
    ''' Defining a student information '''
    _name = 'student.student'
    _table = "student_student"
    _description = 'Student Information'

    @api.model
    def _search(self, args, offset=0, limit=None, order=None, count=False,
                access_rights_uid=None):
        '''Method to get student of parent having group teacher'''
        teacher_group = self.env.user.has_group('school.group_school_teacher')
        parent_grp = self.env.user.has_group('school.group_school_parent')
        login_user = self.env['res.users'].browse(self._uid)
        name = self._context.get('student_id')
        if name and teacher_group and parent_grp:
            parent_login_stud = self.env['school.parent'
                                         ].search([('partner_id', '=',
                                                  login_user.partner_id.id)
                                                   ])
            childrens = parent_login_stud.student_id
            args.append(('id', 'in', childrens.ids))
        return super(StudentStudent, self)._search(
            args=args, offset=offset, limit=limit, order=order, count=count,
            access_rights_uid=access_rights_uid)

    @api.depends('date_of_birth')
    def _compute_student_age(self):
        '''Method to calculate student age'''
        current_dt = date.today()
        for rec in self:
            if rec.date_of_birth:
                start = rec.date_of_birth
                age_calc = ((current_dt - start).days / 365)
                # Age should be greater than 0
                if age_calc > 0.0:
                    rec.age = age_calc

    @api.constrains('date_of_birth')
    def check_age(self):
        '''Method to check age should be greater than 5'''
        current_dt = date.today()
        if self.date_of_birth:
            start = self.date_of_birth
            age_calc = ((current_dt - start).days / 365)
            # Check if age less than 5 years
            if age_calc <= 2:
                raise ValidationError(_('''Age of student should be greater
                than 2 years!'''))

    @api.model
    def create(self, vals):
        '''Method to create user when student is created'''
        if vals.get('pid', _('New')) == _('New'):
            vals['pid'] = self.env['ir.sequence'
                                   ].next_by_code('student.student'
                                                  ) or _('New')
        if vals.get('pid', False):
            vals['login'] = vals['pid']
            vals['password'] = vals['pid']
        else:
            raise except_orm(_('Error!'),
                             _('''PID not valid
                                 so record will not be saved.'''))
        if vals.get('company_id', False):
            company_vals = {'company_ids': [(4, vals.get('company_id'))]}
            vals.update(company_vals)
        if vals.get('email'):
            school.emailvalidation(vals.get('email'))
        res = super(StudentStudent, self).create(vals)
        teacher = self.env['school.teacher']
        for data in res.parent_ids:
            teacher_rec = teacher.search([('stu_parent_id','=', data.id)])
            for record in teacher_rec:
                record.write({'student_id': [(4, res.id, None)]})
        # Assign group to student based on condition
        emp_grp = self.env.ref('base.group_user')
        if res.state == 'draft':
            admission_group = self.env.ref('school.group_is_admission')
            new_grp_list = [admission_group.id, emp_grp.id]
            res.user_id.write({'groups_id': [(6, 0, new_grp_list)]})
        elif res.state == 'done':
            done_student = self.env.ref('school.group_school_student')
            group_list = [done_student.id, emp_grp.id]
            res.user_id.write({'groups_id': [(6, 0, group_list)]})
        return res

    
    def write(self, vals):
        teacher = self.env['school.teacher']
        if vals.get('parent_ids'):
            for parent in vals.get('parent_ids')[0][2]:
                teacher_rec = teacher.search([('stu_parent_id',
                                               '=', parent)])
                for data in teacher_rec:
                    data.write({'student_id': [(4, self.id)]})
        return super(StudentStudent, self).write(vals)

    @api.model
    def _default_image(self):
        '''Method to get default Image'''
        image_path = get_module_resource('hr', 'static/src/img',
                                         'default_image.png')
        return tools.image_resize_image_big(base64.b64encode(open(image_path,
                                                                  'rb').read()
                                                             ))

    @api.depends('state')
    def _compute_teacher_user(self):
        for rec in self:
            if rec.state == 'done':
                teacher = self.env.user.has_group("school.group_school_teacher"
                                                  )
                if teacher:
                    rec.teachr_user_grp = True

    @api.model
    def check_current_year(self):
        '''Method to get default value of logged in Student'''
        res = self.env['academic.year'].search([('current', '=',
                                                 True)])
        if not res:
            raise ValidationError(_('''There is no current Academic Year
                                    defined!Please contact to Administator!'''
                                    ))
        return res.id

    family_con_ids = fields.One2many('student.family.contact',
                                     'family_contact_id',
                                     'Détail Contact Famille',
                                     states={'done': [('readonly', True)]})
    user_id = fields.Many2one('res.users', 'ID User', ondelete="cascade",
                              required=True, delegate=True)
    student_name = fields.Char('Nom élève/étudiant', related='user_id.name',
                               store=True, readonly=True)
    pid = fields.Char('ID élève', required=True,
                      default=lambda self: _('New'),
                      help='Personal IDentification Number')
    reg_code = fields.Char('Code Enregistrement',
                           help='Student Registration Code')
    student_id = fields.Many2one("student", string=_("Elève"), help="")
    school_fee_id = fields.Many2one("school.fee", string=_("Modèle de frais"), help="")
    school_fee_ids = fields.Many2many("school.fee", string=_("Frais Scolaire"), required=True, help="")
    partner_id = fields.Many2one("res.partner", related="user_id.partner_id", store=True, string=_("Partenaire"), help="")
    student_code = fields.Char('Code élève')
    contact_phone = fields.Char('N° Téléphone')
    contact_mobile = fields.Char('N° Mobile')
    roll_no = fields.Integer('N° Roll', readonly=True)
    photo = fields.Binary('Photo', default=_default_image)
    year = fields.Many2one('academic.year', 'Année Académique', readonly=True,
                           default=check_current_year)
    cast_id = fields.Many2one('student.cast', 'Religion/Caste')
    relation = fields.Many2one('student.relation.master', 'Relation')

    admission_date = fields.Date('Date Admission', default=date.today())
    middle = fields.Char('Deuxième nom', required=False,
                         states={'done': [('readonly', True)]})
    last = fields.Char('Prénom', required=False,
                       states={'done': [('readonly', True)]})
    gender = fields.Selection([('male', 'Male'), ('female', 'Female')],
                              'Genre', states={'done': [('readonly', True)]})
    date_of_birth = fields.Date('Date de naissance', required=True,
                                states={'done': [('readonly', True)]})
    place_of_birth = fields.Char('Lieu de naissance', required=True,
                                 states={'done': [('readonly', True)]})
    mother_tongue = fields.Many2one('mother.toungue', "Langue maternelle")
    age = fields.Integer(compute='_compute_student_age', string='Age',
                         readonly=True)
    maritual_status = fields.Selection([('unmarried', 'Unmarried'),
                                        ('married', 'Married')],
                                       'État civil',
                                       states={'done': [('readonly', True)]})
    reference_ids = fields.One2many('student.reference', 'reference_id',
                                    'Réferences',
                                    states={'done': [('readonly', True)]})
    previous_school_ids = fields.One2many('student.previous.school',
                                          'previous_school_id',
                                          "Détail de l'école précédente",
                                          states={'done': [('readonly',
                                                            True)]})
    doctor = fields.Char('Nom Docteur', states={'done': [('readonly', True)]})
    designation = fields.Char('Désignation')
    doctor_phone = fields.Char('N° Contact')
    blood_group = fields.Char('Group Sanguin')
    height = fields.Float('Taille', help="Taille en C.M")
    weight = fields.Float('Poids', help="Poids in K.G")
    eye = fields.Boolean('Yeux')
    ear = fields.Boolean('Oreilles')
    nose_throat = fields.Boolean('Nez et gorge')
    respiratory = fields.Boolean('Respiratoire')
    cardiovascular = fields.Boolean('Cardiovasculaire')
    neurological = fields.Boolean('Neurologique')
    muskoskeletal = fields.Boolean('Musculo-squelettique')
    dermatological = fields.Boolean('Dermatologique')
    blood_pressure = fields.Boolean('Pression artérielle')
    remark = fields.Text('Remarque', states={'done': [('readonly', True)]})
    school_id = fields.Many2one('school.school', 'Ecole',
                                states={'done': [('readonly', True)]})
    state = fields.Selection([('draft', 'Brouillon'),
                              ('done', 'Fait'),
                              ('terminate', 'Terminé'),
                              ('cancel', 'Annulé'),
                              ('alumni', 'Ancien')],
                             'Status', readonly=True, default="draft")
    history_ids = fields.One2many('student.history', 'student_id', 'Historique')
    certificate_ids = fields.One2many('student.certificate', 'student_id',
                                      'Certificat')
    student_discipline_line = fields.One2many('student.descipline',
                                              'student_id', 'Descipline')
    document = fields.One2many('student.document', 'doc_id', 'Documents')
    description = fields.One2many('student.description', 'des_id',
                                  'Description')
    award_list = fields.One2many('student.award', 'award_list_id',
                                 'Liste des récompenses/prix')
    stu_name = fields.Char('Nom', related='user_id.name',
                           readonly=True)
    Acadamic_year = fields.Char('Année Académique', related='year.name',
                                help='Academic Year', readonly=True)
    division_id = fields.Many2one('standard.division', 'Division')
    medium_id = fields.Many2one('standard.medium', 'Cycle/Départment')
    standard_id = fields.Many2one('school.standard', 'Classe')

    parent_ids = fields.Many2many('school.parent',  string=_('Parent(s)'), states={'done': [('readonly', True)]}) #'students_student_parents_rel', 'student_student_id','parent_id',

    terminate_reason = fields.Text('Raison exclusion')
    active = fields.Boolean(default=True)
    teachr_user_grp = fields.Boolean("Groupe professeur",
                                     compute="_compute_teacher_user",
                                     )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    discount = fields.Float(string=_("Remise"), default=0)
    discount_student_aply = fields.Boolean(string=_("Remise Appliqué"), default=False)
    discount_rate = fields.Float(string=_("Taux Remise"), default=0)
    invoice_ids = fields.One2many("account.move", "student_student_id",  domain=[('type','in',['out_invoice','out_refund'])], string=_("Factures"), readonly=True, help="")
    account_payment_ids = fields.One2many("account.payment", "student_student_id", string=_("Admission"), readonly=True, help="")
    invoice_out_count = fields.Integer(string=_("Facture(s)"), compute="_compute_invoice_count", store=True)
    doc_count = fields.Integer(string=_("Nb Document"), compute="_compute_doc_count", help="")
    payment_count = fields.Integer(string=_("Paiments"), compute="_compute_invoice_count", help="")

    _sql_constraints = [
        ('student_student_uniq',
         'UNIQUE (student_id,year)',
         "Cette inscription a déjà été générée !")]

    @api.onchange("standard_id")
    def onchange_standard_id(self):
        if self.standard_id.division_id:
            self.division_id = self.standard_id.division_id.id

    @api.onchange("student_id")
    def onchange_student_id(self):
        for rec in self:
            rec.middle = rec.student_id.middle
            rec.name = rec.student_id.name
            rec.photo = rec.student_id.photo
            rec.partner_id = rec.student_id.partner_id.id
            rec.family_con_ids = rec.student_id.family_con_ids.ids
            rec.student_code = rec.student_id.student_code
            rec.contact_phone = rec.student_id.contact_phone
            rec.contact_mobile = rec.student_id.contact_mobile
            rec.photo = rec.student_id.photo
            rec.last = rec.student_id.last
            rec.gender = rec.student_id.gender
            rec.date_of_birth = rec.student_id.date_of_birth
            rec.place_of_birth = rec.student_id.place_of_birth
            rec.mother_tongue = rec.student_id.mother_tongue
            rec.maritual_status = rec.student_id.maritual_status
            rec.doctor = rec.student_id.doctor
            rec.designation = rec.student_id.designation
            rec.doctor_phone = rec.student_id.doctor_phone
            rec.blood_group = rec.student_id.blood_group
            rec.height = rec.student_id.height
            rec.weight = rec.student_id.weight
            rec.eye = rec.student_id.eye
            rec.ear = rec.student_id.ear
            rec.nose_throat = rec.student_id.nose_throat
            rec.respiratory = rec.student_id.respiratory
            rec.cardiovascular = rec.student_id.cardiovascular
            rec.neurological = rec.student_id.neurological
            rec.muskoskeletal = rec.student_id.muskoskeletal
            rec.dermatological = rec.student_id.dermatological
            rec.blood_pressure = rec.student_id.blood_pressure
            rec.remark = rec.student_id.remark
            rec.parent_ids = rec.student_id.parent_ids.ids
            rec.school_id = rec.student_id.school_id.id
            rec.stu_name = rec.student_id.stu_name
            rec.description = rec.student_id.description.ids
            rec.country_id = rec.student_id.country_id.id
            rec.street = rec.student_id.street
            rec.city = rec.student_id.city


    # @api.onchange("standard_id")
    # def onchange_standard_id(self):
    #     fees = self.env['school.fee'].search([('is_mandatory','=',True)])
    #     test_in = False
    #     for fee in fees:
    #         for class_standard in fee.class_standard_ids:
    #             if self.standard_id.standard_id.id == class_standard.id:
    #                 self.write({'school_fee_ids':[(4,fee.id)]})
    #                 test_in = True
    #                 break





    
    def set_to_draft(self):
        '''Method to change state to draft'''
        self.state = 'draft'

    
    def set_alumni(self):
        '''Method to change state to alumni'''
        student_user = self.env['res.users']
        for rec in self:
            rec.state = 'alumni'
            rec.standard_id._compute_total_student()
            user = student_user.search([('id', '=',
                                         rec.user_id.id)])
            rec.active = False
            if user:
                user.active = False

    
    def set_done(self):
        '''Method to change state to done'''
        self.state = 'done'

    
    def admission_draft(self):
        '''Set the state to draft'''
        self.state = 'draft'



    
    def set_terminate(self):
        self.state = 'terminate'

    
    def cancel_admission(self):
        self.state = 'cancel'

    
    def admission_done(self):
        '''Method to confirm admission'''
        school_standard_obj = self.env['school.standard']
        ir_sequence = self.env['ir.sequence']
        student_group = self.env.ref('school.group_school_student')
        emp_group = self.env.ref('base.group_user')
        for rec in self:
            if not rec.standard_id:
                raise ValidationError(_('''Please select class!'''))
            if rec.standard_id.remaining_seats <= 0:
                raise ValidationError(_('Seats of class %s are full'
                                        ) % rec.standard_id.standard_id.name)
            domain = [('school_id', '=', rec.school_id.id)]
            # Checks the standard if not defined raise error
            if not school_standard_obj.search(domain):
                raise except_orm(_('Warning'),
                                 _('''The standard is not defined in
                                     school'''))
            # Assign group to student
            rec.user_id.write({'groups_id': [(6, 0, [emp_group.id,
                                                     student_group.id])]})
            # Assign roll no to student
            number = 1
            for rec_std in rec.search(domain):
                rec_std.roll_no = number
                number += 1
            # Assign registration code to student
            reg_code = ir_sequence.next_by_code('student.registration')
            registation_code = (str(rec.school_id.state_id.name) + str('/') +
                                str(rec.school_id.city) + str('/') +
                                str(rec.school_id.name) + str('/') +
                                str(reg_code))
            stu_code = ir_sequence.next_by_code('student.code')
            student_code = (str(rec.school_id.code) + str('/') +
                            str(rec.year.code) + str('/') +
                            str(stu_code))
            rec.write({'state': 'done',
                       'admission_date': time.strftime('%Y-%m-%d'),
                       'student_code': student_code,
                       'reg_code': registation_code})

            rec.student_id.standard_id = rec.standard_id.id
            rec.student_id.admission_date = rec.admission_date
            rec.partner_id.write({'name': rec.student_id.full_name})
            #Create fee etudent
            for fee in rec.school_fee_ids:
                for detail in fee.fee_details_ids:
                    invoice = self.env['account.move'].create({'partner_id': self.get_partner(),
                                                                  'invoice_date': detail.begin_date.strftime('%Y-%m-%d'),
                                                                  'invoice_date_due': detail.end_date.strftime('%Y-%m-%d'),
                                                                  'currency_id': rec.company_id.currency_id.id,
                                                                  'invoice_origin': (rec.reg_code or rec.student_code),
                                                                  'type': 'out_invoice',
                                                                  'student_student_id':rec.id,
                                                                  'priority_order_payment':detail.priority_order_payment,
                                                                  'narration':detail.name,
                                                                  'journal_id': self.env['account.move']._get_default_journal().id,
                                                                   'company_id': rec.company_id.id,
                                                                  'account_id': rec.user_id.partner_id.property_account_receivable_id.id})

                    invoice_line = self.env['account.move.line'].create({'product_id': detail.product_id.id,
                                                                            'name': detail.name,
                                                                            'quantity': 1,
                                                                            'price_unit': detail.fee_detail_value,
                                                                            'account_id': detail.product_id.categ_id.property_account_income_categ_id.id,
                                                                            'invoice_id': invoice.id})
        return True


    def get_partner(self):
        if len(self.parent_ids) != 0:
            for p in self.parent_ids:
                return p.partner_id.id
        else:
            return self.user_id.partner_id.id



    
    @api.depends("name", "write_date","account_payment_ids","invoice_ids")
    def _compute_invoice_count(self):
        payment_costomer = self.env['account.payment'].search([('student_student_id', '=', self.id), (
        'payment_type', 'in', ['inbound'])])
        invoices_out = self.env['account.move'].search([('student_student_id', '=', self.id), (
            'type', 'in', ['out_invoice', 'out_refund'])])
        self.invoice_out_count = len(invoices_out)
        self.payment_count = len(payment_costomer)


    def school_out_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_student_student_id': self.id, 'default_type': 'out_invoice'}
        action['domain'] = str([('student_student_id', '=', self.id), ('type', 'in', ['out_invoice', 'out_refund'])])
        return action

    
    def _compute_doc_count(self):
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
                             'default_name': self.name, }
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    
    def school_payment_action(self):
        payment_action = self.env.ref('account.action_account_payments')
        action = payment_action.read()[0]
        action['context'] = {'default_payment_type': 'inbound', 'default_partner_type': 'customer', 'search_default_inbound_filter': 1}
        action['domain'] = str([('student_student_id', '=', self.id)])
        return action

    def button_print_identity_card(self):
        return self.env.ref('school.report_student_student').report_action(self.id)


    def button_print_list_student(self):
        return self.env.ref('school.student_student_school_standard_report').report_action(self.id)

    def get_student_student_data_list(self):
        list_all = []
        # academic_year = self.env['academic.year'].search([('current', '=', True)], limit=1)
        studs = self.env['student.student'].search([('year','=',self.year.id),('school_id','=',self.school_id.id)])
        for st in studs:
            list_all.append({'name':(st.name or ""),
                             'gender': st.gender,
                             'age':st.age,
                             'standard':st.standard_id.name,
                             'street': st.street,
                             })
        return list_all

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