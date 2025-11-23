# See LICENSE file for full copyright and licensing details.

# import time
import re
import calendar
from datetime import datetime, date, timedelta
from odoo import models, fields, api
from odoo.tools.translate import _
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
from odoo.exceptions import except_orm
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import time
from dateutil import parser
import json
import logging

_logger = logging.getLogger(__name__)

EM = (r"[_a-z0-9-]+(\.[_a-z0-9-]+)*@[a-z0-9-]+(\.[a-z0-9-]+)*(\.[a-z]{2,4})$")


def emailvalidation(email):

    if email:
        EMAIL_REGEX = re.compile(EM)
        if not EMAIL_REGEX.match(email):
            raise ValidationError(_('''Cela ne semble pas être un e-mail valide.
             Veuillez saisir l'e-mail au format correct!'''))
        else:
            return True


class AcademicYear(models.Model):
    ''' Defines an academic year '''
    _name = "academic.year"
    _description = "Academic Year"
    _order = "sequence"

    sequence = fields.Integer('Séquence', required=True,
                              help="Sequence order you want to see this year.")
    name = fields.Char('Nom', required=True, help='Name of academic year')
    code = fields.Char('Code', required=True, help='Code of academic year')
    date_start = fields.Date('Date début', required=True,
                             help='Starting date of academic year')
    date_stop = fields.Date('Date fin', required=True,
                            help='Ending of academic year')
    month_ids = fields.One2many('academic.month', 'year_id', 'Mois',
                                help="related Academic months")
    grade_id = fields.Many2one('grade.master', "Grade")
    current = fields.Boolean('Courante', help="Set Active Current Year")
    description = fields.Text('Description')

    @api.model
    def next_year(self, sequence):
        '''This method assign sequence to years'''
        year_id = self.search([('sequence', '>', sequence)], order='id',
                              limit=1)
        if year_id:
            return year_id.id
        return False

    
    def name_get(self):
        '''Method to display name and code'''
        return [(rec.id, ' [' + rec.code + ']' + rec.name) for rec in self]

    
    def generate_academicmonth(self):
        interval = 1
        month_obj = self.env['academic.month']
        for data in self:
            ds = data.date_start
            while ds < data.date_stop:
                de = ds + relativedelta(months=interval, days=-1)
                if de > data.date_stop:
                    de = data.date_stop
                month_obj.create({
                    'name': ds.strftime('%B'),
                    'code': ds.strftime('%m/%Y'),
                    'date_start': ds.strftime('%Y-%m-%d'),
                    'date_stop': de.strftime('%Y-%m-%d'),
                    'year_id': data.id,
                })
                ds = ds + relativedelta(months=interval)
        return True

    @api.constrains('date_start', 'date_stop')
    def _check_academic_year(self):
        '''Method to check start date should be greater than end date
           also check that dates are not overlapped with existing academic
           year'''
        new_start_date = self.date_start
        new_stop_date = self.date_stop
        delta = new_stop_date - new_start_date
        if delta.days > 365 and not calendar.isleap(new_start_date.year):
            raise ValidationError(_('''Erreur! La durée de l'année académique
                                       est invalide.'''))
        if (self.date_stop and self.date_start and
                self.date_stop < self.date_start):
            raise ValidationError(_('''La date de début de l'année académique '
                                       devrait être inférieur à la date de fin.'''))
        for old_ac in self.search([('id', 'not in', self.ids)]):
            # Check start date should be less than stop date
            if (old_ac.date_start <= self.date_start <= old_ac.date_stop or
                    old_ac.date_start <= self.date_stop <= old_ac.date_stop):
                raise ValidationError(_('''Erreur! Vous ne pouvez pas définir de chevauchement
                                           années académiques.'''))

    @api.constrains('current')
    def check_current_year(self):
        check_year = self.search([('current', '=', True)])
        if len(check_year.ids) >= 2:
            raise ValidationError(_('''Erreur! Vous ne pouvez pas définir deux courants
             année active!'''))


class AcademicMonth(models.Model):
    ''' Defining a month of an academic year '''
    _name = "academic.month"
    _description = "Academic Month"
    _order = "date_start"

    name = fields.Char('Nom', required=True, help='Name of Academic month')
    code = fields.Char('Code', required=True, help='Code of Academic month')
    date_start = fields.Date('Début de la période', required=True,
                             help='Starting of academic month')
    date_stop = fields.Date('Fin de la période', required=True,
                            help='Ending of academic month')
    year_id = fields.Many2one('academic.year', 'Année Académique', required=True,
                              help="Related academic year ")
    description = fields.Text('Description')

    _sql_constraints = [
        ('month_unique', 'unique(date_start, date_stop, year_id)',
         'Le mois académique doit être unique!'),
    ]

    @api.constrains('date_start', 'date_stop')
    def _check_duration(self):
        '''Method to check duration of date'''
        if (self.date_stop and self.date_start and
                self.date_stop < self.date_start):
            raise ValidationError(_(''' La date de fin de période doit être postérieure à la date de début de période.!'''))

    @api.constrains('year_id', 'date_start', 'date_stop')
    def _check_year_limit(self):
        '''Method to check year limit'''
        if self.year_id and self.date_start and self.date_stop:
            if (self.year_id.date_stop < self.date_stop or
                    self.year_id.date_stop < self.date_start or
                    self.year_id.date_start > self.date_start or
                    self.year_id.date_start > self.date_stop):
                raise ValidationError(_('''Invalid Months ! Some months overlap
                                    or the date period is not in the scope
                                    of the academic year!'''))

    @api.constrains('date_start', 'date_stop')
    def check_months(self):
        for old_month in self.search([('id', 'not in', self.ids)]):
            # Check start date should be less than stop date
            if old_month.date_start <= \
                    self.date_start <= old_month.date_stop \
                    or old_month.date_start <= \
                    self.date_stop <= old_month.date_stop:
                    raise ValidationError(_('''Erreur! Vous ne pouvez pas définir
                     mois qui se chevauchent!'''))


class SchoolFaculty(models.Model):
    ''' Defining a Faculty(Science, Lettre, Medecine)'''
    _name = "standard.faculty"
    _description = "Standard Faculty"
    _order = "sequence"

    sequence = fields.Integer('Séquence', required=True)
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    description = fields.Text('Description')

class StandardMedium(models.Model):
    ''' Defining a medium(ENGLISH, HINDI, GUJARATI) related to standard cylce/departement'''
    _name = "standard.medium"
    _description = "Standard Medium"
    _order = "sequence"

    sequence = fields.Integer('Séquence', required=True)
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    description = fields.Text('Description')


class StandardDivision(models.Model):
    ''' Defining a division(A, B, C) related to standard division par niveau des classe genre 6eme 1, 2 , 4eme All1 '''
    _name = "standard.division"
    _description = "Standard Division"
    _order = "sequence"

    sequence = fields.Integer('Séquence', required=True)
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    description = fields.Text('Description')


class StandardStandard(models.Model):
    ''' Defining Standard Information classe standard gérer par l'ecole '''
    _name = 'standard.standard'
    _description = 'Standard Information'
    _order = "sequence"

    sequence = fields.Integer('Séquence', required=True)
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    description = fields.Text('Description')
    faculty_id = fields.Many2one("standard.faculty", string=_("Faculté"), help="")

    @api.model
    def next_standard(self, sequence):
        '''This method check sequence of standard'''
        stand_ids = self.search([('sequence', '>', sequence)], order='id',
                                limit=1)
        if stand_ids:
            return stand_ids.id
        return False


class SchoolStandard(models.Model):
    ''' Defining a standard related to school / classe normal sur une année scolaire '''
    _name = 'school.standard'
    _description = 'School Standards'
    _rec_name = "standard_id"

    @api.depends('standard_id', 'school_id', 'division_id', 'medium_id',
                 'school_id')
    def _compute_student(self):
        '''Compute student of done state'''
        student_obj = self.env['student.student']
        for rec in self:
            rec.student_ids = student_obj.\
                search([('standard_id', '=', rec.id),
                        ('school_id', '=', rec.school_id.id),
                        ('division_id', '=', rec.division_id.id),
                        ('medium_id', '=', rec.medium_id.id),
                        ('state', '=', 'done')])

    @api.onchange('standard_id', 'division_id')
    def onchange_combine(self):
        self.name = str(self.standard_id.name
                        ) + '-' + str(self.division_id.name)
        self.faculty_id = self.standard_id.faculty_id.id

    @api.depends('subject_ids')
    def _compute_subject(self):
        '''Method to compute subjects'''
        for rec in self:
            rec.total_no_subjects = len(rec.subject_ids)

    @api.depends('student_ids')
    def _compute_total_student(self):
        for rec in self:
            rec.total_students = len(rec.student_ids)

    @api.depends("capacity", "total_students")
    def _compute_remain_seats(self):
        for rec in self:
            rec.remaining_seats = rec.capacity - rec.total_students

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    school_id = fields.Many2one('school.school', 'Ecole', required=True)
    standard_id = fields.Many2one('standard.standard', 'Classe Standard',
                                  required=True)
    division_id = fields.Many2one('standard.division', 'Division',
                                  required=True)
    medium_id = fields.Many2one('standard.medium', 'Cycle/Départment', required=True)
    subject_ids = fields.Many2many('subject.subject', 'subject_standards_rel','subject_id', 'standard_id', 'Matières')
    subject_standard_ids = fields.Many2many('subject.standard', 'subject_standards_standards_rel','subject_id', 'subject_standard_id', 'Matières Année')
    user_id = fields.Many2one('school.teacher', 'Professeur Principal')
    student_ids = fields.One2many('student.student', 'standard_id','Étudiant en classe',
                                  compute='_compute_student', store=True
                                  )
    faculty_id = fields.Many2one("standard.faculty", string=_("Faculté"), help="")
    color = fields.Integer('Color Index')
    cmp_id = fields.Many2one('res.company', 'Société',
                             related='school_id.company_id', store=True)
    syllabus_ids = fields.One2many('subject.syllabus', 'standard_id',
                                   'Programme')
    total_no_subjects = fields.Integer('Nombre total de matières',
                                       compute="_compute_subject")
    name = fields.Char('Nom')
    capacity = fields.Integer("Nombre total de sièges", default=50)
    total_students = fields.Integer("Total élève/étudiant",
                                    compute="_compute_total_student",
                                    store=True)
    remaining_seats = fields.Integer("Places libres",
                                     compute="_compute_remain_seats",
                                     store=True)
    class_room_id = fields.Many2one('class.room', 'Numéro de Salle')

    academic_year_id = fields.Many2one("academic.year",string=_("Année Académique"), default=_default_acedemic_year, help="")


    @api.constrains('standard_id', 'division_id')
    def check_standard_unique(self):
        standard_search = self.env['school.standard'
                                   ].search([('standard_id', '=',
                                              self.standard_id.id),
                                             ('division_id', '=',
                                              self.division_id.id),
                                             ('school_id', '=',
                                              self.school_id.id),
                                             ('id', 'not in', self.ids)])
        if standard_search:
            raise ValidationError(_('''La division et la classe standard doivent être uniques!'''
                                    ))

    
    def unlink(self):
        for rec in self:
            if rec.student_ids or rec.subject_ids or rec.syllabus_ids:
                raise ValidationError(_('''Vous ne pouvez pas supprimer cette norme
                 parce qu'il a une référence avec l'étudiant ou la matière ou
                 programme!'''))
        return super(SchoolStandard, self).unlink()

    @api.constrains('capacity')
    def check_seats(self):
        if self.capacity <= 0:
            raise ValidationError(_('''Le nombre total de sièges doit être supérieur à 0!'''))

    
    def name_get(self):
        '''Method to display standard and division'''
        return [(rec.id, rec.standard_id.name + '[' + rec.division_id.name +
                 ']') for rec in self]

    def button_print_list_student(self):
        self._compute_student()
        return self.env.ref('school.student_school_standard_report').report_action(self.id)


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

class SchoolSchool(models.Model):
    ''' Defining School Information '''
    _name = 'school.school'
    _description = 'School Information'
    _rec_name = "com_name"

    @api.model
    def _lang_get(self):
        '''Method to get language'''
        languages = self.env['res.lang'].search([])
        return [(language.code, language.name) for language in languages]

    company_id = fields.Many2one('res.company', 'Société',
                                 ondelete="cascade",
                                 required=True,
                                 delegate=True)
    com_name = fields.Char('Nom école', related='company_id.name',
                           store=True)
    code = fields.Char('Code', required=True)
    standards = fields.One2many('school.standard', 'school_id',
                                'Classe Standards')
    lang = fields.Selection(_lang_get, 'Language',
                            help='''If the selected language is loaded in the
                                system, all documents related to this partner
                                will be printed in this language.
                                If not, it will be English.''')
    motto = fields.Char(string=_("Devise"), help="")
    supervising_ministry = fields.Char(string=_("Ministère de tutel"))
    regional_delegation = fields.Char(string=_("Délégation régional"))
    department_delegation = fields.Char(string=_("Délégation Departemental"))
    school_type = fields.Selection([('primary','Primaire'),
                                    ('secondary','Secondaire'),
                                    ('superior','Supérieure')], string=_("Type Ecole"))

    @api.model
    def create(self, vals):
        res = super(SchoolSchool, self).create(vals)
        main_company = self.env.ref('base.main_company')
        res.company_id.parent_id = main_company.id
        return res


class SubjectSubject(models.Model):
    '''Defining a subject '''
    _name = "subject.subject"
    _description = "Subjects"

    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    maximum_marks = fields.Integer("Notes maximales")
    minimum_marks = fields.Integer("Notes minimales")
    weightage = fields.Float("pondération de la matière (coef)")
    teacher_ids = fields.Many2many('school.teacher', 'subject_teacher_rel',
                                   'subject_id', 'teacher_id', 'Professeur')
    standard_ids = fields.Many2many('standard.standard',
                                    string='Classes Standards')
    standard_id = fields.Many2one('standard.standard', 'Classe Standard')
    is_practical = fields.Boolean('Est pratique',
                                  help='Check this if subject is practical.')
    elective_id = fields.Many2one('subject.elective')
    student_ids = fields.Many2many('student.student',
                                   'elective_subject_student_rel',
                                   'subject_id', 'student_id', 'Elève')

class SubjectStandard(models.Model):
    '''Defining a subject standard '''

    _name = "subject.standard"
    _description = "Subjects Standard"
    _rec_name = "complete_name"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    name = fields.Char('Nom', required=True)
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,help="")
    complete_name = fields.Char('Nom', compute="_compute_complete_name", store=True)
    code = fields.Char('Code', required=True)
    maximum_marks = fields.Integer("Notes maximales")
    minimum_marks = fields.Integer("Notes minimales")
    weightage = fields.Float("pondération de la matière (coef)", default=1)
    teacher_ids = fields.Many2many('school.teacher', 'subject_standard_teacher_rel',
                                   'subject_id', 'teacher_id', 'Professeur')
    teacher_id = fields.Many2one('school.teacher', 'Professeur actif')
    subject_id = fields.Many2one('subject.subject', 'Matière Concerné')
    standard_id = fields.Many2one('standard.standard', 'Classe')
    school_id = fields.Many2one('school.school', 'Ecole')

    company_id = fields.Many2one('res.company', 'Société',
                             related='school_id.company_id', store=True)
    is_practical = fields.Boolean('Est pratique', help='Check this if subject is practical.')
    elective_id = fields.Many2one('subject.elective')
    student_ids = fields.Many2many('student.student',
                                   'elective_subject_standard_student_rel',
                                   'subject_id', 'student_id', 'Elève')
    section = fields.Selection([('group_1','Groupe 1 / Scientifique'),
                                ('group_2','Groupe 2/Litteraire'),
                                ('group_3','Groupe 3/ Autre')], string=_("Groupe/Section"), help="" )

    section_primary = fields.Selection([('group_1','Groupe 1 / Connaissance du français I'),
                                ('group_2','Groupe 2 / Connaissance du français II'),
                                ('group_3','Groupe 3 / Mathematiques '),
                                ('group_4','Groupe 4 / Science Et Technologies '),
                                ('group_5','Groupe 5 / Science Humaines et sociales '),
                                ('group_6','Groupe 6 / Deuxieme Langue '),
                                ('group_7','Groupe 7 / Activités Pratique '),
                                        ], string=_("Groupe/Section primaire"), help="" )


    @api.depends("name")
    def _compute_complete_name(self):
        for rec in self:
            rec.complete_name = rec.name+"["+rec.standard_id.name+"]"

    _sql_constraints = [
        ('subject_unique', 'unique(standard_id,subject_id,academic_year_id)',
         'La matière année doit être unique par année academique, par classe par matière!')
    ]


    @api.onchange("subject_id")
    def onchange_subject_id(self):
        self.name = self.subject_id.name
        self.code = self.subject_id.code


class SubjectSyllabus(models.Model):
    '''Defining a  syllabus'''
    _name = "subject.syllabus"
    _description = "Syllabus"
    _rec_name = "subject_id"

    standard_id = fields.Many2one('school.standard', 'Classe Standard')
    subject_id = fields.Many2one('subject.subject', 'Matière')
    syllabus_doc = fields.Binary("Doc Programme",
                                 help="Attach syllabus related to Subject")


class SubjectElective(models.Model):
    ''' Defining Subject Elective '''
    _name = 'subject.elective'
    _description = "Elective Subject"

    name = fields.Char("Nom")
    subject_ids = fields.One2many('subject.subject', 'elective_id',
                                  'Matières optionnelles')


class MotherTongue(models.Model):
    _name = 'mother.toungue'
    _description = "Mother Toungue"

    name = fields.Char("Langue Maternelle")


class StudentAward(models.Model):
    _name = 'student.award'
    _description = "Student Awards"

    award_list_id = fields.Many2one('student.student', 'Elève')
    name = fields.Char('Nom du prix/distinction')
    description = fields.Char('Description')


class AttendanceType(models.Model):
    _name = "attendance.type"
    _description = "School Type"

    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)


class StudentDocument(models.Model):
    _name = 'student.document'
    _description = "Student Document"
    _rec_name = "doc_type"

    doc_id = fields.Many2one('student.student', 'Elève')
    file_no = fields.Char('File No', readonly="1", default=lambda obj:
                          obj.env['ir.sequence'].
                          next_by_code('student.document'))
    submited_date = fields.Date('Date proposée')
    doc_type = fields.Many2one('document.type', 'Type Document', required=True)
    file_name = fields.Char('Nom de fichier',)
    return_date = fields.Date('Date de retour')
    new_datas = fields.Binary('Pièces jointes')


class DocumentType(models.Model):
    ''' Defining a Document Type(SSC,Leaving)'''
    _name = "document.type"
    _description = "Document Type"
    _rec_name = "doc_type"
    _order = "seq_no"

    seq_no = fields.Char('Séquence', readonly=True,
                         default=lambda self: _('New'))
    doc_type = fields.Char('Type Document', required=True)

    @api.model
    def create(self, vals):
        if vals.get('seq_no', _('New')) == _('New'):
            vals['seq_no'] = self.env['ir.sequence'
                                      ].next_by_code('document.type'
                                                     ) or _('New')
        return super(DocumentType, self).create(vals)


class StudentDescription(models.Model):
    ''' Defining a Student Description'''
    _name = 'student.description'
    _description = "Student Description"

    des_id = fields.Many2one('student.student', 'Ref. Elève')
    name = fields.Char('Nom')
    description = fields.Char('Description')


class StudentDescipline(models.Model):
    _name = 'student.descipline'
    _description = "Student Discipline"

    student_id = fields.Many2one('student.student', 'Elève')
    teacher_id = fields.Many2one('school.teacher', 'Professeur')
    date = fields.Date('Date')
    class_id = fields.Many2one('standard.standard', 'Classe')
    note = fields.Text('Note')
    action_taken = fields.Text('Action prise')


class StudentHistory(models.Model):
    _name = "student.history"
    _description = "Student History"

    student_id = fields.Many2one('student.student', 'Elève/étudiant')
    academice_year_id = fields.Many2one('academic.year', 'Année Académique',
                                        )
    standard_id = fields.Many2one('school.standard', 'Classe Standard')
    percentage = fields.Float("Pourcentage", readonly=True)
    result = fields.Char('Resultat', readonly=True)


class StudentCertificate(models.Model):
    _name = "student.certificate"
    _description = "Student Certificate"

    student_id = fields.Many2one('student.student', 'Elève')
    description = fields.Char('Description')
    certi = fields.Binary('Certificat', required=True)


class StudentReference(models.Model):
    ''' Defining a student reference information '''
    _name = "student.reference"
    _description = "Student Reference"

    reference_id = fields.Many2one('student.student', 'Elève')
    name = fields.Char('Nom', required=True)
    middle = fields.Char('Deuxième nom', required=True)
    last = fields.Char('Prénom', required=True)
    designation = fields.Char('Désignation', required=True)
    phone = fields.Char('Téléphone', required=True)
    gender = fields.Selection([('male', 'Male'), ('female', 'Female')],
                              'Genre')


class StudentPreviousSchool(models.Model):
    ''' Defining a student previous school information '''
    _name = "student.previous.school"
    _description = "Student Previous School"

    previous_school_id = fields.Many2one('student.student', 'Elève')
    previous_school_student_id = fields.Many2one('student', 'Elève')
    name = fields.Char('Nom', required=True)
    registration_no = fields.Char("N ° d'enregistrement", required=True)
    admission_date = fields.Date('Date Admission')
    exit_date = fields.Date('Date de sortie')
    course_id = fields.Many2one('standard.standard', 'Cours', required=False)
    add_sub = fields.One2many('academic.subject', 'add_sub_id', 'Ajouter des matières')

    @api.constrains('admission_date', 'exit_date')
    def check_date(self):
        curr_dt = date.today()
        if self.admission_date >= curr_dt or self.exit_date >= curr_dt:
            raise ValidationError(_('''Votre date d'admission et date de sortie
             devrait être inférieure à la date actuelle dans les détails de l'école précédente!'''))
        if self.admission_date > self.exit_date:
            raise ValidationError(_(''' La date d'admission doit être inférieure à
             date de sortie à l'école précédente!'''))


class AcademicSubject(models.Model):
    ''' Defining a student previous school information '''
    _name = "academic.subject"
    _description = "Student Previous School"

    add_sub_id = fields.Many2one('student.previous.school', 'Ajouter des sujets/Matières',
                                 invisible=True)
    name = fields.Char('Nom', required=True)
    maximum_marks = fields.Integer("Note Maximale")
    minimum_marks = fields.Integer("Note Minimale")


class StudentFamilyContact(models.Model):
    ''' Defining a student emergency contact information '''
    _name = "student.family.contact"
    _description = "Student Family Contact"

    @api.depends('relation', 'stu_name')
    def _compute_get_name(self):
        for rec in self:
            if rec.stu_name:
                rec.relative_name = rec.stu_name.name
            else:
                rec.relative_name = rec.name

    family_contact_id = fields.Many2one('student.student', 'Réf élève.')
    rel_name = fields.Selection([('exist', 'Link to Existing Student'),
                                 ('new', 'Create New Relative Name')],
                                'Élève lié', help="Select Name",
                                required=True)
    user_id = fields.Many2one('res.users', 'User ID', ondelete="cascade")
    stu_name = fields.Many2one('student.student', 'Élève existant',
                               help="Select Student From Existing List")
    name = fields.Char('Nom relatif')
    relation = fields.Many2one('student.relation.master', 'Relation',
                               required=True)
    phone = fields.Char('Téléphone', required=True)
    email = fields.Char('E-Mail')
    relative_name = fields.Char(compute='_compute_get_name', string='Nom')


class StudentRelationMaster(models.Model):
    ''' Student Relation Information '''
    _name = "student.relation.master"
    _description = "Student Relation Master"

    name = fields.Char('Nom', required=True, help="Enter Relation name")
    seq_no = fields.Integer('Séquence')


class GradeMaster(models.Model):
    _name = 'grade.master'
    _description = "Grade Master"

    name = fields.Char('Grade', required=True)
    grade_ids = fields.One2many('grade.line', 'grade_id', 'Lignes de grade')


class GradeLine(models.Model):
    _name = 'grade.line'
    _description = "Grades"
    _rec_name = 'grade'

    from_mark = fields.Float('Note de', required=True,
                               help='The grade will starts from this marks.')
    to_mark = fields.Float('Note à', required=True,
                             help='The grade will ends to this marks.')
    grade = fields.Char('Grade', required=True, help="Grade")
    sequence = fields.Integer('Sequence', help="Sequence order of the grade.")
    fail = fields.Boolean('Fail', help='If fail field is set to True,\
                                  it will allow you to set the grade as fail.')
    grade_id = fields.Many2one("grade.master", 'Grade Ref.')
    name = fields.Char('Nom')


class StudentNews(models.Model):
    _name = 'student.news'
    _description = 'Student News'
    _rec_name = 'subject'
    _order = 'date asc'

    subject = fields.Char('Matière', required=True,
                          help='Subject of the news.')
    description = fields.Text('Description', help="Description")
    date = fields.Datetime("Date d'expiration", help='Expiry date of the news.')
    user_ids = fields.Many2many('res.users', 'user_news_rel', 'id', 'user_ids',
                                'User News',
                                help='Name to whom this news is related.')
    color = fields.Integer('Color Index', default=0)

    @api.constrains("date")
    def checknews_dates(self):
        new_date = datetime.now()
        if self.date < new_date:
            raise ValidationError(_('''Configure expiry date greater than
            current date!'''))

    
    def news_update(self):
        '''Method to send email to student for news update'''
        emp_obj = self.env['hr.employee']
        obj_mail_server = self.env['ir.mail_server']
        user = self.env['res.users'].browse(self._context.get('uid'))
        # Check if out going mail configured
        mail_server_ids = obj_mail_server.search([])
        if not mail_server_ids:
            raise except_orm(_('Mail Error'),
                             _('''Aucun serveur de messagerie sortant
                                spécifié!'''))
        mail_server_record = mail_server_ids[0]
        email_list = []
        # Check email is defined in student
        for news in self:
            if news.user_ids and news.date:
                email_list = [news_user.email for news_user in news.user_ids
                              if news_user.email]
                if not email_list:
                    raise except_orm(_("Configuration de l'e-mail de l'utilisateur!"),
                                     _("E-mail non trouvé chez les utilisateurs!"))
            # Check email is defined in user created from employee
            else:
                for employee in emp_obj.search([]):
                    if employee.work_email:
                        email_list.append(employee.work_email)
                    elif employee.user_id and employee.user_id.email:
                        email_list.append(employee.user_id.email)
                if not email_list:
                    raise except_orm(_("Configuration des e-mails!"),
                                     _("Email non défini!"))
            news_date = news.date
            # Add company name while sending email
            company = user.company_id.name or ''
            body = """Hi,<br/><br/>
                    Ceci est une mise à jour de <b> %s </b> publiée sur %s <br/>
                    <br/> %s <br/><br/>
                    Thank you.""" % (company,
                                     news_date.strftime('%d-%m-%Y %H:%M:%S'),
                                     news.description or '')
            smtp_user = mail_server_record.smtp_user or False
            # Check if mail of outgoing server configured
            if not smtp_user:
                raise except_orm(_('Email Configuration '),
                                 _("Veuillez configurer le serveur de courrier sortant!"))
            notification = 'Notification for news update.'
            # Configure email
            message = obj_mail_server.build_email(email_from=smtp_user,
                                                  email_to=email_list,
                                                  subject=notification,
                                                  body=body,
                                                  body_alternative=body,
                                                  reply_to=smtp_user,
                                                  subtype='html')
            # Send Email configured above with help of send mail method
            obj_mail_server.send_email(message=message,
                                       mail_server_id=mail_server_ids[0].id)
        return True


class StudentReminder(models.Model):
    _name = 'student.reminder'
    _description = "Student Reminder"

    @api.model
    def check_user(self):
        '''Method to get default value of logged in Student'''
        return self.env['student.student'].search([('user_id', '=',
                                                    self._uid)]).id

    stu_id = fields.Many2one('student.student', 'Nom élève', required=True,
                             default=check_user)
    name = fields.Char('Titre')
    date = fields.Date('Date')
    description = fields.Text('Description')
    color = fields.Integer('Color Index', default=0)


class StudentCast(models.Model):
    _name = "student.cast"
    _description = "Student Cast"

    name = fields.Char("Nom", required=True)


class ClassRoom(models.Model):
    _name = "class.room"
    _description = "Class Room"

    name = fields.Char("Nom")
    number = fields.Char("Numéro salle")


class Report(models.Model):
    _inherit = "ir.actions.report"

    
    def render_template(self, template, values=None):
        student_id = self.env['student.student'].\
            browse(self._context.get('student_id', False))
        if student_id and student_id.state == 'draft':
            raise ValidationError(_('''Vous ne pouvez pas imprimer de rapport pour
                 étudiant dans un état non confirmé!'''))
        return super(Report, self).render_template(template, values)
