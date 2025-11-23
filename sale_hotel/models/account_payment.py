#  -*- coding: utf-8 -*-

'''
Created on 4 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from odoo.exceptions import *
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from . function import *
import logging
import json
from . import integerToWord
_logger = logging.getLogger(__name__)

class SaleHotelAccountPayment(models.Model):
    """
        Class payment
    """

    _inherit = "account.payment"
    _order = "date asc"



    report_deb_date = fields.Date()
    report_end_date = fields.Date()

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    expense_sheet_id = fields.Many2one("hr.expense.sheet", string=_("Dépense"), help="")
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)

    def action_post(self):
        res = super(SaleHotelAccountPayment, self).action_post()

        #Sortie d'argent
        if self.payment_type in ['outbound','inbound'] and len(self.journal_id.responsible_ids.ids) != 0 and (self.env.user.id not in self.journal_id.responsible_ids.ids or self.create_uid.id not in self.journal_id.responsible_ids.ids):
            raise ValidationError(
                "Attention, seul le responsable de la caisse " + self.journal_id.name + " peut valider un decaissement ou un transfert dans sa caisse")

        if self.is_internal_transfer and len(self.journal_id.responsible_ids.ids) != 0 and (self.env.user.id not in self.journal_id.responsible_ids.ids or self.create_uid.id not in self.journal_id.responsible_ids.ids):
            raise ValidationError(
                "Attention, seul le responsable de la caisse " + self.journal_id.name + " peut valider un decaissement ou un transfert dans sa caisse")

        if self.is_internal_transfer and len(self.journal_id.responsible_ids.ids) != 0 and (self.env.user.id not in self.destination_journal_id.responsible_ids.ids or self.create_uid.id not in self.journal_id.responsible_ids.ids):
            raise ValidationError(
                "Attention, seul le responsable de la caisse " + self.destination_journal_id.name + " peut valider un decaissement ou un transfert dans sa caisse")


        return res


    @api.depends("amount")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            if rec.amount != None:
                chn = ""
                symbol = ""
                chn = integerToWord.printer(int(rec.amount))
                chn = chn + " " + symbol
                rec.amount_ttc_letter = chn
            else:
                rec.amount_ttc_letter = ""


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
        return self.env.ref('sale_hotel.sale_etat_caisse_report').report_action(self.id)


    def get_detail_mouvement_caisse(self):
        # list_day = self.get_list_day('2018-01-21')

        list_day = self.get_list_day(self.report_deb_date, self.report_end_date)
        list = []
        list_all = []
        etat_caise = 0
        for j in list_day:
            caisse_mouv = self.env['account.payment'].search([('date','=',j)], order="create_date asc")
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


    def get_paiement_circulation_partner(self, id_partner):
        total_payment_circulation = 0
        paiements = self.env['account.payment'].search([('partner_id', '=', id_partner)])
        partner_type = ""
        paiement_name = ""
        for p in paiements:
            total_amount_invoice = 0
            for invoice in p.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if p.amount > total_amount_invoice:
                if p.payment_type == "inbound" and p.state == "posted":
                    partner_type = "client"
                    paiement_name = paiement_name + ""+p.name+";date:"+p.date.strftime('%d-%m-%Y')+"/"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
                if p.payment_type == "outbound" and p.state == "posted":
                    partner_type = "fournisseur"
                    paiement_name = paiement_name + paiement_name+""+p.name+";date:"+p.date.strftime('%d-%m-%Y')+"/"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)

        return total_payment_circulation, partner_type, paiement_name

    def is_paiement_client_circulation(self):
        for rec in self:
            total_amount_invoice = 0
            for invoice in rec.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if rec.payment_type in ["inbound"] and rec.state == "posted" and rec.amount > total_amount_invoice:
                return True
        return False

    def is_paiement_fournisseur_circulation(self):
        for rec in self:
            total_amount_invoice = 0
            for invoice in rec.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if rec.payment_type in ["outbound"] and rec.state == "posted" and rec.amount > total_amount_invoice:
                return True
        return False



    def get_paiement_circulation_partner_day(self, id_partner, dte):
        total_payment_circulation = 0
        paiements = self.env['account.payment'].search([('partner_id', '=', id_partner), ('date', '=', dte)])
        for p in paiements:
            total_amount_invoice = 0
            for invoice in p.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if p.amount > total_amount_invoice:
                if p.payment_type == "inbound" and p.state == "posted":
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
                if p.payment_type == "outbound" and p.state == "posted":
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)

        return total_payment_circulation

    def get_list_paiement_circulation_partner(self, id_partner):
        list_all = []
        ligne = []
        total = 0
        total_payment_circulation = 0
        paiements = self.env['account.payment'].search([('partner_id', '=', id_partner)])
        partner_type = ""
        for p in paiements:
            total_amount_invoice = 0
            for invoice in p.reconciled_invoice_ids:
                total_amount_invoice += (invoice.amount_total - invoice.amount_residual)
            if p.amount > total_amount_invoice:
                if p.payment_type == "inbound" and p.state == "posted":
                    partner_type = "client"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
                if p.payment_type == "outbound" and p.state == "posted":
                    partner_type = "fournisseur"
                    total_payment_circulation = total_payment_circulation + (p.amount - total_amount_invoice)
            if total_payment_circulation != 0:
                ligne.append({'partner': p.partner_id.name, 'partner_type': partner_type, 'paiement': p.name,
                              'date': p.date.strftime('%d-%m-%Y'), 'montant': int(total_payment_circulation),
                              'projet': ''})
            total = total + total_payment_circulation
            total_payment_circulation = 0
        list_all.append({'ligne': ligne, 'total': int(total)})
        return list_all


    def button_print_ticket(self):
        # return self.env.ref('sale_hotel.payment_report_ticket').report_action(self.id)
        return self.env.ref('sale_hotel.sale_hotel_payment_single_template').report_action(self.id)


    def button_print_recu(self):
        return self.env.ref('sale_hotel.payment_single_report').report_action(self.id)


    def action_reconciled_invoice(self, id_move):
        self.write({'invoice_ids': [(6, 0, [id_move])]})

