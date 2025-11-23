# See LICENSE file for full copyright and licensing details.

import time
import base64
from datetime import date
from odoo import models, fields, api, tools, _
from odoo.modules import get_module_resource
from odoo.exceptions import except_orm
from odoo.exceptions import ValidationError
from .import school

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

    # _inherit = ["res.partner"]
    _name = 'student'
    _description = 'Student Information'
    _rec_name = "full_name"
    _order = "full_name"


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
                                   ].next_by_code('student.single') or _('New')
        # if vals.get('pid', False):
        #     vals['login'] = vals['pid']
        #     vals['password'] = vals['pid']
        # else:
        #     raise except_orm(_('Error!'),
        #                      _('''PID not valid
        #                          so record will not be saved.'''))
        if vals.get('company_id', False):
            company_vals = {'company_ids': [(4, vals.get('company_id'))]}
            vals.update(company_vals)
        if vals.get('email'):
            school.emailvalidation(vals.get('email'))
        res = super(StudentStudent, self).create(vals)

        return res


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


    name = fields.Char(string=_("Nom "),index=True)
    family_con_ids = fields.One2many('student.family.contact',
                                     'family_contact_id',
                                     'Family Contact Detail',
                                     states={'done': [('readonly', True)]})
    user_id = fields.Many2one('res.users', 'User ID', ) #ondelete="cascade" required=True, delegate=True
    partner_id = fields.Many2one('res.partner', string=_("Partenaire"),help="") # ondelete="cascade", required=True, delegate=True ,
    student_name = fields.Char('Student Name', ) #related='partner_id.name', store=True, readonly=True
    pid = fields.Char('Student ID', required=True,
                      default=lambda self: _('New'), #Matricule
                      help='Personal IDentification Number')

    student_code = fields.Char('Code élève')
    contact_phone = fields.Char('N° Téléphone')
    contact_mobile = fields.Char('N° Mobile')
    roll_no = fields.Integer('N° Roll/Table', readonly=True)
    photo = fields.Binary('Photo', default=_default_image)
    cast_id = fields.Many2one('student.cast', 'Religion/Caste')
    relation = fields.Many2one('student.relation.master', 'Relation')
    full_name = fields.Char(string=_("Nom complet"), compute="_compute_full_name", store=True)


    street = fields.Char()
    street2 = fields.Char()
    zip = fields.Char(change_default=True)
    city = fields.Char()
    state_id = fields.Many2one("res.country.state", string='State', ondelete='restrict')
    country_id = fields.Many2one('res.country', string='Country', ondelete='restrict')
    email = fields.Char()
    phone = fields.Char()
    mobile = fields.Char()
    website = fields.Char()
    comment = fields.Text(string='Notes')
    image = fields.Binary("Image", attachment=True,
                          help="This field holds the image used as avatar for this contact, limited to 1024x1024px", )
    image_medium = fields.Binary("Medium-sized image", attachment=True,
                                 help="Medium-sized image of this contact. It is automatically " \
                                      "resized as a 128x128px image, with aspect ratio preserved. " \
                                      "Use this field in form views or some kanban views.")
    image_small = fields.Binary("Small-sized image", attachment=True,
                                help="Small-sized image of this contact. It is automatically " \
                                     "resized as a 64x64px image, with aspect ratio preserved. " \
                                     "Use this field anywhere a small image is required.")
    color = fields.Integer(string='Color Index', default=0)

    admission_date = fields.Date('Date Admission',) # default=date.today()
    middle = fields.Char('Deuxième nom', required=False,
                         states={'done': [('readonly', True)]})
    last = fields.Char('Prénom', required=False,
                       states={'done': [('readonly', True)]})
    gender = fields.Selection([('male', 'Masculin'), ('female', 'Feminin')],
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
                                          'previous_school_student_id',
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
                              ('done', 'Encours'),
                              ('terminate', 'Terminé'),
                              ('exclu', 'Exclu'),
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
                                 'Liste des recompenses/prix')
    stu_name = fields.Char('Nom',  ) #related='partner_id.name',readonly=True
    standard_id = fields.Many2one('school.standard', string=_("Classe actuelle"))
    parent_ids = fields.Many2many('school.parent',  string=_('Parent(s)'), states={'done': [('readonly', True)]}) # 'students_parents_rel','student_id','parent_id',
    terminate_reason = fields.Text('Raison exclusion')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    teachr_user_grp = fields.Boolean("Teacher Group",
                                     compute="_compute_teacher_user",
                                     )
    active = fields.Boolean(default=True)

    
    @api.depends("name","middle","last")
    def _compute_full_name(self):
        for rec in self:
            rec.full_name = (rec.name or "")+" "+(rec.middle or "")+" "+(rec.last or " ")

    
    def set_draft(self):
        '''Method to change state to draft'''
        for rec in self:
            rec.state = 'draft'

    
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

    
    def set_open(self):
        '''Method to change state to done'''
        self.state = 'done'


    
    def set_terminate(self):
        for rec in self:
            rec.state = 'terminate'

    
    def set_exclu(self):
        for rec in self:
            rec.state = 'exclu'

    
    def set_removed(self):
        for rec in self:
            rec.state = 'removed'

    
    def cancel_admission(self):
        for rec in self:
            rec.state = 'cancel'

