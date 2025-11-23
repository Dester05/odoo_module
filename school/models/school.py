# See LICENSE file for full copyright and licensing details.

# import time
import re
import calendar
from datetime import datetime, date, timedelta
from odoo import models, fields, api, modules, _
from odoo.tools.translate import _
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
from odoo.exceptions import *
from odoo.exceptions import *
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import time
from dateutil import parser
import json
import logging

_logger = logging.getLogger(__name__)

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('school', directory, file_path_name),'r',encoding="utf8")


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
    name = fields.Char('Nom', required=True, help='Name of academic year', translate=True,)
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
        for rec in self:
            '''Method to check start date should be greater than end date
               also check that dates are not overlapped with existing academic
               year'''
            new_start_date = rec.date_start
            new_stop_date = rec.date_stop
            delta = new_stop_date - new_start_date
            if delta.days > 365 and not calendar.isleap(new_start_date.year):
                raise ValidationError(_('''Erreur! La durée de l'année académique
                                           est invalide.'''))
            if (rec.date_stop and rec.date_start and
                    rec.date_stop < rec.date_start):
                raise ValidationError(_('''La date de début de l'année académique '
                                           devrait être inférieur à la date de fin.'''))
            for old_ac in rec.search([('id', 'not in', rec.ids)]):
                # Check start date should be less than stop date
                if (old_ac.date_start <= rec.date_start <= old_ac.date_stop or
                        old_ac.date_start <= rec.date_stop <= old_ac.date_stop):
                    raise ValidationError(_('''Erreur! Vous ne pouvez pas définir de chevauchement
                                               années académiques.'''))

    @api.constrains('current')
    def check_current_year(self):
        for rec in self:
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
        for rec in self:
            '''Method to check duration of date'''
            if (rec.date_stop and rec.date_start and
                    rec.date_stop < rec.date_start):
                raise ValidationError(_(''' La date de fin de période doit être postérieure à la date de début de période.!'''))

    @api.constrains('year_id', 'date_start', 'date_stop')
    def _check_year_limit(self):
        for rec in self:
            '''Method to check year limit'''
            if rec.year_id and rec.date_start and rec.date_stop:
                if (rec.year_id.date_stop < rec.date_stop or
                        rec.year_id.date_stop < rec.date_start or
                        rec.year_id.date_start > rec.date_start or
                        rec.year_id.date_start > rec.date_stop):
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
    _order = "academic_year_id desc"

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
            rec.set_name()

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
            som = 0
            for line in rec.student_ids:
                som = 0
                if line.state in ['open']:
                    som += 1
            rec.total_students = som

    @api.depends("capacity", "total_students")
    def _compute_remain_seats(self):
        for rec in self:
            rec.remaining_seats = rec.capacity - rec.total_students

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    school_id = fields.Many2one('school.school', 'Ecole', required=True, default=_default_school_env,)
    standard_id = fields.Many2one('standard.standard', 'Classe Standard',
                                  required=True)
    school_sigle = fields.Char(string=_("Code Ecole"), related="school_id.code")
    standard_code = fields.Char(string=_("Code Classe"), related="standard_id.code")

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
    active = fields.Boolean(default=True)

    def set_name(self):
        for rec in self:
            rec.name = str(rec.standard_id.name
                            ) + '-' + str(rec.division_id.name)


    def name_get(self):
        res = []
        fname = ""
        for rec in self:
            fname = str(rec.standard_id.name) + '-' + str(rec.division_id.name)
            res.append((rec.id, fname))
        return res

    def duplicate_standard(self):
        for rec in self:
            academic_year = self.env['academic.year'].search([('current', '=', True)])
            standard_new = self.env['school.standard'].create({'name': rec.name+" (copy)",
                                                               'school_id': rec.school_id.id,
                                                               'standard_id': rec.standard_id.id,
                                                               'division_id': rec.division_id.id,
                                                               'medium_id': rec.medium_id.id,
                                                               'subject_ids': [(6, 0, rec.subject_ids.ids)],
                                                               'subject_standard_ids': [(6, 0, rec.subject_standard_ids.ids)],
                                                               'user_id': rec.user_id.id,
                                                               'student_ids': [(6, 0, rec.student_ids.ids)],
                                                               'faculty_id': rec.faculty_id.id,
                                                               'color': rec.color,
                                                               'cmp_id': rec.cmp_id.id,
                                                               'syllabus_ids': [(6, 0, rec.syllabus_ids.ids)],
                                                               'total_no_subjects': rec.total_no_subjects,
                                                               'remaining_seats': rec.remaining_seats,
                                                               'class_room_id': rec.class_room_id.id,
                                                               'academic_year_id': academic_year.id})
            action_vals = {
                'name': _('Classe Année'),
                'domain': [('id', 'in', standard_new.ids)],
                'res_model': 'school.standard',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(standard_new) == 1:
                action_vals.update({'res_id': standard_new[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        return {}


    @api.constrains('standard_id', 'division_id')
    def check_standard_unique(self):
        for rec in self:
            standard_search = self.env['school.standard'
                                       ].search([('standard_id', '=',rec.standard_id.id),
                                                 ('division_id', '=',rec.division_id.id),
                                                 ('school_id', '=',rec.school_id.id),
                                                 ('academic_year_id', '=',rec.academic_year_id.id),
                                                 ('id', 'not in', rec.ids)])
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
        for rec in self:
            if rec.capacity <= 0:
                raise ValidationError(_('''Le nombre total de sièges doit être supérieur à 0!'''))

    
    def name_get(self):
        '''Method to display standard and division'''
        return [(rec.id, rec.standard_id.name + '[' + rec.division_id.name +
                 ']') for rec in self]

    def button_print_list_student(self):
        self.sudo()._compute_total_student()
        self.sudo()._compute_subject()
        return self.sudo().env.ref('school.student_school_standard_report').report_action(self.id)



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
    supervising_ministry = fields.Char(string=_("Ministère de tutel"), translate=True)
    regional_delegation = fields.Char(string=_("Délégation régional"),translate=True)
    department_delegation = fields.Char(string=_("Délégation Departemental"),translate=True)
    school_type = fields.Selection([('primary','Primaire'),
                                    ('secondary','Secondaire'),
                                    ('superior','Supérieure')], string=_("Type Ecole"))
    passing_average = fields.Float(string=_("Moyenne de passage"), default=10)
    honor_average = fields.Float(string=_("Moyenne Tableau d'honneur"), default=12)
    encouragement_average = fields.Float(string=_("Moyenne d'encouragement"), default=13)
    congratulations_average = fields.Float(string=_("Moyenne Felicitation "), default=13)
    hourly_cost = fields.Float(string=_("Coût Horaire Enseignant"), )


    # @api.model
    # def create(self, vals):
    #     res = super(SchoolSchool, self).create(vals)
    #     main_company = self.env.ref('base.main_company')
    #     res.company_id.parent_id = main_company.id
    #     return res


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

class SubjectStandardGroup(models.Model):

    _name = "subject.standard.grouping"
    _description = "Groupage de matiere année"
    _order = "sequence asc"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    maximum_marks = fields.Integer("Notes maximales")
    minimum_marks = fields.Integer("Notes minimales")
    weightage = fields.Float("pondération de la matière (coef)")
    teacher_ids = fields.Many2many('school.teacher', 'subject_standard_teacher_grouping_rel',
                                   'subject_id', 'teacher_id', 'Professeur')
    teacher_standard_ids = fields.One2many("school.teacher.standard", "subject_standard_grouping_id",
                                           string=_("Professeur Matière"))
    teacher_id = fields.Many2one('school.teacher', 'Professeur actif')
    subject_ids = fields.Many2many('subject.standard', string=_('Matières Concernés'))
    student_ids = fields.Many2many('student.student',
                                   'elective_subject_standard_student_group_rel',
                                   'subject_id', 'student_id', 'Elève')
    standard_id = fields.Many2one('school.standard', 'Classe année')
    section = fields.Selection([('group_1', _('Matières Scientifique')),
                                ('group_2', _('Matières Litteraire')),
                                ('group_3', _('Matières complémentaires')),
                                ('group_4', _("Matières de l'enseignement général")),
                                ('group_5', _("Matières de l'enseignement technique et théorique")),
                                ('group_6', _("Matières de l'enseignement professionnel")),
                                ('group_7', _("Matières de l'enseignement complémentaire")),
                                ], string=_("Groupe/Section"), translate=True, help="")

    section_primary = fields.Selection(
        [('group_1', _('COMMUNIQUER EN ANGLAIS, EN FRANÇAIS ET DANS UNE LANGUE NATIONALE')),
         ('group_2', _('UTILISER DES NOTIONS DE BASE EN MATHÉMATIQUES, EN SCIENCES ET EN TECHNOLOGIE')),
         ('group_3', _('METTRE EN PRATIQUE LES VALEURS SOCIALES ET CITOYENNES')),
         ('group_4', _("FAIRE PREUVE D'AUTONOMIE, D'INITIATIVE, DE CRÉATIVITÉ ET D'ESPRIT D'ENTREPRISE")),
         ('group_5', _("UTILISER LES CONCEPTS ET LES OUTILS DE BASE DE L'I.C.T.")),
         ('group_6', _('PRATIQUER DES ACTIVITÉS PHYSIQUES, SPORTIVES ET ARTISTIQUES')),
         ('group_7', _('Activités Pratique')),
         ], string=_("Groupe/Section primaire"), translate=True, help="")

    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env)
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,
                                       help="")
    sequence = fields.Integer(default=0, string=_('Sequence'))
    competence = fields.Selection([('COMPETENCES 1A','COMPETENCES 1A'),
                                   ('COMPETENCES 1B','COMPETENCES 1B'),
                                   ('COMPETENCES 1C','COMPETENCES 1C'),
                                   ('COMPETENCES 2A','COMPETENCES 2A'),
                                   ('COMPETENCES 2B','COMPETENCES 2B'),
                                   ('COMPETENCES 3A','COMPETENCES 3A'),
                                   ('COMPETENCES 3B','COMPETENCES 3B'),
                                   ('COMPETENCES 4','COMPETENCES 4'),
                                   ('COMPETENCES 5','COMPETENCES 5'),
                                   ('COMPETENCES 6A','COMPETENCES 6A'),
                                   ('COMPETENCES 6B','COMPETENCES 6B')], string=_("Compétence"), help="")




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

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    name = fields.Char('Nom', required=True)
    name_to_display = fields.Char('Nom a afficher')
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,help="")
    complete_name = fields.Char('Nom', compute="_compute_complete_name", store=True)
    code = fields.Char('Code', required=True)
    maximum_marks = fields.Integer("Notes maximales")
    minimum_marks = fields.Integer("Notes minimales")
    weightage = fields.Float("pondération de la matière (coef)", default=1)
    teacher_ids = fields.Many2many('school.teacher', 'subject_standard_teacher_rel',
                                   'subject_id', 'teacher_id', 'Professeur')
    teacher_standard_ids = fields.One2many("school.teacher.standard","subject_standard_id", string=_("Professeur Matière"))
    teacher_id = fields.Many2one('school.teacher', 'Professeur actif')
    subject_id = fields.Many2one('subject.subject', 'Matière Concerné')
    standard_id = fields.Many2one('standard.standard', 'Classe')
    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env)

    company_id = fields.Many2one('res.company', 'Société',
                             related='school_id.company_id', store=True)
    is_practical = fields.Boolean('Est pratique', help='Check this if subject is practical.')
    elective_id = fields.Many2one('subject.elective')
    student_ids = fields.Many2many('student.student',
                                   'elective_subject_standard_student_rel',
                                   'subject_id', 'student_id', 'Elève')
    section = fields.Selection([('group_1',_('Matières Scientifique')),
                                ('group_2',_('Matières Litteraire')),
                                ('group_3',_('Matières complémentaires')),
                                ('group_4',_("Matières de l'enseignement général")),
                                ('group_5',_("Matières de l'enseignement technique et théorique")),
                                ('group_6',_("Matières de l'enseignement professionnel")),
                                ('group_7',_("Matières de l'enseignement complémentaire")),
                                ], string=_("Groupe/Section"),translate=True, help="" )

    section_primary = fields.Selection([('group_1', _('COMMUNIQUER EN ANGLAIS, EN FRANÇAIS ET DANS UNE LANGUE NATIONALE')),
                                        ('group_2',_('UTILISER DES NOTIONS DE BASE EN MATHÉMATIQUES, EN SCIENCES ET EN TECHNOLOGIE')),
                                        ('group_3', _('METTRE EN PRATIQUE LES VALEURS SOCIALES ET CITOYENNES')),
                                        ('group_4',_("FAIRE PREUVE D'AUTONOMIE, D'INITIATIVE, DE CRÉATIVITÉ ET D'ESPRIT D'ENTREPRISE")),
                                        ('group_5', _("UTILISER LES CONCEPTS ET LES OUTILS DE BASE DE L'I.C.T.")),
                                        ('group_6', _('PRATIQUER DES ACTIVITÉS PHYSIQUES, SPORTIVES ET ARTISTIQUES')),
                                        ('group_7', _('Activités Pratique')),
                                        ], string=_("Groupe/Section primaire"), translate=True, help="")

    weightage_ids = fields.One2many("subject.standard.weightage","subject_id", string=_("Ponderation par classe"))
    group_id = fields.Many2one("subject.standard.grouping",string=_("Groupage"))
    active = fields.Boolean(default=True)
    bilingue_section = fields.Selection([('french','Français'),
                                         ('english','Anglais'),('bilingue','Bilingue')], string=_("Section Langue"))
    cycle_section = fields.Selection([('nuresery','Marternelle'),
                                 ('primary','Primaire'),
                                 ('secondary','Secondaire')], default='primary', string=_("Cycle"))


    def duplicate_subject(self):
        for rec in self:
            academic_year = self.env['academic.year'].search([('current', '=', True)])
            subject_new = self.env['subject.standard'].create({'name': rec.name+" (copy)",
                                                               'name_to_display': rec.name_to_display + "(copy)",
                                                               'maximum_marks': rec.maximum_marks,
                                                               'minimum_marks': rec.minimum_marks,
                                                               'weightage': rec.weightage,
                                                               'teacher_ids': [(6, 0, rec.teacher_ids.ids)],
                                                               'teacher_standard_ids': [(6, 0, rec.teacher_standard_ids.ids)],
                                                               'teacher_id': rec.teacher_id.id,
                                                               'subject_id': rec.subject_id.id,
                                                               'standard_id': rec.standard_id.id,
                                                               'school_id': rec.school_id.id,
                                                               'code': rec.code,
                                                               'company_id': rec.company_id.id,
                                                               'elective_id': rec.elective_id.id,
                                                               'is_practical': rec.is_practical,
                                                               'student_ids': [(6, 0, rec.student_ids.ids)],
                                                               'weightage_ids': [(6, 0, rec.weightage_ids.ids)],
                                                               'section': rec.section,
                                                               'section_primary': rec.section_primary,
                                                               'group_id': rec.group_id.id,
                                                               'academic_year_id': academic_year.id})

            for line in subject_new.teacher_standard_ids:
                line.write({'academic_year_id': academic_year.id})

            action_vals = {
                'name': _('Matière Année'),
                'domain': [('id', 'in', subject_new.ids)],
                'res_model': 'subject.standard',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(subject_new) == 1:
                action_vals.update({'res_id': subject_new[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        return {}


    def get_section_primary_name(self):
        for rec in self:
            if rec.section_primary == "group_1":
                return _('COMMUNIQUER EN ANGLAIS, EN FRANÇAIS ET DANS UNE LANGUE NATIONALE')
            if rec.section_primary == "group_2":
                return _('UTILISER DES NOTIONS DE BASE EN MATHÉMATIQUES, EN SCIENCES ET EN TECHNOLOGIE')
            if rec.section_primary == "group_3":
                return _('METTRE EN PRATIQUE LES VALEURS SOCIALES ET CITOYENNES')
            if rec.section_primary == "group_4":
                return _("FAIRE PREUVE D'AUTONOMIE, D'INITIATIVE, DE CRÉATIVITÉ ET D'ESPRIT D'ENTREPRISE")
            if rec.section_primary == "group_5":
                return _("UTILISER LES CONCEPTS ET LES OUTILS DE BASE DE L'I.C.T.")
            if rec.section_primary == "group_6":
                return _('PRATIQUER DES ACTIVITÉS PHYSIQUES, SPORTIVES ET ARTISTIQUES')
            if rec.section_primary == "group_7":
                return _('Activités Pratique')
            return ""

    def compute_weightage(self):
        wg = self.env['subject.standard.weightage'].search([('')])


    @api.depends("name")
    def _compute_complete_name(self):
        for rec in self:
            rec.complete_name = rec.name+"["+rec.standard_id.name+"]"

    _sql_constraints = [
        ('subject_unique', 'unique(standard_id,subject_id,academic_year_id)',
         'La matière année doit être unique par année academique, par classe par matière!')
    ]

    @api.constrains('maximum_marks')
    def check_maximum_marks(self):
        for rec in self:
            if rec.maximum_marks <= 0:
                raise Warning("Attention, la note maximale ne doit pas être inferieur ou egale à zero !!")

    @api.onchange("subject_id")
    def onchange_subject_id(self):
        self.name = self.subject_id.name
        self.code = self.subject_id.code

class SubjectStandardweightage(models.Model):
    '''Defining a subject standard '''

    _name = "subject.standard.weightage"
    _description = "weightage standard by subject"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    subject_id = fields.Many2one("subject.standard", string=_("Matière année"))
    standard_id = fields.Many2one("school.standard", string=_("Classe année"))
    weightage = fields.Float("pondération de la matière (coef)", default=1)
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,help="")
    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env)




    _sql_constraints = [
        ('weightage_unique', 'unique(standard_id,subject_id,academic_year_id)',
         'Le coef doit être unique par matière et par classe année !')
    ]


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

    maximum_marks = fields.Float('Note Maximal', required=True,
                           help='The maximal Note.')

    grade = fields.Char('Grade', required=True, translate=True, help="Grade")
    sequence = fields.Integer('Sequence', help="Sequence order of the grade.")
    fail = fields.Boolean('Fail', help='If fail field is set to True,\
                                  it will allow you to set the grade as fail.')
    grade_id = fields.Many2one("grade.master", 'Grade Ref.')
    name = fields.Char('Nom', translate=True,)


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
        for rec in self:
            new_date = datetime.now()
            if rec.date < new_date:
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
            raise UserError(_('''Aucun serveur de messagerie sortant
                                spécifié!'''))
        mail_server_record = mail_server_ids[0]
        email_list = []
        # Check email is defined in student
        for news in self:
            if news.user_ids and news.date:
                email_list = [news_user.email for news_user in news.user_ids
                              if news_user.email]
                if not email_list:
                    raise UserError(_("E-mail non trouvé chez les utilisateurs!"))
            # Check email is defined in user created from employee
            else:
                for employee in emp_obj.search([]):
                    if employee.work_email:
                        email_list.append(employee.work_email)
                    elif employee.user_id and employee.user_id.email:
                        email_list.append(employee.user_id.email)
                if not email_list:
                    raise UserError(_("Email non défini!"))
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
                raise UserError(_("Veuillez configurer le serveur de courrier sortant!"))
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
