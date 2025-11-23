# -*- coding: utf-8 -*-
from odoo import models, fields, api , _
from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError
from odoo.tools.translate import _
import logging
import time
import json
_logger = logging.getLogger(__name__)

class SchoolClub(models.Model):
    """This class represent school fee"""

    _name = 'school.club'
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "School Club"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    name = fields.Char(string=_("Club/Activité"),track_visibility=True,required=True, help="")
    description = fields.Text(string=_("Description"),track_visibility=True, help="")
    teacher_responsible_id = fields.Many2one("school.teacher", track_visibility=True, string=_("Prof Responsable"),help="")
    student_responsible_id = fields.Many2one("student.student",track_visibility=True, string=_("Elève Responsable"),help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année academique"), ondelete='restrict',
                                       index=True, track_visibility=True,
                                       default=_default_acedemic_year)

