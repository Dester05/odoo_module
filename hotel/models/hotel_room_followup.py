# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression
from odoo.addons import decimal_precision as dp
from datetime import datetime, timedelta, date
from dateutil import parser
import uuid
import logging

import qrcode
import base64
from io import BytesIO

_logger = logging.getLogger(__name__)

class HotelRoomFollowup(models.Model):

    _name = "hotel.room.followup"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Hotel Room Followup"

    def _get_default_line_value(self):
        value = []
        rooms = self.env['hotel.room'].search([])
        for room in rooms:
            state = "libre_salle"
            if room.agence_id.id == self.env.user.branch_id.id:
                if room.status == "occupied":
                    state = "recouche"
                value.append((0, 0,
                              {'room_id': room.id, 'state':state}))
        return value

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, tracking=True, help="")
    date = fields.Date(string=_("Date"), default=date.today(), tracking=True, help="")
    lines_ids = fields.One2many("hotel.room.followup.line", "room_followup_id", default=_get_default_line_value, string=_("Ligne de suivi") )
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), tracking=True,
                              default=lambda self: self.env.user, required=True, readonly=True, )
    state = fields.Selection([('open','Brouilon'),('done','Fait'),('close','Cloturer')],default="open", string=_("Status"))
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends("date")
    def _compute_name(self):
        for rec in self:
            if rec.date:
                rec.name = "Suivi chambre du " + rec.date.strftime('%d-%m-%Y')

    _sql_constraints = [
        ('hotel_room_followup_uniq_day',
         'UNIQUE (date)',
         "Suivi de chambre déjà existant !")]

    def get_date_report(self):
        return self.date - timedelta(days=0)

    def validate(self):
        for rec in self:
            for line in rec.lines_ids:
                if line.room_followup_id.date == date.today():
                    line.room_id.write({'state':line.state})
            rec.write({'state':'done'})

    def set_open(self):
        for rec in self:
            rec.write({'state':'open'})

    def set_close(self):
        for rec in self:
            rec.write({'state':'close'})

    def loading_default_data(self):
        rooms = self.env['hotel.room'].search([])
        value = []
        for room in rooms:
            if room.agence_id.id == self.env.user.branch_id.id:
                value.append((0, 0,
                              {'room_id': room.id, 'state':'libre_salle'}))
        self.write({'lines_ids':[(5,0)]})
        self.write({'lines_ids':[(6,0,value)]})


    def get_data_list(self):
        list_all = []
        ligne = []
        for rec in self:
            work_places = self.env['res.branch.work.place'].search([])
            for place in work_places:
                for line in rec.lines_ids:
                    if place.id == line.room_id.work_place_id.id:
                        ligne.append({'room': line.room_id.name,
                                         'state':line.get_name_state(),
                                         'status':line.room_id.status,
                                         'room_status':line.room_id.get_room_status_name(),
                                         'motif_hs': line.room_id.reason,
                                         'observation': line.observation
                                         })
                if len(ligne) != 0:
                    list_all.append({'place': place.name,
                                     'ligne': ligne})
                    ligne = []
            return list_all

    def buton_print_report(self):
        return self.env.ref('hotel.hotel_room_followup_report').report_action(self.id)

    # reçois une date de type date
    def getNameDate(self, dat):
        dat = parser.parse(dat)
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[dat.month - 1]
        d = dat.day
        y = dat.year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

class HotelRoomFollowupLine(models.Model):

    _name = "hotel.room.followup.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Hotel Room Followup Line"

    room_followup_id = fields.Many2one("hotel.room.followup", string=_("Chambre"), help="")
    room_id = fields.Many2one("hotel.room", string=_("Chambre"),tracking=True, help="")
    state = fields.Selection(
        [("libre_salle", "Libre Salle"),("recouche", "Recouche"),  ("libere", "Libéré"), ("libre_propre", "Libre Propre")],
        "Etat",
        default="libre_salle",tracking=True
    )
    observation = fields.Char(string=_("Observation"))

    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


    def update_room(self):
        for rec in self:
            if rec.room_followup_id.state in ['open'] and rec.room_followup_id.date == date.today():
                rec.room_id.write({'state':rec.state})


    def get_name_state(self):
        for rec in self:
            if rec.state == 'libre_salle':
                return "Libre Salle"
            if rec.state == 'recouche':
                return "Recouche"
            if rec.state == 'libere':
                return "Libéré"
            if rec.state == 'libre_propre':
                return "Libre Propre"
            return ""