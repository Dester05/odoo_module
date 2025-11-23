# -*- coding: utf-8 -*-

'''
Created on 25 Nov. 2020

@author: DESTER
'''
# See LICENSE file for full copyright and licensing details.
from odoo.tools.misc import xlwt
import base64
import io
from odoo import fields, models, api, _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser, relativedelta
from odoo.exceptions import *
from fpdf import FPDF
import os
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter

import json
import logging
_logger = logging.getLogger(__name__)


class FolioReportWizard(models.TransientModel):
    _name = "folio.report.wizard"
    _description = "Allow print folio report by date"

    def _default_date_debut(self):
        j = parser.parse(date.today().strftime('%Y-%m-%d'))
        return  j.strftime('%Y-%m-%d') + str(" 06:30:00")

    def _default_date_fin(self):
        j = parser.parse(date.today().strftime('%Y-%m-%d')) + timedelta(days=1)
        return j.strftime('%Y-%m-%d') + str(" 05:30:00")

    def _default_journal(self):
        if self.env.user.branch_id.id == 1:
            return 36
        if self.env.user.branch_id.id == 2:
            return 38
        return False


    name = fields.Char("Hotel Folio Report")
    date_start = fields.Date("Date Début", default=date.today())
    date_in = fields.Datetime("Date In", default=_default_date_debut)
    date_end = fields.Date("Date Fin", default=date.today())
    date_out = fields.Datetime("Date Out", default=_default_date_fin)

    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user,)
    journal_id = fields.Many2one("account.journal", default=_default_journal, string=_("Journal"))
    date = fields.Date(default=date.today())
    type_report = fields.Selection([('dayly',"Report Journalier"),('periodic',"Report Sur Période")], default="dayly", string=_("Type Report"))
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),default=lambda self: self.env.user.work_place_id, help="")  #default=lambda self: self.env.user.work_place_id,
    agence_id = fields.Many2one("res.branch",string=_("Agence"), default=lambda self: self.env.user.branch_id )
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    report_data = fields.Char(string=_("Data"), help="")

    def get_report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.report_data)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)
    def list_to_data_json(self, list_value):
        return json.dumps(list_value)


    @api.onchange("date_in", "date_out")
    def onchange_date(self):
        for rec in self:
            if rec.type_report == "periodic":
                rec.date_start = rec.date_in.strftime("%Y-%m-%d")
                rec.date_end = (rec.date_out - timedelta(days=1)).strftime("%Y-%m-%d")
            else:
                rec.date_start = rec.date.strftime('%Y-%m-%d') + str(" 06:00:00")
                rec.date_end = (rec.date + timedelta(days=1)).strftime("%Y-%m-%d") + str(" 05:59:59")


    def get_employee_by_user(self,id_user):
        emp = self.env['hr.employee'].search([('user_id','=',id_user)])
        for e in emp:
            return e.id
        return False

    def get_user_by_employee(self,employee_id):
        emp = self.env['hr.employee'].browse(employee_id)
        for e in emp:
            return e.user_id.id
        return False


    def print_report(self):
        data = {
            "ids": self.ids,
            "model": "hotel.folio",
            "form": self.read(["date_start", "date_end"])[0],
        }
        return self.env.ref("hotel.report_hotel_management").report_action(
            self, data=data
        )


    def get_solde(self, dte, id_folio_line):
        backup = self.env['hotel.folio.room.backup'].search([('date','=',dte),('folio_line_id','=',id_folio_line)])
        for bk in backup:
            return bk.solde
        hotel_line = self.env['hotel.folio.line'].search([('id','=',id_folio_line)])
        for bk in backup:
            return bk.solde
        return 0


    def get_conso_day(self,dte, id_folio):
        folio = self.env['hotel.folio'].browse(id_folio)
        somme = 0
        for fl in folio:
            for pos in fl.pos_order_folio:
                if pos.date_order.strftime("%Y-%m-%d") == dte:
                    somme += pos.amount_total
        return somme


    def get_deposit_day(self,dte, id_folio):
        folio = self.env['hotel.folio'].browse(id_folio)
        somme = 0
        for fl in folio:
            payments = self.env['account.payment'].search([('date','>=',dte),('folio_id','=',id_folio)])
            for pay in payments:
                somme += pay.amount
        return somme

    def get_deposit_day_folio(self,id_folio):
        folio = self.env['hotel.folio'].browse(id_folio)
        somme = 0
        for fl in folio:
            payments = self.env['account.payment'].search([('date','>=',dte),('folio_id','=',id_folio)])
            for pay in payments:
                somme += pay.amount
        return somme

    def get_rapport_planning_room_day_pass(self, dte):
        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        nb_total = 0

        val_create = []

        j = datetime.strptime(dte, "%Y-%m-%d")

        last_j = j - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 05:59:00")

        j_in_day = last_j.strftime('%Y-%m-%d')  # Date du planning

        j_in = j - timedelta(days=2)  # Date veille du planning
        j_in = j_in.strftime('%Y-%m-%d')

        j_v = j.strftime('%Y-%m-%d') + str(" 05:59:00")

        total_somme_pu = 0
        total_somme_cons = 0
        total_somme_all = 0
        total_somme_deposit = 0
        total_somme_global = 0
        total_somme_solde = 0
        total_somme_global_cons = 0

        solde_j_1 = 0
        total_solde_j_1 = 0
        deposit_j = 0
        total_deposit_j = 0
        cons_j = 0
        total_cons_j = 0
        global_j = 0
        total_global_j = 0
        solde_j = 0
        total_solde_j = 0

        # GET FOLIO DONE AFTER 13
        j_v_13_after = last_j.strftime('%Y-%m-%d') + str(" 14:00:00")

        if self.agence_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done']),('agence_id', '=', self.agence_id.id)])

        if self.work_place_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done']), ('agence_id', '=', self.agence_id.id),
                                                     ('work_place_id', '=', self.work_place_id.id)])
        if not self.agence_id   and not self.work_place_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done'])])

        for folio in folios:
            for folio_line in folio.room_line_ids:
                if folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v_13_after and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v:  # folio_line.folio_id.state in ['sent', 'sale']:#and
                    rooms = self.env['hotel.room'].search(
                        ['|', ('product_id', '=', folio_line.product_id.id), ('name', '=', folio_line.product_id.name)])
                    solde_j_1 = int(self.get_solde(j_in, folio_line.id))
                    total_solde_j_1 += solde_j_1
                    deposit_j = int(self.get_deposit_day(j_in_day, folio_line.folio_id.id))
                    total_deposit_j += deposit_j
                    cons_j = int(self.get_conso_day(j_in_day, folio_line.folio_id.id))
                    total_cons_j += cons_j
                    global_j = int(folio_line.price_unit + solde_j_1 + cons_j)
                    total_global_j += global_j
                    solde_j = int(global_j - deposit_j)
                    total_solde_j += solde_j
                    for room in rooms:
                        ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                      'etage': (room.floor_id.name or ""),
                                      'chambre': room.name,
                                      'type': room.room_categ_id.name,
                                      'etat': 'liberé',
                                      'pu': folio_line.price_unit * (1 - folio_line.discount/100),
                                      'qty_cons': max(
                                          (datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                          1),
                                      'qty_total': folio_line.product_uom_qty,
                                      'total_cons': folio_line.price_unit * max(
                                          (datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                          1) * (1 - folio_line.discount / 100),
                                      'total_all': folio_line.price_unit * folio_line.product_uom_qty,
                                      'client': folio_line.folio_id.partner_id.name,
                                      'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                      'solde': int(folio_line.folio_id.solde_folio),
                                      'deposit': int(folio_line.folio_id.payment_amount),
                                      'global': int(folio_line.folio_id.amount_total_folio),
                                      'global_cons': int(folio_line.price_unit * max(
                                          (datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                          1) * (
                                                                 1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()),
                                      'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                      'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                      'solde_j_1': solde_j_1,
                                      'deposit_j': deposit_j,
                                      'cons_j': cons_j,
                                      'global_j': global_j,
                                      'solde_j': solde_j,
                                      'duree': folio_line.product_uom_qty,
                                      'is_take_after_close': 'ok',
                                      })
                        val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                           "folio_id": folio_line.folio_id.id,
                                           "folio_line_id": folio_line.id,
                                           "date": last_j.strftime('%Y-%m-%d'),
                                           "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                           "room_id": room.id,
                                           "room_type_id": room.room_categ_id.id,
                                           "room_status": 'liberé',
                                           "partner_id": folio_line.folio_id.partner_id.id,
                                           "partner_company_id": (folio_line.folio_id.partner_company_id.id or False),
                                           "checkin_date": folio_line.checkin_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "checkout_date": folio_line.checkout_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "room_price": folio_line.price_unit * (1 - folio_line.discount/100),
                                           "duration_cons": max(
                                               (datetime.strptime(j_v,
                                                                  "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                               1),
                                           "duration_total": folio_line.product_uom_qty,
                                           "amount_cons": folio_line.price_unit * max(
                                               (datetime.strptime(j_v,
                                                                  "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                               1) * (1 - folio_line.discount / 100),
                                           "amount_total": folio_line.price_unit * folio_line.product_uom_qty,
                                           "amount_global": (folio_line.folio_id.amount_total_folio),
                                           "global_cons": int(folio_line.price_unit * max(
                                               (datetime.strptime(j_v,
                                                                  "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                               1) * (
                                                                      1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()),
                                           "amount_deposit": (folio_line.folio_id.payment_amount),
                                           "solde": (folio_line.folio_id.solde_folio),
                                           "is_take_after_close": True,
                                           })
                        # nb_occupe += 1
                        # nb_total += 1
                        total_somme_pu += folio_line.price_unit * (1 - folio_line.discount/100)
                        total_somme_cons += folio_line.price_unit * (
                                datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days * (
                                                    1 - folio_line.discount / 100)
                        total_somme_all += folio_line.price_unit * folio_line.product_uom_qty
                        total_somme_solde += folio_line.folio_id.solde_folio
                        total_somme_deposit += folio_line.folio_id.payment_amount
                        total_somme_global += folio_line.folio_id.amount_total_folio
                        total_somme_global_cons += folio_line.price_unit * (
                                datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days * (
                                                           1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()

        total = []
        total.append(
            {'total_dispo': nb_dispo, 'total_occupe': nb_occupe,
             'total_reserve': nb_reserve, 'total_hs': nb_hs, 'total_room': nb_total,
             'total_somme_pu': total_somme_pu,
             'total_somme_cons': total_somme_cons,
             'total_somme_all': total_somme_all,
             'total_somme_deposit': total_somme_deposit,
             'total_somme_global': total_somme_global,
             'total_somme_global_cons': total_somme_global_cons,
             'total_somme_solde': total_somme_solde,
             'total_solde_j_1': total_solde_j_1,
             'total_solde_j': total_solde_j,
             'total_cons_j': total_cons_j,
             'total_global_j': total_global_j,
             'total_deposit_j': total_deposit_j,
             })
        list_all.append({'ligne': ligne, 'total': total, 'val_create': val_create,
                         'date_deb':j_v_in,'date_fin':j_v,'last_j':last_j.strftime("%d-%m-%Y")})
        # self.report_data = json.dumps(list_all)
        return list_all



    def get_rapport_planning_room(self):
        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        nb_total = 0

        val_create = []

        # j = date.today().strftime('%Y-%m-%d')
        j = self.date.strftime('%Y-%m-%d')

        # last_j = date.today() - timedelta(days=1)
        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 05:59:00")

        j_in_day = last_j.strftime('%Y-%m-%d')#Date du planning

        j_in = self.date - timedelta(days=2) #Date veille du planning
        j_in = j_in.strftime('%Y-%m-%d')

        j_v = j + str(" 05:59:00")
        j_v_c = j + str(" 05:59:00")

        self.date_in = datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S")
        self.date_out = datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S")

        total_somme_pu = 0
        total_somme_cons = 0
        total_somme_all = 0
        total_somme_deposit = 0
        total_somme_global = 0
        total_somme_solde = 0
        total_somme_global_cons = 0

        solde_j_1 = 0
        total_solde_j_1 = 0
        deposit_j = 0
        total_deposit_j = 0
        cons_j = 0
        total_cons_j = 0
        global_j = 0
        total_global_j = 0
        solde_j = 0
        total_solde_j = 0

        self.env['hotel.room'].sudo().set_room_available_from_folio()
        if self.agence_id:
            rooms = self.env['hotel.room'].search([('agence_id', '=', self.agence_id.id)], order="name asc")

        if self.work_place_id:
            rooms = self.env['hotel.room'].search(
                [('agence_id', '=', self.agence_id.id),
                 ('work_place_id', '=', self.work_place_id.id)],
                order="name asc")
        if not self.agence_id and not self.work_place_id:
            rooms = self.env['hotel.room'].search([], order="name asc")
        for room in rooms:
            solde_j_1 = 0
            deposit_j = 0
            cons_j = 0
            global_j = 0
            solde_j = 0
            if room.status == "occupied":
                folios = self.env['hotel.folio'].search([('state', 'in',['sent', 'sale'])])
                # folio_lines = self.env['hotel.folio.line'].search([('product_id', '=', room.product_id.id)])
                for folio in folios:
                    for folio_line in folio.room_line_ids:
                        if (folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v or folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v_in) and folio_line.product_id.id == room.product_id.id : #folio_line.folio_id.state in ['sent', 'sale']:#and
                            folio_line.folio_id.update_compute()
                            # folio_line.folio_id.set_room_available_from_folio()
                            solde_j_1 = int(self.get_solde(j_in, folio_line.id))
                            total_solde_j_1 += solde_j_1
                            deposit_j = int(self.get_deposit_day(j_in_day, folio_line.folio_id.id))
                            total_deposit_j += deposit_j
                            cons_j = int(self.get_conso_day(j_in_day, folio_line.folio_id.id))
                            total_cons_j += cons_j
                            global_j = int(folio_line.price_unit + solde_j_1 + cons_j)
                            total_global_j += global_j
                            solde_j = int(global_j - deposit_j)
                            total_solde_j += solde_j

                            ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                          'etage':  (room.floor_id.name or ""),
                                          'chambre': room.name,
                                          'type': room.room_categ_id.name,
                                          'etat': 'occupée',
                                          'pu':folio_line.price_unit * (1 - folio_line.discount/100),
                                          'qty_cons': folio_line.product_uom_qty, # max((datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,1),
                                          'qty_total': folio_line.product_uom_qty,
                                          'total_cons':folio_line.price_unit * folio_line.product_uom_qty  * (1 - folio_line.discount/100),
                                          'total_all':folio_line.price_unit*folio_line.product_uom_qty,
                                          'client': folio_line.folio_id.partner_id.name,
                                          'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                          'solde':int(folio_line.folio_id.solde_folio),
                                          'solde_j_1': solde_j_1,
                                          'deposit_j': deposit_j,
                                          'cons_j': cons_j,
                                          'global_j': global_j,
                                          'solde_j': solde_j,
                                          'deposit':int(folio_line.folio_id.payment_amount),
                                          'global':int(folio_line.folio_id.amount_total_folio),
                                          'global_cons':int( folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount/100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()  ),
                                          'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                          'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                          'duree': folio_line.product_uom_qty,
                                          'is_take_after_close': '',
                                          })
                            val_create.append({"name": "backup "+room.name+" "+last_j.strftime('%d-%m-%Y'),
                                               "folio_id": folio_line.folio_id.id,
                                               "folio_line_id": folio_line.id,
                                               "date" :last_j.strftime('%Y-%m-%d'),
                                               "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                               "room_id": room.id,
                                               "room_type_id": room.room_categ_id.id,
                                               "room_status":"occupied",
                                               "partner_id": folio_line.folio_id.partner_id.id,
                                               "partner_company_id": (folio_line.folio_id.partner_company_id.id or False),
                                               "checkin_date": folio_line.checkin_date.strftime('%Y-%m-%d %H:%M:%S'),
                                               "checkout_date": folio_line.checkout_date.strftime('%Y-%m-%d %H:%M:%S'),
                                               "room_price" : folio_line.price_unit * (1 - folio_line.discount/100),
                                               "duration_cons": folio_line.product_uom_qty,
                                               "duration_total": folio_line.product_uom_qty,
                                               "amount_cons" : folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount/100),
                                               "amount_total" : folio_line.price_unit*folio_line.product_uom_qty,
                                               "amount_global": (folio_line.folio_id.amount_total_folio),
                                               "global_cons": int(folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()),
                                               "amount_deposit" :(folio_line.folio_id.payment_amount),
                                               "solde": (folio_line.folio_id.solde_folio),
                                               "agence_id": folio_line.folio_id.agence_id.id
                                               })
                            nb_occupe += 1
                            nb_total += 1
                            total_somme_pu += folio_line.price_unit * (1 - folio_line.discount/100)
                            total_somme_cons += folio_line.price_unit * folio_line.product_uom_qty *  (1 - folio_line.discount / 100)
                            total_somme_all += folio_line.price_unit*folio_line.product_uom_qty
                            total_somme_solde += folio_line.folio_id.solde_folio
                            total_somme_deposit += folio_line.folio_id.payment_amount
                            total_somme_global += folio_line.folio_id.amount_total_folio
                            total_somme_global_cons += folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()

            if room.status == "reserved" or room.is_reservation:
                folio_lines = self.env['hotel.folio.line'].search([('product_id', '=', room.product_id.id)])
                for folio_line in folio_lines:
                    if folio_line.folio_id.state in ['draft']:
                        folio_line.folio_id.update_compute()
                        ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                      'etage':  (room.floor_id.name or ""),
                                      'chambre': room.name,
                                      'type': room.room_categ_id.name,
                                      'etat': 'reservée',
                                      'pu': 0,#room.list_price
                                      'qty_cons': 0,
                                      'qty_total': folio_line.product_uom_qty,
                                      'total_cons': 0,
                                      'total_all': 0,
                                      'solde': 0,
                                      'deposit':0,
                                      'global':0,
                                      'global_cons':0,
                                      'solde_j_1': solde_j_1,
                                      'deposit_j': deposit_j,
                                      'cons_j': cons_j,
                                      'global_j': global_j,
                                      'solde_j': solde_j,
                                      'client': folio_line.folio_id.partner_id.name,
                                      'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                      'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                      'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                      'duree': folio_line.product_uom_qty,
                                      'is_take_after_close': '',
                                      })
                        val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                           "folio_id": folio_line.folio_id.id,
                                           "folio_line_id": folio_line.id,
                                           "date": last_j.strftime('%Y-%m-%d'),
                                           "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                           "room_id": room.id,
                                           "room_type_id": room.room_categ_id.id,
                                           "room_status": "reserved",
                                           "partner_id": folio_line.folio_id.partner_id.id,
                                           "partner_company_id": (folio_line.folio_id.partner_company_id.id or False),
                                           "checkin_date": folio_line.checkin_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "checkout_date": folio_line.checkout_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "room_price": 0,#
                                           "duration_cons": 0,
                                           "duration_total": 0,
                                           "amount_cons": 0,
                                           "amount_total": 0,
                                           "amount_global": 0,
                                           "amount_deposit": 0,
                                           "solde": 0,
                                           "agence_id": folio_line.folio_id.agence_id.id
                                           })

                        nb_reserve += 1
                        nb_total += 1

            if room.status == "available":
                ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                              'etage':  (room.floor_id.name or ""),
                              'chambre': room.name,
                              'type': room.room_categ_id.name,
                              'etat': 'disponible',
                              'pu': 0, #room.list_price
                              'qty_cons': 0,
                              'qty_total': 0,
                              'total_cons': 0,
                              'total_all': 0,
                              'solde': 0,
                              'deposit': 0,
                              'global': 0,
                              'global_cons': 0,
                              'solde_j_1': solde_j_1,
                              'deposit_j': deposit_j,
                              'cons_j': cons_j,
                              'global_j': global_j,
                              'solde_j': solde_j,
                              'client': '',
                              'societe': '',
                              'checkin_date': '',
                              'checkout_date': '',
                              'duree': '',
                              'is_take_after_close': '',
                              })
                val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                   "folio_id": False,
                                   "folio_line_id": False,
                                   "date": last_j.strftime('%Y-%m-%d'),
                                   "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                   "room_id": room.id,
                                   "room_type_id": room.room_categ_id.id,
                                   "room_status": "available",
                                   "partner_id": False,
                                   "partner_company_id": False,
                                   "checkin_date": False,
                                   "checkout_date": False,
                                   "room_price": 0,#room.list_price
                                   "duration_cons": 0,
                                   "duration_total": 0,
                                   "amount_cons": 0,
                                   "amount_total": 0,
                                   "amount_global": 0,
                                   "amount_deposit": 0,
                                   "solde": 0,
                                   "agence_id":room.agence_id.id
                                   })
                nb_dispo += 1
                nb_total += 1

            if room.status == "hs":
                ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                              'etage':  (room.floor_id.name or ""),
                              'chambre': room.name,
                              'type': room.room_categ_id.name,
                              'etat': 'hors service',
                              'pu': 0,#room.list_price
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
                              'solde_j_1': solde_j_1,
                              'deposit_j': deposit_j,
                              'cons_j': cons_j,
                              'global_j': global_j,
                              'solde_j': solde_j,
                              'checkin_date': '',
                              'checkout_date': '',
                              'duree': '',
                              'is_take_after_close': '',
                              })
                val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                   "folio_id": False,
                                   "folio_line_id": False,
                                   "date": last_j.strftime('%Y-%m-%d'),
                                   "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                   "room_id": room.id,
                                   "room_type_id": room.room_categ_id.id,
                                   "room_status": room.status,
                                   "partner_id": False,
                                   "partner_company_id": False,
                                   "checkin_date": False,
                                   "checkout_date": False,
                                   "room_price": 0,#room.list_price
                                   "duration_cons": 0,
                                   "duration_total": 0,
                                   "amount_cons": 0,
                                   "amount_total": 0,
                                   "amount_global": 0,
                                   "amount_deposit": 0,
                                   "solde": 0,
                                   "agence_id": room.agence_id.id
                                   })
                nb_hs += 1
                nb_total += 1

        #GET FOLIO DONE AFTER 13
        j_v_13_after = last_j.strftime('%Y-%m-%d') + str(" 14:00:00")
        if self.agence_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done']),('agence_id', '=', self.agence_id.id)])
        if self.work_place_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done']),('agence_id', '=', self.agence_id.id),('work_place_id', '=', self.work_place_id.id)])
        if not self.agence_id and not self.work_place_id:
            folios = self.env['hotel.folio'].search([('state', 'in', ['done'])])
        for folio in folios:
            for folio_line in folio.room_line_ids:
                if folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v_13_after:  # folio_line.folio_id.state in ['sent', 'sale']:#and
                    rooms = self.env['hotel.room'].search(['|', ('product_id', '=', folio_line.product_id.id), ('name', '=', folio_line.product_id.name)])
                    solde_j_1 = int(self.get_solde(j_in, folio_line.id))
                    total_solde_j_1 += solde_j_1
                    deposit_j = int(self.get_deposit_day(j_in_day, folio_line.folio_id.id))
                    total_deposit_j += deposit_j
                    cons_j = int(self.get_conso_day(j_in_day, folio_line.folio_id.id))
                    total_cons_j += cons_j
                    global_j = int(folio_line.price_unit + solde_j_1 + cons_j)
                    total_global_j += global_j
                    solde_j = int(global_j - deposit_j)
                    total_solde_j += solde_j
                    for room in rooms:
                        ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                      'etage': (room.floor_id.name or ""),
                                      'chambre': room.name,
                                      'type': room.room_categ_id.name,
                                      'etat': 'liberé',
                                      'pu': folio_line.price_unit * (1 - folio_line.discount/100),
                                      'qty_cons': max((datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days, 1),
                                      'qty_total': folio_line.product_uom_qty,
                                      'total_cons': folio_line.price_unit * folio_line.product_uom_qty  * (1 - folio_line.discount/100),
                                      'total_all': folio_line.price_unit * folio_line.product_uom_qty,
                                      'client': folio_line.folio_id.partner_id.name,
                                      'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                      'solde': int(folio_line.folio_id.solde_folio),
                                      'deposit': int(folio_line.folio_id.payment_amount),
                                      'global': int(folio_line.folio_id.amount_total_folio),
                                      'global_cons':int( folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount/100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()  ),
                                      'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                      'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                      'solde_j_1': solde_j_1,
                                      'deposit_j': deposit_j,
                                      'cons_j': cons_j,
                                      'global_j': global_j,
                                      'solde_j': solde_j,
                                      'duree': folio_line.product_uom_qty,
                                      'is_take_after_close': 'ok',
                                      })
                        val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                           "folio_id": folio_line.folio_id.id,
                                           "folio_line_id": folio_line.id,
                                           "date": last_j.strftime('%Y-%m-%d'),
                                           "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                           "room_id": room.id,
                                           "room_type_id": room.room_categ_id.id,
                                           "room_status": 'liberé',
                                           "partner_id": folio_line.folio_id.partner_id.id,
                                           "partner_company_id": (folio_line.folio_id.partner_company_id.id or False),
                                           "checkin_date": folio_line.checkin_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "checkout_date": folio_line.checkout_date.strftime('%Y-%m-%d %H:%M:%S'),
                                           "room_price": folio_line.price_unit * (1 - folio_line.discount/100),
                                           "duration_cons": max(
                                               (datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,
                                               1),
                                           "duration_total": folio_line.product_uom_qty,
                                           "amount_cons": folio_line.price_unit * folio_line.product_uom_qty  * (1 - folio_line.discount/100),
                                           "amount_total": folio_line.price_unit * folio_line.product_uom_qty,
                                           "amount_global": (folio_line.folio_id.amount_total_folio),
                                           'global_cons':int( folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount/100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()  ),
                                           "amount_deposit": (folio_line.folio_id.payment_amount),
                                           "solde": (folio_line.folio_id.solde_folio),
                                           "is_take_after_close": True,
                                           "agence_id": folio_line.folio_id.agence_id.id
                                           })
                        nb_occupe += 1
                        nb_total += 1
                        total_somme_pu += folio_line.price_unit * (1 - folio_line.discount/100)
                        total_somme_cons += folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount / 100)
                        total_somme_all += folio_line.price_unit * folio_line.product_uom_qty
                        total_somme_solde += folio_line.folio_id.solde_folio
                        total_somme_deposit += folio_line.folio_id.payment_amount
                        total_somme_global += folio_line.folio_id.amount_total_folio
                        total_somme_global_cons += folio_line.price_unit * folio_line.product_uom_qty * (
                                    1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()


        total = []
        total.append(
            {'total_dispo': nb_dispo,
             'total_occupe': nb_occupe,
             'total_reserve': nb_reserve,
             'total_hs': nb_hs,'total_room':nb_total,
             'total_somme_pu':total_somme_pu,
             'total_somme_cons':total_somme_cons,
             'total_somme_all':total_somme_all,
             'total_somme_deposit':total_somme_deposit,
             'total_somme_global':total_somme_global,
             'total_somme_global_cons':total_somme_global_cons,
             'total_somme_solde':total_somme_solde,
             'total_solde_j_1':total_solde_j_1,
             'total_solde_j':total_solde_j,
             'total_cons_j':total_cons_j,
             'total_global_j':total_global_j,
             'total_deposit_j':total_deposit_j,
             })
        list_all.append({'ligne': ligne, 'total': total, 'val_create': val_create,
                         'date_deb':j_v_in,'date_fin':j_v})
        # self.report_data = json.dumps(list_all)
        return list_all


    def get_rapport_planning_room_day_choice(self, dte):
        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        nb_total = 0

        val_create = []

        # j = date.today().strftime('%Y-%m-%d')
        j = dte.strftime('%Y-%m-%d')

        # last_j = date.today() - timedelta(days=1)
        last_j = dte - timedelta(days=0)



        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 05:59:00")

        j_in_day = last_j.strftime('%Y-%m-%d')#Date du planning

        j_in = dte - timedelta(days=2) #Date veille du planning
        j_in = j_in.strftime('%Y-%m-%d')

        j_v = dte.strftime('%Y-%m-%d') + str(" 13:00:00")
        j_v_siete = dte.strftime('%Y-%m-%d') + str(" 12:00:00")
        j_v_siete2 = dte.strftime('%Y-%m-%d') + str(" 13:00:00")
        next = dte + timedelta(days=1)
        j_v2 = next.strftime('%Y-%m-%d') + str(" 12:00:00")
        j_v2_next_10 = next.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v2_13 = dte.strftime('%Y-%m-%d') + str(" 13:00:00")
        j_v_7 = dte.strftime('%Y-%m-%d') + str(" 07:00:00")
        j_v_entre_tardif = dte.strftime('%Y-%m-%d') + str(" 23:00:00")
        j_v2_tardif = dte.strftime('%Y-%m-%d') + str(" 23:00:00")
        j_v3_siste = dte.strftime('%Y-%m-%d') + str(" 23:00:00")

        total_somme_pu = 0
        total_somme_cons = 0
        total_somme_all = 0
        total_somme_deposit = 0
        total_somme_global = 0
        total_somme_solde = 0
        total_somme_global_cons = 0

        solde_j_1 = 0
        total_solde_j_1 = 0
        deposit_j = 0
        total_deposit_j = 0
        cons_j = 0
        total_cons_j = 0
        global_j = 0
        total_global_j = 0
        solde_j = 0
        total_solde_j = 0

        if self.agence_id:
            rooms = self.env['hotel.room'].search([('agence_id', '=', self.agence_id.id)], order="name asc")

        if self.work_place_id:
            rooms = self.env['hotel.room'].search(
                [('agence_id', '=', self.agence_id.id),
                 ('work_place_id', '=', self.work_place_id.id)],
                order="name asc")
        if not self.agence_id and not self.work_place_id:
            rooms = self.env['hotel.room'].search([], order="name asc")
        list_room = []
        for room in rooms:
            solde_j_1 = 0
            deposit_j = 0
            cons_j = 0
            global_j = 0
            solde_j = 0
            _logger.info("j_v........"+str(j_v))
            _logger.info("j_v2........"+str(j_v2))
            _logger.info("j_v_siete........"+str(j_v_siete))
            _logger.info("j_v2_13........"+str(j_v2_13))
            _logger.info("j_v2_tardif........"+str(j_v2_tardif))
            _logger.info("j_v3_siste........"+str(j_v3_siste))
            _logger.info("j_v_7........"+str(j_v_7))
            _logger.info("j_v_entre_tardif........"+str(j_v_entre_tardif))
            folio_lines = self.env['hotel.folio.line'].search([('room_id','=',room.id)]) #('checkin_date','>=',j_v),('checkout_date','<=',j_v2),

            for folio_line in folio_lines:
                _logger.info("folio_line..ID......" + str(folio_line.id))
                _logger.info("folio_line..name......" + str(folio_line.name))
                _logger.info("folio_line..partner......" + str(folio_line.folio_id.partner_id.name))
                _logger.info("folio_line..checkin_date......" + str(folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S")))
                _logger.info("folio_line..checkout_date......" + str(folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S")))

                if folio_line.folio_id.state not in ['cancel','draft'] and ( (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v and j_v2 <= folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S"))
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v_entre_tardif and j_v2_next_10 <= folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v and j_v2_next_10 <= folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") == j_v and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v3_siste )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") == j_v_siete and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v3_siste )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") == j_v_siete2 and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v3_siste )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v_7 and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v2_tardif )
                                                                             or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v and  folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v2_13 and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v2_tardif )  )  :# and folio_line.product_id.id == room.product_id.id:
                    _logger.info("j_v.....XXXXXXXXXXXXXXXXXXXXXXXXXXXXX..." + str(folio_line))
                    list_room.append(room.id)
                    folio_line.folio_id.update_compute()
                    # folio_line.folio_id.set_room_available_from_folio()
                    solde_j_1 = int(self.get_solde(j_in, folio_line.id))
                    total_solde_j_1 += solde_j_1
                    deposit_j = int(self.get_deposit_day(j_in_day, folio_line.folio_id.id))
                    total_deposit_j += deposit_j
                    cons_j = int(self.get_conso_day(j_in_day, folio_line.folio_id.id))
                    total_cons_j += cons_j
                    global_j = int(folio_line.price_unit + solde_j_1 + cons_j)
                    total_global_j += global_j
                    solde_j = int(global_j - deposit_j)
                    total_solde_j += solde_j

                    #check status
                    status = "occupied"
                    etat = "occupéé"
                    if (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") >= j_v_7 and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v2_tardif ) or (folio_line.checkin_date.strftime("%Y-%m-%d %H:%M:%S") == j_v and folio_line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") <= j_v3_siste ):
                        status = "liberé"
                        etat = "liberé"

                    ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                  'etage':  (room.floor_id.name or ""),
                                  'chambre': room.name,
                                  'type': room.room_categ_id.name,
                                  'etat': etat,
                                  'pu':folio_line.price_unit * (1 - folio_line.discount/100),
                                  'qty_cons': 1, # max((datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,1),
                                  'qty_total': 1,
                                  'total_cons':folio_line.price_unit * 1 * (1 - folio_line.discount/100),
                                  'total_all':folio_line.price_unit * 1,
                                  'client': folio_line.folio_id.partner_id.name,
                                  'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                  'solde':int(folio_line.folio_id.solde_folio),
                                  'solde_j_1': solde_j_1,
                                  'deposit_j': deposit_j,
                                  'cons_j': cons_j,
                                  'global_j': global_j,
                                  'solde_j': solde_j,
                                  'deposit':int(folio_line.folio_id.payment_amount),
                                  'global':int(folio_line.folio_id.amount_total_folio),
                                  'global_cons':int( folio_line.price_unit * 1 * (1 - folio_line.discount/100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()  ),
                                  'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                  'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                  'duree': 1,
                                  'is_take_after_close': '',
                                  })
                    val_create.append({"name": "backup "+room.name+" "+last_j.strftime('%d-%m-%Y'),
                                       "folio_id": folio_line.folio_id.id,
                                       "folio_line_id": folio_line.id,
                                       "date" :last_j.strftime('%Y-%m-%d'),
                                       "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                       "room_id": room.id,
                                       "room_type_id": room.room_categ_id.id,
                                       "room_status": status,
                                       "partner_id": folio_line.folio_id.partner_id.id,
                                       "partner_company_id": (folio_line.folio_id.partner_company_id.id or False),
                                       "checkin_date": folio_line.checkin_date.strftime('%Y-%m-%d %H:%M:%S'),
                                       "checkout_date": folio_line.checkout_date.strftime('%Y-%m-%d %H:%M:%S'),
                                       "room_price" : folio_line.price_unit * (1 - folio_line.discount/100),
                                       "duration_cons": 1, #folio_line.product_uom_qty,
                                       "duration_total": 1,
                                       "amount_cons" : folio_line.price_unit * 1 * (1 - folio_line.discount/100),
                                       "amount_total" : folio_line.price_unit * 1,
                                       "amount_global": (folio_line.folio_id.amount_total_folio),
                                       "global_cons": int(folio_line.price_unit * 1 * (1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()),
                                       "amount_deposit" :(folio_line.folio_id.payment_amount),
                                       "solde": (folio_line.folio_id.solde_folio),
                                       "agence_id": folio_line.folio_id.agence_id.id
                                       })
                    nb_occupe += 1
                    nb_total += 1
                    total_somme_pu += folio_line.price_unit * (1 - folio_line.discount/100)
                    total_somme_cons += folio_line.price_unit * folio_line.product_uom_qty *  (1 - folio_line.discount / 100)
                    total_somme_all += folio_line.price_unit*folio_line.product_uom_qty
                    total_somme_solde += folio_line.folio_id.solde_folio
                    total_somme_deposit += folio_line.folio_id.payment_amount
                    total_somme_global += folio_line.folio_id.amount_total_folio
                    total_somme_global_cons += folio_line.price_unit * folio_line.product_uom_qty * (1 - folio_line.discount / 100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()

        for room in rooms:
            if room.id not in list_room:
                ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                              'etage':  (room.floor_id.name or ""),
                              'chambre': room.name,
                              'type': room.room_categ_id.name,
                              'etat': 'disponible',
                              'pu': 0, #room.list_price
                              'qty_cons': 0,
                              'qty_total': 0,
                              'total_cons': 0,
                              'total_all': 0,
                              'solde': 0,
                              'deposit': 0,
                              'global': 0,
                              'global_cons': 0,
                              'solde_j_1': solde_j_1,
                              'deposit_j': deposit_j,
                              'cons_j': cons_j,
                              'global_j': global_j,
                              'solde_j': solde_j,
                              'client': '',
                              'societe': '',
                              'checkin_date': '',
                              'checkout_date': '',
                              'duree': '',
                              'is_take_after_close': '',
                              })
                val_create.append({"name": "backup " + room.name + " " + last_j.strftime('%d-%m-%Y'),
                                   "folio_id": False,
                                   "folio_line_id": False,
                                   "date": last_j.strftime('%Y-%m-%d'),
                                   "date_time": datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S"),
                                   "room_id": room.id,
                                   "room_type_id": room.room_categ_id.id,
                                   "room_status": "available",
                                   "partner_id": False,
                                   "partner_company_id": False,
                                   "checkin_date": False,
                                   "checkout_date": False,
                                   "room_price": 0,#room.list_price
                                   "duration_cons": 0,
                                   "duration_total": 0,
                                   "amount_cons": 0,
                                   "amount_total": 0,
                                   "amount_global": 0,
                                   "amount_deposit": 0,
                                   "solde": 0,
                                   "agence_id":room.agence_id.id
                                   })

                nb_dispo += 1
                nb_total += 1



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
             'total_solde_j_1':total_solde_j_1,
             'total_solde_j':total_solde_j,
             'total_cons_j':total_cons_j,
             'total_global_j':total_global_j,
             'total_deposit_j':total_deposit_j,
             })
        list_all.append({'ligne': ligne, 'total': total, 'val_create': val_create,
                         'date_deb':j_v_in,'date_fin':j_v})
        # self.report_data = json.dumps(list_all)
        _logger.info("list_all..........value..create.........periodik........."+str(list_all))
        return list_all

    def get_rapport_planning_room_for_day_passed(self):
        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        nb_total = 0

        total_somme_pu = 0
        total_somme_cons = 0
        total_somme_all = 0
        total_somme_deposit = 0
        total_somme_global = 0
        total_somme_solde = 0
        total_somme_global_cons = 0
        status = ""
        checkin_date = ""
        checkout_date = ""
        is_take_after_close = ""
        pu = 0

        solde_j_1 = 0
        total_solde_j_1 = 0
        deposit_j = 0
        total_deposit_j = 0
        cons_j = 0
        total_cons_j = 0
        global_j = 0
        total_global_j = 0
        solde_j = 0
        total_solde_j = 0

        last_j = self.date - timedelta(days=1)
        j = last_j.strftime('%Y-%m-%d')

        j_in_day = last_j.strftime('%Y-%m-%d')  # Date du planning

        j_in = self.date - timedelta(days=2)  # Date veille du planning
        j_in = j_in.strftime('%Y-%m-%d')

        j_v_in = (self.date - timedelta(days=2)).strftime('%Y-%m-%d') + str(" 05:59:00")
        j_v_out = (self.date - timedelta(days=1)).strftime('%Y-%m-%d') + str(" 05:59:00")

        self.date_in = datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S")
        self.date_out = datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S")

        # _logger.info("Date............."+str(j))
        if self.agence_id:
            back_room_planning = self.env['hotel.folio.room.backup'].search([('date','=',j),
                                                                             ('agence_id','=',self.agence_id.id)], order="id asc")
        if self.work_place_id:
            back_room_planning = self.env['hotel.folio.room.backup'].search([('date', '=', j),
                                                                             ('agence_id', '=', self.agence_id.id),
                                                                             ('work_place_id', '=',
                                                                              self.work_place_id.id)], order="id asc")
        if not self.agence_id and not self.work_place_id:
            back_room_planning = self.env['hotel.folio.room.backup'].search([('date','=',j)], order="id asc")

        for b_planing in back_room_planning:

            solde_j_1 = int(self.get_solde(j_in, b_planing.folio_line_id.id))
            total_solde_j_1 += solde_j_1
            deposit_j = int(self.get_deposit_day(j_in_day, b_planing.folio_id.id))
            total_deposit_j += deposit_j
            cons_j = int(self.get_conso_day(j_in_day, b_planing.folio_id.id))
            total_cons_j += cons_j
            global_j = int(b_planing.room_price + solde_j_1 + cons_j)
            total_global_j += global_j
            solde_j = int(global_j - deposit_j)
            total_solde_j += solde_j

            if b_planing.room_status == "available":
                status = "disponible"
                nb_dispo += 1
            if b_planing.room_status in  ["occupied"]:
                status = "occupée"
                nb_occupe += 1
                checkin_date = b_planing.checkin_date.strftime('%d-%m-%Y')
                checkout_date = b_planing.checkout_date.strftime('%d-%m-%Y')
                pu = b_planing.room_price
            if b_planing.room_status == "reserved":
                status = "reservée"
                nb_reserve += 1
            if b_planing.room_status == "hs":
                status = "hors service"
                nb_hs += 1
            if b_planing.room_status == "liberé":
                status = "liberé"
                nb_occupe += 1
                checkin_date = b_planing.checkin_date.strftime('%d-%m-%Y')
                checkout_date = b_planing.checkout_date.strftime('%d-%m-%Y')
                pu = b_planing.room_price
            if b_planing.is_take_after_close:
                is_take_after_close = 'ok'
            ligne.append({'batiment': (b_planing.room_id.floor_id.batiment_id.name or ""),
                          'etage': (b_planing.room_id.floor_id.name or ""),
                          'chambre': b_planing.room_id.name,
                          'type': b_planing.room_id.room_categ_id.name,
                          'etat': status,
                          'pu': b_planing.room_price,
                          'qty_cons':b_planing.duration_cons,
                          'qty_total': b_planing.duration_total,
                          'total_cons': int(b_planing.amount_cons),
                          'total_all': int(b_planing.amount_total),
                          'client': b_planing.partner_id.name,
                          'societe': b_planing.partner_company_id.name,
                          'solde': int(b_planing.solde),
                          'deposit': int(b_planing.amount_deposit),
                          'global': int(b_planing.amount_global),
                          'global_cons': int(b_planing.global_cons),
                          'checkin_date': checkin_date,
                          'checkout_date':checkout_date,
                          'duree': b_planing.duration_total,
                          'solde_j_1': solde_j_1,
                          'deposit_j': deposit_j,
                          'cons_j': cons_j,
                          'global_j': global_j,
                          'solde_j': solde_j,
                          'is_take_after_close':is_take_after_close,
                          })
            status = ""
            checkin_date = ""
            checkout_date = ""

            nb_total += 1
            if b_planing.room_status == "occupied" or b_planing.room_status == "liberé":
                total_somme_pu += pu
                total_somme_cons += b_planing.amount_cons
                total_somme_all += b_planing.amount_total
                total_somme_solde += b_planing.solde
                total_somme_deposit += b_planing.amount_deposit
                total_somme_global += b_planing.amount_global
                total_somme_global_cons += b_planing.global_cons

            pu = 0
        total = []
        total.append(
            {'total_dispo': nb_dispo,
             'total_occupe': nb_occupe,
             'total_reserve': nb_reserve,
             'total_hs': nb_hs,
             'total_room': nb_total,
             'total_somme_pu': total_somme_pu,
             'total_somme_cons': total_somme_cons,
             'total_somme_all': total_somme_all,
             'total_somme_deposit': total_somme_deposit,
             'total_somme_global': total_somme_global,
             'total_somme_global_cons': total_somme_global_cons,
             'total_somme_solde': total_somme_solde,
             'total_solde_j_1': total_solde_j_1,
             'total_solde_j': total_solde_j,
             'total_cons_j': total_cons_j,
             'total_global_j': total_global_j,
             'total_deposit_j': total_deposit_j,
             })
        list_all.append({'ligne': ligne, 'total': total,
                         'date_deb':j_v_in,'date_fin':j_v_out})
        # self.report_data = json.dumps(list_all)
        return list_all


    def separateur_millier(self, n, sep = "."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def button_print_planing_room(self):
        if self.date > date.today():
            # self.get_rapport_planning_room()
            return self.env.ref('hotel.room_planing_report').report_action(self.id)
        else:
            # self.get_rapport_planning_room_for_day_passed()
            return self.env.ref('hotel.room_planing_passed_day_report').report_action(self.id)


    def button_print_planing_room_choice_day(self):
        return self.env.ref('hotel.room_planing_report').report_action(self.id)



    def button_print_planing_daay_room(self):
        # self.get_rapport_planning_room_for_day_passed()
        return self.env.ref('hotel.room_planing_passed_day_report').report_action(self.id)

    def button_print_planing_day_single_room(self):
        if self.date > date.today():
            return self.env.ref('hotel.room_planing_single_report').report_action(self.id)
        else:
            return self.env.ref('hotel.room_planing_single_day_passed_report').report_action(self.id)




    def getNameDate(self, dat):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[parser.parse(dat).month - 1]
        d = parser.parse(dat).day
        y = parser.parse(dat).year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

    def get_amount_ttc_letter(self, nb):
        chn = ""
        if nb < 0:
            chn = "-"
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn


    def partner_views_check_in_folio_active(self):
        j = date.today().strftime('%Y-%m-%d')
        j_v_in = j + str(" 00:00:00")
        j_v_out = j + str(" 13:00:00")
        list_partner = []
        if self.agence_id:
            folio_list = self.env['hotel.folio'].search(['|',('state','in',['sent','sale']),('checkout_date', '>=', j_v_out),('agence_id','=',self.agence_id.id)])
        else:
            folio_list = self.env['hotel.folio'].search(['|',('state','in',['sent','sale']),('checkout_date', '>=', j_v_out)])
        for folio in folio_list:
            list_partner.append(folio.partner_id.id)

        return {
            'name': 'CLIENT EN COURS HOTEL',
            'res_model': 'res.partner',
            'view_type': 'list',
            'view_mode': 'tree,list',
            'context':"{}",
            'domain': "[('id', 'in', "+ str(list_partner)+ ")]",
            'type': 'ir.actions.act_window',
            'target': 'new'  # will open a popup with mail.message list
        }



    def get_partner_folio_come_out_today(self):
        j = date.today().strftime('%Y-%m-%d')

        j_v_in = j + str(" 13:00:00")
        j_v_out = j + str(" 13:00:00")

        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        if self.agence_id:
            rooms = self.env['hotel.room'].search([('agence_id', '=', self.env.user.branch_id.id)], order="name asc")
        else:
            rooms = self.env['hotel.room'].search([('agence_id', '=', self.agence_id.id)], order="name asc")
        for room in rooms:
            if room.status == "occupied":
                folios = self.env['hotel.folio'].search([('state', 'in', ['sent', 'sale'])])
                for folio in folios:
                    for folio_line in folio.room_line_ids:
                        folio_line.folio_id.update_compute()
                        if folio_line.checkout_date.strftime('%Y-%m-%d') == j and folio_line.product_id.id == room.product_id.id:  # folio_line.folio_id.state in ['sent', 'sale']:#and
                            ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                          'etage': (room.floor_id.name or ""),
                                          'chambre': room.name,
                                          'type': room.room_categ_id.name,
                                          'etat': 'occupée',
                                          'client': folio_line.folio_id.partner_id.name,
                                          'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                          'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                          'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                          'duree': folio_line.product_uom_qty,
                                          })
                            nb_occupe += 1

            if room.status == "reserved" or room.is_reservation:
                folio_lines = self.env['hotel.folio.line'].search([('product_id', '=', room.product_id.id)])
                for folio_line in folio_lines:
                    if folio_line.folio_id.checkout_date.strftime('%Y-%m-%d') <= j and folio_line.folio_id.state not in ['done']:
                        ligne.append({'batiment': (room.floor_id.batiment_id.name or ""),
                                      'etage': (room.floor_id.name or ""),
                                      'chambre': room.name,
                                      'type': room.room_categ_id.name,
                                      'etat': 'reservée',
                                      'client': folio_line.folio_id.partner_id.name,
                                      'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                      'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                      'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                      'duree': folio_line.product_uom_qty,
                                      })
                        nb_reserve += 1


        total = []
        total.append(
            {'total_dispo': nb_dispo, 'total_occupe': nb_occupe, 'total_reserve': nb_reserve, 'total_hs': nb_hs})
        list_all.append({'ligne': ligne, 'total': total})

        return list_all

    def button_partner_come_out_today_room(self):
        return self.env.ref('hotel.partner_comme_out_report').report_action(self.id)

    def get_partner_folio_confirm_with_solde(self):
        ligne = []
        if self.agence_id:
            folios = self.env['hotel.folio'].search([('state','in',['done']),('solde_folio','>',0),('is_partner_company','=',False),('agence_id','=',self.agence_id.id)])
        else:
            folios = self.env['hotel.folio'].search([('state','in',['done']),('solde_folio','>',0),('is_partner_company','=',False)])
        for folio in folios:
            ligne.append({'folio':folio.name,
                          'client':folio.partner_id.name,
                          'societe': (folio.partner_company_id.name or ""),
                          'checkin_date': folio.checkin_date.strftime('%d-%m-%Y'),
                          'checkout_date': folio.checkout_date.strftime('%d-%m-%Y'),
                          'solde':self.separateur_millier_with_vide(folio.solde_folio,''),
                          })
        return ligne


    def get_partner_folio_draft_with_solde(self):
        ligne = []
        if self.agence_id:
            folios = self.env['hotel.folio'].search([('state','in',['draft']),('solde_folio','<',0),('is_partner_company','=',False),('agence_id','=',self.agence_id.id)])
        else:
            folios = self.env['hotel.folio'].search([('state','in',['draft']),('solde_folio','<',0),('is_partner_company','=',False)])
        for folio in folios:
            ligne.append({'folio':folio.name,
                          'client':folio.partner_id.name,
                          'societe': (folio.partner_company_id.name or ""),
                          'checkin_date': folio.checkin_date.strftime('%d-%m-%Y'),
                          'checkout_date': folio.checkout_date.strftime('%d-%m-%Y'),
                          'solde':self.separateur_millier_with_vide(folio.solde_folio,''),
                          })
        return ligne


    def get_solde_folio_offert(self,folio):
        partner = folio.partner_id
        # if folio.is_partner_company:
        #     partner = folio.partner_company_id
        som = 0
        for rec in self:
            pos_list = self.env['pos.order'].search(
                [('partner_id', '=', partner.id), ('date_order', '>=', date.today()),
                 ('date_order', '<=', date.today()), ('state', 'in', ['paid', 'done', 'invoiced'])])
            for pos in pos_list:
                for payment in pos.payment_ids:
                    if payment.payment_method_id.id == 6: #self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id:
                        som += payment.amount
        return som

    def get_solde_folio_loge(self,folio):
        partner = folio.partner_id
        # if folio.is_partner_company:
        #     partner = folio.partner_company_id
        som = 0
        for rec in self:
            pos_list = self.env['pos.order'].search(
                [('partner_id', '=', partner.id), ('date_order', '>=', date.today()),
                 ('date_order', '<=', date.today()), ('state', 'in', ['paid', 'done', 'invoiced'])])
            for pos in pos_list:
                for payment in pos.payment_ids:
                    if payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id or payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id:
                        som += payment.amount
        return som



    def get_partner_encours(self):
        j = date.today().strftime('%Y-%m-%d')
        j_v_in = j + str(" 00:00:00")
        j_v_out = j + str(" 13:00:00")

        j_v = j + str(" 13:00:00")

        today_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        list_all = []
        ligne = []
        nb_dispo = 0
        nb_occupe = 0
        nb_hs = 0
        nb_reserve = 0
        if self.agence_id:
            rooms = self.env['hotel.room'].search([ ('agence_id', '=', self.agence_id.id)], order="name asc")
        else:
            rooms = self.env['hotel.room'].search([], order="name asc")
        for room in rooms:
            if room.status == "occupied" or room.status == "reserved" or room.is_reservation:
                folios = self.env['hotel.folio'].search([('state', 'in', ['sent', 'sale'])])
                for folio in folios:
                    for folio_line in folio.room_line_ids:
                        if folio_line.checkout_date.strftime("%Y-%m-%d") >= j and folio_line.product_id.id == room.product_id.id:  # folio_line.folio_id.state in ['sent', 'sale']:#and
                            ligne.append({'batiment': room.floor_id.batiment_id.name,
                                          'etage': room.floor_id.name,
                                          'chambre': room.name,
                                          'folio': folio.name,
                                          'token_product': (room.product_token_id.default_code or ""),
                                          'type': room.room_categ_id.name,
                                          'etat': 'occupée',
                                          'qty_cons': max((datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S") - folio_line.checkin_date).days,1),
                                          'qty_total': int(folio_line.product_uom_qty),
                                          'total_cons': folio_line.price_unit * max((datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S")  - folio_line.checkin_date).days,1) * (
                                                  1 - folio_line.discount / 100),
                                          't_hgmnt': int(
                                              folio_line.folio_id.amount_total_folio - folio_line.folio_id.get_amount_add_pos() - folio_line.folio_id.get_amount_services()),
                                          'total_all': folio_line.price_unit * folio_line.product_uom_qty,
                                          'price_unit': folio_line.price_unit,
                                          'client': folio_line.folio_id.partner_id.name,
                                          'societe': (folio_line.folio_id.partner_company_id.name or ""),
                                          'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                          'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                          'folio_checkout_date': folio_line.folio_id.checkout_date.strftime('%d-%m-%Y'),
                                          'solde':int(folio_line.folio_id.solde_folio),
                                          'deposit':int(folio_line.folio_id.payment_amount),
                                          'global':int(folio_line.folio_id.amount_total_folio),
                                          'global_cons':int( folio_line.price_unit*(datetime.strptime(j_v, "%Y-%m-%d %H:%M:%S")  - folio_line.checkin_date).days * (1 - folio_line.discount/100) + folio_line.folio_id.get_amount_add_pos() + folio_line.folio_id.get_amount_services()  ),
                                          'checkin_date': folio_line.checkin_date.strftime('%d-%m-%Y'),
                                          'checkout_date': folio_line.checkout_date.strftime('%d-%m-%Y'),
                                          'duree': folio_line.product_uom_qty,
                                          'obs':folio_line.folio_id.observation,
                                          'pdj_offer':folio_line.folio_id.pdj_offer,
                                          'amount_purchase_order': folio_line.folio_id.amount_purchase_order,
                                          'solde_offert': self.get_solde_folio_offert(folio),
                                          'solde_loge': self.get_solde_folio_loge(folio),
                                          })
                            nb_occupe += 1



        total = []
        total.append(
            {'total_dispo': nb_dispo, 'total_occupe': nb_occupe, 'total_reserve': nb_reserve, 'total_hs': nb_hs})
        list_all.append({'ligne': ligne, 'total': nb_occupe})
        return list_all


    def button_partner_encours(self):
        return self.env.ref('hotel.partner_en_cours_report').report_action(self.id)

    def button_partner_encours_bar_resto(self):
        return self.env.ref('hotel.partner_en_cours_bar_resto_report').report_action(self.id)

    def button_partner_debiteur_divers(self):
        return self.env.ref('hotel.partner_debiteur_divers_report').report_action(self.id)


    ##########################################DETAIL CA

    def get_rooms_folio_partner(self, id_partner,checkout_date):
        list_room = ""
        folio = self.env['hotel.folio'].search([('partner_id','=',id_partner),('state','in',['sent','sale','done'])], order="id desc")
        for fl in folio:
            for line in fl.room_line_ids:
                list_room = list_room + "["+fl.name+"]"+line.product_id.name+"/"
            break
        return list_room

    def get_caisse_dayly_by_payment_detail(self):
        list_all = []
        list = []
        block = []
        block_user = []
        ligne_bloc = []
        ligne_bloc_user = []
        total_bloc = []


        # jour = parser.parse(self.date.strftime('%Y-%m-%d'))

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        # j_v_out = (self.date + timedelta(days=1)).strftime('%Y-%m-%d') + str(" 05:59:59")
        j_v_out = j + str(" 05:59:59")

        list_move_line_to_exclude = []
        list_move_line_to_exclude_id = []
        pos_session = self.env['pos.session'].search([('state', 'in', ['closed'])]) # ('stop_at', '<=', self.date_end)

        for sess in pos_session:
            list_move_line_to_exclude.append(sess._get_related_account_moves())
        for l in list_move_line_to_exclude:
            list_move_line_to_exclude_id += l.mapped('line_ids').ids

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        self.date_in = datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S")
        self.date_out = datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S")


        total_decaissement_depense = 0
        total_decaissement_achat = 0
        total_encaissement_sale = 0
        total_encaissement_pos = 0
        total_caisse = 0
        caisse = 0

        line_value = []
        aff = True
        ligne = {'method':'','decaissement_depense':0,'decaissement_achat':0,'encaissement_sale':0,'encaissement_pos':0,'caisse':0}

        # PAIEMENT POS
        if self.agence_id:
            list_payments_pos_method = self.env['pos.payment.method'].search([('agence_id', '=', self.agence_id.id)])
        else:
            list_payments_pos_method = self.env['pos.payment.method'].search([])

        # if self.work_place_id:
        #     list_payments_pos_method = self.env['pos.payment.method'].search([]) #('agence_id', '=', self.agence_id.id) ('work_place_id', '=', self.work_place_id.id)

        for payment_method in list_payments_pos_method:
            pos_payment = self.env['pos.payment'].search(
                [('payment_method_id', '=', payment_method.id),
                 ('payment_date', '>=', j_v_in),
                 ('payment_date', '<=', j_v_out),])  # ('create_uid','=',self.user_id.id) ('agence_id', '=', self.agence_id.id)

            if self.work_place_id:
                pos_payment = self.env['pos.payment'].search(
                    [('payment_method_id', '=', payment_method.id), ('payment_date', '>=', j_v_in),
                     ('payment_date', '<=', j_v_out),
                     ])  # ('create_uid','=',self.user_id.id)

            for pos_pay in pos_payment:
                if pos_pay.pos_order_id.state in ['paid','done','invoiced']: # and pos_pay.amount >= 0
                    total_encaissement_pos += pos_pay.amount
                    caisse += pos_pay.amount
                    total_caisse += pos_pay.amount
                    partner_name = "Client-POS"
                    rooms = ""
                    if pos_pay.pos_order_id.partner_id:
                        partner_name = pos_pay.pos_order_id.partner_id.name
                        rooms = self.get_rooms_folio_partner(pos_pay.pos_order_id.partner_id.id,j)
                    # pos_pay.create_uid.partner_id.name
                    line_value.append({'partner': partner_name,'room':rooms,'memo':rooms,
                                       'user': pos_pay.pos_order_id.employee_id.name,
                                       'amount':int(pos_pay.amount) ,'method': 'POS-'+payment_method.name })

            if total_encaissement_pos != 0:
                pos_type = ""
                aff = True
                if payment_method.is_cash_count:
                    pos_type = payment_method.journal_id.type
                if payment_method.id == 5:
                    aff = False
                total_bloc.append({'total': int(total_encaissement_pos), 'name':'POS-'+payment_method.name,'signe':'+','type': pos_type,'aff':aff })
                block.append({'ligne': line_value, 'total': total_bloc })
                line_value = []
                total_bloc = []

                ligne.update({'method':'POS-'+payment_method.name,'encaissement_pos':int(total_encaissement_pos),'caisse':int(caisse)})
                list.append(ligne)
                ligne = {'method': '', 'decaissement_depense': 0, 'decaissement_achat': 0, 'encaissement_sale': 0,
                         'encaissement_pos': 0, 'caisse': 0}
                total_decaissement_depense = 0
                total_decaissement_achat = 0
                total_encaissement_sale = 0
                total_encaissement_pos = 0
                caisse = 0

        line_value = []
        total_bloc = []
        partner_name = ""
        #VENTE DIRECT
        list_account_journals = self.env['account.journal'].search(
            [('type', 'in', ['cash', 'bank'])])
        if self.agence_id:
            list_account_journals = self.env['account.journal'].search(
                [('type', 'in', ['cash', 'bank']), ('agence_id', '=', self.agence_id.id)])
        if self.work_place_id:
            list_account_journals = self.env['account.journal'].search(
                [('type', 'in', ['cash', 'bank']), ('agence_id', '=', self.agence_id.id),
                 ('work_place_id', '=', self.work_place_id.id)])



        for journal in list_account_journals:
            # PAIEMENT CLIENT
            type = journal.type
            move_line_report = self.env['account.move.line'].search(
                [('company_id', '=', self.env.user.company_id.id),
                 ('account_id', 'in', [journal.default_account_id.id]),
                 ('date', '>=', j_v_in), ('date', '<=', j_v_out),
                 ('id', 'not in', list_move_line_to_exclude_id)
                 ])  # ('journal_id', '=', caisse.id)
            if self.agence_id:
                move_line_report = self.env['account.move.line'].search(
                    [('company_id', '=', self.env.user.company_id.id),
                     ('account_id', 'in', [journal.default_account_id.id]),
                     ('date', '>=', j_v_in), ('date', '<=', j_v_out),
                     ('branch_id', '=', self.agence_id.id),
                     ('id','not in',list_move_line_to_exclude_id)
                     ])  # ('journal_id', '=', caisse.id)
            if self.work_place_id:
                move_line_report = self.env['account.move.line'].search(
                    [('company_id', '=', self.env.user.company_id.id),
                     ('account_id', 'in', [journal.default_account_id.id]),
                     ('date', '>=', j_v_in), ('date', '<=', j_v_out),
                     ('branch_id', '=', self.agence_id.id), ('work_place_id', '=', self.work_place_id.id),
                     ('id', 'not in', list_move_line_to_exclude_id)
                     ])
            for m_line in move_line_report:
                if m_line.move_id.state in ['posted'] and len(m_line.move_id.pos_order_ids) == 0 and len(
                        m_line.move_id.pos_payment_ids) == 0:
                    debit = int(m_line.debit)
                    credit = int(m_line.credit)
                    balance = (debit - credit)
                    if m_line.debit > m_line.credit:
                        type_piece = "entrée"
                    else:
                        type_piece = "sortie"
                    if m_line.partner_id:
                        partner_name = m_line.partner_id.name
                    if balance > 0:
                        total_encaissement_sale += (m_line.debit - m_line.credit)
                    else:
                        total_decaissement_depense += (m_line.debit - m_line.credit)

                    total_caisse += (m_line.debit - m_line.credit)
                    caisse += (m_line.debit - m_line.credit)
                    line_value.append(
                        {'partner': partner_name, 'room': "", 'sale': "", 'invoice': m_line.move_id.name,
                         'paiement_ref': m_line.name, 'memo': (m_line.move_id.ref or "") +" # "+(m_line.name or ""),
                         'user': m_line.create_uid.partner_id.name, 'amount': int(balance),
                         'method': journal.name})

            if total_encaissement_sale != 0:
                total_bloc.append({'total': int(total_encaissement_sale), 'name': journal.name, 'signe': '+', 'type': type,'aff': True})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update({'method': journal.name, 'encaissement_sale': int(total_encaissement_sale),
                              'caisse': int(caisse)})

            if total_decaissement_depense != 0:
                total_bloc.append({'total': int(total_decaissement_depense), 'name': journal.name, 'signe': '-', 'type': type,'aff': True})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update({'method': journal.name, 'decaissement_depense': int(total_decaissement_depense),
                              'caisse': int(caisse)})

            #
            if total_decaissement_depense != 0 or total_decaissement_achat != 0 or total_encaissement_sale != 0:
                list.append(ligne)

            ligne = {'method': '', 'decaissement_depense': 0, 'decaissement_achat': 0, 'encaissement_sale': 0,
                     'encaissement_pos': 0, 'caisse': 0}

            total_decaissement_depense = 0
            total_decaissement_achat = 0
            total_encaissement_sale = 0
            total_encaissement_pos = 0
            caisse = 0

        total = []
        total.append({'total_caisse': int(total_caisse)})
        list_all.append({'list': list, 'block': block, 'total': total, 'line_value': line_value, 'date_deb': j_v_in,
                         'date_fin': j_v_out, 'last_j': last_j.strftime("%d-%m-%Y")})
        self.report_data = json.dumps(list_all)
        return list_all


    def print_billan_caisse_dayly_by_payment_detail(self):
        self.get_caisse_dayly_by_payment_detail()
        return self.env.ref('hotel.bilan_caisse_dayly_by_payment_detail_report').report_action(self.id)


    def print_billan_caisse_dayly_by_payment(self):
        self.get_caisse_dayly_by_payment_detail()
        return self.env.ref('hotel.bilan_caisse_dayly_by_payment_report').report_action(self.id)


    def get_list_mail_partner(self):
        res_users = self.env['res.users'].search([])
        partner_to_subscribe = set()
        list_mail = ""
        for rs in res_users: #self.env.ref("hotel.group_dex").id in rs.groups_id.ids or or self.env.ref("hotel.group_hotel_manager").id in rs.groups_id.ids
            if self.env.ref("hotel.group_dg").id in rs.groups_id.ids :
                partner_to_subscribe.add(rs.partner_id.id)
                list_mail = list_mail + str(rs.partner_id.id) + ","
        return list_mail

    def create_val_folio_room_back(self):
        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard cron report',
             'company_id': self.env.user.company_id.id,
             'agence_id':self.env.user.branch_id.id,
             'work_place_id':self.env.user.work_place_id.id,
             'user_id': self.env.user.id})
        wizard.write({'date': date.today(), 'type_report': 'dayly'})

        wizard.write({'work_place_id': False, 'agence_id': False})

        vals = wizard.get_rapport_planning_room()[0].get('val_create')
        dte = date.today().strftime('%Y-%m-%d')
        val_exist = self.env['hotel.folio.room.backup'].search([('date', '=', dte)])
        if len(val_exist) == 0:
            for value in vals:
                test_val = self.env['hotel.folio.room.backup'].search([('date', '=', value.get('date')),('room_status','=',value.get('room_status')),('name','=',value.get('name'))])
                if not test_val:
                    self.env['hotel.folio.room.backup'].create(value)
                    self.env.cr.commit()

        return {}

    def btn_create_val_folio_room_back_day_choice(self):
        for rec in self:
            if rec.date_start and rec.date_end:
                rec.create_val_folio_room_back_day_choice(rec.date_start, rec.date_end)
            else:
                raise ValidationError("Vous devriez defnir une période, date début et date fin !!!")


    def create_val_folio_room_back_day_choice(self, dte_deb, dte_fin):
        dte = dte_deb
        while (dte <= dte_fin):
            wizard = self.env['folio.report.wizard'].create(
                {'name': 'wizard cron report',
                 'company_id': self.env.user.company_id.id,
                 'agence_id':self.env.user.branch_id.id,
                 'work_place_id':self.env.user.work_place_id.id,
                 'user_id': self.env.user.id})
            wizard.write({'date': dte, 'type_report': 'dayly'})

            wizard.write({'work_place_id': False, 'agence_id': False})

            vals = self.get_rapport_planning_room_day_choice(dte)[0].get('val_create')

            d_te = dte.strftime('%Y-%m-%d')
            val_exist = self.env['hotel.folio.room.backup'].search([('date', '=', d_te)])
            val_to_delete = self.env['hotel.folio.room.backup'].search([('date', '=', d_te)])
            for hb in val_to_delete:
                hb.sudo().unlink()

            for value in vals:
                _logger.info("value........"+str(value))
                test_val = self.env['hotel.folio.room.backup'].search([('date', '=', value.get('date')),
                                                                       ('room_status','=',value.get('room_status')),
                                                                       ('partner_id','=',value.get('partner_id')),
                                                                       ('name','=',value.get('name'))])
                if not test_val:
                    self.env['hotel.folio.room.backup'].create(value)
                    self.env.cr.commit()
                else:
                    test_val.write(value)
                    self.env.cr.commit()

            dte = dte + timedelta(days=1)
        return {}

    def re_create_val_folio_room_back(self):
        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard cron report',
             'company_id': self.env.user.company_id.id,
             'agence_id':self.env.user.branch_id.id,
             'work_place_id':self.env.user.work_place_id.id,
             'user_id': self.env.user.id})
        wizard.write({'date': date.today(), 'type_report': 'dayly'})
        vals = wizard.get_rapport_planning_room()[0].get('val_create')
        current_tme = datetime.now()

        if (current_tme.hour >= 6 and current_tme.hour <= 11 and current_tme.minute >= 00):
            dte = date.today().strftime('%Y-%m-%d')
            dte_last = date.today() - timedelta(days=1)
            dte_last = dte_last.strftime('%Y-%m-%d')
            val_exist = self.env['hotel.folio.room.backup'].search([('date', '=', dte)])
            if len(val_exist) == 0:

                val_to_delete = self.env['hotel.folio.room.backup'].search([('date', '=', dte_last)])
                for hb in val_to_delete:
                    hb.sudo().unlink()

                for value in vals:
                    test_val = self.env['hotel.folio.room.backup'].search([('date', '=', value.get('date')),('room_status','=',value.get('room_status')),('name','=',value.get('name'))])
                    if not test_val:
                        hfb = self.env['hotel.folio.room.backup'].create(value)
                        hfb.write({'is_recreate':True})
                        self.env.cr.commit()

        else:
            raise UserWarning(_("Désolé, vous pouvez régénerer le backup au délas de 11h "))

        return {}

    def cron_create_val_folio_room_back(self):
        current_tme = datetime.now()

        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard cron report',
             'company_id': self.env.user.company_id.id,
             'agence_id':self.env.user.branch_id.id,
             'work_place_id':self.env.user.work_place_id.id,
             'user_id': self.env.user.id,
             })
        wizard.write({'date': date.today(), 'type_report': 'dayly'})
        wizard.write({'work_place_id': False})

        if (current_tme.hour >= 5 and current_tme.hour <= 9 and current_tme.minute >= 00):
            vals = wizard.get_rapport_planning_room()[0].get('val_create')
            dte = date.today().strftime('%Y-%m-%d')
            val_exist = self.env['hotel.folio.room.backup'].sudo().search([('date','=',dte)])
            if len(val_exist) == 0:
                for value in vals:
                    test_val = self.env['hotel.folio.room.backup'].sudo().search(
                        [('date', '=', value.get('date')), ('room_status', '=', value.get('room_status')),
                         ('name', '=', value.get('name'))])
                    if not test_val:
                        self.env['hotel.folio.room.backup'].create(value)
                        self.env.cr.commit()

            #ajout NH
            dte_choice = date.today() - timedelta(days=1)
            wizard.create_val_folio_room_back_day_choice(dte_choice,dte_choice)

        return {}

    def cron_bilan_report(self):
        # SEND  MAIL
        wizard = self.env['folio.report.wizard'].create({'name':'wizard cron report',
                                                         'company_id': self.env.user.company_id.id,
                                                         'agence_id':self.env.user.branch_id.id,
                                                         'work_place_id':self.env.user.work_place_id.id,
                                                         'user_id':self.env.user.id})
        wizard.write({'date':date.today(),'type_report':'dayly'})

        wizard.write({'work_place_id': False})
        current_tme = datetime.now()
        if (current_tme.hour  >= 6 and  current_tme.hour <=7 and  current_tme.minute >= 30):# or (current_tme.hour  >= 22 and  current_tme.hour <=23 and  current_tme.minute >= 30)

            # wizard.create_val_folio_room_back()
            # _logger.info("CREATE VALUE...0........." )

            template = self.env.ref('hotel.email_template_ca_planning_room_submit')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(wizard.id, force_send=True)

            # wizard.get_caisse_dayly_by_payment_detail()
            #
            # template = self.env.ref('hotel.email_template_bilan_encaissement_submit')
            # mail_template = self.env['mail.template'].sudo().browse(template.id)
            # mail_template.send_mail(wizard.id, force_send=True)

            # wizard.get_sale_by_category_statistique()
            #
            # template = self.env.ref('hotel.email_template_bilan_sale_cat_stat')
            # mail_template = self.env['mail.template'].sudo().browse(template.id)
            # mail_template.send_mail(wizard.id, force_send=True)

            wizard.write({'date': date.today(), 'type_report': 'dayly'})
            wizard.get_chiffre_affaire_global_periode()

            template = self.env.ref('hotel.email_template_bilan_global_ca')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(wizard.id, force_send=True)




    def send_bilan_mails(self):
        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard send manuel report',
             'company_id': self.env.user.company_id.id,
             'agence_id':self.env.user.branch_id.id,
             'work_place_id':self.env.user.work_place_id.id,
             'user_id': self.env.user.id})
        wizard.write({'date': date.today(),'type_report':'dayly'})

        wizard.write({'work_place_id':False})

        wizard.get_chiffre_affaire_global_periode()
        template = self.env.ref('hotel.email_template_bilan_global_ca')
        mail_template = self.env['mail.template'].sudo().browse(template.id)
        mail_template.send_mail(wizard.id, force_send=True)

        template = self.env.ref('hotel.email_template_ca_planning_room_submit')
        mail_template = self.env['mail.template'].sudo().browse(template.id)
        mail_template.send_mail(wizard.id, force_send=True)


        # wizard.get_caisse_dayly_by_payment_detail()
        # template = self.env.ref('hotel.email_template_bilan_encaissement_submit')
        # mail_template = self.env['mail.template'].sudo().browse(template.id)
        # mail_template.send_mail(wizard.id, force_send=True)
        #
        # wizard.get_sale_by_category_statistique()
        # template = self.env.ref('hotel.email_template_bilan_sale_cat_stat')
        # mail_template = self.env['mail.template'].sudo().browse(template.id)
        # mail_template.send_mail(wizard.id, force_send=True)





    def get_paiement_method_pos_order(self, pos_order):
        list_chn = ""
        pos_paiments = self.env['pos.payment'].search([('pos_order_id','=',pos_order.id)])
        for payment in pos_paiments:
            list_chn += payment.payment_method_id.name+"/"
        return list_chn

    def get_paiement_method_sale_order(self, order):
        list_chn = ""
        invoices = self.env['account.move'].search([('name','=',order.name)])
        for move in invoices:
            order_paiments = self.env['account.payment'].search([('partner_id','=',move.partner_id.id)])
            for pay in order_paiments: #
                for iv in pay.reconciled_invoice_ids:
                    if move.id == iv.id:
                        list_chn += pay.journal_id.name+"/"
        return list_chn


    # Permet d'obtenir la liste des ventes des / d'un client
    def get_operation_sale_customer(self):

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_in = last_j.strftime('%Y-%m-%d')

        j_v_out = j + str(" 05:59:59")
        j_v_out_night = j + str(" 01:00:00")

        j_out = j_in = last_j

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")

            j_in = self.date_start.strftime('%Y-%m-%d')
            j_out = self.date_end.strftime('%Y-%m-%d')

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

            last_j = self.date_start

        partner_name = "ALL"

        if self.agence_id:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out),('folio_id','=',False),
                 ('state', 'in', ['posted']),('move_type','in',['out_invoice','in_invoice','out_refund','in_refund']),
                 ('branch_id', '=', self.agence_id.id)])
        else:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out),
                 ('state', 'in', ['posted']),('folio_id','=',False),
                 ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund'])
                 ])

        if self.agence_id:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),('agence_id', '=', self.agence_id.id)])
        else:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])


        # if self.work_place_id:
        #     pos = self.env['pos.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
        #                                         ('state', 'in', ['paid', 'done', 'invoiced']),
        #                                         ('agence_id', '=', self.agence_id.id),
        #                                         ('work_place_id', '=', self.work_place_id.id)]) #('user_id', '=', self.user_id.id),



        list = []
        list_all = []
        som = 0
        total_avance = 0
        total_reste = 0
        folio_name = ""
        list_art = []

        #Get Vente direct
        for s in sale:
            list_art = []
            # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
            for l in s.invoice_line_ids:

                list_art.append(
                    {'produit': l.product_id.name, 'qty': l.quantity, 'unite': l.product_uom_id.name,
                     'prix_unitaire': l.price_unit})
            som += s.amount_total
            total_avance += s.get_avance()
            total_reste += s.get_reste()

            if self.agence_id:
                folios_partner = self.env['hotel.folio'].search([('partner_id','=',s.partner_id.id),
                                                                 ('state','in',['sent','sale','done']),
                                                                 ('checkout_date', '>=', j_v_out_night),
                                                                 ('agence_id','=',self.agence_id.id)])
            else:
                folios_partner = self.env['hotel.folio'].search([('partner_id','=',s.partner_id.id),
                                                                 ('state','in',['sent','sale','done']),
                                                                 ('checkout_date', '>=', j_v_out_night),
                                                                 ])
            room = ""
            societe = ""
            folio_name = ""
            for folio in folios_partner:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name)+str("/")
            list.append(
                {'client': s.partner_id.name,
                 'room':room,
                 'folio':folio_name,
                 'societe':societe,'article': list_art,
                 'vente': s.name or "" + s.invoice_origin or "",
                 'montant': int(s.amount_total),
                 'date_vente': s.invoice_date.strftime('%d-%m-%Y'),
                 'method':self.get_paiement_method_sale_order(s),
                 'time': str(s.create_date.hour) + ":" + str(s.create_date.minute),
                 'avance':int(s.get_avance()),
                 'reste':int(s.get_reste()),
                 'lieu':s.user_id.work_place_id.name,
                 'user':s.user_id.partner_id.name})


        #Get Vente de service folio
        sale_line_folio = self.env['hotel.service.line'].search(
            [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])
        list_art = []
        for l in sale_line_folio:
            if l.price_unit != 0:
                list_art.append(
                    {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'unite': l.product_uom.name,
                     'prix_unitaire': l.price_unit})
            som += l.price_subtotal
            total_avance += l.price_subtotal
            total_reste += 0

            folios_partner = self.env['hotel.folio'].browse(l.folio_id.id)
            room = ""
            societe = ""
            folio_name = ""
            for folio in l.folio_id:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name)+str("/")
            list.append(
                {'client': l.folio_id.partner_id.name,
                 'room':room,
                 'folio':folio_name,
                 'societe':societe,
                 'article': list_art,
                 'vente': l.folio_id.name,
                 'montant': int(l.price_subtotal),
                 'date_vente': l.create_date.strftime('%d-%m-%Y'),
                 'method':"",
                 'time': str(l.create_date.hour) + ":" + str(l.create_date.minute),
                 'avance':int(l.price_subtotal),
                 'reste':int(0),
                 'lieu':l.create_uid.work_place_id.name,
                 'user':l.create_uid.partner_id.name})



        #Get POS vente
        for s in pos:
            list_art = []
            # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            for l in s.lines:
                list_art.append({'produit': l.product_id.name, 'qty': l.qty, 'unite': l.product_uom_id.name,
                                 'prix_unitaire': l.price_unit})
            som += s.amount_total
            total_avance += s.amount_total
            total_reste += 0
            partner = False
            if s.partner_id:
                partner = s.partner_id.id
            folios_partner = self.env['hotel.folio'].search(
                [('partner_id', '=', partner),
                 ('checkout_date', '>=', j_v_out_night),
                 ('state', 'in', ['sent', 'sale','done'])])
            room = ""
            societe = ""
            folio_name = ""
            for folio in folios_partner:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name)+str("/")

            list.append(
                {'client': (s.partner_id.name or "Client POS"),
                 'room':room,
                 'folio':folio_name,
                 'societe':societe,
                 'article': list_art, 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),
                 'method':self.get_paiement_method_pos_order(s),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute),
                 'avance':int(s.amount_total),'reste':0,
                 'lieu':s.user_id.work_place_id.name,
                 'user':s.user_id.partner_id.name})

        list_all.append({'list': list, 'total': int(som),
                         'total_avance':int(total_avance),
                         'total_reste':int(total_reste),
                         'partner': partner_name,
                         'date_deb':j_v_in,'date_fin':j_v_out,
                         'last_j':last_j.strftime("%d-%m-%Y")})
        self.report_data = json.dumps(list_all)
        return {}


    def print_billan_sale_list_detail(self):
        self.get_operation_sale_customer()
        return self.env.ref('hotel.hotel_bilan_list_detail_report').report_action(self.id)

    def get_user_paiement(self,s):
        invoices = self.env['account.move'].search([('invoice_origin', '=', s.name)])
        for inv in invoices:
            paiement = self.env['account.payment'].search(['|',('communication','ilike',inv.name),('communication','=',False)])
            for pay in paiement:
                if inv.id in pay.reconciled_invoice_ids.ids:
                    return pay.create_uid.partner_id.name
        return s.create_uid.partner_id.name


    # Permet d'obtenir la liste des ventes et paiement
    def get_suivi_reglement(self):

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v_out = j + str(" 05:59:59")
        j_v_out_night = j + str(" 01:00:00")

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        partner_name = "ALL"

        # sale = self.env['sale.order'].search(
        #     [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
        #      ('state', 'in', ['sale', 'deliver', 'deliver_not_paid']),
        #      ('is_folio', '=', False),('agence_id','=',self.env.user.branch_id.id)])

        if self.agence_id:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),('agence_id','=',self.agence_id.id)])
        else:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])


        list = []
        list_all = []
        som = 0
        total_avance = 0
        total_reste = 0



        for s in pos:
            list_art = []
            # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            for l in s.lines:
                list_art.append({'produit': l.product_id.name, 'qty': l.qty, 'unite': l.product_uom_id.name,
                                 'prix_unitaire': l.price_unit})
            som += s.amount_total
            total_avance += s.amount_total
            total_reste += 0
            partner = False
            if s.partner_id:
                partner = s.partner_id.id
            folios_partner = self.env['hotel.folio'].search(
                [('partner_id', '=', partner),
                 ('checkout_date', '>=', j_v_out_night),
                 ('state', 'in', ['sent', 'sale', 'done'])])
            room = ""
            societe = ""
            for folio in folios_partner:
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")

            list.append(
                {'client': (s.partner_id.name or "Client POS"),
                 'room': room, 'societe': societe,
                 'article': list_art, 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),
                 'method': self.get_paiement_method_pos_order(s),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute),
                 'avance': int(s.amount_total), 'reste': 0,
                 'lieu': s.user_id.work_place_id.name,
                 'user': s.user_id.partner_id.name})

        # Paiement bloc
        paiements = self.env['account.payment'].search(
            [
                ('state', 'in', ['posted']),
                ('create_date', '>=', j_v_in),
                ('create_date', '<=', j_v_out)])

        for pay in paiements:
            folios_partner = []
            if pay.folio_id:
                folios_partner = self.env['hotel.folio'].browse(pay.folio_id.id)
            room = ""
            societe = ""
            for folio in folios_partner:
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")
            if pay.payment_type in ['inbound']:
                total_avance += pay.amount
                list.append(
                    {'client': (pay.partner_id.name),
                     'room': room, 'societe': societe,
                     'article': "entré caisse", 'vente': pay.name,
                     'montant': int(pay.amount),
                     'date_vente': pay.date.strftime('%d-%m-%Y'),
                     'method': pay.journal_id.name,
                     'time': "",
                     'avance': int(pay.amount), 'reste': 0,
                     'lieu': pay.create_uid.work_place_id.name,
                     'user': pay.create_uid.partner_id.name})

        list_all.append({'list': list, 'total': int(som),
                         'total_avance': int(total_avance),
                         'total_reste': int(total_reste),
                         'partner': partner_name,
                         'date_deb': j_v_in, 'date_fin': j_v_out,
                         'last_j': last_j.strftime("%d-%m-%Y")})
        self.report_data = json.dumps(list_all)
        return {}

    def print_bilan_suivi_reglement(self):
        self.get_suivi_reglement()
        return self.env.ref('hotel.hotel_bilan_suivi_reglement_report').report_action(self.id)



    # Permet d'obtenir la liste des ventes des / d'un client
    def get_detail_operation_vente_compta(self):

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v_out = j + str(" 05:59:59")
        j_v_out_night = j + str(" 01:00:00")
        j_out = j_in = last_j

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_in = self.date_start.strftime('%Y-%m-%d')
            j_out = self.date_end.strftime('%Y-%m-%d')

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        partner_name = "ALL"
        room = ""

        if self.agence_id:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out), ('folio_id', '=', False),
                 ('state', 'in', ['posted']),
                 ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund']),
                 ('branch_id', '=', self.agence_id.id)])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in),
                 ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),('agence_id','=',self.agence_id.id)])

        else:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out), ('folio_id', '=', False),
                 ('state', 'in', ['posted']),
                 ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund'])
                 ])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in),
                 ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])




        list = []
        list_all = []
        list_art = []
        ligne = []
        som = 0
        total_avance = 0
        total_reste = 0
        societe = ""
        folio_name = ""
        for s in sale:
            list_art = []
            # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
            for l in s.order_line:
                list_art.append(
                    {'produit': l.product_id.name,
                     'qty': l.quantity,
                     'unite': l.product_uom_id.name,
                     'prix_unitaire': l.price_unit})

                ligne.append(
                    {'client': s.partner_id.name,
                     'room': room, 'societe':societe,
                     'article': l.product_id.name,
                     'categ':l.product_id.categ_stat_id.name,
                     'vente': s.name,'pu':int(l.price_unit),
                     'montant': int(l.price_subtotal),
                     'qty':l.quantity,
                     'discount':l.discount,
                     'date': s.invoice_date.strftime("%Y-%m-%d %H:%M:%S"),
                     'date_vente': s.invoice_date.strftime('%d-%m-%Y'),
                     'method': self.get_paiement_method_sale_order(s),
                     'time': str(s.create_date.hour) + ":" + str(s.create_date.minute),
                     'avance': int(l.price_subtotal),
                     'reste': int(0),
                     'folio':folio_name,
                     'lieu':s.user_id.work_place_id.name,
                     'user':s.user_id.partner_id.name})

            som += s.amount_total
            total_reste += s.get_reste()
            total_avance += s.get_avance()

            folios_partner = self.env['hotel.folio'].search(
                [('partner_id', '=', s.partner_id.id),
                 ('state', 'in', ['sent', 'sale', 'done']),
                 ('checkout_date', '>=', j_v_out_night),
                 ('agence_id','=',self.env.user.branch_id.id)])
            room = ""
            societe = ""
            folio_name = ""
            for folio in folios_partner:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")
            list.append(
                {'client': s.partner_id.name,
                 'room': room, 'societe': societe,
                 'article': list_art, 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date': s.invoice_date.strftime("%Y-%m-%d %H:%M:%S"),
                 'date_vente': s.create_date.strftime('%d-%m-%Y'),
                 'method': self.get_paiement_method_sale_order(s),
                 'time': str(s.create_date.hour) + ":" + str(s.create_date.minute),
                 'folio':folio_name,
                 })

        # Get Vente de service folio
        sale_line_folio = self.env['hotel.service.line'].search(
            [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])

        for l in sale_line_folio:
            if l.price_unit != 0:
                list_art.append(
                    {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'unite': l.product_uom.name,
                     'prix_unitaire': l.price_unit})
                ligne.append(
                    {'client': (l.folio_id.partner_id.name or "Client folio"),
                     'room': room, 'societe': l.folio_id.partner_company_id.name or "",
                     'folio':folio_name,
                     'article': l.product_id.name,
                     'vente': l.folio_id.name, 'pu': int(l.price_unit),
                     'montant': int(l.price_subtotal),
                     'qty': l.product_uom_qty, 'discount': l.discount,
                     'date': l.create_date.strftime("%Y-%m-%d %H:%M:%S"),
                     'categ': l.product_id.categ_stat_id.name,
                     'date_vente': l.folio_id.date_order.strftime('%d-%m-%Y'),
                     'method': "",
                     'time': str(l.folio_id.date_order.hour) + ":" + str(l.folio_id.date_order.minute),
                     'avance': int(l.price_subtotal),
                     'reste': 0,
                     'lieu': l.create_uid.work_place_id.name,
                     'user': l.create_uid.partner_id.name})
            som += l.price_subtotal
            total_avance += l.price_subtotal
            total_reste += 0

            folios_partner = self.env['hotel.folio'].browse(l.folio_id.id)
            room = ""
            societe = ""
            folio_name = ""
            for folio in l.folio_id:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")

            if l.price_subtotal != 0:
                list.append(
                    {'client': l.order_id.partner_id.name, 'room': room,
                     'societe': societe, 'article': list_art,
                     'vente': l.order_id.name,
                     'montant': int(l.price_subtotal),
                     'date_vente': l.create_date.strftime('%d-%m-%Y'),
                     'method': "",
                     'time': str(l.create_date.hour) + ":" + str(l.create_date.minute),
                     'avance': int(l.price_subtotal),
                     'reste': int(0),
                     'lieu': l.create_uid.work_place_id.name,
                     'folio':folio_name,
                     'user': l.create_uid.partner_id.name}),



        for s in pos:
            list_art = []
            # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            partner = False
            if s.partner_id:
                partner = s.partner_id.id

            if self.agence_id:
                folios_partner = self.env['hotel.folio'].search(
                    [('partner_id', '=', partner),
                     ('state', 'in', ['sent', 'sale', 'done']),
                     ('checkout_date', '>=', j_v_out_night),
                     ('agence_id','=',self.agence_id.id)])
            else:
                folios_partner = self.env['hotel.folio'].search(
                    [('partner_id', '=', partner),
                     ('state', 'in', ['sent', 'sale', 'done']),
                     ('checkout_date', '>=', j_v_out_night),
                     ])
            room = ""
            societe = ""
            folio_name = ""
            for folio in folios_partner:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")

            for l in s.lines:
                list_art.append({'produit': l.product_id.name,
                                 'qty': l.qty,
                                 'unite': l.product_uom_id.name,
                                 'prix_unitaire': l.price_unit})

                ligne.append(
                    {'client': (s.partner_id.name or "Client POS"),
                     'room': room, 'societe': societe,
                     'article': l.product_id.name,
                     'vente': s.name,'pu': int(l.price_unit),
                     'montant': int(l.price_subtotal_incl),
                     'qty': l.qty,'discount':l.discount,
                     'date': s.date_order.strftime("%Y-%m-%d %H:%M:%S"),
                     'categ': l.product_id.categ_stat_id.name,
                     'date_vente': s.date_order.strftime('%d-%m-%Y'),
                     'method': self.get_paiement_method_pos_order(s),
                     'time': str(s.date_order.hour) + ":" + str(s.date_order.minute),
                     'avance': int(l.price_subtotal_incl),
                     'reste': 0,
                     'lieu': s.user_id.work_place_id.name,
                     'folio': folio_name,
                     'user': s.user_id.partner_id.name})


            # ('user_id', '=', self.user_id.id)

            som += s.amount_total
            total_avance += s.amount_total
            total_reste += 0

            list.append(
                {'client': (s.partner_id.name or "Client POS"),
                 'room': room,
                 'article': list_art,
                 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),
                 'method': self.get_paiement_method_pos_order(s),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        list_all.append(
            {'list': list,'ligne':ligne, 'total': int(som),
             'total_avance': int(total_avance),
             'total_reste': int(total_reste),
             'partner': partner_name,
             'date_deb': j_v_in,
             'date_fin': j_v_out,
             'last_j': last_j.strftime("%d-%m-%Y")})
        self.report_data = json.dumps(list_all)
        return {}


    def bilan_suivi_autre_vente(self):
        self.get_detail_operation_vente_compta()
        return self.env.ref('hotel.hotel_bilan_detail_compta_report').report_action(self.id)


    # Permet d'obtenir la liste des ventes suivi des offerts
    def get_detail_operation_vente_suivi_offert(self):

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v_out = j + str(" 05:59:59")
        j_v_out_night = j + str(" 01:00:00")

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        partner_name = "ALL"
        room = ""

        if self.agence_id:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in),
                 ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),
                 ('agence_id','=',self.agence_id.id)])
        else:
            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in),
                 ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),
                 ])


        list = []
        list_all = []
        list_art = []
        ligne = []
        som = 0
        total_avance = 0
        total_reste = 0
        societe = ""
        folio_name = ""
        test_offer = False
        for s in pos:
            test_offer = False
            for pay in s.payment_ids:
                if pay.payment_method_id.id in [6]:
                    test_offer = True
            list_art = []
            # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            partner = False
            if s.partner_id:
                partner = s.partner_id.id
            folios_partner = self.env['hotel.folio'].search(
                [('partner_id', '=', partner),
                 ('state', 'in', ['sent', 'sale', 'done']),
                 ('checkout_date', '>=', j_v_out_night),
                 ('agence_id','=',self.env.user.branch_id.id)])
            room = ""
            societe = ""
            folio_name = ""
            for folio in folios_partner:
                folio_name = folio.name
                if folio.partner_company_id:
                    societe += folio.partner_company_id.name
                for line in folio.room_line_ids:
                    room = room + "["+folio.name+"]"+str(line.product_id.name) + str("/")

            for l in s.lines:
                if test_offer:
                    list_art.append({'produit': l.product_id.name,
                                     'qty': l.qty,
                                     'unite': l.product_uom_id.name,
                                     'prix_unitaire': l.price_unit,
                                     'prix_normal': l.product_id.list_price,
                                     })

                    ligne.append(
                        {'client': (s.partner_id.name or "Client POS"),
                         'room': room, 'societe': societe,
                         'article': l.product_id.name,
                         'vente': s.name,
                         'pu': int(l.price_unit),
                         'pu_normal': int(l.product_id.list_price),
                         'montant': int(l.price_subtotal_incl),
                         'montant_normal': int(l.qty * l.product_id.list_price),
                         'qty': l.qty,'discount':l.discount,
                         'date': s.date_order.strftime("%Y-%m-%d %H:%M:%S"),
                         'categ': l.product_id.categ_stat_id.name,
                         'date_vente': s.date_order.strftime('%d-%m-%Y'),
                         'method': self.get_paiement_method_pos_order(s),
                         'time': str(s.date_order.hour) + ":" + str(s.date_order.minute),
                         'avance': int(l.price_subtotal_incl),
                         'reste': 0,
                         'lieu': s.user_id.work_place_id.name,
                         'folio': folio_name,
                         'user': s.user_id.partner_id.name})


            # ('user_id', '=', self.user_id.id)

            som += s.amount_total
            total_avance += s.amount_total
            total_reste += 0

            if test_offer:
                list.append(
                    {'client': (s.partner_id.name or "Client POS"),
                     'room': room,
                     'folio':folio_name,
                     'article': list_art,
                     'vente': s.name,
                     'montant': int(s.amount_total),
                     'date_vente': s.date_order.strftime('%d-%m-%Y'),
                     'method': self.get_paiement_method_pos_order(s),
                     'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        list_all.append(
            {'list': list,'ligne':ligne, 'total': int(som),
             'total_avance': int(total_avance),
             'total_reste': int(total_reste),
             'partner': partner_name,
             'date_deb': j_v_in,
             'date_fin': j_v_out,
             'last_j': last_j.strftime("%d-%m-%Y")})
        self.report_data = json.dumps(list_all)
        return {}


    def bilan_detail_vente_offert(self):
        self.get_detail_operation_vente_suivi_offert()
        return self.env.ref('hotel.hotel_bilan_list_detail_offer_report').report_action(self.id)


    def get_sale_by_category_statistique(self):
        list_all = []
        ligne = []
        ligne_detail = []
        total = 0
        total_all = 0
        block = []

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")

        j_v_out = j + str(" 05:59:59")
        j_out = j_in = last_j

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_in = self.date_start.strftime('%Y-%m-%d')
            j_out = self.date_end.strftime('%Y-%m-%d')

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        self.date_in = datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S")
        self.date_out = datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S")

        categ_statistiques = self.env['product.category.statistique'].search([('id','not in',[8])])

        # sale = self.env['sale.order'].search(
        #     [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
        #      ('state', 'in', ['sale', 'deliver', 'deliver_not_paid']),('is_folio','=',False),
        #      ('agence_id','=',self.env.user.branch_id.id)])  # ('user_id', '=', self.user_id.id),


        if self.agence_id:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out), ('folio_id', '=', False),
                 ('state', 'in', ['posted']),
                 ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund']),
                 ('branch_id', '=', self.agence_id.id)])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),
                 ('agence_id', '=', self.agence_id.id)])  # ('user_id', '=', self.user_id.id),

        else:
            sale = self.env['account.move'].search(
                [('invoice_date', '>=', j_in), ('invoice_date', '<=', j_out), ('folio_id', '=', False),
                 ('state', 'in', ['posted']),
                 ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund'])
                 ])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']),
                 ])  # ('user_id', '=', self.user_id.id),


        for cat in categ_statistiques:

            for s in sale:
                # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
                for l in s.invoice_line_ids:
                    if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                        if l.price_subtotal != 0:
                            ligne_detail.append({'produit': l.product_id.name, 'qty': l.quantity,'discount':0, 'unite': l.product_uom_id.name,
                                                 'prix_unitaire': int(l.price_unit),'stotal': int(l.price_subtotal) })
                            total += l.price_subtotal

            for s in pos:
                # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
                for l in s.lines:
                    if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                        if l.price_subtotal_incl != 0:
                            ligne_detail.append({'produit': l.product_id.name, 'qty': l.qty, 'discount':l.discount, 'unite': l.product_uom_id.name,
                                                 'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal_incl)})

                            total += l.price_subtotal_incl

            # Get Vente de service folio
            sale_line_folio = self.env['hotel.service.line'].search(
                [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])

            for l in sale_line_folio:
                if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                    if l.price_subtotal != 0:
                        ligne_detail.append(
                            {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'discount': l.discount,
                             'unite': l.product_uom.name,
                             'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                        total += l.price_subtotal

            total_all += total

            if total != 0:
                block.append({'cat':cat.name,'id': cat.id,'ligne_detail':ligne_detail,'total':int(total)})
                ligne.append({'cat':cat.name,'id': cat.id,'total':int(total)})
                total = 0
                ligne_detail = []

        #CAS PRODUCT SANS CATEGORY STATISTIQUE
        for s in sale:
            # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
            for l in s.invoice_line_ids:
                if not l.product_id.product_tmpl_id.categ_stat_id:
                    if l.price_subtotal != 0:
                        ligne_detail.append({'produit': l.product_id.name, 'qty': l.quantity, 'discount':0,
                                             'unite': l.product_uom_id.name,
                                             'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                        total += l.price_subtotal

        # Get Vente de service folio
        sale_line_folio = self.env['hotel.service.line'].search(
            [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])
        for l in sale_line_folio:
            if not l.product_id.product_tmpl_id.categ_stat_id:
                if l.price_subtotal != 0:
                    ligne_detail.append(
                        {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'discount': l.discount,
                         'unite': l.product_uom.name,
                         'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                    total += l.price_subtotal

        for s in pos:
            # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            for l in s.lines:
                if not l.product_id.product_tmpl_id.categ_stat_id:
                    if l.price_subtotal_incl != 0:
                        ligne_detail.append({'produit': l.product_id.name, 'qty': l.qty, 'discount': l.discount,
                                             'unite': l.product_uom_id.name,
                                             'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal_incl)})
                        total += l.price_subtotal_incl

        total_all += total
        if total != 0:
            block.append({'cat': 'AUTRES', 'id': 0, 'ligne_detail': ligne_detail, 'total': int(total)})
            ligne.append({'cat': 'AUTRES', 'id': 0, 'total': int(total)})
            total = 0
            ligne_detail = []

        #Get Hebergement
        total_heb = 0
        if self.type_report == "periodic":
            if self.agence_id:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '>=',self.date_start),
                                                                            ('date', '<=',self.date_end),
                                                                            ('agence_id','=',self.agence_id.id)])
            else:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '>=',self.date_start),
                                                                            ('date', '<=',self.date_end)])
        else:
            if self.agence_id:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', last_j),
                                                                            ('agence_id','=',self.agence_id.id)])
            else:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', last_j)])
        for fl_back in folio_backups:
            if fl_back.room_status in ["occupied","liberé"]:
                total_heb += fl_back.room_price
        if total_heb != 0:
            block.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'ligne_detail': [], 'total': int(total_heb)})
            ligne.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'total': int(total_heb)})

        total_all += total_heb
        list_all.append({'ligne': ligne, 'total': int(total_all),'block':block, 'date_deb':j_v_in,'date_fin':j_v_out,'last_j':last_j.strftime('%d-%m-%Y')})
        self.report_data = json.dumps(list_all)
        _logger.info("list_all......................."+str(list_all))
        return list_all


    def print_billan_sale_cat_statistique(self):
        self.get_sale_by_category_statistique()
        return self.env.ref('hotel.hotel_bilan_sale_cat_stat_report').report_action(self.id)

    def print_billan_sale_cat_statistique_detail(self):
        self.get_sale_by_category_statistique()
        return self.env.ref('hotel.hotel_bilan_sale_cat_stat_detail_report').report_action(self.id)


    def get_sale_by_category_statistique_by_product(self):
        list_all = []
        ligne = []
        ligne_detail = []
        total = 0
        total_cat = 0
        total_all = 0
        block = []

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v_out = j + str(" 05:59:59")

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start
            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        total_qty = 0
        price_unit = 0
        products = []
        list_products = self.env['product.product'].search([])
        for p in list_products:
            products.append({'id':p.id,'name':p.name})

        categ_statistiques = self.env['product.category.statistique'].search([('id','not in',[8])])

        for cat in categ_statistiques:
            for p in products:
                # for s in sale:
                sl = self.env['account.move.line'].search([('product_id','=',p.get('id')), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out) ]) #('order_id', '=', s.id),
                for l in sl:
                    if l.move_id.move_type in ['out_invoice','in_invoice','out_refund','in_refund'] and l.product_id.product_tmpl_id.categ_stat_id.id == cat.id and l.move_id.state in ['posted']:# and l.create_date >= datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S") and l.create_date <= datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S"):#order_id.date_order
                        total_qty += l.quantity
                        total += l.price_subtotal
                        price_unit = l.price_unit

                # Get Vente de service folio
                sale_line_folio = self.env['hotel.service.line'].search(
                    [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])
                for l in sale_line_folio:
                    if p.get('id') == l.product_id.id and l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                        total_qty += l.product_uom_qty
                        total += l.price_subtotal
                        price_unit = l.price_unit



                # for s in pos:
                sl = self.env['pos.order.line'].search([('product_id','=',p.get('id') ), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)]) #('order_id', '=', s.id),
                for l in sl:
                    if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id and l.order_id.state in ['paid', 'done', 'invoiced']:# and l.order_id.date_order >= datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S") and l.order_id.date_order <= datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S"):
                        total_qty += l.qty
                        total += l.price_subtotal_incl
                        price_unit = l.price_unit

                if total != 0:
                    ligne_detail.append({'produit': p.get('name'), 'qty': total_qty,'prix_unitaire': int(price_unit),'stotal': int(total) })

                total_all += total
                total_cat += total
                total = 0
                price_unit = 0
                total_qty = 0


            if total_cat != 0:
                block.append({'cat':cat.name,'id': cat.id,'ligne_detail':ligne_detail,'total':int(total_cat)})
                ligne.append({'cat':cat.name,'id': cat.id,'total':int(total_cat)})
                total_cat = 0
                ligne_detail = []

        #CAS PRODUCT SANS CATEGORY STATISTIQUE

        for p in products:
            # for s in sale:
            sl = self.env['sale.order.line'].search([('product_id','=',p.get('id')), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)]) #('order_id', '=', s.id),
            for l in sl:
                if not l.product_id.product_tmpl_id.categ_stat_id and l.order_id.state in ['sale', 'deliver', 'deliver_not_paid']: # and l.create_date >= datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S") and l.create_date <= datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S"):#order_id.date_order
                    total_qty += l.product_uom_qty
                    total += l.price_subtotal
                    price_unit = l.price_unit

            # Get Vente de service folio
            sale_line_folio = self.env['hotel.service.line'].search(
                [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])
            for l in sale_line_folio:
                if p.get('id') == l.product_id.id and not l.product_id.product_tmpl_id.categ_stat_id:
                    total_qty += l.product_uom_qty
                    total += l.price_subtotal
                    price_unit = l.price_unit

            # for s in pos:
            sl = self.env['pos.order.line'].search([('product_id','=',p.get('id')), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)]) #('order_id', '=', s.id),
            for l in sl:
                if not l.product_id.product_tmpl_id.categ_stat_id and l.order_id.state in ['paid', 'done', 'invoiced']:# and l.order_id.date_order >= datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S") and l.order_id.date_order <= datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S"):
                    total_qty += l.qty
                    total += l.price_subtotal_incl
                    price_unit = l.price_unit

            if total != 0:
                ligne_detail.append({'produit': p.get('name'), 'qty': total_qty, 'prix_unitaire': int(price_unit), 'stotal': int(total)})

            total_all += total
            total_cat += total
            total = 0
            price_unit = 0
            total_qty = 0


        total_all += total
        if total_cat != 0:
            block.append({'cat': 'AUTRES', 'id': 0, 'ligne_detail': ligne_detail, 'total': int(total_cat)})
            ligne.append({'cat': 'AUTRES', 'id': 0, 'total': int(total)})
            total_cat = 0
            ligne_detail = []

        #Get Hebergement
        total_heb = 0
        if self.type_report == "periodic":
            folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=',self.date_start),
                                                                        ('agence_id','=',self.env.user.branch_id.id)])
        else:
            if self.agence_id:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', last_j),
                                                                            ('agence_id','=',self.agence_id.id)])
            else:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', last_j)])

        for fl_back in folio_backups:
            if fl_back.room_status in ["occupied","liberé"]:
                total_heb += fl_back.room_price
        if total_heb != 0:
            block.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'ligne_detail': [], 'total': int(total_heb)})
            ligne.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'total': int(total_heb)})

        total_all += total_heb
        list_all.append({'ligne': ligne, 'total': int(total_all),'block':block, 'date_deb':j_v_in,'date_fin':j_v_out,'last_j':last_j.strftime('%d-%m-%Y')})
        self.report_data = json.dumps(list_all)
        return {}


    def print_billan_sale_cat_statistique_by_product(self):
        self.get_sale_by_category_statistique_by_product()
        return self.env.ref('hotel.hotel_bilan_sale_cat_stat_product_report').report_action(self.id)

    # fonction qui retourne un nombre sur au moins deux caracteres sous chaine
    def str2charNumber(self, nb):
        if (len(str(nb)) == 1):
            return '0' + str(nb)
        else:
            return str(nb)

    # fonction qui retourne une liste de jour des mois a partir d'une date début
    def get_list_day(self, dat_deb, dat_fin):
        fin = parser.parse(dat_fin.strftime('%Y-%m-%d'))
        jour = dat_deb.strftime('%Y-%m-%d')
        list = []
        while (parser.parse(jour) <= fin):
            j = self.str2charNumber(parser.parse(jour).year) + '-' + self.str2charNumber(
                parser.parse(jour).month) + '-' + self.str2charNumber(parser.parse(jour).day)
            list.append(j)
            jour = (parser.parse(jour) + timedelta(days=1)).strftime('%Y-%m-%d')
        return list


    def get_creance_folio_global(self):
        list_all = []
        ligne = []
        total = 0
        folios = self.env['hotel.folio'].search([('solde_folio', '>', 0),('state','not in',['draft','cancel'])])
        for fl in folios:
            check = False
            for vals in ligne:
                if vals.get('partner_id') == fl.partner_id.id:
                    vals.update({'creance': vals.get('creance') + fl.solde_folio})
                    check = True
                    total += fl.solde_folio
            if not check:
                ligne.append({'partner_id':fl.partner_id.id,
                                 'partner': fl.partner_id.name,
                                 'creance': fl.solde_folio
                                 })
                total += fl.solde_folio

        list_all.append({'ligne': ligne,
                         'total': total})
        return list_all

    def get_creance_folio_detail(self):
        list_all = []
        ligne = []
        t_column_name = []
        list_value_key = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12','14']
        t_column = {'partner':"", '0': 'Société', '1': 'JANVIER', '2': 'FEVRIER', '3': 'MARS', '4': 'AVRIL', '5': 'MAI', '6': 'JUIN', '7': 'JUILET', '8': 'AOUT', '9': 'SEPTEMBRE','10':'OCTOBRE','11':'NOVEMBRE','12':'DECEMBRE','14':'TOTAL_CREANCE'}  # 25 = total_ligne
        t_column_name.append(t_column)
        value_month = {'partner_id':0,'partner':"", '0': 0, '1': 0, '2': 0, '3': 0, '4': 0, '5': 0, '6': 0, '7': 0, '8': 0, '9': 0, '10': 0,'11': 0,'12': 0,'13':0,'14':0}  # 25 = total_ligne
        value_month_data = {'partner_id':0,'partner':"", '0': 0, '1': {'val':0,'vendeur':''},
                            '2': {'val':0,'vendeur':''}, '3': {'val':0,'vendeur':''}, '4': {'val':0,'vendeur':''},
                            '5': {'val':0,'vendeur':''}, '6': {'val':0,'vendeur':''}, '7': {'val':0,'vendeur':''},
                            '8': {'val':0,'vendeur':''}, '9': {'val':0,'vendeur':''}, '10': {'val':0,'vendeur':''},
                            '11': {'val':0,'vendeur':''},'12': {'val':0,'vendeur':''},'13':{'val':0,'vendeur':''},'14':{'val':0,'vendeur':''}}  # 25 = total_ligne
        total_colonne = {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0, '6': 0, '7': 0, '8': 0, '9': 0, '10': 0,'11': 0,'12': 0,'13':0,'14':0}  # 25 = total_ligne
        folios = self.env['hotel.folio'].search([('solde_folio', '>', 0),('state','not in',['draft','cancel'])])
        for fl in folios:
            check_in = False
            for vals in ligne:
                if vals.get('partner_id') == fl.partner_id.id:
                    if str(fl.checkin_date.month) in vals:
                        vals.get(str(fl.checkin_date.month)).update(
                            {'val': vals.get(str(fl.checkin_date.month)).get('val') + fl.solde_folio,
                             'vendeur': vals.get(str(fl.checkin_date.month)).get('vendeur') + fl.user_id.partner_id.name or "" + "/"})

                    else:
                        vals.get('13').update({'val': vals.get('13').get('val') + fl.solde_folio,
                                                'vendeur': vals.get('13').get('vendeur') + fl.user_id.partner_id.name or "" + "/"})

                    check_in = True

                    if str(fl.checkin_date.month) in total_colonne:
                        total_colonne.update({str(fl.checkin_date.month): total_colonne.get(
                            str(fl.checkin_date.month)) + int(fl.solde_folio)})



            if not check_in:
                partner_company = ""
                if fl.partner_company_id:
                    partner_company = fl.partner_company_id.name
                value_month_data.update({'partner_id':fl.partner_id.id,
                                    'partner':fl.partner_id.name.upper(),
                                    '0':partner_company
                                    })

                if str(fl.checkin_date.month) in value_month_data:
                    value_month_data.get(str(fl.checkin_date.month)).update({'val': value_month_data.get(str(fl.checkin_date.month)).get('val') + fl.solde_folio,
                                                                            'vendeur': value_month_data.get(str(fl.checkin_date.month)).get('vendeur') + fl.user_id.partner_id.name or "" + "/"})
                else:
                    value_month_data.get('13').update({'val': value_month_data.get('13').get('val') + fl.solde_folio,
                                                        'vendeur': value_month_data.get('13').get('vendeur') + fl.user_id.partner_id.name or "" + "/"})


                ligne.append(value_month_data)
                check_in = False

                if str(fl.checkin_date.month) in total_colonne:
                    total_colonne.update({str(fl.checkin_date.month): total_colonne.get(
                        str(fl.checkin_date.month)) + int(fl.solde_folio)})

                value_month_data = {'partner_id': 0, 'partner': "", '0': 0, '1': {'val': 0, 'vendeur': ''},
                                    '2': {'val': 0, 'vendeur': ''}, '3': {'val': 0, 'vendeur': ''},
                                    '4': {'val': 0, 'vendeur': ''},
                                    '5': {'val': 0, 'vendeur': ''}, '6': {'val': 0, 'vendeur': ''},
                                    '7': {'val': 0, 'vendeur': ''},
                                    '8': {'val': 0, 'vendeur': ''}, '9': {'val': 0, 'vendeur': ''},
                                    '10': {'val': 0, 'vendeur': ''},
                                    '11': {'val': 0, 'vendeur': ''}, '12': {'val': 0, 'vendeur': ''},
                                    '13': {'val': 0, 'vendeur': ''},
                                    '14': {'val': 0, 'vendeur': ''}}  # 25 = total_ligne


        for vals in ligne:
            t_total = 0
            for i in list_value_key:
                t_total += vals.get(i).get('val')
            vals.update({'14': {'val': t_total}})


        t_total = 0
        for i in list_value_key:
            t_total += total_colonne.get(i)
        total_colonne.update({'14': int(t_total)})

        list_all.append({'ligne':ligne,
                         'list_value_key': list_value_key,
                         't_column': t_column,
                         't_column_name': t_column_name,
                         'total_colonne': total_colonne,
                         })

        self.report_data = json.dumps(list_all)
        return  list_all


    def print_hotel_creance_global(self):
        self.get_creance_folio_detail()
        return self.env.ref('hotel.hotel_creance_global_report').report_action(self.id)


    def get_sale_by_category_statistique_horizontal_align(self):
        list_all = []
        ligne = []
        ligne_detail = []
        total = 0
        total_all = 0
        total_heb = 0
        total_heb_hgmt = 0
        total_heb_sieste = 0
        block = []
        t_column_name = []

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_v_out = j + str(" 05:59:59")

        date_debut = j_v_in
        date_fin = j_v_out

        list_day = self.get_list_day(datetime.strptime(last_j.strftime("%Y-%m-%d"),"%Y-%m-%d"), datetime.strptime(last_j.strftime("%Y-%m-%d"),"%Y-%m-%d"))

        som_line = 0
        som_3 = som_4 = som_5 = som_6 = som_7 = som_8 = som_9 = som_10 = som_10 = som_11 = som_12 = som_13 = som_14 = som_15 = som_16 = som_17 = som_18 = som_19 = som_20 = som_21 = som_22 = som_23 = 0
        t_column = {'8': 'HEBERGEMENT','25': 'SIESTE', '10': '', '11': '','4': '','5':'',  '9': '','15': '','26': '', '16': '', '17': '', '18': '', '19': '', '20': '', '21': '', '22': '', '23': '','24':'AUTRE','30':'TOTAL.LIGNE'} #25 = total_ligne

        categ_statistiques = self.env['product.category.statistique'].search([('id', 'not in', [8])],order="id asc")
        for cat in categ_statistiques:
            t_column.update({str(cat.id):cat.name})

        t_column_name.append(t_column)

        list_value_key = ['8','25','10', '11', '5', '9', '15','26','16','19','20','22','24','30'] #25 = total_ligne
        total_colonne = {'8':0,'25':0,'10':0, '11':0,'4':0, '5':0, '9':0, '15':0,'26':0,'16':0,'17':0,'18':0,'19':0,'20':0,'21':0,'22':0,'23':0,'24':0,'30':0}
        value_day_all = []
        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

            date_debut = j_v_in
            date_fin = j_v_out
            list_day = self.get_list_day(self.date_start, self.date_end)

        for day in list_day:

            j_v_in = day + str(" 06:00:00")
            j_plus_1 = datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1)
            j_v_out = j_plus_1.strftime('%Y-%m-%d') + str(" 05:59:59")

            value_day = {'date': '', '8':0,'25':0,'10':0, '11':0,'4':0, '5':0, '9':0, '15':0, '26':0,'16':0,'17':0,'18':0,'19':0,'20':0,'21':0,'22':0,'23':0,'24':0,'30':0} #25 = total_ligne

            value_day.update({'date': parser.parse(day).strftime('%d-%m-%Y')})
            categ_statistiques = self.env['product.category.statistique'].search([('id','not in',[8,25])], order="id asc")

            if self.agence_id:
                sale = self.env['account.move'].search(
                    [('invoice_date', '>=', day), ('invoice_date', '<=', day), ('folio_id', '=', False),
                     ('state', 'in', ['posted']),
                     ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund']),
                     ('branch_id', '=', self.agence_id.id)])

                pos = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']),
                     ('agence_id', '=', self.agence_id.id)])  # ('user_id', '=', self.user_id.id),

            else:
                sale = self.env['account.move'].search(
                    [('invoice_date', '>=', day), ('invoice_date', '<=', day), ('folio_id', '=', False),
                     ('state', 'in', ['posted']),
                     ('move_type', 'in', ['out_invoice', 'in_invoice', 'out_refund', 'in_refund'])
                     ])

                pos = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']),
                     ])  # ('user_id', '=', self.user_id.id),


            for cat in categ_statistiques:

                for s in sale:
                    # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
                    for l in s.invoice_line_ids:
                        if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                            if l.price_subtotal != 0:
                                ligne_detail.append({'produit': l.product_id.name, 'qty': l.quantity,'discount':l.discount, 'unite': l.product_uom_id.name,
                                                     'prix_unitaire': int(l.price_unit),'stotal': int(l.price_subtotal) })
                                total += l.price_subtotal
                                som_line += l.price_subtotal


                for s in pos:
                    # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
                    for l in s.lines:
                        if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                            if l.price_subtotal_incl != 0:
                                ligne_detail.append({'produit': l.product_id.name, 'qty': l.qty, 'discount':l.discount, 'unite': l.product_uom_id.name,
                                                     'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal_incl)})

                                total += l.price_subtotal_incl
                                som_line += l.price_subtotal_incl

                # Get Vente de service folio
                sale_line_folio = self.env['hotel.service.line'].search(
                    [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])

                for l in sale_line_folio:
                    if l.product_id.product_tmpl_id.categ_stat_id.id == cat.id:
                        if l.price_subtotal != 0:
                            ligne_detail.append(
                                {'produit': l.product_id.name, 'qty': l.quantity, 'discount': l.discount,
                                 'unite': l.product_uom.name,
                                 'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                            total += l.price_subtotal
                            som_line += l.price_subtotal

                total_all += total

                if total != 0:
                    if str(cat.id) in value_day:
                        block.append({'cat':cat.name,'id': cat.id,'ligne_detail':ligne_detail,'total':int(total)})
                        ligne.append({'cat':cat.name,'id': cat.id,'total':int(total)})
                        value_day.update({str(cat.id):int(total)})
                        total_colonne.update({str(cat.id): total_colonne.get(str(cat.id)) + int(total)})
                        total = 0
                        ligne_detail = []
                    else:
                        block.append({'id': 24, 'ligne_detail': ligne_detail, 'total': int(total)})
                        ligne.append({'id': 24, 'total': int(total)})
                        value_day.update({str(24): int(total)})
                        total_colonne.update({str(24): total_colonne.get(str(24)) + int(total)})
                        total = 0
                        ligne_detail = []

            #CAS PRODUCT SANS CATEGORY STATISTIQUE

            for s in sale:
                # sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
                for l in s.invoice_line_ids:
                    if not l.product_id.product_tmpl_id.categ_stat_id:
                        if l.price_subtotal != 0:
                            ligne_detail.append({'produit': l.product_id.name, 'qty': l.quantity, 'discount': l.discount,
                                                 'unite': l.product_uom_id.name,
                                                 'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                            total += l.price_subtotal
                            som_line += l.price_subtotal

            # Get Vente de service folio
            sale_line_folio = self.env['hotel.service.line'].search(
                [('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out)])
            for l in sale_line_folio:
                if not l.product_id.product_tmpl_id.categ_stat_id:
                    if l.price_subtotal != 0:
                        ligne_detail.append(
                            {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'discount': l.discount,
                             'unite': l.product_uom.name,
                             'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal)})
                        total += l.price_subtotal
                        som_line += l.price_subtotal

            for s in pos:
                # sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
                for l in s.lines:
                    if not l.product_id.product_tmpl_id.categ_stat_id:
                        if l.price_subtotal_incl != 0:
                            ligne_detail.append({'produit': l.product_id.name, 'qty': l.qty, 'discount': l.discount,
                                                 'unite': l.product_uom_id.name,
                                                 'prix_unitaire': int(l.price_unit), 'stotal': int(l.price_subtotal_incl)})
                            total += l.price_subtotal_incl
                            som_line += l.price_subtotal_incl

            total_all += total
            if total != 0:
                block.append({'cat': 'AUTRE', 'id': 24, 'ligne_detail': ligne_detail, 'total': int(total)})
                ligne.append({'cat': 'AUTRE', 'id': 24, 'total': int(total)})
                value_day.update({'24': int(total)})
                total_colonne.update({'24': total_colonne.get('24') + int(total)})
                total = 0
                ligne_detail = []

            #Get Hebergement
            total_heb = 0
            total_heb_hgmt = 0
            total_heb_sieste = 0
            if self.agence_id:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', day),('agence_id','=',self.agence_id.id)])
            else:
                folio_backups = self.env['hotel.folio.room.backup'].search([('date', '=', day)])
            for fl_back in folio_backups:
                if fl_back.room_status in ["occupied","liberé"]:
                    total_heb += fl_back.room_price
                    if fl_back.folio_id.is_sieste or (fl_back.folio_line_id.price_unit <= 10000 and fl_back.partner_id.id not in [285]):
                        total_heb_sieste += fl_back.room_price
                    else:
                        total_heb_hgmt += fl_back.room_price
            if total_heb != 0:
                #hebergement
                block.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'ligne_detail': [], 'total': int(total_heb_hgmt)})
                ligne.append({'cat': 'HEBERGEMENT (détail cf. état planning room)','id':8 , 'total': int(total_heb_hgmt)})
                value_day.update({'8': int(total_heb_hgmt)})
                # Sieste
                block.append({'cat': 'SIESTE (détail cf. état planning room)', 'id': 25, 'ligne_detail': [],'total': int(total_heb_sieste)})
                ligne.append({'cat': 'SIESTE (détail cf. état planning room)', 'id': 25, 'total': int(total_heb_sieste)})
                value_day.update({'25': int(total_heb_sieste)})

            value_day.update({'30': int(som_line + total_heb)})
            total_colonne.update({'8': total_colonne.get('8') + int(total_heb_hgmt)})
            total_colonne.update({'25': total_colonne.get('25') + int(total_heb_sieste)})
            value_day_all.append(value_day)
            som_line = 0

        total_all += total_heb
        t_total = 0
        for i in list_value_key:
            t_total += total_colonne.get(i)
        total_colonne.update({'30': int(t_total)})



        wizard_brouillard = self.env['report.account.accountant.wizard'].create({'name': 'Brouillard',
                                                                                 'date_start': self.date_start,
                                                                                 'date_end': self.date_end,
                                                                                 'journal_id': self.journal_id.id,
                                                                                 })
        data_brouillard = wizard_brouillard.get_brouillard_de_caisse()
        list_brouillard_sorti = []
        list_brouillard_om = []
        products = self.env['product.template'].search([('can_be_expensed','=',True)])
        for pp in products:
            prod = self.env['product.product'].search([('product_tmpl_id', '=', pp.id)], limit=1)
            for l in data_brouillard[0].get("list"):
                if l['product_id'] == prod.id:
                    check_in = False
                    for vals in list_brouillard_sorti:
                        if vals.get('product_id') == prod.id:
                            vals.update({'debit': vals.get('debit') + l['debit'],
                                         'credit': vals.get('credit') + l['credit']})
                            check_in = True
                    if not check_in:
                        list_brouillard_sorti.append({'product_id': l['product_id'],
                                                      'libelle': pp.name.upper(),
                                                      'debit': l['debit'],
                                                      'credit': l['credit'],
                                                      })
                        check_in = False

        for l in data_brouillard[0].get("list"):
            if l['journal_dest_id'] == 39 and l['type_piece'] == 'sortie':
                check_in = False
                for vals in list_brouillard_om:
                    if vals.get('journal_dest_id') == 39:
                        vals.update({'debit': vals.get('debit') + l['debit'],
                                     'credit': vals.get('credit') + l['credit']})
                        check_in = True
                if not check_in:
                    list_brouillard_om.append({'journal_dest_id': 39,
                                                  'libelle': 'MOUVEMENT OM',
                                                  'debit': l['debit'],
                                                  'credit': l['credit'],
                                                  })
                    check_in = False

        if self.env.user.branch_id.id == 1: #Yde
            wizard_brouillard.write({'journal_ids':[(6,0,[39,36,33])]})

        data_brouillard_all = wizard_brouillard.get_brouillard_all()
        # _logger.info("data_brouillard_all....XXXXXXXXXXXXXXXXX."+str(data_brouillard_all))

        list_all.append({'ligne': ligne, 'total': int(total_all),
                         'block':block, 'date_deb':date_debut,
                         'date_fin':date_fin,'last_j':last_j.strftime('%d-%m-%Y'),
                         'value_day_all':value_day_all,
                         't_column_name':t_column_name,
                         'total_colonne':total_colonne,
                         'list_value_key':list_value_key,
                         'data_brouillard_all': data_brouillard_all,
                         'data_brouillard': data_brouillard[0].get("list"),
                         'brouillard_detail_entree': data_brouillard[0].get("detail_entree"),
                         'brouillard_solde': data_brouillard[0].get("total_solde"),
                         'list_brouillard_sorti': list_brouillard_sorti,
                         'list_brouillard_om': list_brouillard_om,
                         })
        self.report_data = json.dumps(list_all)
        # _logger.info("listall.......XXXXXXXXXXXXXXXX..ALIGN  HORIZON...."+str(list_all))
        return {}


    def print_billan_sale_cat_statistique_horizontal(self):
        self.get_sale_by_category_statistique_horizontal_align()
        return self.env.ref('hotel.hotel_bilan_sale_cat_stat_hor_report').report_action(self.id)


    def print_billan_sale_cat_statistique_horizontal_csv(self):
        raise UserWarning('Fonction en construction')

    def get_pos_order_with_discount(self):
        list_all = []
        ligne = []
        ligne_detail = []
        total_cat = 0
        total_all = 0
        total_vente = 0


        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 01:00:00")
        j_v_in_move = last_j.strftime('%Y-%m-%d')
        j_v_out = j + str(" 00:59:59")
        j_v_out_move = j

        if self.agence_id:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '>=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id)])
        else:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '>=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])

        if self.work_place_id:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id),
                 ('work_place_id', '=', self.work_place_id.id)])

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 07:00:00")
            j_v_in_move = self.date_start.strftime('%Y-%m-%d')
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 23:59:59")
            j_v_out_move = self.date_end.strftime('%Y-%m-%d')

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

            last_j = self.date_start

            if self.agence_id:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id)])
            else:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced'])])


            if self.work_place_id:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id),('work_place_id', '=', self.work_place_id.id)])

        total_discount = 0
        total_vente = 0
        total = []
        partner_name = ""
        for pos in pos_orders:
            if pos.partner_id:
                partner_name = pos.partner_id.name
            for line in pos.lines:
                if line.discount != 0:
                    total_discount += line.price_unit * line.qty * line.discount / 100
                    total_vente += line.price_subtotal_incl
                    ligne.append({'vente':pos.name,
                                  'vendeur':pos.employee_id.name,
                                  'partner_name':partner_name,
                                  'product':line.product_id.name,
                                  'date':pos.date_order.strftime('%d-%m-%Y'),
                                  'pu':int(line.price_unit),
                                  'qty':line.qty,
                                  'discount':line.discount,
                                  'total':int(line.price_subtotal_incl),
                                  'lieu':pos.work_place_id.name,
                                  'amount_discount': int(line.price_unit * line.qty * line.discount / 100)})

        total.append({'total_discount':int(total_discount),'total_vente':int(total_vente)})
        list_all.append({'ligne':ligne,'total':total})
        return list_all


    def print_pos_order_with_discount(self):
        return self.env.ref('hotel.pos_order_discount_detail_report').report_action(self.id)

    #Liste des avances de paiement
    def get_list_paiement_circulation(self):
        list_all = []
        ligne = []
        total = 0
        total_payment_circulation = 0
        if self.agence_id:
            paiements = self.env['account.payment'].search([('state', 'in', ['posted']),('agence_id', '=', self.agence_id.id)])
        else:
            paiements = self.env['account.payment'].search([('state', 'in', ['posted'])])

        if self.work_place_id:
            paiements = self.env['account.payment'].search([('state', 'in', ['posted']),('agence_id', '=', self.agence_id.id),('work_place_id', '=', self.work_place_id.id)])
        partner_type = ""
        paiement_type = ""
        for p in paiements:
            total_amount_invoice = 0
            for invoice in p.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if p.amount > total_amount_invoice:
                if p.payment_type == "inbound":
                    partner_type = "client"
                    paiement_type = "entré"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
                if p.payment_type == "outbound":
                    partner_type = "fournisseur"
                    paiement_type = "sorti"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
            if total_payment_circulation != 0:
                ligne.append({'partner': p.partner_id.name, 'partner_type': partner_type,'paiement_type': paiement_type, 'paiement': p.name,
                              'date': p.date.strftime('%d-%m-%Y'),'montant_paiement':int(p.amount), 'montant': int(total_payment_circulation),
                              'methode': p.journal_id.name})
            total = total + total_payment_circulation
            total_payment_circulation = 0
        list_all.append({'ligne': ligne, 'total': int(total)})
        return list_all


    def print_bilan_paiement_avance(self):
        return self.env.ref('hotel.bilan_paiement_avance_report').report_action(self.id)



    def get_pos_order_with_price_unit_modify(self):
        list_all = []
        ligne = []
        ligne_detail = []
        total_cat = 0
        total_all = 0
        total_vente = 0


        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 01:00:00")
        j_v_in_move = last_j.strftime('%Y-%m-%d')
        j_v_out = j + str(" 00:59:59")
        j_v_out_move = j

        if self.agence_id:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id)])
        else:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])

        if self.work_place_id:
            pos_orders = self.env['pos.order'].search(
                [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                 ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id),
                 ('work_place_id', '=', self.work_place_id.id)])

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_v_in_move = self.date_start.strftime('%Y-%m-%d')
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 00:59:59")
            j_v_out_move = self.date_end.strftime('%Y-%m-%d')
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

            if self.agence_id:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id)])
            else:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced'])])

            if self.work_place_id:
                pos_orders = self.env['pos.order'].search(
                    [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                     ('state', 'in', ['paid', 'done', 'invoiced']), ('agence_id', '=', self.agence_id.id),('work_place_id', '=', self.work_place_id.id)])

        total_discount = 0
        total_montant_variation = 0
        total = []
        taux_variation = 0
        montant_variation = 0
        partner_name = ""
        for pos in pos_orders:
            if pos.partner_id:
                partner_name = pos.partner_id.name
            for line in pos.lines:
                if line.price_unit != line.product_id.list_price:
                    if line.product_id.list_price != 0:
                        taux_variation = ( line.product_id.list_price - line.price_unit) * 100 / line.product_id.list_price
                        montant_variation = line.product_id.list_price - line.price_unit
                    total_montant_variation += montant_variation * line.qty
                    ligne.append({'vente':pos.name,
                                  'vendeur':pos.employee_id.name,
                                  'partner_name':partner_name,
                                  'product':line.product_id.name,
                                  'date':pos.date_order.strftime('%d-%m-%Y'),
                                  'pu':int(line.price_unit),
                                  'pu_default':int(line.product_id.list_price),
                                  'qty':line.qty,
                                  'discount':line.discount,
                                  'taux_variation':round(taux_variation,2),
                                  'montant_variation': int(montant_variation * line.qty) ,
                                  'total':int(line.price_subtotal_incl),
                                  'lieu':pos.work_place_id.name,
                                  'amount_discount': int(line.price_unit * line.qty * line.discount / 100)})
                    montant_variation = 0
                    taux_variation = 0

        total.append({'total_montant_variation':int(total_montant_variation)})
        list_all.append({'ligne':ligne,'total':total})
        return list_all


    def print_pos_order_price_unit_modify(self):
        return self.env.ref('hotel.pos_order_pu_modify_report').report_action(self.id)


    def set_ch_fr_eng(self,a):
        a = str(a)
        a = a.replace('é', 'e')
        a = a.replace('à', 'a')
        a = a.replace('è', 'e')
        a = a.replace('ù', 'u')
        a = a.replace('â', 'a')
        a = a.replace('ê', 'e')
        a = a.replace('î', 'i')
        a = a.replace('ô', 'o')
        a = a.replace('û', 'u')
        a = a.replace('ç', 'c')
        a = a.replace('°', 'o')
        return a


    def get_detail_operation_vente_compta_csv(self):

        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_detail_operation_vente_compta()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_suivi_autres_ventes_"+data[0].get('last_j')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
                u'Date;Heure;Utilisateur;Lieu;Client;Societe;Chambre;folio;Vente.N°;method;Categ;Produit;Total'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get('ligne')
        for line in data_line_value:
            file_line =(
                    str(self.set_ch_fr_eng(line['date_vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['time'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['user'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['lieu'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['client'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['societe'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['room'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['folio'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['method'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['categ'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['article'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['montant'] or "")).replace('.', ',')+"\n"
            )
            full_doc.write(file_line)

        #ADD TOTAL LINE SECTION

        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total') or "").replace('.', ',') +  "\n"
        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'detail_operation_vente',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }


    #get suivi autre reglement
    def get_bilan_suivi_reglement_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_suivi_reglement()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_suivi_autres_reglement_" + data[0].get('last_j')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Date;Utilisateur;Client;Societe;Chambre;Vente.No;method;Avance' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data[0].get('list')
        for line in data_line_value:
            if line['avance'] != 0:
                file_line = (
                        str(self.set_ch_fr_eng(line['date_vente'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['user'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['client'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['societe'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['room'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['vente'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['method'] or "")) + ";" +
                        str(self.set_ch_fr_eng(line['avance'] or "")).replace('.', ',') + "\n"
                )
                full_doc.write(file_line)

        # ADD TOTAL LINE SECTION

        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total_avance') or "").replace('.', ',') + "\n"
        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'bilan_suivi_autres_reglement',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def get_sale_by_category_statistique_by_product_csv(self):

        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_sale_by_category_statistique_by_product()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_vente_category_statistique_by_product_"+data[0].get('last_j')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
                u'Designation;Qté;PU;Total'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_value_bloc = data[0].get('block')
        for bloc in data_value_bloc:
            #Add titre block
            file_line = (
                    str(self.set_ch_fr_eng(bloc['cat'] or "")) + ";;;" "\n"
            )
            full_doc.write(file_line)

            for line in bloc['ligne_detail']:
                file_line =(
                        str(self.set_ch_fr_eng(line['produit'] or ""))+";"+
                        str(self.set_ch_fr_eng(line['qty'] or ""))+";"+
                        str(self.set_ch_fr_eng(line['prix_unitaire'] or "")).replace('.', ',')+";"+
                        str(self.set_ch_fr_eng(line['stotal'] or "")).replace('.', ',')+"\n"
                )
                full_doc.write(file_line)

            #Add total bloc
            file_line = (
                    ";" +
                    ";" +
                    ";" +
                    str(self.set_ch_fr_eng(bloc['total'] or "")).replace('.', ',') + ";" "\n"
            )
            full_doc.write(file_line)

        #ADD TOTAL All LINE SECTION

        file_line = (
                ";" +
                ";" +
                ";" +
                str(data[0].get('total') or "").replace('.', ',') +  "\n"
        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'vente_category_statistique_by_product',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def get_sale_by_category_statistique_horizontal_align_csv(self):

        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_sale_by_category_statistique_horizontal_align()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_vente_category_statistique_par_jour_"+data[0].get('date_deb')+"_"+data[0].get('date_fin')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        data_value_titre = data[0].get('t_column_name')
        for t in data_value_titre:
            file_line = (
                    str(self.set_ch_fr_eng("Date")) + ";"+
                    str(self.set_ch_fr_eng(t['1'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['2'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['3'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['4'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['5'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['6'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['7'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['8'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['9'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['10'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['11'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['15'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['16'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['17'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['18'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['19'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['20'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['21'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['22'] or "")) + ";"+
                    str(self.set_ch_fr_eng(t['23'] or "")) + "\n"
            )

        full_doc.write(file_line)

        #ADD CONTENT
        data_value_bloc = data[0].get('value_day_all')
        for line in data_value_bloc:
            file_line =(
                    str(self.set_ch_fr_eng(line['date'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['1'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['2'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['3'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['4'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['5'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['6'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['7'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['8'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['9'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['10'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['11'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['15'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['16'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['17'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['18'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['19'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['20'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['21'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['22'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['23'] or "")).replace('.', ',')+"\n"
            )
            full_doc.write(file_line)

        # #ADD TOTAL All LINE SECTION
        #
        # file_line = (
        #         ";" +
        #         ";" +
        #         ";" +
        #         str(data[0].get('total') or "").replace('.', ',') +  "\n"
        # )

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'vente_category_statistique_by_product',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def get_detail_operation_vente_suivi_offert_csv(self):

        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_detail_operation_vente_suivi_offert()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_suivi_des_offerts_"+data[0].get('last_j')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
                u'Date;Heure;Utilisateur;Lieu;Client;Societe;Chambre;Vente.N°;method;Categ;Produit;pu;pu_normal;Total;Total_normal'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get('ligne')
        for line in data_line_value:
            file_line =(
                    str(self.set_ch_fr_eng(line['date_vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['time'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['user'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['lieu'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['client'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['societe'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['room'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['method'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['categ'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['article'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['pu'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['pu_normal'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['montant'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['montant_normal'] or "")).replace('.', ',')+"\n"
            )
            full_doc.write(file_line)

        #ADD TOTAL LINE SECTION

        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                "\n"

        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'detail_operation_vente',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }

    def get_billan_sale_list_detail_csv(self):

        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_operation_sale_customer()
        data = self.get_report_data_json_to_list()
        file_name = "bilan_vente_detail_"+data[0].get('last_j')

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
                u'Date;Heure;Client;Societe;Chambre;folio;N° Vente;method;Article;Montant.Vente;Avance;Reste'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get('list')
        for line in data_line_value:
            chn_article = ""
            for art in line['article']:
                chn_article += "Produit: "+(art['produit'] or "")+""+"qty: "+str(art['qty'] or "")+""+"unite: "+(art['unite'] or "")+""+"PU: "+str(art['prix_unitaire'] or "")
            file_line =(
                    str(self.set_ch_fr_eng(line['date_vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['time'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['client'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['societe'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['room'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['folio'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['vente'] or ""))+";"+
                    str(self.set_ch_fr_eng(line['method'] or ""))+";"+
                    str(self.set_ch_fr_eng(chn_article or ""))+";"+
                    str(self.set_ch_fr_eng(line['montant'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['avance'] or "")).replace('.', ',')+";"+
                    str(self.set_ch_fr_eng(line['reste'] or "")).replace('.', ',')+"\n"
            )
            full_doc.write(file_line)

        #ADD TOTAL LINE SECTION

        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total') or "").replace('.', ',') + ";" +
                str(data[0].get('total_avance') or "").replace('.', ',') + ";" +
                str(data[0].get('total_reste') or "").replace('.', ',') +  "\n"
        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'detail_operation_vente',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }


    # Permet d'obtenir la liste des achat
    def get_operation_purchase(self):
        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=0)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 01:00:00")
        j_in = last_j.strftime('%Y-%m-%d')
        j_v_out = j + str(" 23:59:59")
        j_out = j

        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 01:00:00")
            j_in = self.date_start.strftime('%Y-%m-%d')
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 23:59:59")
            j_out = self.date_end.strftime('%Y-%m-%d')
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

        purchase = self.env['purchase.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                      ('status', 'in', ['deliver', 'deliver_not_paid', 'not_deliver','purchase']),
                                                      ('state', 'not in', ['cancel'])])  # ('user_id', '=', self.user_id.id),
        if self.agence_id:
            purchase = self.env['purchase.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                          ('status', 'in', ['deliver', 'deliver_not_paid', 'not_deliver','purchase']),
                                                          ('state', 'not in', ['cancel']),
                                                          ('agence_id', '=',self.agence_id.id)])
        # if self.work_place_id:
        #     purchase = self.env['purchase.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
        #                                                   ('status', 'in',['deliver', 'deliver_not_paid', 'not_deliver','purchase']),
        #                                                   ('state', 'not in', ['cancel']),
        #                                                   ('agence_id', '=', self.agence_id.id),
        #                                                   ('work_place_id', '=',self.work_place_id.id)])  # ('user_id', '=', self.user_id.id),



        list = []
        list_all = []
        ligne = []
        som = 0
        liste_art = []
        for pur in purchase:
            for line in pur.order_line:
                liste_art.append({'product':line.product_id.name,
                                  'qyt':line.product_qty,
                                  'pu':line.price_unit,
                                  'uom':line.product_uom.name,
                                  'total':line.price_subtotal})
                list.append({'partner':pur.partner_id.name,
                             'date':pur.date_order.strftime('%d-%m-%Y'),
                             'ref':pur.name,
                             'number':pur.purchase_number,
                             'memo':pur.memo,
                             'product': line.product_id.name,
                             'qty': line.product_qty,
                             'qty_received': line.qty_received,
                             'pu': line.price_unit,
                             'uom': line.product_uom.name,
                             'total': line.price_subtotal})

            ligne.append({'partner':pur.partner_id.name,
                          'date':pur.date_order.strftime('%d-%m-%Y'),
                          'ref':pur.name,
                          'memo':pur.memo,
                          'article':liste_art,
                          })
            liste_art = []
        list_all.append({'list':list,'ligne':ligne})
        return list_all



    def get_operation_purchase_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_operation_purchase()

        if self.type_report == "dayly":
            dte = self.date.strftime('%d-%m-%Y')
        else:
            dte = self.date_start.strftime('%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y')

        file_name = "liste_achat_" + (self.agence_id.name or " ") + "_" + (
                self.work_place_id.name or "") + "_" + dte

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Fournisseur;Date Commande;Ref Commande;No Commande;Article;Qte Commande;Qte Livre;uom;PU;Montant' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data[0].get('list')
        for line in data_line_value:
            file_line = (
                    str(self.set_ch_fr_eng(line['partner'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['date'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['number'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['product'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['qty'] or "")).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['qty_received'] or "")).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['uom'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['pu'] or "")).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['total'] or "")).replace('.', ',') + ";" + "\n"
            )
            full_doc.write(file_line)


        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'achat',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }







    # Permet d'obtenir la liste des ventes des / d'un client
    def get_chiffre_affaire_global_periode(self):

        j = self.date.strftime('%Y-%m-%d')

        last_j = self.date - timedelta(days=1)

        last_j = datetime.strptime(last_j.strftime("%Y-%m-%d"), "%Y-%m-%d")

        j_v_in = last_j.strftime('%Y-%m-%d') + str(" 06:00:00")
        j_in = last_j.strftime('%Y-%m-%d')

        j_v_out = j + str(" 05:59:59")
        j_v_out_night = j + str(" 01:00:00")
        j_out = j

        total_room_capacity = 0

        if self.agence_id:
            rooms = self.env['hotel.room'].search([('is_surplus_product','=',False),('agence_id','=',self.agence_id.id)])
            room_backup = self.env['hotel.folio.room.backup'].search([('date', '=', j_in),('agence_id','=',self.agence_id.id)])

        else:
            rooms = self.env['hotel.room'].search([('is_surplus_product','=',False)])
            room_backup = self.env['hotel.folio.room.backup'].search([('date', '>=', j_in), ('date', '<', j_out)])

        total_room_capacity = len(rooms)
        if self.type_report == "periodic":
            j_v_in = self.date_start.strftime('%Y-%m-%d') + str(" 06:00:00")
            j_in = self.date_start.strftime('%Y-%m-%d')
            j_v_out = self.date_end.strftime('%Y-%m-%d') + str(" 05:59:59")
            j_out = self.date_end.strftime('%Y-%m-%d')
            last_j = self.date_start

            j_v_in = self.date_in.strftime("%Y-%m-%d %H:%M:%S")
            j_v_out = self.date_out.strftime("%Y-%m-%d %H:%M:%S")

            if self.agence_id:
                rooms = self.env['hotel.room'].search([('is_surplus_product','=',False),('agence_id','=',self.agence_id.id)])
                room_backup = self.env['hotel.folio.room.backup'].search([('date', '>=', j_in), ('date', '<=', j_out),('agence_id','=',self.agence_id.id)])

            else:
                rooms = self.env['hotel.room'].search([('is_surplus_product','=',False)])
                room_backup = self.env['hotel.folio.room.backup'].search([('date', '>=', j_in), ('date', '<=', j_out)])

            r = relativedelta.relativedelta(parser.parse(j_out), parser.parse(j_in))
            total_room_capacity = len(rooms) * (r.years * 365 + r.months * 30 + r.days + 1)

        self.date_in = datetime.strptime(j_v_in, "%Y-%m-%d %H:%M:%S")
        self.date_out = datetime.strptime(j_v_out, "%Y-%m-%d %H:%M:%S")

        list_all = []
        section_room = []
        total_room_available = 0
        total_room_free = 0
        total_room_vendue = 0
        total_room_hs = 0
        total_room_reserved = 0
        somme_room_price = 0
        somme_room_price_hgmt = 0
        somme_room_price_sieste = 0

        for fl_back in room_backup:
            if fl_back.room_status == "available":
                total_room_available += 1
            if fl_back.room_status in ["occupied","liberé"]:
                if fl_back.room_price == 0:
                    total_room_free += 1
                else:
                    total_room_vendue += 1

                somme_room_price += fl_back.room_price
                if fl_back.folio_id.is_sieste or (fl_back.folio_line_id.price_unit <= 10000 and fl_back.partner_id.id not in [285]) :
                    somme_room_price_sieste += fl_back.room_price
                else:
                    somme_room_price_hgmt += fl_back.room_price
            if fl_back.room_status == "hs":
                total_room_hs += 1
            if fl_back.room_status == "reserved":
                total_room_reserved += 1

        room_average = 0
        if total_room_vendue != 0:
            room_average = somme_room_price / total_room_vendue

        section_room.append({'room_capacity':total_room_capacity,
                             'room_hs': total_room_hs,
                             'room_free':total_room_free,
                             'room_avalable_to_sale':total_room_capacity - total_room_free - total_room_hs,
                             'room_vendue':total_room_vendue,
                             'taux_occupation':(total_room_vendue/(total_room_capacity - total_room_free - total_room_hs))*100,
                             'ca': int(somme_room_price),
                             'ca_hgmt': int(somme_room_price_hgmt),
                             'ca_sieste': int(somme_room_price_sieste),
                             'room_average': int(room_average)})

        category_statistique = []
        total_somme_cat = 0
        self.get_sale_by_category_statistique()
        data_cat_stat = self.get_report_data_json_to_list()
        # for data in data_cat_stat:
        #     for line in data.get('ligne'):
        #         category_statistique.append({'cat':line.get('cat'), 'total':line.get('total')})
        #         total_somme_cat += line.get('total')

        wizard_brouillard = self.env['report.account.accountant.wizard'].create({'name': 'Brouillard',
                                                                                 'date_start': self.date_start,
                                                                                 'date_end': self.date_end,
                                                                                 'journal_id': self.journal_id.id,
                                                                                 })
        data_brouillard = wizard_brouillard.get_brouillard_de_caisse()

        list_brouillard_sorti = []
        list_brouillard_om = []
        products = self.env['product.template'].search([('can_be_expensed', '=', True)])
        for pp in products:
            prod = self.env['product.product'].search([('product_tmpl_id', '=', pp.id)], limit=1)
            for l in data_brouillard[0].get("list"):
                if l['product_id'] == prod.id:
                    check_in = False
                    for vals in list_brouillard_sorti:
                        if vals.get('product_id') == prod.id:
                            vals.update({'debit': vals.get('debit') + l['debit'],
                                         'credit': vals.get('credit') + l['credit'],
                                         })
                            check_in = True
                    if not check_in:
                        list_brouillard_sorti.append({'product_id': l['product_id'],
                                                      'libelle': pp.name.upper(),
                                                      'debit': l['debit'],
                                                      'credit': l['credit'],
                                                      })
                        check_in = False

        for l in data_brouillard[0].get("list"):
            if l['journal_dest_id'] == 39 and l['type_piece'] == 'sortie':
                check_in = False
                for vals in list_brouillard_om:
                    if vals.get('journal_dest_id') == 39:
                        vals.update({'debit': vals.get('debit') + l['debit'],
                                     'credit': vals.get('credit') + l['credit']})
                        check_in = True
                if not check_in:
                    list_brouillard_om.append({'journal_dest_id': 39,
                                                  'libelle': 'MOUVEMENT OM',
                                                  'debit': l['debit'],
                                                  'credit': l['credit'],
                                                  })
                    check_in = False

        if self.env.user.branch_id.id == 1: #Yde
            wizard_brouillard.write({'journal_ids':[(6,0,[39,36,33])]})

        data_brouillard_all = wizard_brouillard.get_brouillard_all()

        section_offert = []
        somme_offert_room = 0
        somme_offert_direction = 0
        total_offert = 0
        pos_payment = self.env['pos.payment'].search(
            [('payment_date', '>=', j_v_in),
             ('payment_date', '<=', j_v_out),])
        for line in pos_payment:
            if line.payment_method_id.id == 6:#Offert dans chambre
                somme_offert_room += line.amount
                total_offert += line.amount
            if line.payment_method_id.id == 0:#Offert direction
                somme_offert_direction += line.amount
                total_offert += line.amount
        section_offert.append({'offert_inclus_chambre':int(somme_offert_room),
                               'offert_direction':int(somme_offert_direction)})

        section_caisse = []
        self.get_caisse_dayly_by_payment_detail()
        data_caisse  = self.get_report_data_json_to_list()

        if self.agence_id:
            room_categ = self.env['hotel.room.type'].search([('agence_id','=',self.agence_id.id)])
        else:
            room_categ = self.env['hotel.room.type'].search([])
        nb_room = 0
        somme_ca_room_categ = 0
        total_somme_ca_room_categ = 0
        total_somme_ca_room_categ_average = 0
        somme_categ_average = 0
        total_nb_room_categ = 0
        section_room_categ = []
        for room_type in room_categ:
            for fl_back in room_backup:
                if fl_back.room_type_id.id == room_type.id and fl_back.room_status in ["occupied","liberé"]:

                    if fl_back.room_price != 0:
                        total_nb_room_categ += 1
                        nb_room += 1
                        somme_ca_room_categ += fl_back.room_price
                        total_somme_ca_room_categ += fl_back.room_price

            if nb_room != 0:
                somme_categ_average = somme_ca_room_categ/nb_room
                total_somme_ca_room_categ_average += somme_categ_average
            if nb_room != 0:
                section_room_categ.append({'categ':room_type.name,
                                           'nb_categ': nb_room,
                                           'ca_categ_room':int(somme_ca_room_categ),
                                           'ca_categ_average': int(somme_categ_average),
                                           })
            nb_room = 0
            somme_ca_room_categ = 0
            somme_categ_average = 0

        total_somme_ca_room_categ_average = 0
        if total_nb_room_categ != 0:
            total_somme_ca_room_categ_average = total_somme_ca_room_categ/total_nb_room_categ

        list_all.append({'section_room':section_room,
                         'section_cat_stat':data_cat_stat[0].get('ligne'),
                         'section_offert':section_offert,
                         'total_offert':int(total_offert),
                         'section_caisse':data_caisse[0].get('block'),
                         'section_caisse_list':data_caisse[0].get('list'),
                         'total_section_caisse':data_caisse[0].get('total'),
                         'section_room_categ':section_room_categ,
                         'total_somme_ca_room_categ':int(total_somme_ca_room_categ),
                         'total_nb_room_categ':int(total_nb_room_categ),
                         'total_somme_ca_room_categ_average':int(total_somme_ca_room_categ_average),
                         'data_brouillard':data_brouillard[0].get("list"),
                         'brouillard_detail_entree':data_brouillard[0].get("detail_entree"),
                         'brouillard_solde':data_brouillard[0].get("total_solde"),
                         'list_brouillard_sorti':list_brouillard_sorti,
                         'list_brouillard_om':list_brouillard_om,
                         'data_brouillard_all':data_brouillard_all,
                         'date_deb':j_v_in,'date_fin':j_v_out,'last_j':last_j.strftime("%d-%m-%Y")
                         })


        # self.report_data = json.dumps(list_all)
        _logger.info("VALUE..........."+str(list_all))
        return list_all

    def print_chiffre_affaire_global(self):
        self.get_chiffre_affaire_global_periode()
        return self.env.ref('hotel.bilan_ca_global_report').report_action(self.id)

    # fonction qui retourne un nombre sur au moins deux caracteres sous chaine
    def str2charNumber(self, nb):
        if (len(str(nb)) == 1):
            return '0' + str(nb)
        else:
            return str(nb)

    # fonction qui retourne une liste de jour des mois a partir d'une date début
    def get_list_day(self, dat_deb, dat_fin):
        fin = dat_fin
        jour = dat_deb
        list = []
        while (jour <= fin):
            j = self.str2charNumber(jour.year) + '-' + self.str2charNumber(jour.month) + '-' + self.str2charNumber(
                jour.day)
            list.append(j)
            jour = jour + timedelta(days=1)
        return list







