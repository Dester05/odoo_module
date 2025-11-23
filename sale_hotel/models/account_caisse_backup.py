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
    debit = fields.Float(string=_("Debit"), tracking=True,)
    credit = fields.Float(string=_("Credit"), tracking=True,)
    solde = fields.Float(string=_("Solde Jour"), tracking=True,)
    solde_courant = fields.Float(string=_("Solde Courant"), tracking=True,)
    solde_report = fields.Float(string=_("Solde Report à Nouveau"), tracking=True,)

    state = fields.Selection([('draft','Brouillon'),('close','Fermé')], default='draft', string=_("Etat"))

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")
    solde_equilibre = fields.Float(string=_("Solde Equilibre"), tracking=True, )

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
        _logger.info("LIST.....DAY.............BACKUP...CAISSE....."+str(list))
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
        libelle = "Report à Nouveau"

        if bs.date.month == 1 and bs.date.day == 1:
            move_line = self.env['account.move.line'].search([('account_id', 'in', [33])]) #1377,1378,1379,1384
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)
                for move in moves:
                    if move.date == bs.date:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.env.user.company_id.id),
                                                                                 ('account_id', 'in', [bs.journal_id.default_account_id.id]),
                                                                                 ]) #('journal_id', '=', caisse.id)
                        for line in move_line_report:
                            debit += int(line.debit)
                            credit += int(line.credit)
                            balance += (debit - credit)
                            move = line.move_id
                            libelle = line.name
                            test_in = True

                        if balance != 0:
                            solde = int(balance)
                            debit = 0
                            credit = 0
                            break

                if test_in:
                    break
        # bs.write({'solde_report': solde})
        bs.write({'solde_report': 0})
        return solde



    def generate_all_solde_caisse(self):
        dte = str(self.date.year)+"-01-01"
        # dte = parser.parse(dte)
        journals = self.env['account.journal'].search([('type','in',['cash','bank'])])
        list_day = self.get_list_day(datetime.datetime.strptime(dte, "%Y-%m-%d"), date.today())
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        check_in = False
        for j in list_day:
            for journal in journals:
                move_line_report = self.env['account.move.line'].search(
                    [('company_id', '=', self.env.user.company_id.id),
                     ('account_id', 'in', [journal.default_account_id.id]),
                     ('date', '>=', j), ('date', '<=', j),
                     ])
                for m_line in move_line_report:
                    if m_line.move_id.state in ['posted']:
                        type = ""
                        type_piece = ""
                        partner = ""
                        check_in = True
                        debit += int(m_line.debit)
                        credit += int(m_line.credit)
                        balance += (debit - credit)
                        if m_line.debit > m_line.credit:
                            type_piece = "entrée"
                        else:
                            type_piece = "sortie"
                        if m_line.partner_id:
                            partner = m_line.partner_id.name
                        solde += int(balance)

                        debit = 0
                        credit = 0
                        balance = 0

                back_solde = self.env['caisse.solde.init.backup'].search([('date','=',j),('journal_id','=',journal.id)])
                value = {'name': "Solde " + str(journal.name or "") + " du " + str(j),
                         'journal_id': journal.id,
                         'date': j,
                         'debit': debit,
                         'credit': credit,
                         'solde': solde,
                         'state':'close'}

                if len(back_solde) == 0:
                    b=self.env['caisse.solde.init.backup'].create(value)
                    b.update_solde_caisse()
                else:
                    for bs in back_solde:
                        bs.write(value)
                        bs.update_solde_caisse()
                debit = 0
                credit = 0
                balance = 0
                solde = 0

        return {}



    def compute_solde_courant(self,bs):
        fist_dte = str(bs.date.year) + "-01-01"
        dte = (bs.date - datetime.timedelta(days=1)).strftime('%Y-%m-%d')

        if dte < fist_dte:
            dte = fist_dte

        _logger.info("DAte.........." + str(dte))
        somme = 0
        bs_all = self.env['caisse.solde.init.backup'].search([('journal_id','=',bs.journal_id.id),('date','>=',dte),('date','<',bs.date)], order="id asc")
        for bc in bs_all:
            somme += bc.solde_courant # bc.solde + bc.solde_report + bc.solde_equilibre
        bs.write({'solde_courant':somme + bs.solde + bs.solde_report + bs.solde_equilibre})


    def update_solde_caisse(self):
        journals = self.env['account.journal'].search([('id','=',self.journal_id.id)])
        back_solde = self.env['caisse.solde.init.backup'].browse(self.id)
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        j = back_solde.date.strftime('%Y-%m-%d')
        for journal in journals:
            move_line_report = self.env['account.move.line'].search(
                [('company_id', '=', self.env.user.company_id.id),
                 ('account_id', 'in', [journal.default_account_id.id]),
                 ('date', '>=', j), ('date', '<=', j),
                 ], order="date asc")
            _logger.info("liste.....move.......line.."+str(move_line_report)+"..............len..."+str(len(move_line_report)))
            for m_line in move_line_report:
                if m_line.move_id.state in ['posted']:
                    type = ""
                    type_piece = ""
                    partner = ""
                    _logger.info("mline........"+str(m_line.name))
                    _logger.info("mline.....move..."+str(m_line.move_id.name))

                    _logger.info("mline.....debit--credit..."+str(m_line.debit)+".........."+str(m_line.credit))

                    debit += int(m_line.debit)
                    credit += int(m_line.credit)
                    balance += (debit - credit)
                    if m_line.debit > m_line.credit:
                        type_piece = "entrée"
                    else:
                        type_piece = "sortie"
                    if m_line.partner_id:
                        partner = m_line.partner_id.name
                    solde += int(balance)

                    debit = 0
                    credit = 0
                    balance = 0

            value = {'debit': debit,
                     'credit': credit,
                     'solde': solde,
                     'state':'close'}

            back_solde.write(value)
            _logger.info("Update ....value...."+str(value))
            # self.get_report_a_nouveau_caisse(back_solde)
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
            move_line_report = self.env['account.move.line'].search(
                [('company_id', '=', self.env.user.company_id.id),
                 ('account_id', 'in', [journal.default_account_id.id]),
                 ('date', '>=', j), ('date', '<=', j),
                 ])
            for m_line in move_line_report:
                if m_line.move_id.state in ['posted']:
                    type = ""
                    type_piece = ""
                    partner = ""

                    debit += int(m_line.debit)
                    credit += int(m_line.credit)
                    balance += (debit - credit)
                    if m_line.debit > m_line.credit:
                        type_piece = "entrée"
                    else:
                        type_piece = "sortie"
                    if m_line.partner_id:
                        partner = m_line.partner_id.name
                    solde += int(balance)

                    debit = 0
                    credit = 0
                    balance = 0

            back_solde = self.env['caisse.solde.init.backup'].search([('date', '=', j), ('journal_id', '=', journal.id)])
            value = {'name': "Solde " + str(journal.name or "") + " du " + str(j),
                     'journal_id': journal.id,
                     'date': j,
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


    def update_all_this(self):
        bs_all = self.env['caisse.solde.init.backup'].search([('journal_id','=',self.journal_id.id)], order="id asc")
        for bs in bs_all:
            _logger.info("bs......222 .......this...." + str(bs.name))
            print("bs......222 .......this...." + str(bs.name))
            bs.update_solde_caisse()
            self.get_report_a_nouveau_caisse(bs)
            self.compute_solde_courant(bs)
            self.env.cr.commit()


    def update_all(self):
        bs_all = self.env['caisse.solde.init.backup'].search([], order="id asc")
        for bs in bs_all:
            _logger.info("bs......222...." + str(bs.name))
            print("bs......222...." + str(bs.name))
            bs.update_solde_caisse()
            self.get_report_a_nouveau_caisse(bs)
            self.compute_solde_courant(bs)
            self.env.cr.commit()
