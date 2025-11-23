#  -*- coding: utf-8 -*-

'''
Created on 4 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from dateutil import parser
from datetime import time, date, timedelta, datetime
from . function import *
import logging
import json
from . import integerToWord
_logger = logging.getLogger(__name__)


class CaisseSoldeInitBackup(models.Model):
    """
        Class solde
    """

    _name = "caisse.solde.init.backup"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Class Solde Caisse Journalière backup"
    _order = "date desc"

    name = fields.Char(string=_("Nom"), help="")
    date = fields.Date(string=_("Date"), tracking=True, help="")
    journal_id = fields.Many2one("account.journal", string=_("Caisse"), help="")
    debit = fields.Float(string=_("Debit"), tracking=True)
    credit = fields.Float(string=_("Credit"), tracking=True)
    solde = fields.Float(string=_("Solde Jour"), tracking=True)
    solde_courant = fields.Float(string=_("Solde Courant"), tracking=True)
    solde_report = fields.Float(string=_("Solde Report à Nouveau"), tracking=True)

    state = fields.Selection([('draft','Brouillon'),('close','Fermé')], default='draft', string=_("Etat"))

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")

    data_stat = fields.Char(string=_("Data Stat"))

    _sql_constraints = [
        ('caisse_solde_init_backup_uniq_day',
         'UNIQUE (journal_id,date)',
         "Ce solde de caisse a déjà été générée !")]

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)
    def list_to_data_json(self, list_value):
        return json.dumps(list_value)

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
            jour = (parser.parse(jour) + datetime.timedelta(days=1)).strftime('%Y-%m-%d')
        return list

    def get_report_a_nouveau_caisse(self,bs):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0

        if bs.date.month == 1 and bs.date.day == 1:
            move_line = self.env['account.move.line'].search([('account_id', 'in', [33,3279])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)
                for move in moves:
                    if move.date >= bs.date:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.env.user.company_id.id),
                                                                                 ('account_id', 'in', [bs.journal_id.default_debit_account_id.id]),
                                                                                 ]) #('journal_id', '=', caisse.id)
                        for line in move_line_report:
                            debit += int(line.debit)
                            credit += int(line.credit)
                            balance += (debit - credit)
                            move = line.move_id
                            test_in = True

                        if balance != 0:
                            solde = int(balance)
                            debit = 0
                            credit = 0
                            break

                if test_in:
                    break
        bs.write({'solde_report': solde})
        return solde


    def generate_all_solde_caisse(self):
        journals = self.env['account.journal'].search([('type','in',['cash','bank'])])
        list_day = self.get_list_day(datetime.datetime.strptime("2021-01-01", "%Y-%m-%d"), date.today())
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        for j in list_day:
            for journal in journals:
                paiements = self.env['account.payment'].search(
                    [('payment_date', '>=', j), ('payment_date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled'])], order="payment_date asc")

                for pay in paiements:
                    if pay.journal_id.id == journal.id or pay.destination_journal_id.id == journal.id:
                        if pay.payment_type in ['inbound']:
                            debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            credit += int(0)
                            balance += (debit - credit)
                            type = "client"
                            type_piece = "entrée"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['outbound']:
                            debit += int(0)
                            credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            balance += (debit - credit)
                            type = "fournisseur"
                            type_piece = "sortie"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['transfer']:
                            if pay.journal_id.id == journal.id:
                                debit += int(0)
                                credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                                balance += (debit - credit)
                                type_piece = "transfer sortant"
                            if pay.destination_journal_id.id == journal.id:
                                debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                                credit += int(0)
                                balance += (debit - credit)
                                type_piece = "transfer entrant"

                            type = "fournisseur"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name
                            journal_dest = pay.destination_journal_id.name

                        solde += int(balance)
                        debit = 0
                        credit = 0
                        balance = 0

                back_solde = self.env['caisse.solde.init.backup'].search([('date','=',j),('journal_id','=',journal.id)])
                value = {'name': "Solde " + str(journal.name or "") + " du " + str(j),
                         'journal_id': journal.id,
                         'date': j,
                         'agence_id': journal.agence_id.id,
                         'work_place_id': journal.work_place_id.id,
                         'debit': debit,
                         'credit': credit,
                         'solde': solde,
                         'state':'close'}

                if len(back_solde) == 0:
                    self.env['caisse.solde.init.backup'].create(value)
                else:
                    for bs in back_solde:
                        bs.write(value)
                debit = 0
                credit = 0
                balance = 0
                solde = 0

        return {}

    def compute_solde_courant(self,bs):
        somme = 0
        bs_all = self.env['caisse.solde.init.backup'].search([('journal_id','=',bs.journal_id.id),('date','<',bs.date)], order="id asc")
        for bc in bs_all:
            # if bc.date < bs.date:
            somme += bc.solde + bc.solde_report
            # if bc.date == bs.date and bs.date.day == 1 and bs.date.month == 1 and bs.date.year == date.today().year:
            #     somme += bc.solde + bc.solde_report
        bs.write({'solde_courant':somme + bs.solde + bs.solde_report})

    def update_solde_caisse(self):
        journals = self.env['account.journal'].search([('id','=',self.journal_id.id)])
        back_solde = self.env['caisse.solde.init.backup'].browse(self.id)
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        j = back_solde.date.strftime('%Y-%m-%d')
        for journal in journals:
            paiements = self.env['account.payment'].search(
                [('payment_date', '>=', j), ('payment_date', '<=', j),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['posted', 'sent', 'reconciled'])], order="payment_date asc")

            for pay in paiements:
                if pay.journal_id.id == journal.id or pay.destination_journal_id.id == journal.id:
                    if pay.payment_type in ['inbound']:
                        debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                        credit += int(0)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "entrée"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name

                    if pay.payment_type in ['outbound']:
                        debit += int(0)
                        credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                        balance += (debit - credit)
                        type = "fournisseur"
                        type_piece = "sortie"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name

                    if pay.payment_type in ['transfer']:
                        if pay.journal_id.id == journal.id:
                            debit += int(0)
                            credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            balance += (debit - credit)
                            type_piece = "transfer sortant"
                        if pay.destination_journal_id.id == journal.id:
                            debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            credit += int(0)
                            balance += (debit - credit)
                            type_piece = "transfer entrant"

                        type = "fournisseur"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name
                        journal_dest = pay.destination_journal_id.name

                    solde += int(balance)
                    debit = 0
                    credit = 0
                    balance = 0
            value = {'agence_id': journal.agence_id.id,
                     'work_place_id': journal.work_place_id.id,
                     'debit': debit,
                     'credit': credit,
                     'solde': solde,
                     'state':'close'}
            back_solde.write(value)
            self.get_report_a_nouveau_caisse(back_solde)
            debit = 0
            credit = 0
            balance = 0
            solde = 0
        self.get_report_a_nouveau_caisse(back_solde)
        self.compute_solde_courant(back_solde)
        return {}


    def generate_solde_caisse_day(self):
        journals = self.env['account.journal'].search([('type', 'in', ['cash', 'bank'])])
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        j = date.today().strftime('%Y-%m-%d')
        for journal in journals:
            paiements = self.env['account.payment'].search(
                [('payment_date', '>=', j), ('payment_date', '<=', j),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['posted', 'sent', 'reconciled'])], order="payment_date asc")

            for pay in paiements:
                if pay.journal_id.id == journal.id or pay.destination_journal_id.id == journal.id:
                    if pay.payment_type in ['inbound']:
                        debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                        credit += int(0)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "entrée"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name

                    if pay.payment_type in ['outbound']:
                        debit += int(0)
                        credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                        balance += (debit - credit)
                        type = "fournisseur"
                        type_piece = "sortie"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name

                    if pay.payment_type in ['transfer']:
                        if pay.journal_id.id == journal.id:
                            debit += int(0)
                            credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            balance += (debit - credit)
                            type_piece = "transfer sortant"
                        if pay.destination_journal_id.id == journal.id:
                            debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date,False))#int(pay.amount)
                            credit += int(0)
                            balance += (debit - credit)
                            type_piece = "transfer entrant"

                        type = "fournisseur"
                        partner = pay.partner_id.name
                        journal_src = pay.journal_id.name
                        journal_dest = pay.destination_journal_id.name

                    solde += int(balance)
                    debit = 0
                    credit = 0
                    balance = 0
            back_solde = self.env['caisse.solde.init.backup'].search([('date', '=', j), ('journal_id', '=', journal.id)])
            value = {'name': "Solde " + str(journal.name or "") + " du " + str(j),
                     'journal_id': journal.id,
                     'date': j,
                     'agence_id': journal.agence_id.id,
                     'work_place_id': journal.work_place_id.id,
                     'debit': debit,
                     'credit': credit,
                     'solde': solde,
                     'state':'close'}

            if len(back_solde) == 0:
                self.env['caisse.solde.init.backup'].create(value)
            else:
                for bs in back_solde:
                    bs.write(value)

            debit = 0
            credit = 0
            balance = 0
            solde = 0
        self.update_all()
        return {}


    def update_all(self):
        bs_all = self.env['caisse.solde.init.backup'].search([], order="id asc")
        for bs in bs_all:
            bs.update_solde_caisse()
            self.get_report_a_nouveau_caisse(bs)
            self.compute_solde_courant(bs)
