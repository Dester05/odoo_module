# -*- coding: utf-8 -*-

'''
Created on 18 Dec. 2022
@author: DESTER
'''

from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.http import request
from odoo import models, fields, api, exceptions,  _
from datetime import date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import json
import logging
import requests
import socket
import uuid
_logger = logging.getLogger(__name__)

class HotelFolio(models.Model):

    _inherit = "hotel.folio"

    def _default_token_synchro(self):
        return str(time.time())

    folio_token = fields.Char(string=_("Token folio"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))

class HotelFolioLine(models.Model):

    _inherit = "hotel.folio.line"

    def _default_token_synchro(self):
        return str(time.time())

    folio_line_token = fields.Char(string=_("Token line folio"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))

class HotelLineService(models.Model):

    _inherit = "hotel.service.line"

    def _default_token_synchro(self):
        return str(time.time())

    line_service_token = fields.Char(string=_("Token service folio"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))

class HotelRoom(models.Model):

    _inherit = "hotel.room"

    def _default_token_synchro(self):
        return str(time.time())

    room_token = fields.Char(string=_("Token folio"), default=_default_token_synchro, help="")


class ResCompany(models.Model):
    """ """

    _inherit = "res.company"

    company_token = fields.Char(string=_("Token synchronisation"))

class ResUsers(models.Model):
    """ """

    _inherit = "res.users"

    def _default_token_synchro(self):
        return str(time.time())

    user_token = fields.Char(string=_("Token User"), default=_default_token_synchro,)


class ResCompanyBranch(models.Model):
    """ """
    _inherit = "res.branch"

    branch_token = fields.Char(string=_("Token synchronisation"))


class ResCompanyBranchWorkPlace(models.Model):
    """ """
    _inherit = "res.branch.work.place"

    workplace_token = fields.Char(string=_("Token synchronisation"))


class ResPartner(models.Model):
    """ """
    _inherit = "res.partner"

    def _default_token_synchro(self):
        return str(time.time())

    partner_token = fields.Char(string=_("Partner token"), default=_default_token_synchro, help="")
    create_user_id = fields.Char(string=_("User Create"), help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))


class Purchase(models.Model):
    """ """
    _inherit = "purchase.order"

    def _default_token_synchro(self):
        return str(time.time())

    purchase_token = fields.Char(string=_("Purchase token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))

class SaleOrder(models.Model):
    """ """
    _inherit = "sale.order"

    def _default_token_synchro(self):
        return str(time.time())

    sale_token = fields.Char(string=_("Sale token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))

class Expense(models.Model):
    """ """
    _inherit = "hr.expense"

    def _default_token_synchro(self):
        return str(time.time())

    expense_token = fields.Char(string=_("Expense token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))


class HrEmployee(models.Model):
    """ """
    _inherit = "hr.employee"

    def _default_token_synchro(self):
        return str(time.time())

    employee_token = fields.Char(string=_("Employee token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))


class AccountPayment(models.Model):

    _inherit = "account.payment"

    def _default_token_synchro(self):
        return str(time.time())

    paiement_token = fields.Char(string=_("Paiement token"), default=_default_token_synchro, help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user.id)
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))

class AccountJournal(models.Model):

    _inherit = "account.journal"

    def _default_token_synchro(self):
        return str(time.time())

    journal_token = fields.Char(string=_("Journal token"), default=_default_token_synchro, help="")


class AccountMove(models.Model):
    _inherit = "account.move"

    def _default_token_synchro(self):
        return str(time.time())

    move_token = fields.Char(string=_("Move line token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))
    invoice_origin_token = fields.Char(string=_("Origine Token"))


class PosOder(models.Model):

    _inherit = "pos.order"

    def _default_token_synchro(self):
        return str(time.time())

    pos_token = fields.Char(string=_("Pos token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))

class PosOderLine(models.Model):

    _inherit = "pos.order.line"

    def _default_token_synchro(self):
        return str(time.time())

    pos_line_token = fields.Char(string=_("Pos token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))


class PosSession(models.Model):

    _inherit = "pos.session"

    def _default_token_synchro(self):
        return str(time.time())

    session_token = fields.Char(string=_("Pos Session token"), default=_default_token_synchro, help="")


class PosConfig(models.Model):

    _inherit = "pos.config"

    def _default_token_synchro(self):
        return str(time.time())

    config_token = fields.Char(string=_("Pos Config token"), default=_default_token_synchro, help="")

class PosRestaurantFloor(models.Model):

    _inherit = "restaurant.floor"

    def _default_token_synchro(self):
        return str(time.time())

    resto_floor_token = fields.Char(string=_("Resto Floor token"), default=_default_token_synchro, help="")


class PosRestaurantTable(models.Model):

    _inherit = "restaurant.table"

    def _default_token_synchro(self):
        return str(time.time())

    resto_table_token = fields.Char(string=_("Resto Table token"), default=_default_token_synchro, help="")




class PosOderPayment(models.Model):

    _inherit = "pos.payment"

    def _default_token_synchro(self):
        return str(time.time())

    pos_payment_token = fields.Char(string=_("Pos Payment token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))



class PosOderPaymentMethod(models.Model):

    _inherit = "pos.payment.method"

    def _default_token_synchro(self):
        return str(time.time())

    pos_payment_method_token = fields.Char(string=_("Pos Payment Method token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))


class AccountMoveLine(models.Model):

    _inherit = "account.move.line"

    def _default_token_synchro(self):
        return str(time.time())

    move_line_token = fields.Char(string=_("Move line token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))



class StockPicking(models.Model):

    _inherit = "stock.picking"

    def _default_token_synchro(self):
        return str(time.time())

    picking_token = fields.Char(string=_("Picking token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
    name_origin_server = fields.Char(string=_("Ref Server d'origine"))

class ProductTemplate(models.Model):

    _inherit = "product.template"

    def _default_token_synchro(self):
        return str(time.time())

    product_token = fields.Char(string=_("Product token"), default=_default_token_synchro, help="")
    is_synchronized = fields.Boolean(default=False, string=_("déjà synchronisé"))
