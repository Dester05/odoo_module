# See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _


class StudentStudentExcluToDoneWizard(models.TransientModel):

    _name = "student.exclu.to.done.wizard"
    _description = "Remettre un eleve exclu encours"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False


    def _default_student(self):
        value = []
        list_id = self.env.context.get('active_ids', [])
        if self.env.context.get('active_model') == 'student.student':
            list_id = self.env.context.get('active_ids', [])
            return [(6, 0, list_id)]
        return []


    student_student_id = fields.Many2one("student.student", string=_("Elève"), help="")
    standard_id = fields.Many2one("school.standard", string=_("Classe Année"), help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,
                                       help="")
    student_student_ids = fields.Many2many("student.student", default=_default_student, string=_("Elèves"), help="")

    def validate(self):
        for rec in self:
            if rec.student_student_id and rec.standard_id:
                rec.student_student_id.write({'standard_id': rec.standard_id.id,
                                               'state':'done',
                                               'active':True,
                                               'medium_id': rec.standard_id.medium_id.id,
                                               'division_id':rec.standard_id.division_id.id})


    def validate_admission(self):
        for rec in self:
            for line in rec.student_student_ids:
                line.admission_done()