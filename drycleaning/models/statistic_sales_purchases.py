# -*- coding: utf-8 -*-

# -*- coding: utf-8 -*-

'''
Created on 16 Sep. 2019

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from . funtions import *
import json
import logging

_logger = logging.getLogger(__name__)

class StatisticSaleProduct(models.Model):
    """

    """

    _name = "statistic.sale.products"
    _description = "Statistic Sales Products"
    _order = "date_stat desc"


    name = fields.Char(string=_("Nom "), default="Stat du ", compute="_compute_name", store=True, help="")
    benefice = fields.Float(string=_("Benefice"), default=0.0)
    gain_benef = fields.Float(string=_("Gain Benef"), default=0.0)

    solde_depense_jour = fields.Float(string=_("Cumul Solde Depense"), default=0.0)
    vente_jour = fields.Float(string=_("Vente du Jour"), default=0.0, help="")
    solde_vente_jour = fields.Float(string=_("Encaissement vente"), default=0.0)
    achat_jour = fields.Float(string=_("Achat Jour"), default=0.0, help="")
    solde_achat_jour = fields.Float(string=_("Decaissement Achat"), default=0.0)
    solde_pos_jour = fields.Float(string=_("Cumul Solde POS"), default=0.0)
    etat_caisse_jour = fields.Float(string=_("Caisse Journalier"), default=0.0)

    date_stat = fields.Date(string=_("Date Stat"), default=date.today())
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)

    @api.one
    @api.depends("date_stat")
    def _compute_name(self):
        self.name = "Stat du "+self.date_stat.strftime('%d-%m-%Y')

    _sql_constraints = [
        ('date_stat_uniq',
         'UNIQUE (date_stat)',
         "Statistique Vente pour ce jour deja existante, Date: " + date.today().strftime('%d-%m-%Y'))]


    def generat_state_day(self):
        _logger.info("GENERATION STAT JOUR....................")
        #block get etat caisse
        list_etat_caisse = []
        j = parser.parse(date.today().strftime('%Y-%m-%d'))
        j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
        j_v_out = j.strftime('%Y-%m-%d') + str(" 23:59:00")
        ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver'])])
        achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase'])])
        pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('payment_date','=',j)])
        pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('payment_date','=',j)])
        depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('payment_date','=',j)])
        pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('payment_date','=',j)])

        solde_vente = 0
        vente = 0
        solde_achat = 0
        achat = 0
        solde_pos = 0
        solde_depense = 0
        etat_caise = 0
        for pc in pay_clt:
            solde_vente = solde_vente + pc.amount
        for ve in ventes_jour:
            vente += ve.amount_total
        for pf in pay_four:
            solde_achat = solde_achat + pf.amount
        for ac in achats_jour:
            achat += ac.amount_total
        for pos in pos_caisse:
            solde_pos = solde_pos + pos.amount
        for d in depense:
            solde_depense = solde_depense + d.amount
        etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)

        list_etat_caisse.append({'solde_vente_jour':solde_vente,'solde_achat_jour':solde_achat,'solde_pos_jour':solde_pos,'etat_caisse_jour':etat_caise,'solde_depense_jour':solde_depense,'date_stat':j})

        test_stat_exist = self.env['statistic.sale.products'].search([('date_stat','=',date.today().strftime('%Y-%m-%d'))])

        if (len(test_stat_exist) == 0):
            stat = self.env['statistic.sale.products'].create({'etat_caisse_jour':etat_caise,
                                                               'solde_depense_jour':solde_depense,
                                                               'solde_vente_jour':solde_vente,
                                                               'vente_jour':vente,
                                                               'solde_achat_jour':solde_achat,
                                                               'achat_jour':achat,
                                                               'solde_pos_jour':solde_pos,
                                                               'date_stat':date.today(),
                                                               })

            self.env.cr.commit()
        else:
            test_stat_exist.write({'etat_caisse_jour':etat_caise,
                                   'solde_depense_jour':solde_depense,
                                   'solde_vente_jour':solde_vente,
                                   'vente_jour': vente,
                                   'solde_achat_jour':solde_achat,
                                   'achat_jour': achat,
                                   'solde_pos_jour':solde_pos,
                                   })

        return {}


    def update_stat_day(self):
        _logger.info("UPDATE STAT JOUR....................")
        #block get etat caisse
        jour = parser.parse("2019-09-12")


        list_etat_caisse = []
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        while jour <= parser.parse(date.today().strftime('%Y-%m-%d')):
            j = jour.strftime('%Y-%m-%d')
            j_v_in = j+str(" 00:00:00")
            j_v_out = j+str(" 23:59:00")
            ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver'])])
            achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase'])])
            pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('payment_date','=',j)])
            pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('payment_date','=',j)])
            depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('payment_date','=',j)])
            pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('payment_date','=',j)])

            solde_vente = 0
            vente = 0
            solde_achat = 0
            achat = 0
            solde_pos = 0
            solde_depense = 0
            etat_caise = 0
            for pc in pay_clt:
                solde_vente = solde_vente + pc.amount
            for ve in ventes_jour:
                vente += ve.amount_total
            for pf in pay_four:
                solde_achat = solde_achat + pf.amount
            for ac in achats_jour:
                achat += ac.amount_total
            for pos in pos_caisse:
                solde_pos = solde_pos + pos.amount
            for d in depense:
                solde_depense = solde_depense + d.amount
            etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)

            list_etat_caisse.append({'solde_vente_jour':solde_vente,'solde_achat_jour':solde_achat,'solde_pos_jour':solde_pos,'etat_caisse_jour':etat_caise,'solde_depense_jour':solde_depense,'date_stat':j})

            test_stat_exist = self.env['statistic.sale.products'].search([('date_stat','=',j)])

            if len(test_stat_exist) != 0:
                test_stat_exist.write({'etat_caisse_jour':etat_caise,
                                       'solde_depense_jour':solde_depense,
                                       'solde_vente_jour':solde_vente,
                                       'vente_jour': vente,
                                       'solde_achat_jour':solde_achat,
                                       'achat_jour': achat,
                                       'solde_pos_jour':solde_pos,
                                       })
            else:
                if (len(test_stat_exist) == 0):
                    stat = self.env['statistic.sale.products'].create({'etat_caisse_jour': etat_caise,
                                                                       'solde_depense_jour': solde_depense,
                                                                       'solde_vente_jour': solde_vente,
                                                                       'vente_jour': vente,
                                                                       'solde_achat_jour': solde_achat,
                                                                       'achat_jour': achat,
                                                                       'solde_pos_jour': solde_pos,
                                                                       'date_stat': j,
                                                                       })

                    self.env.cr.commit()

            jour = parser.parse(jour.strftime('%Y-%m-%d')) + timedelta(days=1)
            solde_vente = 0
            vente = 0
            solde_achat = 0
            achat = 0
            solde_pos = 0
            solde_depense = 0
            etat_caise = 0
        return {}



    def update_sta_dayly(self):
        _logger.info("UPDATE STAT JOURNALIER....................")

        stat = self.env['statistic.sale.products'].browse(self.id)
        jour = stat.date_stat
        j = jour.strftime('%Y-%m-%d')
        j_v_in = j+str(" 00:00:00")
        j_v_out = j+str(" 23:59:00")
        ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver'])])
        achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase'])])
        pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('payment_date','=',j)])
        pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('payment_date','=',j)])
        depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('payment_date','=',j)])
        pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('payment_date','=',j)])

        solde_vente = 0
        vente = 0
        solde_achat = 0
        achat = 0
        solde_pos = 0
        solde_depense = 0
        etat_caise = 0
        for pc in pay_clt:
            solde_vente = solde_vente + pc.amount
        for ve in ventes_jour:
            vente += ve.amount_total
        for pf in pay_four:
            solde_achat = solde_achat + pf.amount
        for ac in achats_jour:
            achat += ac.amount_total
        for pos in pos_caisse:
            solde_pos = solde_pos + pos.amount
        for d in depense:
            solde_depense = solde_depense + d.amount
        etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)

        stat.write({'etat_caisse_jour':etat_caise,
                               'solde_depense_jour':solde_depense,
                               'solde_vente_jour':solde_vente,
                               'vente_jour': vente,
                               'solde_achat_jour':solde_achat,
                               'achat_jour': achat,
                               'solde_pos_jour':solde_pos,
                               })

        return {}