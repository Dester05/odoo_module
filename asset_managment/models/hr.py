# -*- coding: utf-8 -*-

'''
Created on 12 Octobre. 2022

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class HrDepartment(models.Model):
    """ DIRECTION """
    _inherit = "hr.department"

    code = fields.Char(string=_("Code"), help="")


class HrService(models.Model):
    """ """

    _name = "hr.service"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Services/Bureau"

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), help="")
    department_id = fields.Many2one("hr.department", string=_("Departement/Direction"), help="")
    manager_id = fields.Many2one("hr.employee", string=_("gestionnaire"), help="")
    parent_id = fields.Many2one("hr.service", string=_("Service Parent"), help="")
    active = fields.Boolean('Active', default=True, tracking=True, )
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    complete_name = fields.Char('Complete Name', compute='_compute_complete_name', store=True)
    member_ids = fields.One2many('hr.employee', 'service_id', string='Membre', readonly=True)
    note = fields.Text('Note')
    color = fields.Integer('Color Index')



    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for service in self:
            if service.parent_id:
                service.complete_name = '%s / %s' % (service.parent_id.complete_name, service.name)
            else:
                service.complete_name = service.name

    @api.constrains('parent_id')
    def _check_parent_id(self):
        if not self._check_recursion():
            raise ValidationError(_('You cannot create recursive services.'))



class HrMinister(models.Model):
    """ """
    _name = "hr.minister"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Ministere"

    name = fields.Char(string=_("Nom Ministère"), help="")
    code = fields.Char(string=_("Code"), help="")
    active = fields.Boolean('Active', default=True, tracking=True, )
    manager_id = fields.Many2one("hr.employee", string=_("gestionnaire"), help="")
    note = fields.Text('Note')
    color = fields.Integer('Color Index')



class HrEmployee(models.Model):
    """ DIRECTION """
    _inherit = "hr.employee"

    service_id = fields.Many2one("hr.service", string=_("Structure"), help="")
    code_user = fields.Char(string=_("Code Utilisateur"))


    def get_data_attribution(self):
        list_all = []
        for rec in self:
            attribs = self.env['asset.attribution'].search([('employee_id','=',rec.id),('state','in',['validated'])])
            for at in attribs:
                list_all.append({'employee':rec.name,
                                 'asset': at.asset_id.name,
                                 'marque': at.asset_id.mark,
                                 'serial_number': at.asset_id.serial_number,
                                 'model_number': at.asset_id.model_number,
                                 'immatriculation': at.asset_id.immatriculation,
                                 'code': at.code,
                                 'qty': at.quantity,
                                 'pu': at.asset_id.original_value,
                                 'date_attrib':at.date.strftime('%d-%m-%Y'),
                                 'acquisition_date':at.asset_id.acquisition_date.strftime('%d-%m-%Y'),
                                 })
        return list_all


    def print_fiche_detenteur(self):
        return self.env.ref('asset_managment.fiche_detenteur_report').report_action(self.id)


    def separateur_millier(self, n, sep=" "):
        s = str(n)
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep=" "):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s