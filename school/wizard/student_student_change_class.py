# See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _


class StudentStudentChangeClass(models.TransientModel):

    _name = "student.student.change.class"
    _description = "Student Change Class"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    student_student_id = fields.Many2one("student.student", string=_("Elève"), help="")
    standard_id = fields.Many2one("school.standard", string=_("Classe Année"), help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,help="")

    def validate(self):
        for rec in self:
            rec.student_student_id.write({'standard_id': rec.standard_id.id,
                                          'division_id':rec.standard_id.division_id.id,
                                          'medium_id':rec.standard_id.medium_id.id})
        return {}