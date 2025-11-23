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


class Caisse(models.Model):
    """

    """
    _name = "caisse.dayly"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Class Gestion Caisse Journalière"
    _order = "id desc"

    @api.model
    def create(self, vals):
        res = super(Caisse, self).create(vals)
        if res.date_debut > res.date_fin:
            raise UserWarning(_("La date debut est supérieur à la date de fin, veuillez modifier !!!"))
        return res


    def _default_date_debut(self):
        j = parser.parse(date.today().strftime('%Y-%m-%d'))
        return  j.strftime('%Y-%m-%d') + str(" 00:00:00")

    def _default_date_fin(self):
        j = parser.parse(date.today().strftime('%Y-%m-%d'))
        return  datetime.datetime.now()


    name = fields.Char(string=_("Solde de caisse"), compute="_compute_name", tracking=True, store=True, help="")
    user_id = fields.Many2one("res.users",string=_("Utilisateur"), tracking=True, default=lambda self: self.env.user, required=True, readonly=True,)
    date = fields.Date(string=_("Date"), default=date.today(), tracking=True, help="")
    date_debut = fields.Datetime(string=_("Date début"), default=_default_date_debut, tracking=True, help="")
    date_fin = fields.Datetime(string=_("Date fin"), default=_default_date_fin, tracking=True, help="")
    state = fields.Selection([('draft','Brouillon'),('open','Ouvert'),('close','Cloturé')], tracking=True, default='open', string=_("Status"), readonly=True)
    solde_depense_jour = fields.Float(string=_("Depense/Perte Jour"), readonly=True, default=0.0)
    vente_jour = fields.Float(string=_("Vente Direct Jour"), readonly=True, default=0.0, help="")
    vente_pos = fields.Float(string=_("Vente POS Jour"), readonly=True, default=0.0, help="")
    solde_vente_jour = fields.Float(string=_("Encaissement Vente Direct"), readonly=True, default=0.0)
    achat_jour = fields.Float(string=_("Achat Jour"), default=0.0, readonly=True, help="")
    solde_achat_jour = fields.Float(string=_("Decaissement"), readonly=True, default=0.0)
    solde_pos_jour = fields.Float(string=_("Encaissement POS"),readonly=True, default=0.0)
    etat_caisse_jour = fields.Float(string=_("Caisse Journalier"), tracking=True, readonly=True, default=0.0)
    stock_location_id = fields.Many2one("stock.location", string=_("Magasin/Depot"), help="")
    etat_caisse_jour_reel = fields.Float(string=_("Solde de cloture"), tracking=True, default=0.0)

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")

    data_stat = fields.Char(string=_("Data Stat"))

    # group de visibilité
    visibly_group_id = fields.Many2one("group.category.visibly", default=lambda self: self.env.user.visibly_group_id, copy=True, string=_("Groupe d'accès"))
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    @api.depends("visibly_group_id", "name","etat_caisse_jour")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.visibly_group_id.group_doc_ids.ids
            list_id.sort()
            if len(rec.visibly_group_id.group_doc_ids) != 0:
                for d in list_id:
                    liste.append(d)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    def update_group_visibly(self):
        sales = self.env['caisse.dayly'].search([])
        for s in sales:
            s.write({'visibly_group_id': s.user_id.visibly_group_id.id})
            s.compute_group_doc()

    # def write(self, vals):
    #     res = super(Caisse, self).write(vals)
    #     if "etat_caisse_jour_reel" in vals and vals.get('etat_caisse_jour_reel') != self.etat_caisse_jour:
    #         self.env.user.notify_warning(
    #                     message="ATTENTION, LA VALEUR DU SOLDE ENTREE EST DIFFERENTE DE LA VALEUR DU SOLDE EN CAISSE",
    #                     title="MESSAGE", sticky="red")  # Envoie notification popup
    #     return res


    def data_stat_json_to_list(self):
        self.ensure_one()
        return json.loads(self.data_stat)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)

    def list_to_data_json(self, list_value):
        return json.dumps(list_value)

    @api.depends("date","user_id")
    def _compute_name(self):
        for rec in self:
            if rec.date and rec.user_id:
                rec.name = "Solde de Caisse "+rec.user_id.partner_id.name+" du " + rec.date.strftime('%d-%m-%Y')

    _sql_constraints = [
        ('caisse_user_uniq_day',
         'UNIQUE (user_id,date)',
         "Cette caisse utilisateur a déjà été générée !")]

    def set_all_value(self):
        for rec in self:
            rec.solde_vente_jour = 0
            rec.solde_achat_jour = 0
            rec.solde_depense_jour = 0
            rec.solde_pos_jour = 0
            rec.etat_caisse_jour = 0
            rec.etat_caisse_jour_reel = 0

    def generat_caisse_day_user(self):
        # block get etat caisse
        for rec in self:
            list_etat_caisse = []

            j = parser.parse(rec.date.strftime('%Y-%m-%d'))
            j_v_in = datetime.datetime.strptime(self.date_debut.strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M")
            j_v_out = datetime.datetime.strptime(self.date_fin.strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M")

            ventes_jour = self.env['sale.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                         ('state', 'in', ['sale', 'deliver', 'deliver_not_paid']),('user_id','=',self.user_id.id)])
            ventes_pos_jour = self.env['pos.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                            ('state', 'in', ['paid', 'done', 'invoiced']),('user_id','=',self.user_id.id)])
            achats_jour = self.env['purchase.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                             ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid']),('user_id','=',self.user_id.id)])
            pay_clt = self.env['account.payment'].search(
                [('payment_type', '=', 'inbound'), ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            pay_four = self.env['account.payment'].search(
                [('payment_type', '=', 'outbound'), ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            depense = self.env['account.payment'].search(
                [('payment_type', '=', 'outbound'), ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            pos_caisse = self.env['account.payment'].search(
                [('payment_type', '=', 'inbound'), ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])

            pos_payment = self.env['pos.payment'].search(
                [ ('payment_date', '>=', j_v_in),
                 ('payment_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)]) #('payment_method_id', '=', payment_method.id),

            solde_vente = 0
            vente_pos = 0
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

            for pos in ventes_pos_jour:
                vente_pos += pos.amount_total

            for pf in pay_four:
                solde_achat = solde_achat + pf.amount

            for ac in achats_jour:
                achat += ac.amount_total

            # for pos in pos_caisse:
            #     solde_pos = solde_pos + pos.amount

            for pos in pos_payment:
                if pos.pos_order_id.state in ['paid','done','invoiced'] and pos.amount >= 0:
                    solde_pos = solde_pos + pos.amount

            for d in depense:
                # if d.partner_id:
                solde_depense = solde_depense + d.amount
            etat_caise = etat_caise + (solde_vente + solde_pos) - (solde_achat + solde_depense)

            list_etat_caisse.append(
                {'solde_vente_jour': solde_vente, 'solde_achat_jour': solde_achat, 'solde_pos_jour': solde_pos,
                 'etat_caisse_jour': etat_caise, 'solde_depense_jour': solde_depense, 'date': j})

            test_stat_exist = self.env['caisse.dayly'].search(
                [('date', '=', date.today().strftime('%Y-%m-%d')),('user_id','=',self.user_id.id)])

            if (len(test_stat_exist) == 0):
                stat = self.env['caisse.dayly'].create({'etat_caisse_jour': etat_caise,
                                                                   'solde_depense_jour': solde_depense,
                                                                   'solde_vente_jour': solde_vente,
                                                                   'vente_jour': vente,
                                                                   'vente_pos': vente_pos,
                                                                   'solde_achat_jour': solde_achat,
                                                                   'achat_jour': achat,
                                                                   'solde_pos_jour': solde_pos,
                                                                   'date': date.today(),
                                                                    'user_id': self.user_id.id,
                                                                   })

                self.env.cr.commit()
            else:
                test_stat_exist.write({'etat_caisse_jour': etat_caise,
                                       'solde_depense_jour': solde_depense,
                                       'solde_vente_jour': solde_vente,
                                       'vente_jour': vente,
                                       'vente_pos': vente_pos,
                                       'solde_achat_jour': solde_achat,
                                       'achat_jour': achat,
                                       'solde_pos_jour': solde_pos,
                                       })

            return {}


    def update_stat_day(self):
        #block get etat caisse
        # jour = parser.parse("2020-11-25")
        jour = parser.parse(self.date.strftime('%Y-%m-%d'))

        list_etat_caisse = []
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        while jour <= parser.parse(date.today().strftime('%Y-%m-%d')):
            j = jour.strftime('%Y-%m-%d')

            j_v_in = datetime.datetime.strptime(self.date_debut.strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M:%S")
            j_v_out = datetime.datetime.strptime(self.date_fin.strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M:%S")

            ventes_jour = self.env['sale.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['sale','deliver','deliver_not_paid']),('user_id','=',self.user_id.id)])
            ventes_pos_jour = self.env['pos.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['paid', 'done', 'invoiced']),('user_id','=',self.user_id.id)])
            achats_jour = self.env['purchase.order'].search([('date_order','>=',j_v_in),('date_order','<=',j_v_out),('state','in',['purchase','deliver','deliver_not_paid']),('user_id','=',self.user_id.id)])
            pay_clt = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['posted']),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            pay_four = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['posted']),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            depense = self.env['account.payment'].search([('payment_type','=','outbound'),('state','in',['reconciled']),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            pos_caisse = self.env['account.payment'].search([('payment_type','=','inbound'),('state','in',['reconciled']),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])

            pos_payment = self.env['pos.payment'].search(
                [ ('payment_date', '>=', j_v_in),
                 ('payment_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)]) #('payment_method_id', '=', payment_method.id),

            solde_vente = 0
            vente = 0
            vente_pos = 0
            solde_achat = 0
            achat = 0
            solde_pos = 0
            solde_depense = 0
            etat_caise = 0
            for pc in pay_clt:
                solde_vente = solde_vente + pc.amount
            for ve in ventes_jour:
                vente += ve.amount_total
            for pos in ventes_pos_jour:
                vente_pos += pos.amount_total
            for pf in pay_four:
                # if pf.partner_id:
                solde_achat = solde_achat + pf.amount
            for ac in achats_jour:
                achat += ac.amount_total
            # for pos in pos_caisse:
            #     solde_pos = solde_pos + pos.amount

            for pos in pos_payment:
                if pos.pos_order_id.state in ['paid','done','invoiced'] and pos.amount >= 0:
                    solde_pos = solde_pos + pos.amount

            for d in depense:
                # if d.partner_id:
                solde_depense = solde_depense + d.amount
            etat_caise = etat_caise + (solde_vente+solde_pos) - (solde_achat+solde_depense)

            list_etat_caisse.append({'solde_vente_jour':solde_vente,'solde_achat_jour':solde_achat,'solde_pos_jour':solde_pos,'etat_caisse_jour':etat_caise,'solde_depense_jour':solde_depense,'date':j})

            test_stat_exist = self.env['caisse.dayly'].search([('date','=',j),('user_id','=',self.user_id.id)])

            if len(test_stat_exist) != 0:
                test_stat_exist.write({'etat_caisse_jour':etat_caise,
                                       'solde_depense_jour':solde_depense,
                                       'solde_vente_jour':solde_vente,
                                       'vente_jour': vente,
                                       'vente_pos': vente_pos,
                                       'solde_achat_jour':solde_achat,
                                       'achat_jour': achat,
                                       'solde_pos_jour':solde_pos,
                                       })
            else:
                if (len(test_stat_exist) == 0):
                    stat = self.env['caisse.dayly'].create({'etat_caisse_jour': etat_caise,
                                                                       'solde_depense_jour': solde_depense,
                                                                       'solde_vente_jour': solde_vente,
                                                                       'vente_jour': vente,
                                                                       'vente_pos': vente_pos,
                                                                       'solde_achat_jour': solde_achat,
                                                                       'achat_jour': achat,
                                                                       'solde_pos_jour': solde_pos,
                                                                       'date': j,
                                                                        'user_id': self.user_id.id,
                                                                       })

                    self.env.cr.commit()

            jour = parser.parse(jour.strftime('%Y-%m-%d')) + timedelta(days=1)
            solde_vente = 0
            vente = 0
            vente_pos = 0
            solde_achat = 0
            achat = 0
            solde_pos = 0
            solde_depense = 0
            etat_caise = 0
        return {}

    def update_sta_dayly(self):

        stat = self.env['caisse.dayly'].browse(self.id)
        jour = stat.date
        j = jour.strftime('%Y-%m-%d')
        j_v_in = self.date_debut.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = self.date_fin.strftime("%Y-%m-%d %H:%M:%S")

        ventes_jour = self.env['sale.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                     ('state', 'in', ['sale', 'deliver', 'deliver_not_paid']),('user_id','=',self.user_id.id)])
        ventes_pos_jour = self.env['pos.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                        ('state', 'in', ['paid','done','invoiced']),('user_id','=',self.user_id.id)])
        achats_jour = self.env['purchase.order'].search([('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
                                                         ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid']),('user_id','=',self.user_id.id)])
        pay_clt = self.env['account.payment'].search(
            [('payment_type', '=', 'inbound'), ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
        pay_four = self.env['account.payment'].search(
            [('payment_type', '=', 'outbound'), ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
        depense = self.env['account.payment'].search(
            [('payment_type', '=', 'outbound'), ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
        pos_caisse = self.env['account.payment'].search(
            [('payment_type', '=', 'inbound'), ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])

        pos_payment = self.env['pos.payment'].search(
            [ ('payment_date', '>=', j_v_in),
             ('payment_date', '<=', j_v_out),
             ('create_uid', '=', self.user_id.id)]) #('payment_method_id', '=', payment_method.id),

        solde_vente = 0
        vente = 0
        vente_pos = 0
        solde_achat = 0
        achat = 0
        solde_pos = 0
        solde_depense = 0
        etat_caise = 0
        for pc in pay_clt:
            solde_vente = solde_vente + pc.amount

        for ve in ventes_jour:
            vente += ve.amount_total
        for pos in ventes_pos_jour:
            vente_pos += pos.amount_total
        for pf in pay_four:
            if pf.partner_id:
                solde_achat = solde_achat + pf.amount
        for ac in achats_jour:
            achat += ac.amount_total

        for pos in pos_payment:
            if pos.pos_order_id.state in ['paid', 'done', 'invoiced'] and pos.amount >= 0:
                solde_pos = solde_pos + pos.amount

        for d in depense:
            # if d.partner_id:
            solde_depense = solde_depense + d.amount
        etat_caise = etat_caise + (solde_vente + solde_pos) - (solde_achat + solde_depense)

        stat.write({'etat_caisse_jour': etat_caise,
                    'solde_depense_jour': solde_depense,
                    'solde_vente_jour': solde_vente,
                    'vente_jour': vente,
                    'vente_pos': vente_pos,
                    'solde_achat_jour': solde_achat,
                    'achat_jour': achat,
                    'solde_pos_jour': solde_pos,
                    })

        return {}

    def get_all_list_data_tree_stat(self, liste_id_stat):
        self.update_stat_day()
        list_id = liste_id_stat
        list_all = []
        ligne = []
        ligne_total = []
        total_vente_jour = 0
        total_encaissement_jour = 0
        total_depense_jour = 0
        total_achat_jour = 0
        total_decaissement_achat_jour = 0
        total_etat_caisse_jour = 0
        for l_id in list_id:
            l = self.env['caisse.dayly'].browse(l_id)
            ligne.append({'date': l.date.strftime('%d-%m-%Y'),
                          'vente_jour': l.vente_jour,
                          'encaissement_jour': l.solde_vente_jour,
                          'depense_jour': l.solde_depense_jour,
                          'achat_jour': l.achat_jour,
                          'decaissement_achat_jour': l.solde_achat_jour,
                          'etat_caisse_jour': l.etat_caisse_jour})
            total_vente_jour += l.vente_jour
            total_encaissement_jour += l.solde_vente_jour
            total_depense_jour += l.solde_depense_jour
            total_achat_jour += l.achat_jour
            total_decaissement_achat_jour += l.solde_achat_jour
            total_etat_caisse_jour += l.etat_caisse_jour
            # ligne = []
        ligne_total.append({'total_vente_jour': total_vente_jour,
                            'total_encaissement_jour': total_encaissement_jour,
                            'total_depense_jour': total_depense_jour,
                            'total_achat_jour': total_achat_jour,
                            'total_decaissement_achat_jour': total_decaissement_achat_jour,
                            'total_etat_caisse_jour': total_etat_caisse_jour})
        list_all.append({'ligne': ligne, 'ligne_total': ligne_total})

        self.data_stat = self.list_to_data_json(list_all)
        return list_all

    def get_all_list_data_tree_stat(self, liste_id_stat):
        self.update_stat_day()
        list_id = liste_id_stat
        list_all = []
        ligne = []
        ligne_total = []
        total_vente_jour = 0
        total_encaissement_jour = 0
        total_depense_jour = 0
        total_achat_jour = 0
        total_decaissement_achat_jour = 0
        total_etat_caisse_jour = 0
        total_etat_caisse_jour_reel = 0
        for l_id in list_id:
            l = self.env['caisse.dayly'].browse(l_id)
            ligne.append({'date': l.date.strftime('%d-%m-%Y'),
                          'vente_jour': l.vente_jour,
                          'encaissement_jour': l.solde_vente_jour,
                          'depense_jour': l.solde_depense_jour,
                          'achat_jour': l.achat_jour,
                          'decaissement_achat_jour': l.solde_achat_jour,
                          'etat_caisse_jour': l.etat_caisse_jour,
                          'etat_caisse_jour_reel':l.etat_caisse_jour_reel})
            total_vente_jour += l.vente_jour
            total_encaissement_jour += l.solde_vente_jour
            total_depense_jour += l.solde_depense_jour
            total_achat_jour += l.achat_jour
            total_decaissement_achat_jour += l.solde_achat_jour
            total_etat_caisse_jour += l.etat_caisse_jour
            total_etat_caisse_jour_reel += l.etat_caisse_jour_reel
            # ligne = []
        ligne_total.append({'total_vente_jour': total_vente_jour,
                            'total_encaissement_jour': total_encaissement_jour,
                            'total_depense_jour': total_depense_jour,
                            'total_achat_jour': total_achat_jour,
                            'total_decaissement_achat_jour': total_decaissement_achat_jour,
                            'total_etat_caisse_jour': total_etat_caisse_jour,
                            'total_etat_caisse_jour_reel': total_etat_caisse_jour,
                            })
        list_all.append({'ligne': ligne, 'ligne_total': ligne_total})

        self.data_stat = self.list_to_data_json(list_all)
        return list_all


    def get_user_list_data_tree_stat(self, liste_id_stat, id_user):
        self.update_stat_day()
        list_id = liste_id_stat
        list_all = []
        ligne = []
        ligne_total = []
        total_vente_jour = 0
        total_encaissement_jour = 0
        total_depense_jour = 0
        total_achat_jour = 0
        total_decaissement_achat_jour = 0
        total_etat_caisse_jour = 0
        total_etat_caisse_jour_reel = 0
        caisses = self.env['caisse.dayly'].search([('user_id','=',id_user),('id','in',liste_id_stat)])
        for l in caisses:
            ligne.append({'date': l.date.strftime('%d-%m-%Y'),
                          'user_id': l.user_id.partner_id.name,
                          'vente_jour': l.vente_jour,
                          'encaissement_jour': l.solde_vente_jour,
                          'depense_jour': l.solde_depense_jour,
                          'achat_jour': l.achat_jour,
                          'decaissement_achat_jour': l.solde_achat_jour,
                          'etat_caisse_jour': l.etat_caisse_jour,
                          'etat_caisse_jour_reel':l.etat_caisse_jour_reel})
            total_vente_jour += l.vente_jour
            total_encaissement_jour += l.solde_vente_jour
            total_depense_jour += l.solde_depense_jour
            total_achat_jour += l.achat_jour
            total_decaissement_achat_jour += l.solde_achat_jour
            total_etat_caisse_jour += l.etat_caisse_jour
            total_etat_caisse_jour_reel += l.etat_caisse_jour_reel
            # ligne = []
        ligne_total.append({'total_vente_jour': total_vente_jour,
                            'total_encaissement_jour': total_encaissement_jour,
                            'total_depense_jour': total_depense_jour,
                            'total_achat_jour': total_achat_jour,
                            'total_decaissement_achat_jour': total_decaissement_achat_jour,
                            'total_etat_caisse_jour': total_etat_caisse_jour,
                            'total_etat_caisse_jour_reel': total_etat_caisse_jour,
                            })
        list_all.append({'ligne': ligne, 'ligne_total': ligne_total})

        self.data_stat = self.list_to_data_json(list_all)
        return list_all

    def get_user_employee(self,id_user):
        emp = self.env['hr.employee'].search([('user_id','=',id_user)])
        for e in emp:
            return e.id
        return False

    def get_caisse_dayly_by_payment(self):
        list_all = []
        list = []
        # jour = parser.parse(self.date.strftime('%Y-%m-%d'))
        j = self.date.strftime('%Y-%m-%d')
        # j_v_in = j + str(" 00:00:00")
        # j_v_out = j + str(" 23:59:00")

        j_v_in = self.date_debut.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = self.date_fin.strftime("%Y-%m-%d %H:%M:%S")

        total_decaissement_depense = 0
        total_decaissement_achat = 0
        total_encaissement_sale = 0
        total_encaissement_pos = 0
        total_transfer = 0
        total_caisse = 0
        caisse = 0

        ligne = {'method':'','decaissement_depense':0,'decaissement_achat':0,'encaissement_sale':0,'transfer':0,'encaissement_pos':0,'caisse':0}

        # PAIEMENT POS
        list_payments_pos_method = self.env['pos.payment.method'].search([])
        for payment_method in list_payments_pos_method:
            pos_payment = self.env['pos.payment'].search([('payment_method_id','=',payment_method.id),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                                                         ])#('create_uid','=',self.user_id.id)
            for pos_pay in pos_payment:
                if pos_pay.pos_order_id.state in ['paid','done','invoiced'] and pos_pay.pos_order_id.employee_id.id == self.get_user_employee(self.user_id.id):# and pos_pay.amount >= 0
                    total_encaissement_pos += pos_pay.amount
                    caisse += pos_pay.amount
                    total_caisse += pos_pay.amount
            if total_encaissement_pos != 0:
                ligne.update({'method':'POS-'+payment_method.name,'encaissement_pos':total_encaissement_pos,'caisse':caisse})
                list.append(ligne)
                ligne = {'method': '', 'decaissement_depense': 0, 'decaissement_achat': 0, 'encaissement_sale': 0,
                         'encaissement_pos': 0,'transfer':0, 'caisse': 0}
                total_decaissement_depense = 0
                total_decaissement_achat = 0
                total_encaissement_sale = 0
                total_encaissement_pos = 0
                caisse = 0

        #VENTE DIRECT
        list_account_journals = self.env['account.journal'].search([('type','in',['cash','bank'])])
        for journal in list_account_journals:
            #PAIEMENT CLIENT
            payment_sale = self.env['account.payment'].search(
                [('journal_id','=',journal.id), ('payment_type', '=', 'inbound'),  ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for sale_pay in payment_sale:
                total_encaissement_sale += sale_pay.amount
                total_caisse += sale_pay.amount
                caisse += sale_pay.amount
            if total_encaissement_sale != 0:
                ligne.update({'method':journal.name,'encaissement_sale':total_encaissement_sale,'caisse':caisse})

            #PAIEMENT FOURNISSEUR
            payment_purchase = self.env['account.payment'].search([('journal_id', '=', journal.id), ('payment_type', '=', 'outbound'), ('state', 'in', ['posted']),
                 ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for pur_pay in payment_purchase:
                # if pur_pay.partner_id
                total_decaissement_achat += pur_pay.amount
                total_caisse -= pur_pay.amount
                caisse -= pur_pay.amount
            if total_decaissement_achat != 0:
                ligne.update({'method': journal.name, 'decaissement_achat': total_decaissement_achat, 'caisse': caisse})

            # DEPENSE FRAIS
            depenses = self.env['account.payment'].search(
                [('journal_id', '=', journal.id), ('payment_type', '=', 'outbound'),
                 ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])

            for dep in depenses:
                total_decaissement_depense += dep.amount
                total_caisse -= dep.amount
                caisse -= dep.amount
            if total_decaissement_depense != 0:
                ligne.update(
                    {'method': journal.name, 'decaissement_depense': total_decaissement_depense, 'caisse': caisse})


            # TRANSFER DE FOND
            transfers = self.env['account.payment'].search(
                [('journal_id', '=', journal.id), ('payment_type', '=', 'transfer'),
                 ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for trn in transfers:
                total_transfer += trn.amount
                total_caisse -= trn.amount
                caisse -= trn.amount
            if total_transfer != 0:
                ligne.update(
                    {'method': journal.name,'transfer': total_transfer, 'caisse': caisse})

            if total_decaissement_depense != 0 or total_decaissement_achat != 0 or total_encaissement_sale != 0 or total_transfer != 0:
                list.append(ligne)

            ligne = {'method': '', 'decaissement_depense': 0, 'decaissement_achat': 0, 'encaissement_sale': 0,
                     'encaissement_pos': 0,'transfer':0, 'caisse': 0}

            total_decaissement_depense = 0
            total_decaissement_achat = 0
            total_encaissement_sale = 0
            total_encaissement_pos = 0
            total_transfer = 0
            caisse = 0


        total = []
        total.append({'total_caisse':total_caisse})
        list_all.append({'list':list, 'total':total})
        return list_all


    def print_caisse_dayly_by_payment(self):
        self.update_sta_dayly()
        return self.env.ref('sale_lgd.caisse_dayly_by_payment_report').report_action(self.id)

    def get_rooms_folio_partner(self, id_partner,checkout_date):
        list_room = ""
        folio = self.env['hotel.folio'].search([('partner_id','=',id_partner),('state','in',['sent','sale','done'])], order="id desc")
        for fl in folio:
            for line in fl.room_line_ids:
                # if line.checkout_date.checkout_date.strftime('%Y-%m-%d') <= checkout_date:
                list_room = list_room + line.product_id.name+"/"
            break
        return list_room

    def get_caisse_dayly_by_payment_detail(self):
        list_all = []
        list = []
        block = []
        ligne_bloc = []
        total_bloc = []
        # jour = parser.parse(self.date.strftime('%Y-%m-%d'))
        j = self.date.strftime('%Y-%m-%d')
        # j_v_in = j + str(" 00:00:00")
        # j_v_out = j + str(" 23:59:00")

        j_v_in = self.date_debut.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = self.date_fin.strftime("%Y-%m-%d %H:%M:%S")

        total_decaissement_depense = 0
        total_decaissement_achat = 0
        total_encaissement_sale = 0
        total_encaissement_pos = 0
        total_transfer = 0
        total_caisse = 0
        caisse = 0

        line_value = []
        ligne = {'method':'','decaissement_depense':0,'decaissement_achat':0,'encaissement_sale':0,'encaissement_pos':0,'caisse':0}

        # PAIEMENT POS
        list_payments_pos_method = self.env['pos.payment.method'].search([])
        for payment_method in list_payments_pos_method:
            pos_payment = self.env['pos.payment'].search([('payment_method_id','=',payment_method.id),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                                                         ]) #('create_uid','=',self.user_id.id)
            for pos_pay in pos_payment:
                if pos_pay.pos_order_id.state in ['paid','done','invoiced'] and pos_pay.pos_order_id.employee_id.id == self.get_user_employee(self.user_id.id): # and pos_pay.amount >= 0
                    total_encaissement_pos += pos_pay.amount
                    caisse += pos_pay.amount
                    total_caisse += pos_pay.amount
                    partner_name = "Client-POS"
                    rooms = ""
                    if pos_pay.pos_order_id.partner_id:
                        partner_name = pos_pay.pos_order_id.partner_id.name
                        # rooms = self.get_rooms_folio_partner(pos_pay.pos_order_id.partner_id.id,j)
                    line_value.append({'partner': partner_name,'room':rooms, 'amount':pos_pay.amount,'method': 'POS-'+payment_method.name })

            if total_encaissement_pos != 0:
                total_bloc.append({'total': total_encaissement_pos, 'name':'POS-'+payment_method.name,'signe':'+'})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []

                ligne.update({'method':'POS-'+payment_method.name,'encaissement_pos':total_encaissement_pos,'caisse':caisse})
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
        #VENTE DIRECT
        list_account_journals = self.env['account.journal'].search([('type','in',['cash','bank'])])
        for journal in list_account_journals:
            #PAIEMENT CLIENT
            payment_sale = self.env['account.payment'].search([('journal_id','=',journal.id), ('payment_type', '=', 'inbound'),  ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid', '=', self.user_id.id)])
            for sale_pay in payment_sale:
                total_encaissement_sale += sale_pay.amount
                total_caisse += sale_pay.amount
                caisse += sale_pay.amount
                partner_name = "Client-ESP"
                rooms = ""
                if sale_pay.partner_id:
                    partner_name = sale_pay.partner_id.name
                    # rooms = self.get_rooms_folio_partner(sale_pay.partner_id.id, j_v_out)
                line_value.append(
                    {'partner': partner_name,'room': rooms, 'amount': sale_pay.amount, 'method':  journal.name})



            if total_encaissement_sale != 0:
                total_bloc.append({'total': total_encaissement_sale, 'name':journal.name,'signe':'+'})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update({'method':journal.name,'encaissement_sale':total_encaissement_sale,'caisse':caisse})

            #PAIEMENT FOURNISSEUR
            payment_purchase = self.env['account.payment'].search([('journal_id', '=', journal.id), ('payment_type', '=', 'outbound'), ('state', 'in', ['posted']),
                 ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for pur_pay in payment_purchase:
                # if pur_pay.partner_id
                total_decaissement_achat += pur_pay.amount
                total_caisse -= pur_pay.amount
                caisse -= pur_pay.amount
                partner_name = "Four-ESP"
                rooms = ""
                if pur_pay.partner_id:
                    partner_name = pur_pay.partner_id.name
                    # rooms = self.get_rooms_folio_partner(pur_pay.partner_id.id, j_v_out)
                line_value.append(
                    {'partner': partner_name,'room':rooms, 'amount': pur_pay.amount, 'method': journal.name})


            if total_decaissement_achat != 0:
                total_bloc.append({'total': total_decaissement_achat,'name': journal.name, 'signe':'-'})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update({'method': journal.name, 'decaissement_achat': total_decaissement_achat, 'caisse': caisse})

            # DEPENSE FRAIS
            depenses = self.env['account.payment'].search(
                [('journal_id', '=', journal.id), ('payment_type', '=', 'outbound'),
                 ('state', 'in', ['reconciled']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for dep in depenses:
                total_decaissement_depense += dep.amount
                total_caisse -= dep.amount
                caisse -= dep.amount
                partner_name = "Client-DEP"
                rooms = ""
                if dep.partner_id:
                    partner_name = dep.partner_id.name
                    # rooms = self.get_rooms_folio_partner(pur_pay.partner_id.id, j_v_out)
                line_value.append(
                    {'partner': partner_name,'room':rooms, 'amount': dep.amount, 'method': journal.name})

            if total_decaissement_depense != 0:
                total_bloc.append({'total': total_decaissement_depense,'name': journal.name,'signe':'-'})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update(
                    {'method': journal.name, 'decaissement_depense': total_decaissement_depense, 'caisse': caisse})

            # TRANSFER DE FOND
            transfers = self.env['account.payment'].search(
                [('journal_id', '=', journal.id), ('payment_type', '=', 'transfer'),
                 ('state', 'in', ['posted']), ('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),
                 ('create_uid', '=', self.user_id.id)])
            for trn in transfers:
                total_transfer += trn.amount
                total_caisse -= trn.amount
                caisse -= trn.amount
                partner_name = "Tranfert de caisse de " + trn.journal_id.name + " vers " + trn.destination_journal_id.name
                rooms = ""
                line_value.append(
                    {'partner': partner_name, 'room': rooms, 'amount': trn.amount, 'method': journal.name})

            if total_transfer != 0:
                total_bloc.append({'total': total_transfer, 'name': journal.name, 'signe': '-'})
                block.append({'ligne': line_value, 'total': total_bloc})
                line_value = []
                total_bloc = []
                ligne.update(
                    {'method': journal.name, 'transfer': total_transfer, 'caisse': caisse})


            if total_decaissement_depense != 0 or total_decaissement_achat != 0 or total_encaissement_sale != 0 or total_transfer != 0:
                list.append(ligne)

            ligne = {'method': '', 'decaissement_depense': 0, 'decaissement_achat': 0, 'encaissement_sale': 0,
                     'encaissement_pos': 0, 'caisse': 0}
            total_decaissement_depense = 0
            total_decaissement_achat = 0
            total_encaissement_sale = 0
            total_encaissement_pos = 0
            caisse = 0

        total = []
        total.append({'total_caisse':total_caisse})
        list_all.append({'list':list,'block':block, 'total':total,'line_value':line_value})
        return list_all


    def print_caisse_dayly_by_payment_detail(self):
        self.update_sta_dayly()
        return self.env.ref('sale_lgd.caisse_dayly_by_payment_detail_detail_report').report_action(self.id)

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return total


    def get_qty_in_prod(self, id_stock_location, id_product, date_deb, date_fin):
        qty_moved_in = 0
        stock_line_in = self.env['stock.move.line'].search([('date', '>=', date_deb), ('date', '<=', date_fin), ('product_id', '=', id_product),('location_dest_id','=',id_stock_location)])
        for st_in in stock_line_in:
            stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
            for value in stock_picking_in:
                if value.picking_type_id.code in ["incoming", "internal", "mrp_operation"]:
                    qty_moved_in += st_in.qty_done
        return qty_moved_in


    # Permet d'obtenir la liste des ventes des / d'un client
    def get_stat_sale_user_dayly(self):

        j = self.date.strftime('%Y-%m-%d')
        # j_v_in = j + str(" 00:00:00")
        # j_v_out = j + str(" 23:59:00")
        j_v_in = self.date_debut.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = self.date_fin.strftime("%Y-%m-%d %H:%M:%S")
        ligne = []
        list_all = []
        total_remise = 0
        total = 0
        qty_moved_in = 0
        qty_moved_out = 0
        old_qty = 0
        actual_qty = 0
        qty = 0
        pu = 0
        discount = 0
        sous_total = 0

        products = self.env['product.product'].search([('type','=','product')], order="name asc")
        for p in products:
            list_stock_line_prod = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out), ('create_uid','=',self.user_id.id),('product_id','=',p.id)])
            # POS VENTE
            for stock_line in list_stock_line_prod:
                #Stock En Entree (User Manager)

                # stock_line_in = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out),('product_id','=',stock_line.product_id.id),('create_uid','!=',self.user_id.id)])
                # _logger.info("PROD......."+str(p.name)+"........."+str(stock_line_in)+".....PROD_ID"+str(p.id))
                # for st_in in stock_line_in:
                #     stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
                #     if stock_picking_in.picking_type_id.code in ["incoming" ,"internal","mrp_operation"]:
                #         qty_moved_in += st_in.qty_done
                #         _logger.info("PRODUIT....."+stock_line.product_id.name+"...QTY.IN.."+str(qty_moved_in)+".......REF.."+str(stock_picking_in.name))

                #
                qty_moved_in = self.get_qty_in_prod(self.stock_location_id.id,p.id,j_v_in,j_v_out)
                _logger.info("PRODUIT....."+stock_line.product_id.name+"...QTY.IN.."+str(qty_moved_in))

                #Stock En Sortie (User concerné uniquement)
                stock_picking_out = self.env['stock.picking'].search([('name', '=', stock_line.reference)])
                if stock_picking_out.picking_type_id.code == "outgoing":
                    qty_moved_out += stock_line.qty_done

            sale_lines = self.env['sale.order.line'].search([('product_id', '=', p.id),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            for line in sale_lines:
                if line.order_id.state in ['sale','deliver','deliver_not_paid']:
                    pu = line.price_unit
                    discount += line.price_unit * line.discount/100
                    sous_total += line.price_subtotal
                    qty += line.product_uom_qty

            pos_lines = self.env['pos.order.line'].search([('product_id', '=', p.id),('create_date', '>=', j_v_in), ('create_date', '<=', j_v_out),('create_uid','=',self.user_id.id)])
            for line in pos_lines:
                if line.order_id.state in ['paid', 'done', 'invoiced']:
                    pu = line.price_unit
                    discount += line.price_unit * line.discount / 100
                    sous_total += line.price_subtotal_incl
                    qty += line.qty


            actual_qty =  self.get_product_qty(self.stock_location_id.id, p.id)  #p.qty_available

            old_qty = actual_qty - (qty_moved_in - qty_moved_out)

            if qty_moved_out != 0 or qty_moved_in != 0 or actual_qty != 0:
                ligne.append( {'product': p.name,
                                'code': p.product_tmpl_id.default_code,
                                'old_qty': old_qty,
                                'qty_moved_in': qty_moved_in,
                                'qty':qty,
                                'qty_moved_out': qty_moved_out,
                               'pu': pu,
                               'discount': discount,
                               'sous_total': sous_total,
                                'actual_qty': actual_qty})

                total_remise += discount
                total += sous_total

            qty_moved_in = 0
            qty_moved_out = 0
            old_qty = 0
            actual_qty = 0
            qty = 0
            pu = 0
            discount = 0
            sous_total = 0

        list_all.append({'ligne': ligne, 'total': int(total), 'discount': int(total_remise)})
        return list_all


    def get_paiement_method_pos_order(self, pos_order):
        list_chn = ""
        pos_paiments = self.env['pos.payment'].search([('pos_order_id','=',pos_order.id)])
        for payment in pos_paiments:
            list_chn += payment.payment_method_id.name+"/"
        return list_chn

    def get_paiement_method_sale_order(self, order):
        list_chn = ""
        invoices = self.env['account.move'].search([('invoice_origin','=',order.name)])
        for move in invoices:
            order_paiments = self.env['account.payment'].search([])
            for payment in order_paiments:
                if move.id in payment.invoice_ids.ids:
                    list_chn += payment.journal_id.name+"/"
        return list_chn


    # Permet d'obtenir la liste des ventes des / d'un client
    def get_operation_sale_customer(self):

        j = self.date.strftime('%Y-%m-%d')
        # j_v_in = j + str(" 00:00:00")
        # j_v_out = j + str(" 23:59:00")
        j_v_in = self.date_debut.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = self.date_fin.strftime("%Y-%m-%d %H:%M:%S")

        partner_name = "ALL"

        sale = self.env['sale.order'].search(
            [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
             ('user_id', '=', self.user_id.id),
             ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

        pos = self.env['pos.order'].search(
            [('date_order', '>=', j_v_in), ('date_order', '<=', j_v_out),
             ('user_id', '=', self.user_id.id),
             ('state', 'in', ['paid', 'done', 'invoiced'])])

        list = []
        list_all = []
        som = 0
        for s in sale:
            list_art = []
            sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
            for l in sl:
                list_art.append(
                    {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'unite': l.product_uom.name,
                     'prix_unitaire': l.price_unit})
            som += s.amount_total
            # folios_partner = self.env['hotel.folio'].search([('partner_id','=',s.partner_id.id),('state','in',['sent','sale','done'])])
            room = ""
            # for folio in folios_partner:
            #     for line in folio.room_line_ids:
            #         room = room + str(line.product_id.name)+str("/")
            list.append(
                {'client': s.partner_id.name,'room':room,'article': list_art, 'vente': s.name, 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),'method':self.get_paiement_method_sale_order(s),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        som = 0
        for s in pos:
            list_art = []
            sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            for l in sl:
                list_art.append({'produit': l.product_id.name, 'qty': l.qty, 'unite': l.product_uom_id.name,
                                 'prix_unitaire': l.price_unit})
            som += s.amount_total

            partner = False
            # if s.partner_id:
            #     partner = s.partner_id.id
            # folios_partner = self.env['hotel.folio'].search(
            #         [('partner_id', '=', partner), ('state', 'in', ['sent', 'sale','done'])])
            room = ""
            # for folio in folios_partner:
            #     for line in folio.room_line_ids:
            #         room = room + str(line.product_id.name)+str("/")

            list.append(
                {'client': (s.partner_id.name or "Client POS"),'room':room, 'article': list_art, 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),'method':self.get_paiement_method_pos_order(s),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        list_all.append({'list': list, 'total': int(som), 'partner': partner_name})
        return list_all


    def print_stat_stock_day(self):
        self.update_sta_dayly
        return self.env.ref('sale_lgd.sale_stock_stat_day_report').report_action(self.id)

    def print_vente_detail_user(self):
        self.update_sta_dayly()
        return self.env.ref('sale_lgd.hotel_etat_list_detail_report').report_action(self.id)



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

    def _default_cashbox_lines(self):
        value = []
        value.append((0,0, {'coin_value':25,'number':0}))
        value.append((0,0, {'coin_value':50,'number':0}))
        value.append((0,0, {'coin_value':100,'number':0}))
        value.append((0,0, {'coin_value':500,'number':0}))
        value.append((0,0, {'coin_value':1000,'number':0}))
        value.append((0,0, {'coin_value':2000,'number':0}))
        value.append((0,0, {'coin_value':5000,'number':0}))
        value.append((0,0, {'coin_value':10000,'number':0}))
        return value



    # def open_cashbox_id(self):
    #     self.ensure_one()
    #     cashbox_id = False
    #     cashbox = self.env['account.bank.statement.cashbox'].search([('caisse_dayly_id','=',self.id)])
    #     for c in cashbox:
    #         cashbox_id = c.id
    #     context = dict(self.env.context or {})
    #     context['default_cashbox_lines_ids'] = self._default_cashbox_lines()
    #     action = {
    #         'name': _('Cash Control'),
    #         'view_mode': 'form',
    #         'res_model': 'account.bank.statement.cashbox',
    #         'view_id': self.env.ref('account.view_account_bnk_stmt_cashbox_footer').id,
    #         'type': 'ir.actions.act_window',
    #         'res_id': cashbox_id,
    #         'context': context,
    #         'target': 'new'
    #     }
    #     return action


    # def open_cashbox_pos(self):
    #
    #     self.ensure_one()
    #     action = self.open_cashbox_id()
    #     action['view_id'] = self.env.ref('sale_lgd.view_hotel_bnk_stmt_cashbox_footer').id
    #     action['context']['default_caisse_dayly_id'] = self.id
    #     return action

    # GENERATE PAIEMENT DETAIL
    def action_get_attachment_caisse_par_paiement(self):
        # this method called from button action in view xml
        pdf = self.env.ref('sale_lgd.caisse_dayly_by_payment_detail_detail_report').render_qweb_pdf(self.ids)
        b64_pdf = base64.b64encode(pdf[0])
        # save pdf as attachment
        name = "caisse_par_paiement_detail_de_"+self.user_id.partner_id.name +"_du_"+ str(self.date.strftime('%d-%m-%Y'))
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': b64_pdf,
            # 'datas_fname': name + '.pdf',
            'store_fname': name,
            'res_model': 'caisse.dayly',
            'res_id': self.id,
            'mimetype': 'application/x-pdf',
            'document_nature': self.env.ref('gesdoc.group_visibly_prive').id,
        })

    # GENERATE PAIEMENT PAR MODE
    def action_get_attachment_caisse_detail_par_paiement(self):
        # this method called from button action in view xml
        pdf = self.env.ref('sale_lgd.caisse_dayly_by_payment_report').render_qweb_pdf(self.ids)
        b64_pdf = base64.b64encode(pdf[0])
        # save pdf as attachment
        name = "caisse_par_paiement_de_" + self.user_id.partner_id.name + "_du_" + str(
            self.date.strftime('%d-%m-%Y'))
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': b64_pdf,
            # 'datas_fname': name + '.pdf',
            'store_fname': name,
            'res_model': 'caisse.dayly',
            'res_id': self.id,
            'mimetype': 'application/x-pdf',
            'document_nature': self.env.ref('gesdoc.group_visibly_prive').id,
        })

    # GENERATE DETAIUL VENTE PAR MODE
    def action_get_attachment_liste_vente_detail(self):
        # this method called from button action in view xml
        pdf = self.env.ref('sale_lgd.hotel_etat_list_detail_report').render_qweb_pdf(self.ids)
        b64_pdf = base64.b64encode(pdf[0])
        # save pdf as attachment
        name = "liste_vente_detail" + self.user_id.partner_id.name + "_du_" + str(
            self.date.strftime('%d-%m-%Y'))
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': b64_pdf,
            # 'datas_fname': name + '.pdf',
            'store_fname': name,
            'res_model': 'caisse.dayly',
            'res_id': self.id,
            'mimetype': 'application/x-pdf',
            'document_nature': self.env.ref('gesdoc.group_visibly_prive').id,
        })



    def set_close(self):
        for rec in self:
            rec.write({'state': 'close'})
            # self.action_get_attachment_liste_vente_detail()
            # self.action_get_attachment_caisse_detail_par_paiement()
            # self.action_get_attachment_caisse_par_paiement()

            # if rec.etat_caisse_jour_reel == rec.etat_caisse_jour:
            #     rec.write({'state':'close'})
            # else:
            #     raise Warning(_("ATTENTION, LA VALEUR DU SOLDE ENTREE EST DIFFERENTE DE LA VALEUR DU SOLDE EN CAISSE"))

    def set_open(self):
        for rec in self:
            rec.write({'state':'open'})


# class CaisseAccountBankStmtCashWizard(models.Model):
#     """
#     Account Bank Statement popup that allows entering cash details.
#     """
#     _inherit = 'account.bank.statement.cashbox'
#     _description = 'Bank Statement Cashbox'
#
#     caisse_dayly_id = fields.Many2one("caisse.dayly", string=_("Solde de Caisse "))
#
#
#     def get_total_cashbox(self):
#         for cashbox in self:
#             if cashbox.caisse_dayly_id:
#                 cashbox.caisse_dayly_id.write({'etat_caisse_jour_reel': cashbox.total })