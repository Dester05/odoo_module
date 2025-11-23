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

from . import integerToWord
from .function import *

import json
import logging

_logger = logging.getLogger(__name__)


class HotelAccountMoveAgregate(models.Model):
    """"""

    _name = "account.move.aggregate"
    _description = "Account Move Aggregate"

    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, help="")
    date = fields.Date(string=_("Date"), default=date.today())
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), help="")
    move_ids = fields.Many2many("account.move", string=_("Factures"), help="")
    pos_order_ids = fields.Many2many("pos.order", string=_("Vente Pos"), help="")
    code = fields.Char(string=_("Code"), default="New", help="")
    state = fields.Selection([('draft','Brouillon'),('done','Terminé')], default='draft', string=_("Etat"), readonly=True)
    amount_total = fields.Float(string=_("Montant Total"), compute="_compute_amount_total", store=True)
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), tracking=True,
                              default=lambda self: self.env.user, required=True, readonly=True, )
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one("res.currency", string=_("Société"), default=lambda self: self.env.user.company_id.currency_id)

    @api.depends("date")
    def _compute_name(self):
        for rec in self:
            if rec.date:
                rec.name = "Invoices Aggregate du " + rec.date.strftime('%d-%m-%Y')


    def set_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})


    def set_done(self):
        for rec in self:
            rec.write({'state': 'done'})


    def valided(self):
        for rec in self:
            rec.write({'state': 'done'})
            rec.write({'code': self.env["ir.sequence"].next_by_code("hotel.account.move.aggregat")})


    @api.depends("move_ids","pos_order_ids")
    def _compute_amount_total(self):
        total = 0
        for rec in self:
            for line in rec.move_ids:
                total += line.amount_total_folio

            for line in rec.pos_order_ids:
                total += line.amount_total

            rec.amount_total = total


    def get_line_data(self):
        list_all = []
        block = []
        ligne_room_block = []
        total = 0
        total_pdj = 0
        total_dj = 0
        total_autre = 0
        total_room_service = 0
        total_all = 0
        for move in self.move_ids:
            #BLOCK LIGNE DIRECT
            partner = move.partner_id
            if move.folio_id:
                partner = move.folio_id.partner_id

            for line in move.invoice_line_ids:
                #hebergement
                categ_stat1 = self.env['product.category.statistique'].search([('name','like','HEBERGEMENT')])
                if line.display_type != "line_section" and line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat1.ids:
                    if line.price_total != 0:
                        ligne_room_block.append({'libelle': "Hébergement "+partner.name+" du "+move.folio_id.checkin_date.strftime('%d-%m-%Y')+" au "+move.folio_id.checkout_date.strftime('%d-%m-%Y'),
                                             'uom': 'Nuités',
                                             'qty': line.quantity,
                                             'pu': line.price_unit,
                                             'taxe': line.price_total - line.price_subtotal,
                                             'total':line.price_total})
                        total += line.price_total #line.price_subtotal

                #service de chambre
                categ_stat2 = self.env['product.category.statistique'].search([('name', 'like', 'SERVICE/LOCATION')])
                if line.display_type != "line_section" and line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat2.ids:
                    if line.price_total != 0:
                        total += line.price_total # line.quantity * line.price_unit
                        total_room_service += line.price_total # line.quantity * line.price_unit

                #restauration
                categ_stat3 = self.env['product.category.statistique'].search([('name', 'like', 'RESTAURATION')])
                if line.display_type != "line_section" and line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat3.ids:
                    if line.price_subtotal != 0:
                        total += line.price_total #line.quantity * line.price_unit
                        total_pdj += line.price_total # line.quantity * line.price_unit

                #dejeuner
                categ_stat4 = self.env['product.category.statistique'].search([('name', 'like', 'DEJEUNER')])
                if line.display_type != "line_section" and line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat4.ids:
                    if line.price_total != 0:
                        total += line.price_total # line.quantity * line.price_unit
                        total_dj += line.price_total #line.quantity * line.price_unit

                list_categ_stat = categ_stat1.ids + categ_stat2.ids + categ_stat3.ids + categ_stat4.ids
                if line.display_type != "line_section" and line.product_id.product_tmpl_id.categ_stat_id.id not in list_categ_stat:
                    if line.price_total != 0:
                        total += line.price_total #line.quantity * line.price_unit
                        total_autre += line.price_total # line.quantity * line.price_unit

            #BLOCK LINE POS
            for pos in move.hotel_folio_pos_ids:
                for line in pos.pos_order_id.lines:
                    if line.product_id.product_tmpl_id.categ_stat_id.id in [13]:
                        if line.price_subtotal_incl != 0:
                            total += line.price_subtotal_incl # line.qty * line.price_unit
                            total_room_service += line.price_subtotal_incl #line.qty * line.price_unit
                    if  line.product_id.product_tmpl_id.categ_stat_id.id in [18]:
                        if line.price_subtotal_incl != 0:
                            total += line.price_subtotal_incl #line.qty * line.price_unit
                            total_pdj += line.price_subtotal_incl # line.qty * line.price_unit

                    if line.product_id.product_tmpl_id.categ_stat_id.id in [8,2,7]:
                        if line.price_subtotal_incl != 0:

                            total += line.price_subtotal_incl # line.qty * line.price_unit
                            total_dj += line.price_subtotal_incl # line.qty * line.price_unit

                    if  line.product_id.product_tmpl_id.categ_stat_id.id not in [13,18,8,2,7]:
                        if line.price_subtotal_incl != 0:
                            total += line.price_subtotal_incl #line.qty * line.price_unit
                            total_autre += line.price_subtotal_incl # line.qty * line.price_unit

            if total_pdj != 0:
                ligne_room_block.append({'libelle': "RESTAURATION ",
                                                 'uom': 'Unité',
                                                 'qty': 1,
                                                 'taxe': 0,
                                                 'pu': total_pdj,
                                                 'total':total_pdj})
            if total_dj != 0:
                ligne_room_block.append({'libelle': "DEJEUNER ",
                                                 'uom': 'Unité',
                                                 'qty': 1,
                                                 'taxe': 0,
                                                 'pu': total_dj,
                                                 'total':total_dj})
            if total_room_service != 0:
                ligne_room_block.append({'libelle': "SERVICE/LOCATION ",
                                                 'uom': 'Unité',
                                                 'qty': 1,'taxe': 0,
                                                 'pu': total_room_service,
                                                 'total':total_room_service})
            if total_autre != 0:
                ligne_room_block.append({'libelle': "AUTRE SERVICE ",
                                                 'uom': 'Unité',
                                                 'qty': 1,'taxe': 0,
                                                 'pu': total_autre,
                                                 'total':total_autre})

            block.append({'ligne': ligne_room_block,'libelle':move.name,'amount': move.amount_total_folio})
            total_all += move.amount_total_folio
            ligne_room_block = []
            # total = 0
            total_pdj = 0
            total_dj = 0
            total_autre = 0
            total_room_service = 0

        # BLOCK  POS Ventes
        for pos in self.pos_order_ids:  # move.hotel_folio_pos_ids:
            for line in pos.lines:
                # service de chambre
                categ_stat2 = self.env['product.category.statistique'].search([('name', 'like', 'SERVICE/LOCATION')])
                if line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat2.ids:
                    if line.price_subtotal_incl != 0:
                        total += line.price_subtotal_incl # line.qty * line.price_unit
                        total_room_service += line.price_subtotal_incl # line.qty * line.price_unit

                # restauration
                categ_stat3 = self.env['product.category.statistique'].search([('name', 'like', 'RESTAURATION')])
                if line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat3.ids:
                    if line.price_subtotal_incl != 0:
                        total += line.price_subtotal_incl # line.qty * line.price_unit
                        total_pdj += line.price_subtotal_incl # line.qty * line.price_unit

                # dejeuner
                categ_stat4 = self.env['product.category.statistique'].search([('name', 'like', 'DEJEUNER')])
                if line.product_id.product_tmpl_id.categ_stat_id.id in categ_stat4.ids:
                    if line.price_subtotal_incl != 0:
                        total += line.price_subtotal_incl # line.qty * line.price_unit
                        total_dj += line.price_subtotal_incl # line.qty * line.price_unit

                list_categ_stat = categ_stat2.ids + categ_stat3.ids + categ_stat4.ids
                if line.product_id.product_tmpl_id.categ_stat_id.id not in list_categ_stat:
                    if line.price_subtotal_incl != 0:
                        total += line.price_subtotal_incl #line.qty * line.price_unit
                        total_autre += line.price_subtotal_incl # line.qty * line.price_unit

            if total_pdj != 0:
                ligne_room_block.append({'libelle': "RESTAURATION ",
                                         'uom': 'Unité',
                                         'qty': 1,'taxe': 0,
                                         'pu': total_pdj,
                                         'total': total_pdj})
            if total_dj != 0:
                ligne_room_block.append({'libelle': "JUS/BOISSONS ",
                                         'uom': 'Unité',
                                         'qty': 1,'taxe': 0,
                                         'pu': total_dj,
                                         'total': total_dj})
            if total_room_service != 0:
                ligne_room_block.append({'libelle': "SERVICE/LOCATION ",
                                         'uom': 'Unité',
                                         'qty': 1,'taxe': 0,
                                         'pu': total_room_service,
                                         'total': total_room_service})
            if total_autre != 0:
                ligne_room_block.append({'libelle': "AUTRE SERVICE ",
                                         'uom': 'Unité',
                                         'qty': 1,'taxe': 0,
                                         'pu': total_autre,
                                         'total': total_autre})

            block.append({'ligne': ligne_room_block, 'libelle': pos.name,'amount': pos.amount_total})
            total_all += pos.amount_total
            ligne_room_block = []
            # total = 0
            total_pdj = 0
            total_dj = 0
            total_autre = 0
            total_room_service = 0

        list_all.append({'block': block, 'total': total,'total_all':total_all})
        return list_all


    def button_print_account_move_aggregate(self):
        return self.env.ref('hotel.folio_account_move_aggregate_nodetail_report').report_action(self.id)


    def button_print_account_move_aggregate_detail(self):
        return self.env.ref('hotel.folio_account_move_aggregate_report').report_action(self.id)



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