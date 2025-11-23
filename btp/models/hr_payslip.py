# -*- coding: utf-8 -*-

'''
Created on 10 Oct. 2017

@author: DESTER
'''
import base64
from odoo.http import request
from odoo.tools import float_compare, float_is_zero
from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
import odoo.addons.decimal_precision as dp
from odoo.exceptions import *
from fpdf import FPDF
import os
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter
from odoo.exceptions import UserError
from odoo import exceptions
import logging
import json
_logger = logging.getLogger(__name__)



class hr_Payslip(models.Model):
    """
    Class Payslip
    """


    _inherit = 'hr.payslip'

    project_id = fields.Many2one("project.project", ondelete='cascade', copy=True, string=_("BTP Chantier"), index=True,
                                 help="")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la position budgetaire")


    @api.onchange("payslip_run_id")
    def onchange_payslip_run_id(self):
        for rec in self:
            if rec.payslip_run_id and  rec.payslip_run_id.project_id:
                rec.project_id = rec.payslip_run_id.project_id.id

            if rec.payslip_run_id and rec.payslip_run_id.budget_post_id:
                rec.budget_post_id = rec.payslip_run_id.budget_post_id.id



class HrPayslipRun(models.Model):

    _inherit = "hr.payslip.run"

    project_id = fields.Many2one("project.project", ondelete='cascade', copy=True, string=_("BTP Chantier"), index=True,
                                 help="")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la position budgetaire")
