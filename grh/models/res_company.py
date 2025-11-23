# -*- coding: utf-8 -*-

'''
Created on 01 Mars. 2018

@author: DESTER
'''

from odoo import fields, models, api, _

class ResCompany(models.Model):
    """

    """
    _inherit = 'res.company'

    country_code = fields.Char("Code Pays", compute="_compute_code_country", store=True)


    @api.depends("country_id")
    def _compute_code_country(self):
        for hr_emp in self:
            hr_emp.country_code = hr_emp.country_id.code

