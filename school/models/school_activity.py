# -*- coding: utf-8 -*-
from odoo import models, fields, api , _
from datetime import time, date, timedelta, datetime
import time
from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError
from odoo.tools.translate import _
import logging
import time
import json
_logger = logging.getLogger(__name__)

class SchoolActivity(models.Model):
    """This class represent school fee"""

    _name = 'school.activity'
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "School Activity"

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

    name = fields.Char(string=_("Activité"), track_visibility=True, required=True, help="")
    description = fields.Text(string=_("Description"), track_visibility=True, help="")
    date = fields.Date(default=date.today(), string=_("Date"))
    responsible_ids = fields.Many2many("res.partner", track_visibility=True, string=_("Personnes Concernées"),
                                             help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année academique"), ondelete='restrict',
                                       index=True, track_visibility=True,
                                       default=_default_acedemic_year)

    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env,
                                states={'done': [('readonly', True)]})