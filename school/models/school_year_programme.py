# See LICENSE file for full copyright and licensing details.

import time
import base64
from datetime import date
from odoo import models, fields, api, tools, _
from odoo.modules import get_module_resource
from odoo.exceptions import *
from odoo.exceptions import ValidationError
from .import school
from dateutil import parser
import json
import logging

_logger = logging.getLogger(__name__)

class SchoolYearProgramme(models.Model):

    _name = "school.year.program"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "School Year Program"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, help="")
    school_id = fields.Many2one('school.school', 'Ecole', required=True)
    standard_id = fields.Many2one('standard.standard', 'Classe Standard',required=True)
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year, help="")
    subject_id = fields.Many2one('subject.standard', 'Matière Concerné')
    lines_ids = fields.One2many("school.year.program.line","school_program_id", string=_("Ligne de programme"))

    _sql_constraints = [
        ('programme_unique', 'unique(school_id,standard_id,academic_year_id,subject_id)',
         'Le programme doit être unique par année academique, par classe par matière!')
    ]

    
    @api.depends("subject_id","standard_id")
    def _compute_name(self):
        for rec in self:
            rec.name = "Programme "+ str(rec.subject_id.name or "") +" "+ str(rec.standard_id.name or "")


class SchoolYearProgrammeLine(models.Model):

    _name = "school.year.program.line"
    _description = "School Year Program Line"

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True)
    school_program_id = fields.Many2one("school.year.program", string=_("Programme cours") , help="")
    chapter = fields.Char(string=_("Chapitre"), help="")
    lesson = fields.Char(string=_("Leçon"), help="")
    content = fields.Text(string=_("Contenue Leçon"), help="")

    
    @api.depends("chapter","lesson","content")
    def _compute_name(self):
        for rec in self:
            rec.name = (rec.chapter or "" )+" - "+(rec.lesson or "") + " - "+(rec.content or "")



class CourseProgramFollowup(models.Model):
    """ """
    _name = "course.program.followup"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Suivi de programme de cours"

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, help="")
    teacher_id = fields.Many2one('school.teacher', 'Professeur', required=True)
    school_program_id = fields.Many2one("school.year.program", string=_("Programme cours"), required=True, help="")
    subject_id = fields.Many2one('subject.standard', 'Matière Concerné')
    date = fields.Date(string=_("Date"), default=date.today(),help="")
    standard_id = fields.Many2one('school.standard', 'Classe Année', required=True)
    lines_ids = fields.One2many("course.program.followup.line","cours_program_id", string=_("Programme"))


    
    @api.depends("standard_id","subject_id","school_program_id")
    def _compute_name(self):
        for rec in self:
            rec.name = "Suivi de cours "+(rec.standard_id.name or "")+" - "+(rec.subject_id.name or "")+" - "+(rec.school_program_id.name or "")

class CourseProgramFollowupLine(models.Model):
    """ """
    _name = "course.program.followup.line"
    _description = "Ligne Suivi de programme de cours"
    _rec_name = "chapter"

    cours_program_id = fields.Many2one("course.program.followup", string=_("Suivi"), help="")
    school_year_program_line_id = fields.Many2one("school.year.program.line", string=_("Programme"), help="")
    chapter = fields.Char(string=_("Chapitre"), help="")
    lesson = fields.Char(string=_("Leçon"), help="")
    content = fields.Text(string=_("Contenue Leçon"), help="")
    date = fields.Date(string=_("Date"))
    date_day = fields.Char(string=_("Jour"))

    @api.onchange('date')
    def onchange_date_day(self):
        for rec in self:
            if rec.date:
                rec.date_day = rec.date.strftime("%A").title()


    @api.onchange("school_year_program_line_id")
    def onchange_school_year_program_line_id(self):
        for rec in self:
            rec.chapter = rec.school_year_program_line_id.chapter
            rec.lesson = rec.school_year_program_line_id.lesson


