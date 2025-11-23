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

def get_default_img(directory,file_path_name):
    with open(modules.get_module_resource('school', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('school', directory, file_path_name),'r',encoding="utf8")


# from lxml import etree
# added import statement in try-except because when server runs on
# windows operating system issue arise because this library is not in Windows.
try:
    from odoo.tools import image_colorize, image_resize_image_big
except:
    image_colorize = False
    image_resize_image_big = False

import logging
import json

_logger = logging.getLogger(__name__)

class StudentStudent(models.Model):
    ''' Defining a student information '''

    # _inherit = ["res.partner"]
    _name = 'student'
    _description = 'Student Information'
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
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
                else:
                    rec.age = False
            else:
                rec.age = False

    @api.constrains('date_of_birth')
    def check_age(self):
        '''Method to check age should be greater than 5'''
        for rec in self:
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
        # if vals.get('pid', _('New')) == _('New'):
        #     vals['pid'] = self.env['ir.sequence'].next_by_code('student.single') or _('New')
        #     vals['pid'] = vals['pid']+'TS'


        # if vals.get('pid', False):
        #     vals['login'] = vals['pid']
        #     vals['password'] = vals['pid']
        # else:
        #     raise UserError(_('''PID not valid
        #                          so record will not be saved.'''))


        # if vals.get('company_id', False):
        #     company_vals = {'company_ids': [(4, vals.get('company_id'))]}
        #     vals.update(company_vals)
        if vals.get('email'):
            school.emailvalidation(vals.get('email'))
        res = super(StudentStudent, self).create(vals)

        return res


    @api.model
    def _default_image(self):
        '''Method to get default Image'''
        image_path = get_module_resource('hr', 'static/src/img',
                                         'default_image.png')
        # return tools.image_resize_image_big(base64.b64encode(open(image_path,
        #                                                           'rb').read()
        #                                                      ))
        return get_default_img('static/src/image', 'default_image.png')

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    # @api.depends('state')
    def _compute_teacher_user(self):
        for rec in self:
            if rec.state == 'done':
                teacher = self.env.user.has_group("school.group_school_teacher")
                if teacher:
                    rec.teachr_user_grp = True
                else:
                    rec.teachr_user_grp = False
            else:
                rec.teachr_user_grp = False


    name = fields.Char(string=_("Nom "),index=True, tracking=True,)
    family_con_ids = fields.One2many('student.family.contact',
                                     'family_contact_id',
                                     'Family Contact Detail',
                                     states={'done': [('readonly', True)]})
    user_id = fields.Many2one('res.users', 'User ID', ) #ondelete="cascade" required=True, delegate=True
    partner_id = fields.Many2one('res.partner', string=_("Partenaire"),help="") # ondelete="cascade", required=True, delegate=True ,
    student_name = fields.Char('Student Name', tracking=True, ) #related='partner_id.name', store=True, readonly=True
    pid = fields.Char('Student ID', required=True,
                      default=lambda self: _('New'), #Matricule
                      help='Personal IDentification Number')

    student_code = fields.Char('Code élève', tracking=True,)
    contact_phone = fields.Char('N° Téléphone')
    contact_mobile = fields.Char('N° Mobile')
    roll_no = fields.Integer('N° Roll/Table', readonly=True)
    photo = fields.Binary('Photo', ) #default=_default_image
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
    color = fields.Integer(string='Color Index', default=3)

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
                                       'État civil', default="unmarried",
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
    school_id = fields.Many2one('school.school', 'Ecole', tracking=True, default=_default_school_env,
                                states={'done': [('readonly', True)]})
    state = fields.Selection([('draft', 'Brouillon'),
                              ('done', 'Encours'),
                              ('terminate', 'Terminé'),
                              ('exclu', 'Exclu'),
                              ('alumni', 'Ancien')],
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
    active = fields.Boolean(default=True, tracking=True,)
    doc_count = fields.Integer(string=_("Nb Document"), compute="_compute_doc_count", help="")
    diplomes_ids = fields.One2many("hr.employee.diplomes", "student_id", string=_("Diplomes"))

    @api.depends("name","middle","last")
    def _compute_full_name(self):
        for rec in self:
            rec.full_name = (rec.name or "")+" "+(rec.middle or "")+" "+(rec.last or " ")

    
    def set_draft(self):
        for rec in self:
            '''Method to change state to draft'''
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
        for rec in self:
            '''Method to change state to done'''
            rec.state = 'done'


    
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


    def loading_student_old(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            dte_bith = parser.parse("2017-01-01")
            if len(tab_ligne[1].strip()) == 10:
                dte = tab_ligne[1].strip()
                day = dte[0:2]
                month = dte[3:5]
                year = dte[6:10]
                dte = year + "-" + month + "-" + day
                dte_bith = parser.parse(dte)

            stud = self.env['student'].create({'name':tab_ligne[0].strip(),
                                               'stu_name':tab_ligne[0].strip(),
                                               'student_name':tab_ligne[0].strip(),
                                               'date_of_birth':dte_bith,
                                               'place_of_birth':tab_ligne[2].strip(),
                                               'gender':tab_ligne[6].strip(),
                                               'city':tab_ligne[4].strip(),
                                               'country_id': self.env.ref('base.cm').id,
                                               'school_id': 1,
                                               })

            print("XXXXXXXX..........."+tab_ligne[0].strip()+"........"+str(cpt))
            cpt = cpt + 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}



    def loading_student_data(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            partner_sexe = False
            tab_ligne = str(line).split(";")
            stud_name = tab_ligne[0].strip()
            gender = tab_ligne[1].strip()
            stud_class = tab_ligne[2].strip()
            stud_dte_year = tab_ligne[3].strip()
            stud_parent = tab_ligne[4].strip()
            stud_phone = tab_ligne[5].strip()

            if gender == 'M':
                partner_sexe = "male"
            else:
                partner_sexe = "female"

            sur_name = False
            first_name = stud_name
            last_name = False

            if len(stud_phone) != 0:
                stud_phone = "00237"+stud_phone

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

            dte_year = False
            parent = False
            dte_bith = False
            student  = False
            dte = False
            if len(stud_dte_year) != 0 and stud_dte_year != "-":
                dte_year = stud_dte_year
                if len(dte_year) == 10:
                    dte = dte_year
                    day = dte[0:2]
                    month = dte[3:5]
                    year = dte[6:10]
                    dte = year + "-" + month + "-" + day


            print("inta............."+str(stud_name))

            if dte == False:
                dte = '2020-01-01'

            if len(first_name) != 0:
                print("inta..........first_name. .. .." + str(first_name))
                stud_search = self.env['student'].search([('name','=',first_name),
                                                          ('middle','in',[sur_name, last_name]),
                                                          ('last','=',last_name)])
                if not stud_search:
                    print("inta..........stud_search. .. .." + str(stud_search))

                    value = {'name':first_name,
                             'middle': (sur_name or last_name),
                             'last': last_name,
                            'stu_name': stud_name,
                            'student_name': stud_name,
                           'school_id':1,
                           'city': 'Yaoundé',
                           'street': 'Bibong Bidoum',
                           'phone': stud_phone,
                           'country_id': self.env.ref('base.cm').id,
                           'date_of_birth':dte,
                           'place_of_birth': 'Yaoundé',
                           'gender':partner_sexe,
                           'contact_phone': stud_phone,
                           # 'parent_ids':[(4, parent.id)],
                           'maritual_status':'unmarried',
                            'state':'alumni',
                                                       }
                    print("value........"+str(value))
                    student = self.env['student'].create(value)
                    print("inta..........student. .created. .." + str(student))
                    student._compute_full_name()
                    print("stud.....create.."+str(student.full_name))
                    cpt = cpt + 1
                    self.env.cr.commit()
                else:
                    print("stud.....update.." + str(first_name))
                    print("stud.....update...stud_search......" + str(len(stud_search)))

            if len(stud_parent) != 0:
                parent_seach = self.env['school.parent'].search([('name','=',stud_parent)])
                if parent_seach:
                    for p in parent_seach:
                        parent = p
                        print("inta...........parent_seach.." + str(parent_seach))
                        break
                else:
                    if len(stud_parent) != 0:
                        print("inta..........parent_create..." + str(stud_parent))
                        p_name_l = stud_parent.split(' ')
                        email = ""
                        if len(p_name_l) == 1:
                            email = p_name_l[0].lower()
                        if len(p_name_l) == 2:
                            email = p_name_l[1].lower()+'.'+p_name_l[0].lower()
                        if len(p_name_l) == 3:
                            email = p_name_l[2].lower()+'.'+p_name_l[0].lower()

                        if len(p_name_l) == 4:
                            email = p_name_l[3].lower()+'.'+p_name_l[0].lower()

                        parent = self.env['school.parent'].sudo().create({'name':stud_parent,
                                                                   'country_id':self.env.ref('base.cm').id,
                                                                   'street':'Bibong Bidoum',
                                                                   'city':'Yaoundé',
                                                                   'phone': stud_phone,
                                                                          'email':email,
                                                                          'company_id': 2,
                                                                          'student_id':[(4, student.id)]
                                                                   })
                        print("inta..........parent_create. ..  one.." + str(parent))

        file_data_csv.close()
        self.env.cr.commit()
        return {}




class Employee_diplome(models.Model):
    """
    Diplômes of employee
    """

    _inherit = "hr.employee.diplomes"

    student_id = fields.Many2one("student", string=_("Eleve/Etudiant"))
    student_student_id = fields.Many2one("student.student", string=_("Eleve/Etudiant"))

