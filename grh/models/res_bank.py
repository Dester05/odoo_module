# -*- coding: utf-8 -*-

'''
Created on 24 Dec. 2019

@author: DESTER
'''


from odoo.tools import float_compare, float_is_zero
from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
import odoo.addons.decimal_precision as dp
from odoo.exceptions import *
import logging
_logger = logging.getLogger(__name__)

class ResBank(models.Model):
    """

    """

    _inherit = "res.bank"

    code_swift = fields.Char(string=_("SWIFT"), help="")
    res_bank_agency_ids = fields.One2many("res.bank.agency", "parent_id", string=_("Agence"), help="")





class ResBankAgency(models.Model):
    """    """

    _name = "res.bank.agency"
    _description = "Class Bank Agency"

    name = fields.Char(required=True, string=_("Nom Agence"))
    street = fields.Char()
    street2 = fields.Char()
    zip = fields.Char()
    city = fields.Char()
    state = fields.Many2one('res.country.state', 'Fed. State', domain="[('country_id', '=?', country)]")
    country = fields.Many2one('res.country')
    email = fields.Char()
    phone = fields.Char()
    active = fields.Boolean(default=True)
    bic = fields.Char(string=_("Code agence"), index=True, help="Sometimes called BIC or Swift.")
    code_swift = fields.Char(string=_("SWIFT"), help="")
    parent_id = fields.Many2one("res.bank", help="Banque Principal")


    @api.onchange("parent_id")
    def onchange_parent_id(self):
        self.code_swift = self.parent_id.code_swift

    @api.depends("code_swift","bic","parent_id")
    def _compute_rib(self):
        for rec in self:
            rec.rib = (rec.parent_id.bic or "None") + " "+ (rec.bic or "None") + " " + (rec.parent_id.acc_number or "None" )




class ResPartnerBank(models.Model):

    _inherit = 'res.partner.bank'
    _rec_name = 'complete_name'

    res_bank_agency_id = fields.Many2one("res.bank.agency", string=_("Agence"), help="")
    acc_number = fields.Char(string=_('Numéro de compte'), placeholder="XXXXXXXXXX-YY", required=True)
    rib = fields.Char(string=_("RIB"), compute="compute_rib", store=True)
    complete_name = fields.Char(string=_("Nom"), compute="compute_rib", store=True)

    @api.depends("res_bank_agency_id","bank_id","acc_number")
    def compute_rib(self):
        for rec in self:
            rec.rib = (rec.res_bank_agency_id.parent_id.bic or "None") + " " + (rec.res_bank_agency_id.bic or "None") + " " + (rec.acc_number or "None")
            rec.complete_name = (rec.res_bank_agency_id.parent_id.bic or "None") + " " + (rec.res_bank_agency_id.bic or "None") + " " + (rec.acc_number or "None")



    # @api.onchange("res_bank_agency_id")
    # def onchange_res_bank_agency_id(self):
    #     self.rib = self.res_bank_agency_id.rib
