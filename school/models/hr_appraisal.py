# -*- coding: utf-8 -*-

'''
Created on 27 April. 2023
@author: DESTER
'''


from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
from . import integerToWord

_logger = logging.getLogger(__name__)


class HrAppraisalGoalBank(models.Model):

    _name = "hr.appraisal.goal.bank"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Banque De Critère D'évaluation "

    name = fields.Char(string=_("Nom"), index=True, tracking=True,)
    category_id = fields.Many2one("hr.appraisal.goal.bank.category", string=_("Categorie"))
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)


class HrAppraisalGoalBankCategorie(models.Model):

    _name = "hr.appraisal.goal.bank.category"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Banque De Critère D'évaluation Categorie"

    name = fields.Char(string=_("Nom catégorie"), index=True, tracking=True,)
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)



class HrAppraisalGoal(models.Model):

    _inherit = "hr.appraisal.goal"

    objective_id = fields.Many2one("hr.appraisal.goal.bank", string=_("Objectif"))


    @api.onchange("objective_id")
    def onchange_objective_id(self):
        for rec in self:
            rec.name = rec.objective_id.name