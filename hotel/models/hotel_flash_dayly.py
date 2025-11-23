# -*- coding: utf-8 -*-

'''
Created on 27 Dec. 2020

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

class HotelFlashDayly(models.Model):
    """"""
    _name = "hotel.flash.dayly"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Hotel Flash Dayly"
    _order = "date desc"

    def _get_default_line_value(self):
        value = []
        product_cat_stat = self.env['product.category.statistique'].search([], order="sequence asc")#('id','not in',[8,16,19,10])
        for categ in product_cat_stat:
            if categ.is_display:
                value.append((0, 0, {'categ_stat_id': categ.id, 'amount_prev': 0,'amount_reel': 0,'amount_prev_cumul':0, 'amount_reel_cumul':0, 'type':'cumul_auto'}))
        return value

    def _get_default_line_manuel_value(self):
        value = []
        product_cat_stat = self.env['product.category.statistique'].search([('id','in',[0])], order="sequence asc")
        for categ in product_cat_stat:
            if categ.is_display:
                value.append((0, 0, {'categ_stat_id': categ.id, 'amount_prev': 0,'amount_reel': 0,'amount_prev_cumul':0, 'amount_reel_cumul':0,'type':'cumul_manuel'}))
        return value

    def _default_room_available(self):
        rooms = self.env['hotel.room'].search([('is_surplus_product','=',False)])
        return len(rooms)

    def _default_room_hs(self):
        rooms = self.env['hotel.room'].search([('status','in',['hs'])])
        return len(rooms)


    name= fields.Char(string=_("Nom"), compute="_compute_name", tracking=True, store=True)
    date = fields.Date(string=_("Date"), default=date.today(), tracking=True,)
    date_report = fields.Date(string=_("Date Report"), compute="_compute_report", store=True, tracking=True,)
    room_capacity_prev = fields.Float(string=_("Capacité prévu"), default=_default_room_available, tracking=True, help="")
    room_capacity_prev_cumul = fields.Float(string=_("Capacité prévu Cumul"),  tracking=True, help="")
    room_capacity_reel = fields.Float(string=_("Capacité réel"), default=_default_room_available, tracking=True, help="")
    room_capacity_reel_cumul = fields.Float(string=_("Capacité réel Cumul"), tracking=True, help="")
    room_available_prev = fields.Float(string=_("Total Chambre disponible"),  tracking=True, help="")
    room_available_prev_cumul = fields.Float(string=_("Total Chambre disponible cumul"), default=0, help="")
    room_available_reel = fields.Float(string=_("Total Chambre disponible réel"), help="")
    room_available_reel_cumul = fields.Float(string=_("Total Chambre disponible réel cumul"), help="")
    room_hs_prev = fields.Float(string=_("Total Chambre hors service"), default=_default_room_hs, tracking=True, help="")
    room_hs_prev_cumul = fields.Float(string=_("Total Chambre hors service prévu cumul"), help="")
    room_hs_reel = fields.Float(string=_("Total Chambre hors service réel"), help="")
    room_hs_reel_cumul = fields.Float(string=_("Total Chambre hors service réel cumul"), help="")
    room_occupied_prev = fields.Float(string=_("Total Chambre vendue prévu"), default=0, tracking=True, help="")
    room_occupied_prev_cumul = fields.Float(string=_("Total Chambre vendue prévu cumul"), help="")
    room_occupied_reel = fields.Float(string=_("Total Chambre vendue réel"), help="")
    room_occupied_reel_cumul = fields.Float(string=_("Total Chambre vendue réel cumul"), help="")
    room_reserved_reel = fields.Float(string=_("Total Chambre reservé réel"), help="")
    room_reserved_reel_cumul = fields.Float(string=_("Total Chambre reservé réel cumul"), help="")
    room_reserved_prev = fields.Float(string=_("Total Chambre reservé prévu"), help="")
    room_reserved_prev_cumul = fields.Float(string=_("Total Chambre reservé prévu cumul"), help="")

    total_partner_day_prev = fields.Float(string=_("Total Client prévu"), default=0, tracking=True, help="")
    total_partner_day_prev_cumul = fields.Float(string=_("Total Client prévu cumul"), help="")
    total_partner_day_reel = fields.Float(string=_("Total Client réel"), help="")
    total_partner_day_reel_cumul = fields.Float(string=_("Total Client réel cumul"), help="")

    flash_dayly_line_ids = fields.One2many("hotel.flash.dayly.line", "flash_dayly_id", default=_get_default_line_value, string=_("Flash dayly"), tracking=True, help="")
    flash_dayly_manuel_line_ids = fields.One2many("hotel.flash.dayly.manuel.line", "flash_dayly_id" ,default=_get_default_line_manuel_value, string=_("Flash dayly"), tracking=True, help="")
    observation = fields.Text(string=_("Observation"), help="")

    user_id = fields.Many2one("res.users", string=_("Utilisateur"), tracking=True,
                              default=lambda self: self.env.user, required=True, readonly=True, )
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends("date")
    def _compute_name(self):
        for rec in self:
            if rec.date:
                rec.name = "Flash Daily Report du "+rec.date.strftime('%d-%m-%Y')


    @api.depends("date")
    def _compute_report(self):
        for rec in self:
            rec.date_report = rec.date - timedelta(days=1)

    _sql_constraints = [
        ('flash_dayly_uniq_day',
         'UNIQUE (date)',
         "Flash Dayly déjà existant !")]

    def get_date_report(self):
        return self.date - timedelta(days=1)

    def compute_all_global(self):
        daylys = self.env['hotel.flash.dayly'].search([], order="date asc")
        for d in daylys:
            if d.date.month == self.date.month and d.date.year == self.date.year:
                d.compute_all()

    def loading_default_value_objective_mensuel(self):
        list_cat_exist = []
        for line in self.flash_dayly_line_ids:
            list_cat_exist.append(line.categ_stat_id.id)

        product_cat_stat = self.env['product.category.statistique'].search([('id', 'not in', [0])],
                                                                           order="sequence asc")
        for categ in product_cat_stat:
            if categ.is_display and categ.id not in list_cat_exist:
                self.write({'flash_dayly_line_ids': [(0, 0,
                                                      {'categ_stat_id': categ.id, 'amount_prev': 0, 'amount_reel': 0,
                                                       'amount_prev_cumul': 0, 'amount_reel_cumul': 0,
                                                       'type': 'cumul_auto'})]})

    def compute_all(self):
        self.loading_default_value_objective_mensuel()
        self.compute_amount_reel_all()
        self.compute_amount_cumul_all()
        self.compute_amount_cumul_manuel_all()
        self.compute_taux_occupation()
        self.compute_price_moyen_room()
        self.compute_indice_frequentation()

    def compute_amount_reel_all(self):
        for rec in self:
            wizard = self.env['folio.report.wizard'].create(
                {'name': 'wizard report name','date': rec.date.strftime('%Y-%m-%d'),
                 'company_id': self.env.user.company_id.id,'type_report':'dayly',
                 'agence_id':self.env.user.branch_id.id,
                 'work_place_id':self.env.user.work_place_id.id,
                 'user_id': self.env.user.id})
            last_j = rec.date - timedelta(days=1)

            room_backup = self.env['hotel.folio.room.backup'].search([('date','=',last_j.strftime('%Y-%m-%d'))])
            total_room_available = 0
            total_room_vendue = 0
            total_room_hs = 0
            total_room_reserved = 0
            total_partner = 0
            for fl_back in room_backup:
                if fl_back.room_status == "available":
                    total_room_available += 1
                if fl_back.room_status in ["occupied","liberé"]:
                    total_room_vendue += 1
                if fl_back.room_status == "hs":
                    total_room_hs += 1
                if fl_back.room_status == "reserved":
                    total_room_reserved += 1
                folio_backup = self.env['hotel.folio'].browse(fl_back.folio_id.id)
                for fl in folio_backup:
                    total_partner += fl.nb_person_male + fl.nb_person_female + fl.nb_person_child


            wizard.get_sale_by_category_statistique()
            data_cat_stat = wizard.get_report_data_json_to_list()
            for data in data_cat_stat:
                for line in data.get('ligne'):
                    for d_line in self.flash_dayly_line_ids:
                        if line.get('id') == d_line.categ_stat_id.id:
                            d_line.amount_reel = line.get('total')
                        if line.get('id') == 0 and d_line.categ_stat_id.id == 19:
                            d_line.amount_reel = line.get('total')

            rec.room_capacity_reel = rec.room_capacity_prev
            rec.room_available_prev = rec.room_capacity_prev - rec.room_hs_prev
            rec.room_available_reel =  rec.room_available_prev - rec.room_hs_reel #  total_room_available
            rec.room_hs_reel = total_room_hs
            rec.room_occupied_reel = total_room_vendue
            rec.room_reserved_reel = total_room_reserved
            rec.total_partner_day_reel = total_partner


    def compute_amount_cumul_all(self):
        list_last_cumul_line = []
        for rec in self:
            last_day = self.date - timedelta(days=1)
            if last_day.day != 1:
                last_flash = self.env['hotel.flash.dayly'].search([('date','=',last_day.strftime('%Y-%m-%d'))])
            else:
                last_flash = self.env['hotel.flash.dayly'].search([('id','=',0)])

            last_room_capacity_prev_cumul = 0
            last_room_capacity_reel_cumul = 0
            last_room_available_prev_cumul = 0
            last_room_available_reel_cumul = 0
            last_room_hs_prev_cumul = 0
            last_room_hs_reel_cumul = 0
            last_room_occupied_prev_cumul = 0
            last_room_occupied_reel_cumul = 0
            last_room_reserve_prev_cumul = 0
            last_room_reserve_reel_cumul = 0
            last_total_partner_day_prev_cumul = 0
            last_total_partner_day_reel_cumul = 0

            #Recherche valeur cumul jours passé (jour n-1)
            for l_flash in last_flash:
                last_room_capacity_prev_cumul = l_flash.room_capacity_prev_cumul
                last_room_capacity_reel_cumul = l_flash.room_capacity_reel_cumul

                last_room_available_prev_cumul = l_flash.room_available_prev_cumul
                last_room_available_reel_cumul = l_flash.room_available_reel_cumul

                last_room_hs_prev_cumul = l_flash.room_hs_prev_cumul
                last_room_hs_reel_cumul = l_flash.room_hs_reel_cumul

                last_room_occupied_prev_cumul = l_flash.room_occupied_prev_cumul
                last_room_occupied_reel_cumul = l_flash.room_occupied_reel_cumul

                last_room_reserve_prev_cumul = l_flash.room_reserved_prev_cumul
                last_room_reserve_reel_cumul = l_flash.room_reserved_reel_cumul

                last_total_partner_day_prev_cumul = l_flash.total_partner_day_prev_cumul
                last_total_partner_day_reel_cumul = l_flash.total_partner_day_reel_cumul
                for line in l_flash.flash_dayly_line_ids:
                    list_last_cumul_line.append({'cat_id':line.categ_stat_id.id,'amount_prev_cumul': line.amount_prev_cumul,'amount_reel_cumul': line.amount_reel_cumul})

            rec.room_capacity_prev_cumul = last_room_capacity_prev_cumul + rec.room_capacity_prev
            rec.room_capacity_reel_cumul = last_room_capacity_reel_cumul + rec.room_capacity_reel

            rec.room_available_prev_cumul = last_room_available_prev_cumul + rec.room_available_prev
            rec.room_available_reel_cumul = last_room_available_reel_cumul + rec.room_available_reel

            rec.room_hs_prev_cumul = last_room_hs_prev_cumul + rec.room_hs_prev
            rec.room_hs_reel_cumul = last_room_hs_reel_cumul + rec.room_hs_reel

            rec.room_occupied_prev_cumul = last_room_occupied_prev_cumul + rec.room_occupied_prev
            rec.room_occupied_reel_cumul = last_room_occupied_reel_cumul + rec.room_occupied_reel

            rec.room_reserved_prev_cumul = last_room_reserve_prev_cumul + rec.room_reserved_prev
            rec.room_reserved_reel_cumul = last_room_reserve_reel_cumul + rec.room_reserved_reel

            rec.total_partner_day_prev_cumul = last_total_partner_day_prev_cumul + rec.total_partner_day_prev
            rec.total_partner_day_reel_cumul = last_total_partner_day_reel_cumul + rec.total_partner_day_reel

            if len(list_last_cumul_line) != 0:
                for line in list_last_cumul_line:
                    for d_line in rec.flash_dayly_line_ids:
                        if line.get('cat_id') == d_line.categ_stat_id.id:
                            d_line.amount_prev_cumul = line.get('amount_prev_cumul') + d_line.amount_prev
                            d_line.amount_reel_cumul = line.get('amount_reel_cumul') + d_line.amount_reel
                        if not d_line.categ_stat_id.is_totalisable:
                            d_line.amount_prev_cumul = d_line.amount_prev
                            d_line.amount_reel_cumul = d_line.amount_reel

            else:
                for d_line in rec.flash_dayly_line_ids:
                    if d_line.categ_stat_id.is_totalisable:
                        d_line.amount_prev_cumul = d_line.amount_prev
                        d_line.amount_reel_cumul = d_line.amount_reel



    def compute_amount_cumul_manuel_all(self):
        list_last_cumul_line = []
        for rec in self:
            last_day = self.date - timedelta(days=1)
            if last_day.day != 1:
                last_flash = self.env['hotel.flash.dayly'].search([('date','=',last_day.strftime('%Y-%m-%d'))])
            else:
                last_flash = self.env['hotel.flash.dayly'].search([('id','=',0)])

            #Recherche valeur cumul jours passé (jour n-1)
            for l_flash in last_flash:
                for line in l_flash.flash_dayly_manuel_line_ids:
                    list_last_cumul_line.append({'cat_id':line.categ_stat_id.id,'amount_prev_cumul': line.amount_prev_cumul,'amount_reel_cumul': line.amount_reel_cumul})

            if len(list_last_cumul_line) != 0:
                for line in list_last_cumul_line:
                    for d_line in rec.flash_dayly_manuel_line_ids:
                        if line.get('cat_id') == d_line.categ_stat_id.id:
                            d_line.amount_prev_cumul = line.get('amount_prev_cumul') + d_line.amount_prev
                            d_line.amount_reel_cumul = line.get('amount_reel_cumul') + d_line.amount_reel
                        if not d_line.categ_stat_id.is_totalisable:
                            d_line.amount_prev_cumul = d_line.amount_prev
                            d_line.amount_reel_cumul = d_line.amount_reel

            else:
                for d_line in rec.flash_dayly_manuel_line_ids:
                    d_line.amount_prev_cumul =  d_line.amount_prev
                    d_line.amount_reel_cumul =  d_line.amount_reel


    def compute_taux_occupation(self):
        taux_reel = 0
        taux_reel_cumul = 0
        taux_prev_cumul = 0
        for rec in self:
            if (rec.room_available_prev) != 0:
                taux_reel = (rec.room_occupied_reel / (rec.room_available_reel))*100
            if rec.room_available_reel_cumul != 0:
                taux_reel_cumul = (rec.room_occupied_reel_cumul / (rec.room_available_reel_cumul))*100
            if rec.room_available_prev_cumul != 0:
                taux_prev_cumul = (rec.room_occupied_prev_cumul / (rec.room_available_prev_cumul))*100
            for d_line in rec.flash_dayly_line_ids:
                if d_line.categ_stat_id.id == 25:
                    d_line.amount_reel = taux_reel
                    d_line.amount_reel_cumul = taux_reel_cumul
                    d_line.amount_prev_cumul = taux_prev_cumul


    def compute_price_moyen_room(self):
        rooms = self.env['hotel.room'].search([])
        total = 0
        nb = 0
        for rec in self:
            hgmt_reel = 0
            hgmt_reel_cumul = 0
            hgmt_prev_cumul = 0
            for d_line in rec.flash_dayly_line_ids:
                if d_line.categ_stat_id.id == 24:
                    hgmt_reel = d_line.amount_reel
                    hgmt_reel_cumul = d_line.amount_reel_cumul
                    hgmt_prev_cumul = d_line.amount_prev_cumul

            for d_line in rec.flash_dayly_line_ids:
                if d_line.categ_stat_id.id == 27:
                    if self.room_occupied_reel != 0:
                        d_line.amount_reel = round(hgmt_reel/self.room_occupied_reel)
                    if self.room_occupied_reel_cumul != 0:
                        d_line.amount_reel_cumul = round(hgmt_reel_cumul/self.room_occupied_reel_cumul)
                    if self.room_occupied_prev_cumul != 0:
                        d_line.amount_prev_cumul = round(hgmt_prev_cumul/self.room_occupied_prev_cumul)


    def compute_indice_frequentation(self):
        indice_freq = 0 #Nombre de client diviser par chambre occupé
        indice_freq_cumul = 0
        indice_freq_prev_cumul = 0
        for rec in self:
            if rec.room_occupied_reel != 0:
                indice_freq = round(rec.total_partner_day_reel / rec.room_occupied_reel, 2)
                indice_freq_cumul = round(rec.total_partner_day_reel_cumul / rec.room_occupied_reel_cumul, 2)
            if rec.room_occupied_prev != 0:
                indice_freq_prev_cumul = round(rec.total_partner_day_prev_cumul / rec.room_occupied_prev_cumul, 2)
            for d_line in rec.flash_dayly_line_ids:
                if d_line.categ_stat_id.id == 26:
                    d_line.amount_reel = indice_freq
                    d_line.amount_reel_cumul = indice_freq_cumul
                    d_line.amount_prev_cumul = indice_freq_prev_cumul


    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + " " + symbol
        return chn

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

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

    def get_flash_dayly_line_data(self):
        list_all = []
        ligne = []
        ligne_manuel = []
        list_total = []
        total_prev = 0
        total_reel = 0
        total_prev_cumul = 0
        total_reel_cumul = 0
        for line in self.flash_dayly_line_ids:
            if line.type == "cumul_auto":
                ligne.append({'cat':line.categ_stat_id.name,
                              'id':line.categ_stat_id.id,
                              'amount_prev':line.amount_prev,
                              'amount_reel':line.amount_reel,
                              'amount_prev_cumul':line.amount_prev_cumul,
                              'amount_reel_cumul':line.amount_reel_cumul,
                              'totalisable': line.categ_stat_id.is_totalisable})
                if line.categ_stat_id.is_totalisable:
                    total_prev += line.amount_prev
                    total_reel += line.amount_reel
                    total_prev_cumul += line.amount_prev_cumul
                    total_reel_cumul += line.amount_reel_cumul
        list_total.append({'total_prev':total_prev,
                           'total_reel':total_reel,
                           'total_prev_cumul':total_prev_cumul,
                           'total_reel_cumul':total_reel_cumul})

        list_all.append({'ligne':ligne,'total':list_total})
        return list_all

    def buton_print_report(self):
        self.compute_all()
        return self.env.ref('hotel.hotel_flash_dayly_report').report_action(self.id)


    def get_sale_by_category_statistique(self):
        for rec in self:
            wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard report name', 'date': rec.date.strftime('%Y-%m-%d'),
             'company_id': self.env.user.company_id.id,
             'agence_id':self.env.user.branch_id.id,
             'work_place_id':self.env.user.work_place_id.id,
             'user_id': self.env.user.id,'type_report':'dayly'})
        data=wizard.get_sale_by_category_statistique()
        return data.get_report_data_json_to_list()


class HotelFlashDaylyLine(models.Model):
    """"""
    _name = "hotel.flash.dayly.line"
    _description = "Hotel Flash Dayly Line"
    _rec_name = "flash_dayly_id"

    flash_dayly_id = fields.Many2one("hotel.flash.dayly", string=_("Flash Daily"), help="")
    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Catégorie"), help="")
    amount_prev = fields.Float(string=_("Prévu"), default=0, help="")
    amount_prev_cumul = fields.Float(string=_("Cumul Prévu"), default=0, help="")

    amount_reel = fields.Float(string=_("Réel"), default=0, help="")
    amount_reel_cumul = fields.Float(string=_("Cumul Réel"), default=0, help="")

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    type = fields.Selection([('cumul_auto','Cumul Auto'),('cumul_manuel','Cumul_Manuel')], default='cumul_auto')



class HotelF(models.Model):
    """ """
    _name = "hotel.flash.dayly.manuel.line"
    _description = "hotel.flash.dayly.manuel.line"

    _rec_name = "flash_dayly_id"

    flash_dayly_id = fields.Many2one("hotel.flash.dayly", string=_("Flash Daily"), help="")
    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Catégorie"), help="")
    amount_prev = fields.Float(string=_("Prévu"), default=0, help="")
    amount_prev_cumul = fields.Float(string=_("Cumul Prévu"), default=0, help="")

    amount_reel = fields.Float(string=_("Réel"), default=0, help="")
    amount_reel_cumul = fields.Float(string=_("Cumul Réel"), default=0, help="")

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    type = fields.Selection([('cumul_auto', 'Cumul Auto'), ('cumul_manuel', 'Cumul_Manuel')], default='cumul_auto')



