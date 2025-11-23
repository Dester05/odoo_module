# -*- coding: utf-8 -*-

'''
Created on 25 Nov. 2020

@author: DESTER
'''
import base64
from dateutil import parser
from odoo import models, fields, api, _
from datetime import time, date, timedelta, datetime

from odoo.exceptions import *
from .function import *

import json
import logging

_logger = logging.getLogger(__name__)


class HotelFolioRoomBackup(models.Model):
    """"""

    _name = "hotel.folio.room.backup"
    _description = "Hotel Folio Backup Day"
    _order = "id desc"

    name = fields.Char(string=_("Nom"), required=True, help="")
    folio_id = fields.Many2one("hotel.folio", string=_("Folio"), help="")
    folio_line_id = fields.Many2one("hotel.folio.line", string=_("Ligne folio"), help="")
    date = fields.Date(string=_("Date"), help="")
    date_time = fields.Datetime(string=_("Date heure"), help="")
    room_id = fields.Many2one("hotel.room", string=_("Chambre"), required=True, help="")
    room_type_id = fields.Many2one("hotel.room.type", string=_("Type Chambre"),  help="")
    room_status = fields.Char(string=_("Status"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Client"),  help="")
    partner_company_id = fields.Many2one("res.partner", string=_("Société"), help="")
    checkin_date = fields.Datetime(string=_("Date entré"), help="")
    checkout_date = fields.Datetime(string=_("Date sortie"), help="")
    room_price = fields.Float(string=_("Prix "))
    duration_cons = fields.Float(string=_("Durée consommé "))
    duration_total = fields.Float(string=_("Durée total "))
    amount_cons = fields.Float(string=_("Montant consommé "))
    amount_total = fields.Float(string=_("Montant total "))
    amount_global = fields.Float(string=_("Montant global "), help="Indique le montant total y compris les depenses pos")
    global_cons = fields.Float(string=_("global Cons"), help="Indique le montant total y compris les depenses pos")
    amount_deposit = fields.Float(string=_("Montant déposit "))
    solde = fields.Float(string=_("Solde"))
    is_take_after_close = fields.Boolean(default=False)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  # default=lambda self: self.env.user.branch_id
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu', related="room_id.work_place_id", store=True)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    def get_rapport_planning_room(self):
        list_all = []
        ligne = []
        ligne_block = []
        block = []

        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        nb_total = 0

        val_create = []

        j = self.date.strftime('%Y-%m-%d')

        last_j = date.today() - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 05:59:00")

        j_v = j + str(" 05:59:00")
        j_v_c = j + str(" 05:59:00")

        total_somme_pu = 0
        total_somme_cons = 0
        total_somme_all = 0
        total_somme_deposit = 0
        total_somme_global = 0
        total_somme_solde = 0
        total_somme_global_cons = 0
        roomstype = self.env['hotel.room.type'].search([('agence_id', '=', self.env.user.branch_id.id)], order="name asc")
        for type in roomstype:
            backup_rooms = self.env['hotel.folio.room.backup'].search([('agence_id', '=', self.env.user.branch_id.id),('date','=',self.date)])
            for back in backup_rooms:
                if back.status == "occupied" and back.room_type_id.id == type.id:
                    ligne.append({'batiment': (back.room_id.floor_id.batiment_id.name or ""),
                                  'etage':  (back.room_id.floor_id.name or ""),
                                  'chambre': back.room_id.name,
                                  'type': back.room_type_id.name,
                                  'etat': 'occupée',
                                  'pu':back.folio_line_id.price_unit,
                                  'qty_cons': back.duration_cons,
                                  'qty_total': back.duration_total,
                                  'total_cons': back.amount_cons,
                                  'total_all':back.amount_total,
                                  'client': back.partner_id.name,
                                  'societe': (back.partner_company_id.name or ""),
                                  'solde':int(back.solde),
                                  'deposit':int(back.amount_deposit),
                                  'global':int(back.amount_global),
                                  'global_cons':int( back.amount_global  ),
                                  'checkin_date': back.checkin_date.strftime('%d-%m-%Y'),
                                  'checkout_date': back.checkout_date.strftime('%d-%m-%Y'),
                                  'duree': back.folio_line_id.product_uom_qty,
                                  })

                    nb_occupe += 1
                    nb_total += 1
                    total_somme_pu += folio_line.price_unit
                    total_somme_cons += folio_line.price_unit*(datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S")  - folio_line.checkin_date).days *  (1 - folio_line.discount / 100)
                    total_somme_all += folio_line.price_unit*folio_line.product_uom_qty
                    total_somme_solde += folio_line.folio_id.solde_folio
                    total_somme_deposit += folio_line.folio_id.payment_amount
                    total_somme_global += folio_line.folio_id.amount_total_folio
                    total_somme_global_cons += folio_line.price_unit * (datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days * (1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()

                if back.status == "reserved" and back.room_type_id.id == type.id:
                    ligne.append({'batiment': (back.room_id.floor_id.batiment_id.name or ""),
                                  'etage':  (back.room_id.floor_id.name or ""),
                                  'chambre': back.room_id.name,
                                  'type': back.room_type_id.name,
                                  'etat': 'reservée',
                                  'pu': back.room_id.list_price,
                                  'qty_cons': 0,
                                  'qty_total': back.duration_total,
                                  'total_cons': 0,
                                  'total_all': 0,

                                  'client': back.partner_id.name,
                                  'societe': (back.partner_company_id.name or ""),
                                  'solde':int(back.solde),
                                  'deposit':int(back.amount_deposit),
                                  'global':int(back.amount_global),
                                  'global_cons':int( back.amount_global  ),
                                  'checkin_date': back.checkin_date.strftime('%d-%m-%Y'),
                                  'checkout_date': back.checkout_date.strftime('%d-%m-%Y'),
                                  'duree': back.folio_line_id.product_uom_qty,
                                  })


                    nb_reserve += 1
                    nb_total += 1

                if room.status == "available" and back.room_type_id.id == type.id:
                    ligne.append({'batiment': (back.room_id.floor_id.batiment_id.name or ""),
                                  'etage':  (back.room_id.floor_id.name or ""),
                                  'chambre': back.room_id.name,
                                  'type': back.room_type_id.name,
                                  'etat': 'disponible',
                                  'pu': back.room_id.list_price,
                                  'qty_cons': 0,
                                  'qty_total': 0,
                                  'total_cons': 0,
                                  'total_all': 0,
                                  'solde': 0,
                                  'deposit': 0,
                                  'global': 0,
                                  'global_cons': 0,
                                  'client': '',
                                  'societe': '',
                                  'checkin_date': '',
                                  'checkout_date': '',
                                  'duree': '',
                                  })

                    nb_dispo += 1
                    nb_total += 1

                if room.status == "hs" and back.room_type_id.id == type.id:
                    ligne.append({'batiment': (back.room_id.floor_id.batiment_id.name or ""),
                                  'etage':  (back.room_id.floor_id.name or ""),
                                  'chambre': back.room_id.name,
                                  'type': back.room_type_id.name,
                                  'etat': 'hors service',
                                  'pu': back.room_id.list_price,
                                  'qty_cons': 0,
                                  'qty_total': 0,
                                  'total_cons': 0,
                                  'total_all': 0,
                                  'client': '',
                                  'societe': '',
                                  'solde': 0,
                                  'deposit': 0,
                                  'global': 0,
                                  'global_cons': 0,
                                  'checkin_date': '',
                                  'checkout_date': '',
                                  'duree': '',
                                  })

                    nb_hs += 1
                    nb_total += 1

            ligne_block.append({'room_type': type.name,})

        total = []
        total.append(
            {'total_dispo': nb_dispo, 'total_occupe': nb_occupe,
             'total_reserve': nb_reserve, 'total_hs': nb_hs,'total_room':nb_total,
             'total_somme_pu':total_somme_pu,
             'total_somme_cons':total_somme_cons,
             'total_somme_all':total_somme_all,
             'total_somme_deposit':total_somme_deposit,
             'total_somme_global':total_somme_global,
             'total_somme_global_cons':total_somme_global_cons,
             'total_somme_solde':total_somme_solde,
             })
        list_all.append({'ligne': ligne, 'total': total, 'val_create': val_create })

        return list_all




