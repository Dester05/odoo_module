# -*- coding: utf-8 -*-

'''
Created on 22 Nov. 2019
@author: DESTER
'''

from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.http import request
from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import datetime
from dateutil import parser
from odoo.exceptions import *
import json
import logging
import requests
import socket
_logger = logging.getLogger(__name__)

class ResCompany(models.Model):
    """ """
    _inherit = "res.company"

    company_token = fields.Char(string=_("Token synchronisation"))

class ResPartner(models.Model):
    """ """
    _inherit = "res.partner"

    partner_token = fields.Char(string=_("Partner token"), help="")

class Purchase(models.Model):
    """ """
    _inherit = "purchase.order"

    purchase_token = fields.Char(string=_("Purchase token"), help="")

class Sale(models.Model):
    """ """
    _inherit = "sale.order"

    sale_token = fields.Char(string=_("Sale token"), help="")

class Expense(models.Model):
    """ """
    _inherit = "hr.expense"

    expense_token = fields.Char(string=_("Expense token"), help="")

class HrEmployee(models.Model):
    """ """
    _inherit = "hr.employee"

    employee_token = fields.Char(string=_("Employee token"), help="")
    is_synchronized = fields.Boolean(string=_("Peut être synchronisé sur smartphone"), default=False)



class AccountJournal(models.Model):
    """ """
    _inherit = "account.journal"

    journal_token = fields.Char(string=_("journal token"), help="")
    is_synchronized = fields.Boolean(string=_("Peut être synchronisé sur smartphone"), default=True)


class ProjectDeviceSynchronized(models.Model):
    """ """

    _name = "school.device.synchronized"
    _description = "Device synchronized"

    AUTH_TOKEN_KEY = "8f1aa6bd8b6b42949ed088fc99b213@202094304"

    name = fields.Char(string=_("Nom Device"), help="")
    synchronized_auth = fields.Boolean(default=True, string=_("Synchronisation autorisé"), help="")
    last_date_synch = fields.Datetime(string=_("Date dernier sync"), help="")
    device_number = fields.Char(string=_("Device Name/Number"), help="")
    server_token = fields.Char(string=_("Server token auth"), default=AUTH_TOKEN_KEY)
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)


class Authentification(models.Model):

    _name = "school.auth.synchronized"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "School Auth Sync"

    name = fields.Char(string=_("Nom"), index=True)
    user_id = fields.Many2one("res.users", string=_("Utiliateur"))
    date = fields.Datetime(string=_("Date"))
    heure = fields.Char(string=_("Heure"))
    qr_barre_code = fields.Text(string=_("QR/Barre Code"))
    nature = fields.Char(string=_("Nature"))
    status = fields.Char(string=_("Status"))
    description_status = fields.Char("Description Status")
    res_model = fields.Char(string=_("Models"))
    res_id = fields.Char(string=_("Objet Id"))
    auth_token = fields.Char(string=_("Token"))
    latitude = fields.Char(string=_("Latitude"))
    longitude = fields.Char(string=_("Longitude"))
    type = fields.Char(string=_("Type"))
    company_id = fields.Many2one('res.company', string='Société', change_default=True,
                                 required=True, readonly=True,
                                 default=lambda self: self.env.user.company_id.id)





