# See LICENSE file for full copyright and licensing details.

import time
import base64
from datetime import date
from odoo import models, fields, api, tools, modules, _
from odoo.modules import get_module_resource
from odoo.exceptions import *
from odoo.exceptions import ValidationError
from .import school
from dateutil import parser
import json
import qrcode
import base64
from io import BytesIO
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

def get_default_img(directory,file_path_name):
    with open(modules.get_module_resource('school', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())


def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('school', directory, file_path_name),'r',encoding="utf8")



class StudentStudent(models.Model):
    ''' Defining a student information '''
    _name = 'student.student'
    _table = "student_student"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = 'Student Information'
    _order = "name asc"

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, access_rights_uid=None):
        '''Method to get student of parent having group teacher'''
        teacher_group = self.env.user.has_group('school.group_school_teacher')
        parent_grp = self.env.user.has_group('school.group_school_parent')
        login_user = self.env['res.users'].browse(self._uid)
        name = self._context.get('student_id')
        if name and teacher_group and parent_grp:

            parent_login_stud = self.env['school.parent'].search([('partner_id', '=',login_user.partner_id.id)])


            childrens = parent_login_stud.student_id
            args.append(('id', 'in', childrens.ids))
        return super(StudentStudent, self)._search(domain=domain, offset=offset, limit=limit, order=order,  access_rights_uid=access_rights_uid)

    @api.depends('date_of_birth')
    def _compute_student_age(self):
        '''Method to calculate student age'''
        for rec in self:
            current_dt = date.today()
            if rec.date_of_birth:
                start = rec.date_of_birth
                age_calc = ((current_dt - start).days / 365)
                # Age should be greater than 0
                if age_calc > 0.0:
                    rec.age = age_calc
                else:
                    rec.age = False
            else:
                rec.age = False


    @api.constrains('date_of_birth')
    def check_age(self):
        for rec in self:
            '''Method to check age should be greater than 5'''
            current_dt = date.today()
            if rec.date_of_birth:
                start = rec.date_of_birth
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
            raise UserError(_('''PID not valid
                                 so record will not be saved.'''))
        # if vals.get('company_id', False):
        #     company_vals = {'company_ids': [(4, vals.get('company_id'))]}
        #     vals.update(company_vals)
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
        # image_path = get_module_resource('school', 'static/src/img',
        #                                  'default_image.png')
        # return tools.image_resize_image_big(base64.b64encode(open(image_path,
        #                                                           'rb').read()
        #                                                      ))
        return get_default_img('static/image', 'default_image.png')

    @api.depends('state')
    def _compute_teacher_user(self):
        for rec in self:
            if rec.state == 'done':
                teacher = self.env.user.has_group("school.group_school_teacher"
                                                  )
                if teacher:
                    rec.teachr_user_grp = True
                else:
                    rec.teachr_user_grp = False
            else:
                rec.teachr_user_grp = False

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

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False


    family_con_ids = fields.One2many('student.family.contact',
                                     'family_contact_id',
                                     'Détail Contact Famille',
                                     states={'done': [('readonly', True)]})
    user_id = fields.Many2one('res.users', 'ID User', ondelete="cascade",
                              required=True, delegate=True) #delegate=True
    student_name = fields.Char('Nom élève/étudiant', related='user_id.name', tracking=True,
                               store=True, readonly=True)
    pid = fields.Char('ID élève', required=True,
                      default=lambda self: _('New'),
                      help='Personal IDentification Number')
    reg_code = fields.Char('Code Enregistrement',
                           help='Student Registration Code')
    student_id = fields.Many2one("student", string=_("Elève"), tracking=True, help="")
    school_fee_id = fields.Many2one("school.fee", string=_("Modèle de frais"), tracking=True, help="")
    school_fee_ids = fields.Many2many("school.fee", string=_("Frais Scolaire"), tracking=True, required=True, help="")
    school_club_ids = fields.Many2many("school.club", string=_("Activités/Club"), tracking=True, help="")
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

    admission_date = fields.Date('Date Admission', default=date.today(), tracking=True,)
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
    remark = fields.Text('Remarque',)
    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env)
    state = fields.Selection([('draft', 'Brouillon'),
                              ('done', 'Fait'),
                              ('terminate', 'Terminé'),
                              ('cancel', 'Annulé'),
                              ('alumni', 'Ancien'),
                              ('exclu', 'Exclu')],
                             'Status', readonly=True, default="draft", tracking=True,)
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
    active = fields.Boolean(default=True, tracking=True,)
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    cmp_id = fields.Many2one('res.company', 'Société',
                             related='company_id', store=True)
    discount_student_aply = fields.Boolean(string=_("Remise Appliqué"), default=False)
    discount_student_type = fields.Selection([('rate','Remise en Taux'),('amount','Remise en montant')], default='rate', string=_("Type Remise"))
    discount_rate = fields.Float(string=_("Taux Remise"), default=0)
    discount = fields.Float(string=_("Remise"), _compute="_compute_discount", store=True, default=0)

    invoice_ids = fields.One2many("account.move", "student_student_id",  domain=[('move_type','in',['out_invoice','out_refund'])], string=_("Factures"), readonly=True, tracking=True, help="")
    account_payment_ids = fields.One2many("account.payment", "student_student_id", string=_("Admission"), readonly=True, help="")
    invoice_out_count = fields.Integer(string=_("Facture(s)"), compute="_compute_invoice_count", store=True)
    doc_count = fields.Integer(string=_("Nb Document"), compute="_compute_doc_count", help="")
    payment_count = fields.Integer(string=_("Paiments"), compute="_compute_invoice_count", help="")

    diplomes_ids = fields.One2many("hr.employee.diplomes", "student_student_id", string=_("Diplomes"))

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code", attachment=True, store=True)

    _sql_constraints = [
        ('student_student_uniq',
         'UNIQUE (student_id,year)',
         "Cette inscription a déjà été générée !")]

    def generate_qr_code(self):
        # self.get_solde_student()
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        admission_date = ""
        if self.admission_date:
            admission_date = self.admission_date.strftime('%d-%m-%Y')
        parent_chn = ""
        for p in self.parent_ids:
            parent_chn += p.name+"/"

        chn = "Nom Elève : " + (self.name)+ "\n" + \
              "Code Elève : " + self.student_code +"\n" + \
              "Ecole: "+(self.school_id.name or "") + "\n" \
              "Année Academique: "+ self.year.name+ "\n" + \
              "Classe: "+self.standard_id.name+ "\n" +\
              "Sexe : "+(self.gender or "")+ "\n" + \
              "Date Naissance: "+self.date_of_birth.strftime('%d-%m-%Y')+ "\n" + \
              "Date Admission: "+ admission_date + "\n" + \
              "Age: "+str(self.age or "") + "\n" +\
              "Parent Tuteur: "+parent_chn+ "\n"+\
              "#student.student#"+str(self.id)+"\n"


        # "Solde à Date: " + str(self.solde) + self.company_id.currency_id.symbol + "\n" + \

        qr.add_data(chn)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image


    # @api.onchange('standard_id')
    # def onchange__standard_id(self):
    #     fee_lines = None
    #     fee_lines_all = self.env['school.fee'].search([])
    #     l_id = []
    #     fee_lines = fee_lines_all
    #     for f in fee_lines_all:
    #         if self.standard_id.standard_id.id in f.class_register_ids.ids:
    #             l_id.append(f.id)
    #         fee_lines = self.env['school.fee'].search([('id', 'in', l_id)])
    #     return {'domain': {'school_fee_ids': [('id', 'in', fee_lines.ids)]}}



    @api.onchange("standard_id")
    def onchange_standard_id(self):
        for rec in self:
            if rec.standard_id.division_id:
                rec.division_id = rec.standard_id.division_id.id


    @api.onchange("standard_id","school_fee_ids")
    def onchange_school_fee_ids(self):
        fee_lines_all = self.env['school.fee'].search([('id','in',self.school_fee_ids.ids)])
        return {'domain': {'school_fee_id': [('id', 'in', fee_lines_all.ids)]}}

    @api.onchange("student_id")
    def onchange_student_id(self):
        self.middle = self.student_id.middle
        self.name = self.student_id.name
        self.photo = self.student_id.photo
        self.partner_id = self.student_id.partner_id.id
        self.family_con_ids = self.student_id.family_con_ids.ids
        self.student_code = self.student_id.student_code
        self.contact_phone = self.student_id.contact_phone
        self.contact_mobile = self.student_id.contact_mobile
        self.photo = self.student_id.photo
        self.last = self.student_id.last
        self.gender = self.student_id.gender
        self.date_of_birth = self.student_id.date_of_birth
        self.place_of_birth = self.student_id.place_of_birth
        self.mother_tongue = self.student_id.mother_tongue
        self.maritual_status = self.student_id.maritual_status
        self.doctor = self.student_id.doctor
        self.designation = self.student_id.designation
        self.doctor_phone = self.student_id.doctor_phone
        self.blood_group = self.student_id.blood_group
        self.height = self.student_id.height
        self.weight = self.student_id.weight
        self.eye = self.student_id.eye
        self.ear = self.student_id.ear
        self.nose_throat = self.student_id.nose_throat
        self.respiratory = self.student_id.respiratory
        self.cardiovascular = self.student_id.cardiovascular
        self.neurological = self.student_id.neurological
        self.muskoskeletal = self.student_id.muskoskeletal
        self.dermatological = self.student_id.dermatological
        self.blood_pressure = self.student_id.blood_pressure
        self.remark = self.student_id.remark
        self.parent_ids = self.student_id.parent_ids.ids
        self.school_id = self.student_id.school_id.id
        self.stu_name = self.student_id.stu_name
        self.description = self.student_id.description.ids
        self.country_id = self.student_id.country_id.id
        self.street = self.student_id.street
        self.city = self.student_id.city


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
        for rec in self:
            '''Method to change state to draft'''
            rec.state = 'draft'

    
    def set_alumni(self):
        '''Method to change state to alumni'''
        student_user = self.env['res.users']
        for rec in self:
            rec.state = 'alumni'
            rec.standard_id._compute_total_student()
            rec.standard_id = False
            user = student_user.search([('id', '=',
                                         rec.user_id.id)])
            rec.active = False
            if user:
                user.active = False

    
    def set_done(self):
        for rec in self:
            '''Method to change state to done'''
            rec.state = 'done'
            student_user = self.env['res.users']
            if not rec.active:
                rec.active = True
            user = student_user.search([('id', '=',
                                         rec.user_id.id)])
            if user and not user.active:
                user.active = True
    
    def admission_draft(self):
        for rec in self:
            '''Set the state to draft'''
            rec.state = 'draft'
            student_user = self.env['res.users']
            if not rec.active:
                rec.active = True
            user = student_user.search([('id', '=',
                                         rec.user_id.id)])
            if user and not user.active:
                user.active = True



    
    def set_terminate(self):
        for rec in self:
            rec.state = 'terminate'


    
    def set_exclu(self):
        for record in self:
            record.state = 'exclu'
            record.standard_id = False
            student_user = self.env['res.users']
            for rec in record:
                rec.standard_id._compute_total_student()
                user = student_user.search([('id', '=',
                                             rec.user_id.id)])
                rec.active = False
                if user:
                    user.active = False

        if self.student_id:
            self.student_id.state = "exclu"


    
    def cancel_admission(self):
        for rec in self:
            rec.state = 'cancel'


    def name_get(self):
        res = []
        fname = ""
        for rec in self:
            fname = str(rec.name or "") + ' ' + str(rec.middle or "")+ ' '+(rec.last or "")+" - ["+self.year.code+"]"
            res.append((rec.id, fname))
        return res
    
    def admission_done(self):
        '''Method to confirm admission'''
        school_standard_obj = self.env['school.standard']
        ir_sequence = self.env['ir.sequence']
        student_group = self.env.ref('school.group_school_student')
        emp_group = self.env.ref('base.group_user')

        for rec in self:
            if rec.state == 'done':
                return {}

            if not rec.standard_id:
                raise ValidationError(_('''Please select class!'''))
            if rec.standard_id.remaining_seats <= 0:
                raise ValidationError(_('Seats of class %s are full'
                                        ) % rec.standard_id.standard_id.name)
            domain = [('school_id', '=', rec.school_id.id)]
            # Checks the standard if not defined raise error
            if not school_standard_obj.search(domain):
                raise UserError(_('''The standard is not defined in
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

            registation_code = rec.reg_code
            if not rec.reg_code:
                reg_code = ir_sequence.next_by_code('student.registration')
                registation_code = (str(rec.school_id.state_id.name) + str('/') +
                                    str(rec.school_id.city) + str('/') +
                                    str(rec.school_id.code) + str('/') +
                                    str(reg_code))
            stu_code = False
            if not rec.reg_code:
                stu_code = ir_sequence.next_by_code('student.code')

            student_code = rec.student_code
            if not rec.student_id.student_code:
                student_code = (str(rec.school_id.code) + str('/') +
                                str(rec.year.date_start.strftime('%d-%m-%Y')[8:10]+rec.year.date_stop.strftime('%d-%m-%Y')[8:10]) + str('/') +
                                str(stu_code))
            else:
                student_code = rec.student_id.student_code

            rec.write({'state': 'done',
                       'admission_date': time.strftime('%Y-%m-%d'),
                       'student_code': student_code,
                       'reg_code': registation_code})

            rec.student_id.write({'student_code':student_code})

            rec.student_id.standard_id = rec.standard_id.id
            rec.student_id.admission_date = rec.admission_date
            rec.partner_id.write({'name': rec.student_id.full_name})
            #Create fee etudent

            journal_domain = [
                ('type', '=', 'sale'),
                ('company_id', '=', rec.company_id.id),
            ]

            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            for fee in rec.school_fee_ids:
                check_discount = False
                discount = 0
                if rec.school_fee_id and fee.id == rec.school_fee_id.id:
                    if rec.discount_rate != 0:
                        discount = self.discount_rate
                    else:
                        if rec.discount != 0:
                            discount = (rec.discount * 100) / fee.total_fee_amount
                            discount = min(discount, 100)

                for detail in fee.fee_details_ids:

                    invoice = self.env['account.move'].create({'ref': detail.name or '',
                                                     'move_type': 'out_invoice',
                                                     'narration': detail.name,
                                                     'currency_id': rec.company_id.currency_id.id,
                                                     'invoice_user_id': self.env.user.id,
                                                     'partner_id': rec.get_partner(),
                                                     'partner_shipping_id': rec.get_partner(),
                                                     'student_student_id': rec.id,
                                                     'journal_id': default_journal_id.id,
                                                     # company comes from the journal
                                                     'invoice_origin': (rec.pid or rec.reg_code or rec.student_code),
                                                     'invoice_date':  detail.begin_date.strftime('%Y-%m-%d'),
                                                     'invoice_date_due': detail.end_date.strftime('%Y-%m-%d'),
                                                     'company_id': rec.company_id.id,
                                                     'school_id': rec.school_id.id,
                                                     'priority_order_payment': detail.priority_order_payment,
                                                     })
                    # invoice_line = self.env['account.move.line'].create({'product_id': detail.product_id.id,
                    #                                                         'name': detail.name,
                    #                                                         'quantity': 1,
                    #                                                         'price_unit': detail.fee_detail_value,
                    #                                                         'account_id': detail.product_id.categ_id.property_account_income_categ_id.id,
                    #                                                         'invoice_id': invoice.id})
                    invoice.write({'invoice_line_ids': [(0, 0, {'product_id': detail.product_id.id,
                                                                'name': detail.name,
                                                                'quantity': 1,
                                                                'price_unit': detail.fee_detail_value,
                                                                'discount': discount,
                                                                'product_uom_id': detail.product_id.uom_id.id,
                                                                'tax_ids': [],
                                                                'account_id': detail.product_id.categ_id.property_account_income_categ_id.id,
                                                                'move_id': invoice.id})]
                                   })

                    invoice.action_post()
        return True


    def get_partner(self):
        for rec in self:
            if len(rec.parent_ids) != 0:
                for p in rec.parent_ids:
                    return p.partner_id.id
            else:
                return self.user_id.partner_id.id

    def get_parent_name(self):
        chn = ""
        for rec in self:
            for pt in rec.parent_ids:
                chn += pt.name + " / "
            if chn == "":
                chn = rec.user_id.partner_id.name
            return chn


    @api.depends("name","write_date","account_payment_ids","invoice_ids")
    def _compute_invoice_count(self):
        for rec in self:
            payment_costomer = self.env['account.payment'].search(['|',('student_student_id', '=', rec.id),('partner_id', '=', rec.get_partner()), (
            'payment_type', 'in', ['inbound'])])
            invoices_out = self.env['account.move'].search([('student_student_id', '=', rec.id), (
                'move_type', 'in', ['out_invoice', 'out_refund'])])
            rec.invoice_out_count = len(invoices_out)
            rec.payment_count = len(payment_costomer)


    def school_out_invoice_action(self):
        for rec in self:
            invoice = self.env['account.move'].search(
                [('student_student_id', '=', rec.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])

            action_vals = {
                'name': _('Facture'),
                'domain': [('id', 'in', invoice.ids)],
                'context': {'default_student_student_id': self.id,
                            'default_partner_id': self.get_partner(),
                            'default_type': 'out_invoice'},
                'res_model': 'account.move',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(invoice) == 1:
                action_vals.update({'res_id': invoice[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals


    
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
        paiements = self.env['account.payment'].search(
            ['|',('student_student_id', '=', self.id),('partner_id','=',self.get_partner())])

        action_vals = {
            'name': _('Paiement'),
            'domain': [('id', 'in', paiements.ids)],
            'context': {'default_student_student_id':self.id,
                        'default_partner_id':self.get_partner(),
                        'default_payment_type':'inbound',
                        'default_amount':self.solde},
            'res_model': 'account.payment',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(paiements) == 1:
            action_vals.update({'res_id': paiements[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    solde = fields.Float(string=_("Solde"),  compute="_compute_solde_student", store=True)

    @api.depends("write_date")
    def _compute_solde_student(self):
        for rec in self:
            solde = 0
            moves  = self.env['account.move'].search([('student_student_id', '=', rec.id),
                                                        ('move_type', 'in', ['out_invoice', 'out_refund']),
                                                        ('state','in',['posted'])])
            avance = rec.get_payment_student_student()
            for mv in moves:
                solde += mv.amount_total
            rec.solde = solde - avance


    def get_solde_student(self):
        for rec in self:
            solde = 0
            rec.generate_qr_code()
            rec._compute_solde_student()
            moves  = self.env['account.move'].search([('student_student_id', '=', rec.id),
                                                        ('move_type', 'in', ['out_invoice', 'out_refund']),
                                                        ('state','in',['posted'])])
            avance = rec.get_payment_student_student()
            for mv in moves:
                solde += mv.amount_total

            return (solde - avance)



    def button_print_identity_card(self):
        return self.env.ref('school.report_student_student').report_action(self.id)


    def button_print_list_student(self):
        return self.env.ref('school.student_student_school_standard_report').report_action(self.id)

    def get_student_student_data(self,id):
        list_all = []
        # academic_year = self.env['academic.year'].search([('current', '=', True)], limit=1)
        studs = self.env['student.student'].browse(id)
        for st in studs:
            list_all.append({'name':(st.name or ""),
                             'gender': st.gender,
                             'age':st.age,
                             'standard':st.standard_id.name,
                             'street': st.street,
                             'student_code': st.student_code,
                             })
        return list_all

    def get_student_student_data_id_list(self):
        list_all = []
        # academic_year = self.env['academic.year'].search([('current', '=', True)], limit=1)
        studs = self.env['student.student'].search([('year','=',self.year.id),('school_id','=',self.school_id.id)], order="name asc")
        for st in studs:
            list_all.append(st.id)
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

    #test si une chaine de caractère commence par une voyelle
    def _test_debut_chaine_voyelle(self,chaine):
        voyelle = ['a','e','i','o','u','y','à','â','é','è','ê','î','ï','û','A','E','I','O','U','Y']
        if chaine[0] in voyelle:
            return True
        else:
            return False

    def button_print_certificate_student(self):
        self.standard_id.set_name()
        return self.sudo().env.ref('school.student_certificate_scolary').report_action(self.id)


    def get_payment_student_student(self):
        for rec in self:
            list_payment = self.env['account.payment'].search(
                [('student_student_id', '=', rec.id), ('state', 'in', ['posted'])])
            som = 0
            for pay in list_payment:
                if pay.payment_type == 'inbound':
                    som += pay.amount
                if pay.payment_type == 'outbound':
                    som -= pay.amount
            return som


    def get_situation_student_student(self):
        self.get_solde_student()
        list_invoice = self.env['account.move'].search([('student_student_id', '=', self.id),
                                                        ('move_type', 'in', ['out_invoice', 'out_refund']),
                                                        ('state','in',['posted'])])
        list_all = []
        som_signed = 0
        for line in list_invoice:
            som_signed += line.amount_total_signed - line.amount_residual_signed
            list_all.append({'student':line.student_student_id.name,
                             'facture':line.name,
                             'description':line.narration,
                             'total': line.amount_total_signed,
                             'reste': 0,
                             'avance': 0,
                             })

        list_all.append({'student': self.name,
                         'facture': "",
                         'description': "Paiement",
                         'total': 0,
                         'reste': 0,
                         'avance': self.get_payment_student_student(),
                         })
        return list_all


    def button_situation_student_student(self):
        return self.env.ref('school.solde_student_report').report_action(self.id)

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def update_student_code(self):
        studs = self.env['student.student'].search([])
        for rec in studs:
            if rec.student_code:
                stu_code = rec.student_code[len(rec.student_code)-7:len(rec.student_code)]
            else:
                stu_code = "NEW"
            student_code = (str(rec.school_id.code) + str('/') +
                            str(rec.year.date_start.strftime('%d-%m-%Y')[8:10]+rec.year.date_stop.strftime('%d-%m-%Y')[8:10]) + str('/') +
                            str(stu_code))
            rec.write({'student_code':student_code})
            self.env.cr.commit()

    
    def action_solde_student_student_send(self):
        '''
        This function opens a window to compose an email, with the edi sale template message loaded by default
        '''
        self.ensure_one()
        ir_model_data = self.env['ir.model.data']
        try:
            template_id = ir_model_data.get_object_reference('school', 'email_template_solde_student_student')[1]
        except ValueError:
            template_id = False
        try:
            compose_form_id = ir_model_data.get_object_reference('mail', 'email_compose_message_wizard_form')[1]
        except ValueError:
            compose_form_id = False
        ctx = {
            'default_model': 'student.student',
            'default_res_id': self.ids[0],
            'default_use_template': bool(template_id),
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'mark_so_as_sent': True,
            'custom_layout': "mail.mail_notification_paynow",
            'student': self.env.context.get('student', False),
            'force_email': True
        }
        return {
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(compose_form_id, 'form')],
            'view_id': compose_form_id,
            'target': 'new',
            'context': ctx,
        }

    def get_region(self, nom):
        ct = self.env['res.country.state'].search([('name','=',nom)])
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





    def loanding_student_student(self, file_name, id_class_standard, id_frais):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            matricule = tab_ligne[1].strip()
            nom = tab_ligne[2].strip()
            dte_birth = tab_ligne[3].strip()
            place_birth = tab_ligne[4].strip()
            sexe = tab_ligne[5].strip()
            region = tab_ligne[6].strip()
            nationalite = tab_ligne[7].strip()
            diplome = tab_ligne[8].strip()
            diplome_type = tab_ligne[9].strip()
            diplome_mention = tab_ligne[10].strip()
            diplome_place = tab_ligne[11].strip()
            phone = tab_ligne[13].strip()
            observation = tab_ligne[14].strip()

            if sexe == 'F':
                sexe = 'female'
            if sexe == 'M':
                sexe = 'male'
            if len(dte_birth) == 10:
                day_b = dte_birth[0:2]
                month_b = dte_birth[3:5]
                year_b = dte_birth[6:10]
                dte_birth = year_b+"-"+month_b+"-"+day_b

            stud_name = nom
            sur_name = False
            first_name = stud_name
            last_name = False

            if len(stud_name.split(' ')) != 0:
                first_name = stud_name.split(' ')[0]
                name_list = stud_name.split(' ')

                print("len.........stud_name..."+str(name_list))

                if len(name_list) == 2:
                    last_name = stud_name.split(' ')[1]

                if len(name_list) == 3:
                    sur_name = stud_name.split(' ')[1]
                    last_name = stud_name.split(' ')[2]

                if len(name_list) == 4:
                    sur_name = stud_name.split(' ')[1]
                    last_name = stud_name.split(' ')[2]+ " "+stud_name.split(' ')[3]

            student = self.env['student'].search([('pid','=',matricule)])
            student_new = False
            if not student:
                print("Inta................"+str(stud_name))
                student_new = self.env['student'].create({'name':first_name,
                                                         'middle': (sur_name or last_name),
                                                         'last': last_name,
                                                         'stu_name': stud_name,
                                                          'student_name': stud_name,
                                                          'pid': matricule,
                                                          'student_name': nom,
                                                          'student_code':matricule,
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
                                                          'country_id':self.get_country(nationalite),
                                                          'school_id': 1,
                                                          'company_id': 2,
                                                          'diplomes_ids':[(0,0,{'name': (diplome or "") + (diplome_type or ""),
                                                                                'mention':'passable',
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
                                                          'state': 'alumni',
                                                          'state_id': self.get_region(region),
                                                            'school_id': 1,
                                                            'company_id': 2,
                                                          'country_id': self.get_country(nationalite),
                                                          'diplomes_ids': [
                                                              (0, 0, {'name': (diplome or "") + (diplome_type or ""),
                                                                      'mention': 'passable',
                                                                      'lieu_obtention': diplome_place})]
                                                          })

            if student:
                print("Inta......student..student........" + str(student.name))
                stud_stud = self.env['student.student'].search([('student_id', '=', student.id)], limit=1)
                class_standard = self.env['school.standard'].browse(id_class_standard)
                if not stud_stud and class_standard:
                    stud_stud_new = self.env['student.student'].create({'student_id': student.id,
                                                                        'middle': (sur_name or last_name),
                                                                        'last': last_name,
                                                                        'stu_name': stud_name,
                                                                        'student_name': stud_name,
                                                                        'name':student.name,
                                                                        'city': 'GAROUA',
                                                                        'year':1,
                                                                        'standard_id': class_standard.id,
                                                                        'division_id': class_standard.division_id.id,
                                                                        'medium_id': class_standard.medium_id.id,
                                                                        'state': 'draft',
                                                                        'gender': sexe,
                                                                        'date_of_birth': dte_birth,
                                                                        'place_of_birth': place_birth,
                                                                        'school_id': 1,
                                                                        'company_id': 2,
                                                                        'school_fee_id': id_frais,
                                                                        'school_fee_ids': [(4, id_frais)],
                                                                        })
                    stud_stud_new.onchange_student_id()

                    print("Inscription create......."+str(cpt))
                    cpt = cpt + 1

                else:
                    if stud_stud:
                        stud_stud.write({'student_id': student.id,
                                        'middle': (sur_name or last_name),
                                        'last': last_name,
                                        'stu_name': stud_name,
                                        'student_name': stud_name,
                                         'city': 'GAROUA',
                                        'year':1,
                                        'standard_id': class_standard.id,
                                        'division_id': class_standard.division_id.id,
                                        'medium_id': class_standard.medium_id.id,
                                        'state': 'draft',
                                        'gender': sexe,
                                        'date_of_birth': dte_birth,
                                        'place_of_birth': place_birth,
                                         'school_id': 1,
                                         'company_id':2,
                                         'school_fee_id': id_frais,
                                         'school_fee_ids': [(4, id_frais)],
                                        })
                        stud_stud.onchange_student_id()
                        print("Inscription update......." + str(cpt))
                        cpt = cpt + 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}