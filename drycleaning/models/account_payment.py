#  -*- coding: utf-8 -*-

'''
Created on 4 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from . funtions import *
import logging
_logger = logging.getLogger(__name__)

class DrycleaningAccountPayment(models.Model):
    """
        Class payment
    """

    #_name = "sale.order.versement"
    _name = "account.payment"
    _inherit = "account.payment"
    _order = "payment_date asc"

    report_deb_date = fields.Date()
    report_end_date = fields.Date()

    # fonction qui retourne une liste de jour des mois a partir d'une date début
    def get_list_day(self, dat_deb, dat_fin):
        fin = parser.parse(dat_fin.strftime('%Y-%m-%d'))
        jour = dat_deb.strftime('%Y-%m-%d')
        list = []
        while (parser.parse(jour) <= fin):
            j = self.str2charNumber(parser.parse(jour).year) + '-' + self.str2charNumber(
                parser.parse(jour).month) + '-' + self.str2charNumber(parser.parse(jour).day)
            list.append(j)
            jour = (parser.parse(jour) + datetime.timedelta(days=1)).strftime('%Y-%m-%d')
        return list

    def print_caisse_detail(self):
        return self.env.ref('drycleaning.drycleaning_etat_caisse_report').report_action(self.id)


    def get_detail_mouvement_caisse(self):
        # list_day = self.get_list_day('2018-01-21')

        list_day = self.get_list_day(self.report_deb_date, self.report_end_date)
        list = []
        list_all = []
        etat_caise = 0
        for j in list_day:
            caisse_mouv = self.env['account.payment'].search([('payment_date','=',j)], order="create_date asc")
            et_caisse = 0
            for c_mov in caisse_mouv:
                if c_mov.payment_type == "inbound" and c_mov.state == "posted":
                    etat_caise = etat_caise + c_mov.amount
                    list.append({'date_jour':parser.parse(j).strftime('%d-%m-%Y %H:%m'),'partner':c_mov.partner_id.name,'nature':'vente','entree':c_mov.amount,'sortie':0,'caisse':etat_caise})

                if c_mov.payment_type == "outbound" and c_mov.state == "posted":
                    etat_caise = etat_caise - c_mov.amount
                    list.append({'date_jour':parser.parse(j).strftime('%d-%m-%Y %H:%m'),'partner':c_mov.partner_id.name,'nature':'achat','entree':0,'sortie':c_mov.amount,'caisse':etat_caise})

                if c_mov.payment_type == "inbound" and c_mov.state == "reconciled":
                    etat_caise = etat_caise + c_mov.amount
                    list.append({'date_jour':parser.parse(j).strftime('%d-%m-%Y %H:%m'),'partner':c_mov.partner_id.name,'nature':'pos','entree':c_mov.amount,'sortie':0,'caisse':etat_caise})

                if c_mov.payment_type == "outbound" and c_mov.state == "reconciled":
                    etat_caise = etat_caise - c_mov.amount
                    list.append({'date_jour':parser.parse(j).strftime('%d-%m-%Y %H:%m'),'partner':c_mov.partner_id.name,'nature':'dépense','entree':0,'sortie':c_mov.amount,'caisse':etat_caise})


            if (j == date.today().strftime('%Y-%m-%d')):
                break
        list_all.append({'list':list,'caisse':etat_caise})
        return list_all

    # fonction qui retourne un nombre sur au moins deux caracteres sous chaine
    def str2charNumber(self, nb):
        if (len(str(nb)) == 1):
            return '0' + str(nb)
        else:
            return str(nb)


    def get_month(self):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[date.today().month-1]
        return m+' '+str(date.today().year)+'  '+self.str2charNumber(datetime.datetime.today().hour+1)+'H'+self.str2charNumber(datetime.datetime.today().minute)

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

    # Retourne vrai si l'année passé en paramètre est bissextile
    def bissextile(self, annee):
        annee = int(annee)
        bissextile = False
        if annee % 400 == 0:
            bissextile = True
        elif annee % 100 == 0:
            bissextile = False
        elif annee % 4 == 0:
            bissextile = True
        else:
            bissextile = False
        return bissextile


    def genered_caisse(self):
        self.env['statistic.sale.products'].generat_state_day()


    def update_stat(self):
        self.env['statistic.sale.products'].update_stat_day()

