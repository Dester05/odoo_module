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
from . function import *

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

    solde_depense_jour = fields.Float(string=_("Depense"), default=0.0)
    vente_jour = fields.Float(string=_("Vente du Jour"), default=0.0, help="")
    vente_pos = fields.Float(string=_("Vente Pos du Jour"), default=0.0, help="")
    solde_vente_jour = fields.Float(string=_("Encaissement vente"), default=0.0)
    achat_jour = fields.Float(string=_("Achat Jour"), default=0.0, help="")
    solde_achat_jour = fields.Float(string=_("Decaissement Achat"), default=0.0)
    solde_pos_jour = fields.Float(string=_("Encaissement POS"), default=0.0)
    etat_caisse_jour = fields.Float(string=_("Caisse Journalier"), default=0.0)

    date_stat = fields.Date(string=_("Date Stat"), default=date.today())
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    data_stat = fields.Char(string=_("Data Stat"))

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)

    
    def data_stat_json_to_list(self):
        self.ensure_one()
        return json.loads(self.data_stat)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)
    
    def list_to_data_json(self, list_value):
        return json.dumps(list_value)

    
    @api.depends("date_stat")
    def _compute_name(self):
        self.name = "Stat du "+self.date_stat.strftime('%d-%m-%Y')

    _sql_constraints = [
        ('date_stat_uniq',
         'UNIQUE (date_stat)',
         "Statistique Vente pour ce jour deja existante, Date: " + date.today().strftime('%d-%m-%Y'))]

    @api.model
    def generat_state_day(self):
        #block get etat caisse
        # list_etat_caisse = []
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        # j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
        # j_v = j.strftime('%Y-%m-%d') + str(" 05:00:00")
        # j_v_out = j.strftime('%Y-%m-%d') + str(" 23:59:00")
        #
        # ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver','deliver_not_paid']),('is_folio','=',False)])
        #
        # folio_jour = self.env['hotel.folio.line'].search([('checkout_date', '>=', j_v),('checkin_date', '<', j_v)]) #('state','in',['sale','sent'])
        #
        # ventes_pos_jour = self.env['pos.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['paid', 'done', 'invoiced'])])
        # achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase','deliver','deliver_not_paid'])])
        # pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('date','=',j)])
        # pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('date','=',j)])
        # depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('date','=',j)])
        # pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('date','=',j)])
        #
        # solde_vente = 0
        # vente_pos = 0
        # vente = 0
        # solde_achat = 0
        # achat = 0
        # solde_pos = 0
        # solde_depense = 0
        # etat_caise = 0
        # for pc in pay_clt:
        #     solde_vente = solde_vente + pc.amount
        #
        # for ve in ventes_jour:
        #     vente += ve.amount_total
        #
        # for folio in folio_jour:
        #     # for line in folio.room_line_ids:
        #     #     if line.checkout_date >= parser.parse(j_v):
        #     vente += folio.price_unit
        #
        # for pos in ventes_pos_jour:
        #     vente_pos += pos.amount_total
        #
        # for pf in pay_four:
        #     solde_achat = solde_achat + pf.amount
        #
        # for ac in achats_jour:
        #     achat += ac.amount_total
        #
        # for pos in pos_caisse:
        #     solde_pos = solde_pos + pos.amount
        #
        # for d in depense:
        #     solde_depense = solde_depense + d.amount
        # etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)
        #
        # list_etat_caisse.append({'solde_vente_jour':solde_vente,'solde_achat_jour':solde_achat,'solde_pos_jour':solde_pos,'etat_caisse_jour':etat_caise,'solde_depense_jour':solde_depense,'date_stat':j})
        #
        # test_stat_exist = self.env['statistic.sale.products'].search([('date_stat','=',date.today().strftime('%Y-%m-%d'))])
        #
        # if (len(test_stat_exist) == 0):
        #     stat = self.env['statistic.sale.products'].create({'etat_caisse_jour':etat_caise,
        #                                                        'solde_depense_jour':solde_depense,
        #                                                        'solde_vente_jour':solde_vente,
        #                                                        'vente_jour':vente,
        #                                                        'vente_pos':vente_pos,
        #                                                        'solde_achat_jour':solde_achat,
        #                                                        'achat_jour':achat,
        #                                                        'solde_pos_jour':solde_pos,
        #                                                        'date_stat':date.today(),
        #                                                        })
        #
        #     self.env.cr.commit()
        # else:
        #     test_stat_exist.write({'etat_caisse_jour':etat_caise,
        #                            'solde_depense_jour':solde_depense,
        #                            'solde_vente_jour':solde_vente,
        #                            'vente_jour': vente,
        #                            'vente_pos': vente_pos,
        #                            'solde_achat_jour':solde_achat,
        #                            'achat_jour': achat,
        #                            'solde_pos_jour':solde_pos,
        #                            })

        return {}


    def update_stat_day(self):
        #block get etat caisse
        # jour = parser.parse("2020-11-25")
        #
        #
        # list_etat_caisse = []
        # # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        # while jour <= parser.parse(date.today().strftime('%Y-%m-%d')):
        #     j = jour.strftime('%Y-%m-%d')
        #     j_v_in = j+str(" 00:00:00")
        #     j_v = j+str(" 00:00:00")
        #     j_v_out = j+str(" 23:59:00")
        #     ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver','deliver_not_paid']),('is_folio','=',False)])
        #     folio_jour = self.env['hotel.folio.line'].search(
        #         [('checkout_date', '>=', j_v),('checkin_date', '<', j_v)]) # ('state', 'in', ['sale', 'sent'])
        #
        #     ventes_pos_jour = self.env['pos.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['paid', 'done', 'invoiced'])])
        #     achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase','deliver','deliver_not_paid'])])
        #     pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('date','=',j)])
        #     pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('date','=',j)])
        #     depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('date','=',j)])
        #     pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('date','=',j)])
        #
        #     solde_vente = 0
        #     vente = 0
        #     vente_pos = 0
        #     solde_achat = 0
        #     achat = 0
        #     solde_pos = 0
        #     solde_depense = 0
        #     etat_caise = 0
        #     for pc in pay_clt:
        #         solde_vente = solde_vente + pc.amount
        #     for ve in ventes_jour:
        #         vente += ve.amount_total
        #
        #     for folio in folio_jour:
        #         # for line in folio.room_line_ids:
        #         #     if line.checkout_date >= parser.parse(j_v):
        #         vente += folio.price_unit
        #
        #     for pos in ventes_pos_jour:
        #         vente_pos += pos.amount_total
        #     for pf in pay_four:
        #         solde_achat = solde_achat + pf.amount
        #     for ac in achats_jour:
        #         achat += ac.amount_total
        #     for pos in pos_caisse:
        #         solde_pos = solde_pos + pos.amount
        #     for d in depense:
        #         solde_depense = solde_depense + d.amount
        #     etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)
        #
        #     list_etat_caisse.append({'solde_vente_jour':solde_vente,'solde_achat_jour':solde_achat,'solde_pos_jour':solde_pos,'etat_caisse_jour':etat_caise,'solde_depense_jour':solde_depense,'date_stat':j})
        #
        #     test_stat_exist = self.env['statistic.sale.products'].search([('date_stat','=',j)])
        #
        #     if len(test_stat_exist) != 0:
        #         test_stat_exist.write({'etat_caisse_jour':etat_caise,
        #                                'solde_depense_jour':solde_depense,
        #                                'solde_vente_jour':solde_vente,
        #                                'vente_jour': vente,
        #                                'vente_pos': vente_pos,
        #                                'solde_achat_jour':solde_achat,
        #                                'achat_jour': achat,
        #                                'solde_pos_jour':solde_pos,
        #                                })
        #     else:
        #         if (len(test_stat_exist) == 0):
        #             stat = self.env['statistic.sale.products'].create({'etat_caisse_jour': etat_caise,
        #                                                                'solde_depense_jour': solde_depense,
        #                                                                'solde_vente_jour': solde_vente,
        #                                                                'vente_jour': vente,
        #                                                                'vente_pos': vente_pos,
        #                                                                'solde_achat_jour': solde_achat,
        #                                                                'achat_jour': achat,
        #                                                                'solde_pos_jour': solde_pos,
        #                                                                'date_stat': j,
        #                                                                })
        #
        #             self.env.cr.commit()
        #
        #     jour = parser.parse(jour.strftime('%Y-%m-%d')) + timedelta(days=1)
        #     solde_vente = 0
        #     vente = 0
        #     vente_pos = 0
        #     solde_achat = 0
        #     achat = 0
        #     solde_pos = 0
        #     solde_depense = 0
        #     etat_caise = 0
        return {}



    def update_sta_dayly(self):

        # stat = self.env['statistic.sale.products'].browse(self.id)
        # jour = stat.date_stat
        # j = jour.strftime('%Y-%m-%d')
        # j_v_in = j+str(" 00:00:00")
        # j_v = j+str(" 05:00:00")
        # j_v_out = j+str(" 23:59:00")
        # ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver','deliver_not_paid']),('is_folio','=',False)])
        #
        # folio_jour = self.env['hotel.folio.line'].search(
        #     [('checkout_date', '>=', j_v ),('checkin_date', '<', j_v)]) #, ('state', 'in', ['sale', 'sent'])
        #
        # ventes_pos_jour = self.env['pos.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['paid', 'done', 'invoiced'])])
        # achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase','deliver','deliver_not_paid'])])
        # pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('date','=',j)])
        # pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('date','=',j)])
        # depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('date','=',j)])
        # pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('date','=',j)])
        #
        # solde_vente = 0
        # vente = 0
        # vente_pos = 0
        # solde_achat = 0
        # achat = 0
        # solde_pos = 0
        # solde_depense = 0
        # etat_caise = 0
        # for pc in pay_clt:
        #     solde_vente = solde_vente + pc.amount
        #
        # for ve in ventes_jour:
        #     vente += ve.amount_total
        #
        # for folio in folio_jour:
        #     # for line in folio.room_line_ids:
        #     #     if line.checkout_date >= parser.parse(j_v):
        #     vente += folio.price_unit
        #
        # for pos in ventes_pos_jour:
        #     vente_pos += pos.amount_total
        # for pf in pay_four:
        #     solde_achat = solde_achat + pf.amount
        # for ac in achats_jour:
        #     achat += ac.amount_total
        # for pos in pos_caisse:
        #     solde_pos = solde_pos + pos.amount
        # for d in depense:
        #     solde_depense = solde_depense + d.amount
        # etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)
        #
        # stat.write({'etat_caisse_jour':etat_caise,
        #                        'solde_depense_jour':solde_depense,
        #                        'solde_vente_jour':solde_vente,
        #                        'vente_jour': vente,
        #                         'vente_pos':vente_pos,
        #                        'solde_achat_jour':solde_achat,
        #                        'achat_jour': achat,
        #                        'solde_pos_jour':solde_pos,
        #                        })

        return {}


    def get_list_data_tree_stat(self, liste_id_stat):
        # self.update_stat_day()
        list_id = liste_id_stat
        list_all = []
        # ligne = []
        # ligne_total = []
        # total_vente_jour = 0
        # total_encaissement_jour = 0
        # total_depense_jour = 0
        # total_achat_jour = 0
        # total_decaissement_achat_jour = 0
        # total_etat_caisse_jour = 0
        # for l_id in list_id:
        #     l = self.env['statistic.sale.products'].browse(l_id)
        #     ligne.append({'date_stat':l.date_stat.strftime('%d-%m-%Y'),
        #                      'vente_jour':l.vente_jour,
        #                      'encaissement_jour':l.solde_vente_jour,
        #                      'depense_jour':l.solde_depense_jour,
        #                      'achat_jour':l.achat_jour,
        #                      'decaissement_achat_jour':l.solde_achat_jour,
        #                      'etat_caisse_jour':l.etat_caisse_jour})
        #     total_vente_jour += l.vente_jour
        #     total_encaissement_jour += l.solde_vente_jour
        #     total_depense_jour += l.solde_depense_jour
        #     total_achat_jour += l.achat_jour
        #     total_decaissement_achat_jour += l.solde_achat_jour
        #     total_etat_caisse_jour += l.etat_caisse_jour
        #     # ligne = []
        # ligne_total.append({'total_vente_jour':total_vente_jour,
        #                     'total_encaissement_jour':total_encaissement_jour,
        #                     'total_depense_jour':total_depense_jour,
        #                     'total_achat_jour':total_achat_jour,
        #                     'total_decaissement_achat_jour':total_decaissement_achat_jour,
        #                     'total_etat_caisse_jour':total_etat_caisse_jour})
        # list_all.append({'ligne':ligne,'ligne_total':ligne_total})
        #
        # self.data_stat = self.list_to_data_json(list_all)
        return list_all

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


class ProductStat(models.Model):
    """ """

    _name = "product.statistique"
    _description = "Product Statistique"
    _rec_name = "product_id"

    product_id = fields.Many2one("product.product", string=_("Produit"), help="")
    date = fields.Date(string=_("Date Stat"), default=date.today(), help="")
    old_qty = fields.Float(string=_("Quantité précedente"), help="")
    in_qty = fields.Float(string=_("Quantité Entrée"), help="")
    out_qty = fields.Float(string=_("Quantité Sortie"), help="")
    actual_qty = fields.Float(string=_("Quantité Actuel"), help="")

    reference = fields.Char(string=_("Reference"), help="")
    sale_name = fields.Char(string=_("N° Vente"), help="")
    sale_id = fields.Many2one("sale.order", string=_("Vente"), help="")

    pos_name = fields.Char(string=_("N° Vente POS"), help="")
    pos_id = fields.Many2one("pos.order", string=_("Vente"), help="")

    purchase_name = fields.Char(string=_("N° Achat"), help="")
    purchase_id = fields.Many2one("purchase.order", string=_("Achat"), help="")

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)

    def generate_product_stat(self):
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        # j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
        # j_v_out = j.strftime('%Y-%m-%d') + str(" 23:59:00")
        # products = self.env['product.product'].search([])
        #
        # for p in products:
        #     stock_line_prod = self.env['stock.move.line'].search(
        #         [('date', '>=', j_v_in), ('date', '<=', j_v_out), ('product_id', '=', p.id)])
        #     qty_moved_in = 0
        #     qty_moved_out = 0
        #     old_qty = 0
        #     actual_qty = 0
        #     purchase_name = ""
        #     sale_name = ""
        #     pos_name = ""
        #     sale = False
        #     purchase = False
        #     pos = False
        #     for line in stock_line_prod:
        #         stock_move = self.env['stock.picking'].search([('name', '=', line.reference)])
        #         if stock_move.picking_type_id.code in ["incoming" ,"internal","mrp_operation"]:
        #             qty_moved_in += line.qty_done
        #             purchase_name = stock_move.origin
        #             purchase = self.env['purchase.order'].search([('name', '=', stock_move.origin)])
        #             if purchase:
        #                 purchase = purchase.id
        #         if stock_move.picking_type_id.code == "outgoing":
        #             qty_moved_out += line.qty_done
        #
        #             sale = self.env['sale.order'].search([('name', '=', stock_move.origin)])
        #             pos = self.env['pos.order'].search([('name', '=', stock_move.origin)])
        #             if sale:
        #                 sale = sale.id
        #                 sale_name = stock_move.origin
        #             if pos:
        #                 pos = pos.id
        #                 pos_name = stock_move.origin
        #
        #         actual_qty = p.qty_available
        #         old_qty = actual_qty - (qty_moved_in - qty_moved_out)
        #         sale_name = stock_move.origin
        #
        #         stat = self.env['product.statistique'].search(
        #             [('date', '=', j.strftime('%Y-%m-%d')), ('product_id', '=', p.id)])
        #         if not stat:
        #             self.env['product.statistique'].create({'product_id': p.id,
        #                                                     'date': j,
        #                                                     'old_qty': old_qty,
        #                                                     'in_qty': qty_moved_in,
        #                                                     'out_qty': qty_moved_out,
        #                                                     'actual_qty': actual_qty,
        #                                                     'reference': line.reference,
        #                                                     'sale_id': sale,
        #                                                     'sale_name': sale_name,
        #                                                     'pos_id': pos,
        #                                                     'pos_name': pos_name,
        #                                                     'purchase_id': purchase,
        #                                                     'purchase_name': purchase_name})
        #         else:
        #             stat.write({'product_id': p.id,
        #                         'date': j,
        #                         'old_qty': old_qty,
        #                         'in_qty': qty_moved_in,
        #                         'out_qty': qty_moved_out,
        #                         'actual_qty': actual_qty,
        #                         'reference': line.reference,
        #                         'sale_id': sale,
        #                         'sale_name': sale_name,
        #                         'pos_id': pos,
        #                         'pos_name': pos_name,
        #                         'purchase_id': purchase,
        #                         'purchase_name': purchase_name})
        #
        # _logger.info(".......Product Stat Générate............................................")
        # self.env.user.notify_info(message="Product Stat Générate", title="MESSAGE",
        #                           sticky="red")  # Envoie notification popup

        return {}

    def update_sta_dayly(self):
        # stat = self.env['product.statistique'].browse(self.id)
        # j = stat.date
        # j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
        # j_v_out = j.strftime('%Y-%m-%d') + str(" 23:59:00")
        # products = self.env['product.product'].search([('id', '=', stat.product_id.id)])
        # for p in products:
        #     stock_line_prod = self.env['stock.move.line'].search(
        #         [('date', '>=', j_v_in), ('date', '<=', j_v_out), ('product_id', '=', p.id)])
        #     qty_moved_in = 0
        #     qty_moved_out = 0
        #     old_qty = 0
        #     actual_qty = 0
        #     purchase_name = ""
        #     sale_name = ""
        #     sale = False
        #     purchase = False
        #     pos = False
        #     pos_name = ""
        #     for line in stock_line_prod:
        #         stock_move = self.env['stock.picking'].search([('name', '=', line.reference)])
        #         if stock_move.picking_type_id.code == "incoming":
        #             qty_moved_in += line.qty_done
        #             purchase_name = stock_move.origin
        #             purchase = self.env['purchase.order'].search([('name', '=', stock_move.origin)])
        #             if purchase:
        #                 purchase = purchase.id
        #         if stock_move.picking_type_id.code == "outgoing":
        #             qty_moved_out += line.qty_done
        #             sale_name = stock_move.origin
        #             sale = self.env['sale.order'].search([('name', '=', stock_move.origin)])
        #             pos = self.env['pos.order'].search([('name', '=', stock_move.origin)])
        #             if sale:
        #                 sale = sale.id
        #                 sale_name = stock_move.origin
        #
        #             if pos:
        #                 pos = pos.id
        #                 pos_name = stock_move.origin
        #
        #         actual_qty = p.qty_available
        #         old_qty = actual_qty - (qty_moved_in - qty_moved_out)
        #         sale_name = stock_move.origin
        #
        #         stat.write({'product_id': p.id,
        #                     'date': j,
        #                     'old_qty': old_qty,
        #                     'in_qty': qty_moved_in,
        #                     'out_qty': qty_moved_out,
        #                     'actual_qty': actual_qty,
        #                     'reference': line.reference,
        #                     'sale_id': sale,
        #                     'sale_name': sale_name,
        #                     'pos_id': pos,
        #                     'pos_name': pos_name,
        #                     'purchase_id': purchase,
        #                     'purchase_name': purchase_name})

        return {}

    def generate_product_stat_periode(self, date_deb, date_fin):

        j = parser.parse(date_deb.strftime('%Y-%m-%d'))
        dat_fin = parser.parse(date_fin.strftime('%Y-%m-%d'))

        while j <= dat_fin:

            j_v_in = j.strftime('%Y-%m-%d') + str(" 00:00:00")
            j_v_out = j.strftime('%Y-%m-%d') + str(" 23:59:00")

            products = self.env['product.product'].search([])
            for p in products:
                stock_line_prod = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out), ('product_id', '=', p.id)])
                qty_moved_in = 0
                qty_moved_out = 0
                old_qty = 0
                actual_qty = 0
                purchase_name = ""
                sale_name = ""
                pos_name = ""
                sale = False
                purchase = False
                pos = False
                for line in stock_line_prod:
                    stock_move = self.env['stock.picking'].search([('name', '=', line.reference)])
                    if stock_move.picking_type_id.code in ["incoming" ,"internal","mrp_operation"]:
                        qty_moved_in += line.qty_done
                        purchase_name = stock_move.origin
                        purchase = self.env['purchase.order'].search([('name', '=', stock_move.origin)])
                        if purchase:
                            purchase = purchase.id
                    if stock_move.picking_type_id.code == "outgoing":
                        qty_moved_out += line.qty_done

                        sale = self.env['sale.order'].search([('name', '=', stock_move.origin)])
                        pos = self.env['pos.order'].search([('name', '=', stock_move.origin)])
                        if sale:
                            sale = sale.id
                            sale_name = stock_move.origin

                        if pos:
                            pos = pos.id
                            pos_name = stock_move.origin

                    actual_qty = p.qty_available
                    old_qty = actual_qty - (qty_moved_in - qty_moved_out)
                    sale_name = stock_move.origin

                    stat = self.env['product.statistique'].search(
                        [('date', '=', j.strftime('%Y-%m-%d')), ('product_id', '=', p.id)])

                    if not stat:
                        self.env['product.statistique'].create({'product_id': p.id,
                                                                'date': j,
                                                                'old_qty': old_qty,
                                                                'in_qty': qty_moved_in,
                                                                'out_qty': qty_moved_out,
                                                                'actual_qty': actual_qty,
                                                                'reference': line.reference,
                                                                'sale_id': sale,
                                                                'sale_name': sale_name,
                                                                'pos_id': pos,
                                                                'pos_name': pos_name,
                                                                'purchase_id': purchase,
                                                                'purchase_name': purchase_name})
                    else:
                        stat.write({'product_id': p.id,
                                    'date': j,
                                    'old_qty': old_qty,
                                    'in_qty': qty_moved_in,
                                    'out_qty': qty_moved_out,
                                    'actual_qty': actual_qty,
                                    'reference': line.reference,
                                    'sale_id': sale,
                                    'sale_name': sale_name,
                                    'pos_id': pos,
                                    'pos_name': pos_name,
                                    'purchase_id': purchase,
                                    'purchase_name': purchase_name})

            j = parser.parse(j.strftime('%Y-%m-%d')) + tim