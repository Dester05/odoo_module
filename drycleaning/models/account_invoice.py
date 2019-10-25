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

class DrycleaningAccountInvoice(models.Model):

    """

    """
    _inherit = "account.invoice"

    def get_month(self):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[date.today().month-1]
        return m+' '+str(date.today().year)+'  '+ str2charNumber(datetime.datetime.today().hour+1)+'H'+str2charNumber(datetime.datetime.today().minute)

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

    def print_ticket(self):
        sales = self.env['sale.order'].search([('name','=',self.origin)], limit=1)
        for s in sales:
            return s.print_ticket()


    def set_deliver(self):
        if self.state in ['paid']:
            sales = self.env['sale.order'].search([('name', '=', self.origin)], limit=1)
            for s in sales:
                s.write({'state':'deliver'})
