# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _
from odoo.exceptions import *
from datetime import time, date, timedelta
from dateutil import parser

class HrEmployee(models.Model):

    _inherit = 'hr.employee'

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")


    def set_employee_partner_payable(self):
        employes = self.env['hr.employee'].search([])
        for emp in employes:
            emp.write({'address_home_id': emp.user_id.partner_id.id})
            code = "4220" + "%"
            ac = False
            account = self.env['account.account'].search([('code', '=like', code), ('company_id', '=', self.company_id.id)])
            if account:
                ac =  account.id
            emp.address_home_id.write({'property_account_payable_id': ac,
                                       'is_employee':True})
