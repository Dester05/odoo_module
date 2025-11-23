# -*- coding: utf-8 -*-

'''
Created on 01 Mars. 2021

@author: DESTER
'''
# See LICENSE file for full copyright and licensing details.
import base64
from odoo import fields, models, api, _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
from fpdf import FPDF
import os
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter

import json
import logging

_logger = logging.getLogger(__name__)


class ReportAccoutAccountantWizard(models.TransientModel):

    _name = "report.account.accountant.wizard"
    _description = "Report Account Accountant"

    def _default_date_start(self):
        return str(date.today().year)+"-01-01"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    def _default_school_env(self):
        schools = self.env['school.school'].search([('company_id','=',self.env.user.company_id.id)])
        for sh in schools:
            return sh.id
        return False

    name = fields.Char(string=_("Nom"), default="Report account accountant", help="")
    date_start = fields.Date(string=_("Date début"), default=_default_date_start)
    date_end = fields.Date(string=_("Date fin"), default=date.today())
    journal_id = fields.Many2one("account.journal", string=_("Journal/Caisse"), help="")
    journal_ids = fields.Many2many("account.journal", string=_("Journals/Caisses"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"))
    work_place_id = fields.Many2one("company.branches.work.place", string=_("Lieu de travail"),
                                     help="")#default=lambda self: self.env.user.work_place_id,
    partner_type = fields.Selection([('client', 'Client/Elève/Etudiant'),
                                     ('fournisseur', 'Fournisseur'),
                                     ], default="client", string=_("Type Partenaire"),
                                    help="")
    agence_id = fields.Many2one("company.branches", string=_("Agence"), ) #default=lambda self: self.env.user.branch_id
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    data_report = fields.Char()
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,
                                       help="")
    school_id = fields.Many2one('school.school', 'Ecole', default=_default_school_env)
    standard_id = fields.Many2one('school.standard', 'Classe')


    @api.onchange("partner_type", "date_in", "date_off")
    def onchange_partner_type(self):
        partners = None
        if self.partner_type == "client":
            partners = self.env['res.partner'].search([('customer_rank', '!=', 0)])
        if self.partner_type == "fournisseur":
            partners = self.env['res.partner'].search([('supplier_rank', '!=', 0)])
        else:
            partners = self.env['res.partner'].search([])
        return {'domain': {'res_partner_id': [('id', 'in', partners.ids)]}}

    def report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.data_report)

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

    def get_month(self):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[date.today().month - 1]
        return m + ' ' + str(date.today().year) + '  ' + self.str2charNumber(
            datetime.today().hour + 1) + 'H' + self.str2charNumber(datetime.today().minute)

    def separateur_millier(self, n, sep = "."):
        s = str(n)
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
        # fin = parser.parse(dat_fin.strftime('%Y-%m-%d'))
        # fin = datetime.strptime(dat_fin, "%Y-%m-%d")
        fin = dat_fin
        #jour = dat_deb.strftime('%Y-%m-%d')
        # jour = datetime.strptime(dat_deb, "%Y-%m-%d")
        jour = dat_deb
        list = []
        while (jour <= fin):
            j = self.str2charNumber(jour.year) + '-' + self.str2charNumber(jour.month) + '-' + self.str2charNumber(jour.day)
            list.append(j)
            jour = jour + timedelta(days=1) #.strftime('%Y-%m-%d')
        return list


    # Retourne le solde initial ou le report à nouveau
    def get_report_nouveau(self, partner):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0

        if self.date_start.month == 1 and self.date_start.day == 1:

            move_line = self.env['account.move.line'].search([('account_id', 'in', [33, 1165])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)  # search([('agence_id','=',partner.agence_id.id),('id','=',m_line.move_id.id)])
                # if agence:
                #     moves = self.env['account.move'].search(
                #         [('agence_id', '=', agence.id), ('id', '=', m_line.move_id.id)])
                # if work_place:
                #     moves = self.env['account.move'].search(
                #         [('work_place_id', '=', work_place.id), ('id', '=', m_line.move_id.id)])
                for move in moves:
                    if move.state not in ['cancel', 'draft'] and move.date >= self.date_start:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.company_id.id),
                                                                                 ('partner_id', '=', partner.id)])
                        for line in move_line_report:
                            debit += int(move.currency_id._convert(line.debit,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(line.debit)
                            credit += int(move.currency_id._convert(line.credit,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(line.credit)
                            balance += (debit - credit)
                            move = line.move_id
                            test_in = True

                        if balance != 0:
                            if move.type in ['out_invoice', 'out_refund']:
                                type = "client"
                                type_piece = "normal"
                                if move.type in ['out_refund']:
                                    type_piece = "retour"
                            else:
                                if move.type in ['in_invoice', 'in_refund']:
                                    type = "fournisseur"
                                    type_piece = "normal"
                                    if move.type in ['in_refund']:
                                        type_piece = "retour"
                            solde = int(balance)
                            ligne = {'partner': partner.name,
                                     'journal': move.name,
                                     'libelle': 'Report à nouveau',
                                     'ref': move.ref,
                                     'agence': move.agence_id.name,
                                     'origin': move.invoice_origin,
                                     'type': type,
                                     'type_piece': type_piece,
                                     'date': move.date.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            list.append(ligne)
                            break

                if test_in:
                    break

        return list


    def get_report_a_nouveau_caisse(self,caisse):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0
        libelle = "Report à Nouveau"

        if self.date_start.month == 1 and self.date_start.day == 1:
            move_line = self.env['account.move.line'].search([('account_id', 'in', [33,6712,1377,1378,1379,1384])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)

                for move in moves:
                    if move.date >= self.date_start:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.company_id.id),
                                                                                 ('account_id', 'in', [caisse.default_debit_account_id.id]),
                                                                                 ])#('journal_id', '=', caisse.id)
                        for line in move_line_report:
                            debit += int(move.currency_id._convert(line.debit,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(line.debit)
                            credit += int(move.currency_id._convert(line.credit,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(line.credit)
                            balance += (debit - credit)
                            move = line.move_id
                            test_in = True
                            libelle = line.name

                        if balance != 0:
                            solde = int(balance)

                            ligne = {'partner': "",
                                     'journal': move.name,
                                     'libelle': libelle,
                                     'folio_partner': "",
                                     'ref': move.ref,
                                     'origin': move.invoice_origin,
                                     'type': "",
                                     'user': "",
                                     'type_piece': "",
                                     'date': move.date.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            list.append(ligne)
                            debit = 0
                            credit = 0
                            break

                if test_in:
                    break

        return list


    def get_livre_des_tiers(self):
        list_day = self.get_list_day(self.date_start, self.date_end)
        list = []
        list_all = []
        bloc_partner = []
        partner_name = ""
        partner_type = ""
        type_piece = ""
        type = ""
        solde_report = 0
        total_solde = 0
        debit = 0
        credit = 0
        balance = 0
        solde = 0
        if self.partner_id:
            partner_type = "one"
            partner_name = self.partner_id.name
            report_nouveau = self.get_report_nouveau(self.partner_id)

            if len(report_nouveau) != 0:
                list.append(report_nouveau[0])
                total_solde += report_nouveau[0].get('solde')
                solde += report_nouveau[0].get('solde')

            for j in list_day:
                type = ""
                type_piece = ""
                invoices = self.env['account.move'].search( [('invoice_date', '>=', j), ('invoice_date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_id.id),
                     ('state', 'in', ['posted'])])

                if self.agence_id:
                    invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted']),
                                                                ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted']),
                                                                ('agence_id', '=', self.agence_id.id),('work_place_id','=',self.work_place_id.id)])


                for move in invoices:
                    if move.move_type in ['out_invoice']:
                        debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(move.amount_total)
                        credit += int(0)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "normal"

                    else:
                        if move.move_type in ['out_refund']:
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(move.amount_total)
                            balance += (debit - credit)
                            type_piece = "retour"
                            type = "client"
                        else:
                            if move.move_type in ['in_invoice']:
                                type = "fournisseur"
                                type_piece = "normal"
                                debit += int(0)
                                credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(move.amount_total)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                            else:
                                if move.move_type in ['in_refund']:
                                    type_piece = "retour"
                                    type = "fournisseur"
                                    debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                    credit += int(0)
                                    # balance += (credit - debit)
                                    balance += (debit - credit)

                    solde += int(balance)
                    if balance != 0:
                        ligne = {'partner': self.partner_id.name,
                                 'journal': move.name,
                                 'libelle': move.name,
                                 'ref': move.ref,
                                 'origin': move.invoice_origin,
                                 'type': type,
                                 'type_piece': type_piece,
                                 'date': move.date.strftime('%d-%m-%Y'),
                                 'debit': debit,
                                 'credit': credit,
                                 'solde': solde}
                        total_solde += solde
                        list.append(ligne)

                    debit = 0
                    credit = 0
                    balance = 0

                #Paiement
                paiements = self.env['account.payment'].search([('date', '>=', j), ('date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_id.id),
                     ('state', 'in', ['posted','sent','reconciled'])])
                if self.agence_id:
                    paiements = self.env['account.payment'].search(
                        [('date', '>=', j), ('date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_id.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    paiements = self.env['account.payment'].search(
                        [('date', '>=', j), ('date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_id.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),('agence_id', '=', self.agence_id.id),('work_place_id','=',self.work_place_id.id)])

                # _logger.info("PYMENT........"+str(paiements))
                for pay in paiements:
                    if pay.payment_type in ['inbound']:
                        debit += int(0)
                        credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) # int(pay.amount)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "entrée"

                    if pay.payment_type in ['outbound']:
                        debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                        credit += int(0)
                        # balance += (credit - debit)
                        balance += (debit - credit)
                        type = "fournisseur"
                        type_piece = "sortie"
                    solde += int(balance)
                    if balance != 0:
                        ligne = {'partner': self.partner_id.name,
                                 'journal': pay.journal_id.name,
                                 'libelle': pay.name,
                                 'ref': pay.name,
                                 'origin': pay.ref,
                                 'type': type,
                                 'type_piece': type_piece,
                                 'date': pay.date.strftime('%d-%m-%Y'),
                                 'debit': debit,
                                 'credit': credit,
                                 'solde': solde}
                        total_solde += solde
                        list.append(ligne)

                    debit = 0
                    credit = 0
                    balance = 0

            list_all.append({'list': list,
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'total_solde': int(solde),
                         })
        else:
            bloc_partner = []
            partner_name = ""
            partner_type = "all"
            partners = self.env['res.partner'].search([], order="name asc")
            for p in partners:
                debit = 0
                credit = 0
                balance = 0
                solde = 0
                report_nouveau = self.get_report_nouveau(p)

                if len(report_nouveau) != 0:
                    bloc_partner.append(report_nouveau[0])
                    solde += report_nouveau[0].get('solde')
                    total_solde += report_nouveau[0].get('solde')
                #Invoices
                invoices = self.env['account.move'].search([('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                                                            ('company_id', '=', self.env.user.company_id.id),
                                                            ('partner_id', '=', p.id),
                                                            ('state', 'in', ['posted'])])

                if self.agence_id:
                    invoices = self.env['account.move'].search([('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', p.id),
                                                                ('state', 'in', ['posted']),
                                                                ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    invoices = self.env['account.move'].search(
                        [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                         ('company_id', '=', self.env.user.company_id.id),
                         ('partner_id', '=', p.id),
                         ('state', 'in', ['posted']),
                         ('agence_id', '=', self.agence_id.id),('work_place_id','=',self.work_place_id.id)])

                for move in invoices:
                    if move.move_type in ['out_invoice']:
                        type = "client"
                        type_piece = "normal"
                        debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(move.amount_total)
                        credit += int(0)
                        balance += (debit - credit)

                    else:
                        if move.move_type in ['out_refund']:
                            type_piece = "retour"
                            type = "client"
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                            balance += (debit - credit)
                        else:
                            if move.move_type in ['in_invoice']:
                                type = "fournisseur"
                                type_piece = "normal"
                                debit += int(0)
                                credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) # int(move.amount_total)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                            else:
                                if move.move_type in ['in_refund']:
                                    type_piece = "retour"
                                    type = "fournisseur"
                                    debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                    credit += int(0)
                                    # balance += (credit - debit)
                                    balance += (debit - credit)
                    solde += int(balance)
                    total_solde += solde
                if solde != 0:
                    ligne = {'partner': p.name,
                             'journal': "",
                             'libelle': "Factures",
                             'ref': "",
                             'origin': "",
                             'type': "",
                             'type_piece': "",
                             'date': "",
                             'debit': debit,
                             'credit': credit,
                             'solde': balance}
                    bloc_partner.append(ligne)

                debit = 0
                credit = 0
                balance = 0

                #Paiements
                paiements = self.env['account.payment'].search([('date', '>=', self.date_start), ('date', '<=', self.date_end),
                                                                 ('company_id', '=', self.env.user.company_id.id),
                                                                 ('partner_id', '=', p.id),
                                                                 ('state', 'in', ['posted', 'sent', 'reconciled'])])
                if self.agence_id:
                    paiements = self.env['account.payment'].search(
                        [('date', '>=', self.date_start), ('date', '<=', self.date_end),
                          ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', p.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']), ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    paiements = self.env['account.payment'].search(
                        [('date', '>=', self.date_start), ('date', '<=', self.date_end),
                          ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', p.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']), ('agence_id', '=', self.agence_id.id),('work_place_id','=',self.work_place_id.id)])


                for pay in paiements:
                    if pay.payment_type in ['inbound']:
                        debit += int(0)
                        credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "entrée"
                    if pay.payment_type in ['outbound']:
                        debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                        credit += int(0)
                        # balance += (credit - debit)
                        balance += (debit - credit)
                        type = "fournisseur"
                        type_piece = "sortie"

                    solde += int(balance)
                    total_solde += solde
                if solde != 0:
                    ligne = {'partner': p.name,
                             'journal': "",
                             'libelle': "Paiments",
                             'ref': "",
                             'origin': "",
                             'type': "",
                             'type_piece': "",
                             'date': "",
                             'debit': debit,
                             'credit': credit,
                             'solde': balance}
                    bloc_partner.append(ligne)

                debit = 0
                credit = 0
                balance = 0
                if len(bloc_partner) != 0:
                    list.append({'bloc_partner':bloc_partner,'total':solde,'partner':p.name})
                    solde = 0
                bloc_partner = []

            list_all.append({'list': list,
                             'partner_name': partner_name, 'partner_type': partner_type,
                             'total_solde': int(total_solde),
                             })
        self.data_report = self.list_to_data_json(list_all)

        return {}


    def print_livre_des_tiers(self):
        if not self.partner_id or len(self.partner_id) == 0:
            raise ValidationError(_("Veuillez renseigné un partenaire tiers !!!"))

        self.get_livre_des_tiers()
        return self.env.ref('school.livre_tiers_report').report_action(self.id)


    def get_grand_livre_tiers(self):
        list_day = self.get_list_day(self.date_start, self.date_end)
        list = []
        list_all = []
        bloc_partner = []
        partner_name = ""
        partner_type = ""
        type_piece = ""
        type = ""
        solde_report = 0
        total_solde = 0
        debit = 0
        credit = 0
        balance = 0
        solde = 0

        bloc_partner = []
        partner_name = ""
        partner_type = "all"


        partners = self.env['res.partner'].search(['|',('company_id', '=',False),('company_id', '=',self.company_id.id)])
        for p in partners:
            p.set_partner_customer_supplier()

        partners = self.env['res.partner'].search(['|',('company_id', '=',False),('company_id', '=',self.company_id.id),('customer', '=', True)], order="name asc")
        if self.partner_type == "fournisseur":
            partners = self.env['res.partner'].search(['|',('company_id', '=',False),('company_id', '=',self.company_id.id),('supplier', '=', True)], order="name asc")
        for p in partners:

            debit = 0
            credit = 0
            balance = 0
            solde = 0
            solde_report = 0
            report_nouveau = self.get_report_nouveau(p)

            if len(report_nouveau) != 0:
                bloc_partner.append(report_nouveau[0])
                solde = report_nouveau[0].get('solde')
                total_solde += report_nouveau[0].get('solde')
                solde_report = solde
            # Invoices
            invoices = self.env['account.move'].search(
                [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('partner_id', '=', p.id),
                 ('state', 'in', ['posted'])])

            if self.standard_id:
                invoices = self.env['account.move'].search(
                    [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('state', 'in', ['posted']),
                     ('standard_id', '=', self.standard_id.id)])

            # if self.agence_id:
            #     invoices = self.env['account.move'].search(
            #         [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
            #          ('company_id', '=', self.env.user.company_id.id),
            #          ('partner_id', '=', p.id),
            #          ('state', 'in', ['posted']),
            #          ('agence_id', '=', self.agence_id.id)])
            #
            # if self.work_place_id:
            #     invoices = self.env['account.move'].search(
            #         [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
            #          ('company_id', '=', self.env.user.company_id.id),
            #          ('partner_id', '=', p.id),
            #          ('state', 'in', ['posted']),
            #          ('agence_id', '=', self.agence_id.id), ('work_place_id', '=', self.work_place_id.id)])

            for move in invoices:
                if move.move_type in ['out_invoice']:
                    type = "client"
                    type_piece = "normal"
                    debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                    credit += int(0)
                    balance += (debit - credit)

                else:
                    if move.move_type in ['out_refund']:
                        type_piece = "retour"
                        type = "client"
                        debit += int(0)
                        credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                        balance += (debit - credit)
                    else:
                        if move.move_type in ['in_invoice']:
                            type = "fournisseur"
                            type_piece = "normal"
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                            # balance += (credit - debit)
                            balance += (debit - credit)
                        else:
                            if move.move_type in ['in_refund']:
                                type_piece = "retour"
                                type = "fournisseur"
                                debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                credit += int(0)
                                # balance += (credit - debit)
                                balance += (debit - credit)


            # if balance != 0:
            #     ligne = {'partner': p.name,
            #              'journal': "",
            #              'libelle': "Factures",
            #              'ref': "",
            #              'origin': "",
            #              'type': "",
            #              'type_piece': "",
            #              'date': "",
            #              'debit': debit,
            #              'credit': credit,
            #              'solde': balance}
            #     bloc_partner.append(ligne)

            # Paiements
            paiements = self.env['account.payment'].search(
                [('date', '>=', self.date_start), ('date', '<=', self.date_end),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('partner_id', '=', p.id),
                 ('state', 'in', ['posted', 'sent', 'reconciled'])])
            if self.agence_id:
                paiements = self.env['account.payment'].search(
                    [('date', '>=', self.date_start), ('date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', p.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled']), ('agence_id', '=', self.agence_id.id)])

            if self.work_place_id:
                paiements = self.env['account.payment'].search(
                    [('date', '>=', self.date_start), ('date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', p.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled']), ('agence_id', '=', self.agence_id.id),
                     ('work_place_id', '=', self.work_place_id.id)])

            for pay in paiements:
                if pay.payment_type in ['inbound']:
                    debit += int(0)
                    credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    balance += (debit - credit)
                    type = "client"
                    type_piece = "entrée"
                if pay.payment_type in ['outbound']:
                    debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    credit += int(0)
                    # balance += (credit - debit)
                    balance += (debit - credit)
                    type = "fournisseur"
                    type_piece = "sortie"

            # if solde != 0:
            #     ligne = {'partner': p.name,
            #              'journal': "",
            #              'libelle': "Paiments",
            #              'ref': "",
            #              'origin': "",
            #              'type': "",
            #              'type_piece': "",
            #              'date': "",
            #              'debit': debit,
            #              'credit': credit,
            #              'solde': balance}
            #     bloc_partner.append(ligne)
            # if self.partner_type == "client":
            #     solde = debit - credit + solde_report
            #     total_solde += solde
            # else:
            solde = debit - credit + solde_report
            total_solde += solde
            if solde != 0:
                list.append({'bloc_partner': bloc_partner,'debit':debit,'credit':credit,'solde_report':solde_report, 'solde': solde, 'partner': p.name})
                solde = 0
                debit = 0
                credit = 0
                balance = 0
            bloc_partner = []

        list_all.append({'list': list,
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'total_solde': int(total_solde),
                         })
        self.data_report = self.list_to_data_json(list_all)
        return {}


    def print_grand_livre_des_tiers_client(self):
        self.get_grand_livre_tiers()
        if self.standard_id:
            self.standard_id.set_name()
        return self.env.ref('school.grand_livre_tiers_report').report_action(self.id)



    def print_grand_livre_des_tiers_fournisseur(self):
        self.get_grand_livre_tiers()
        if self.standard_id:
            self.standard_id.set_name()
        return self.env.ref('school.grand_livre_tiers_report').report_action(self.id)


    def get_expense_payment(self, pay):
        expense = False
        moveline_pay = self.env['account.move.line'].search([('payment_id', '=', pay.id)])
        for m_line in moveline_pay:
            if m_line.expense_id:
                expense = m_line.expense_id
        return expense


    def get_expense_sheet_date(self, sheet):
        date_expense = False
        for line in sheet.expense_line_ids:
            return line.date.strftime('%d-%m-%Y')
        return ""


    def get_move_payment_by_piece(self,day,journal,total_solde):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0
        libelle = ""
        ref = ""
        list_unique_move = []
        account_account_piece = self.env['account.account'].search(['|','|','|','|','|',('code','=like','462%'),
                                                                    ('code','=like','44%'),
                                                                    ('code','=like','431%'),
                                                                    ('code','=like','422%'),
                                                                    ('code','=like','6318%'),
                                                                    ('code','=like','6312%')])#Compte Associé ('code','=like','462%')

        # _logger.info("account_account_piece............."+str(account_account_piece.ids))
        move_line = self.env['account.move.line'].search([('account_id', 'in', account_account_piece.ids),('company_id', '=',self.company_id.id)])
        for m_line in move_line:
            if m_line.move_id.id not in list_unique_move and not m_line.expense_id and not m_line.payment_id:
                list_unique_move.append(m_line.move_id.id)
                _logger.info("MOVE.....list_unique_move.........." + str(list_unique_move))

        # moves = self.env['account.move'].browse(m_line.move_id.id)
        moves = self.env['account.move'].search([('id', 'in', list_unique_move)])
        for move in moves:
            # _logger.info("MOVE.....PIECE.DAY........."+str(move.date.strftime('%Y-%m-%d')))
            # _logger.info("MOVE.....LOOP DAY.........."+str(day))
            _logger.info("MOVE.....LOOP DAY.........."+str(move.name))
            if move.date.strftime('%Y-%m-%d') == day:
                if datetime.strptime(move.date.strftime('%Y-%m-%d'), "%Y-%m-%d") <=  datetime.strptime('2022-07-31', "%Y-%m-%d"):
                    move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                             ('company_id', '=',self.company_id.id),
                                                                             ('account_id', 'in', [journal.default_debit_account_id.id]),
                                                                             ])
                else:
                    move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                             ('company_id', '=',self.company_id.id),
                                                                             ('account_id', 'in',[journal.default_debit_account_id.id]),
                                                                             ('expense_id', '=', False)
                                                                             ])
                for line in move_line_report:
                    # _logger.info("LINE..........."+str(line.name))
                    _logger.info("LINE.....ACCOUNT......"+str(line.account_id.code))
                    # _logger.info("LINE.....MOVE AMOUNT......"+str(move.amount_total))
                    if move.state not in ['draft','cancel']:
                        debit += int(line.debit)
                        credit += int(line.credit)
                        balance += (debit - credit)
                        move = line.move_id
                        ref = move.name
                        libelle = line.name or move.ref
                        test_in = True
                        # _logger.info("LINE.....ACCOUNT....INTA CODE.." + str(line.account_id.code))

                if balance != 0:
                    solde = int(balance)
                    total_solde += int(balance)
                    ligne = {'partner': "",
                             'journal': move.name,
                             'libelle': libelle,
                             'folio_partner': "",
                             'ref': ref,
                             'origin': move.invoice_origin,
                             'type': "",
                             'user': "",
                             'beneficiare': "",
                             'type_piece': "",
                             'date': move.date.strftime('%d-%m-%Y'),
                             'debit': debit,
                             'credit': credit,
                             'solde': total_solde,
                             'solde_get': solde,
                             }
                    list.append(ligne)
                    debit = 0
                    credit = 0
                    balance = 0


        # if test_in:
        #     break
        # _logger.info("LIST........."+str(list))
        return list

    def get_brouillard_de_caisse_new(self):
        list_day = []
        dte_deb_year = str(self.date_start.year) + "-01-01"
        if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
            list_day = self.get_list_day(self.date_start + timedelta(days=1), self.date_end)
        else:
            list_day = self.get_list_day(self.date_start, self.date_end)
        list = []
        list_all = []
        report_nouveau = []
        total_debit = 0
        total_credit = 0
        caisse_name = ""
        report_type = ""
        type_piece = ""
        type = ""
        solde_report = 0
        total_solde = 0
        solde = 0
        balance = 0
        credit = 0
        debit = 0
        if self.journal_id:
            report_type = "one"
            caisse_name = self.journal_id.name
            account_id = self.journal_id.default_debit_account_id.id
            solde = 0

            # Solde initial (dernier solde)
            dte_deb_year = str(self.date_start.year) + "-01-01"
            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                last_day = self.date_start + timedelta(days=0)
            else:
                last_day = self.date_start - timedelta(days=1)
            last_solde = 0

            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                self.date_start = self.date_start + timedelta(days=1)

            # if self.date_start.strftime("%Y-%m-%d") != dte_deb_year:
            back_solde = self.env['caisse.solde.init.backup'].search(
                [('date', '=', datetime.strptime(last_day.strftime("%Y-%m-%d"), "%Y-%m-%d")),
                 ('journal_id', '=', self.journal_id.id)])

            for back_s in back_solde:
                back_s.update_solde_caisse()
                ligne = {'partner': "",
                         'journal': "",
                         'libelle': 'Dernier Solde',
                         'ref': "",
                         'origin': "",
                         'user': "",
                         'user_expense': "",
                         'beneficiare': "",
                         'type': "",
                         'type_piece': "",
                         'date': back_s.date.strftime('%d-%m-%Y'),
                         'debit': 0,
                         'credit': 0,
                         'solde': int(back_s.solde_courant)}
                list.append(ligne)
                total_solde += int(back_s.solde)
                solde += int(back_s.solde_courant)
                break

            for j in list_day:

                move_line_report = self.env['account.move.line'].search([('company_id', '=', self.env.user.company_id.id),
                                                                         ('account_id', 'in',[self.journal_id.default_debit_account_id.id]),
                                                                         ('date', '>=', j), ('date', '<=', j),
                                                                         ], order="create_date asc")  # ('journal_id', '=', caisse.id)
                for m_line in move_line_report:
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
                    user_expense = ""
                    if m_line.expense_id:
                        user_expense = m_line.expense_id.beneficiary
                    else:
                        if m_line.payment_id:
                            user_expense = m_line.payment_id.create_uid.partner_id.name
                        else:
                            user_expense = m_line.create_uid.partner_id.name
                    if balance != 0:
                        ligne = {'partner': partner,
                                 'journal': m_line.journal_id.name,
                                 'libelle': m_line.name,
                                 'ref': m_line.move_id.name,
                                 'type': "",
                                 'user': user_expense,
                                 'user_expense': user_expense,
                                 'beneficiare': user_expense,
                                 'type_piece': type_piece,
                                 'date': m_line.date.strftime('%d-%m-%Y'),
                                 'debit': debit,
                                 'credit': credit,
                                 'solde': solde}
                        total_solde += solde
                        total_debit += debit
                        total_credit += credit
                        list.append(ligne)

                    debit = 0
                    credit = 0
                    balance = 0
            list_all.append({'list': list, 'caisse_name': caisse_name, 'report_type': report_type,
                             'total_solde': int(solde),
                             'total_debit': int(total_debit),
                             'total_credit': int(total_credit),
                             })
        return list_all


    def get_brouillard_de_caisse_old(self):
        list_day = []
        dte_deb_year = str(self.date_start.year) + "-01-01"
        if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
            list_day = self.get_list_day(self.date_start + timedelta(days=1), self.date_end)
        else:
            list_day = self.get_list_day(self.date_start, self.date_end)
        # _logger.info("LISTDAY..........."+str(list_day))
        list = []
        list_all = []
        report_nouveau = []
        total_solde = 0
        caisse_name = ""
        report_type = ""
        type_piece = ""
        type = ""
        solde_report = 0
        total_solde = 0
        solde = 0
        balance = 0
        credit = 0
        debit = 0
        if self.journal_id:
            caisse_name = self.journal_id.name
            report_type = "one"

            #Solde initial (dernier solde)
            dte_deb_year = str(self.date_start.year) + "-01-01"
            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                last_day = self.date_start + timedelta(days=0)
            else:
                last_day = self.date_start - timedelta(days=1)
            last_solde = 0

            test_deb_chng_in = False

            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                test_deb_chng_in = True
                self.date_start = self.date_start + timedelta(days=1)

            # if self.date_start.strftime("%Y-%m-%d") != dte_deb_year:
            back_solde = self.env['caisse.solde.init.backup'].search(
                [('date', '=', datetime.strptime(last_day.strftime("%Y-%m-%d"), "%Y-%m-%d")),
                 ('journal_id', '=', self.journal_id.id)])
            for back_s in back_solde:
                # back_s.update_solde_caisse()
                if test_deb_chng_in:
                    b_solde_courant = back_s.solde_report
                else:
                    b_solde_courant = back_s.solde_courant
                ligne = {'partner': "",
                         'journal': "",
                         'libelle': 'Dernier/Report Solde',
                         'ref': "",
                         'origin': "",
                         'type': "",
                         'user':"",
                         'beneficiare':"",
                         'type_piece': "",
                         'date': back_s.date.strftime('%d-%m-%Y'),
                         'debit': 0,
                         'credit': 0,
                         'solde': int(b_solde_courant),
                         'id':''}
                list.append(ligne)
                total_solde += int(back_s.solde)
                solde += int(b_solde_courant)
                break

            paiement_list_all_id = []
            move_paiement_list_all_id = []
            for j in list_day:
                type = ""
                type_piece = ""
                paiement_list_id = []
                expenses = self.env['hr.expense'].search(
                    [('date', '>=', j), ('date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['done'])], order="date asc")
                if self.agence_id:
                    expenses = self.env['hr.expense'].search(
                        [('date', '>=', j), ('date', '<=', j),
                         ('company_id', '=', self.env.user.company_id.id),
                         ('agence_id', '=', self.agence_id.id),
                         ('state', 'in', ['done'])], order="date asc")

                for exp in expenses:
                    moveline_exp = self.env['account.move.line'].search([('expense_id', '=', exp.id)])
                    for ml in moveline_exp:
                        if ml.payment_id.id not in paiement_list_id:
                            paiement_list_id.append(ml.payment_id.id)
                            paiement_list_all_id.append(ml.payment_id.id)

                    paiements_exp = self.env['account.payment'].search(
                        [('expense_sheet_id', '=', exp.sheet_id.id)])
                    for pay in paiements_exp:
                        if pay.id not in paiement_list_id:
                            paiement_list_id.append(pay.id)
                            paiement_list_all_id.append(pay.id)


                expense_paiements = self.env['account.payment'].search(
                    [('id', 'in', paiement_list_id)], order="date asc")

                paiements = self.env['account.payment'].search(
                    [('date', '>=', j), ('date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('id', 'not in', paiement_list_all_id),
                     ('expense_sheet_id', '=', False),
                     ('state', 'in', ['posted', 'sent', 'reconciled'])], order="date asc")

                if self.agence_id:
                    paiements = self.env['account.payment'].search(
                        [('date', '>=', j), ('date', '<=', j),
                         ('company_id', '=', self.env.user.company_id.id),
                         ('id', 'not in', paiement_list_all_id),
                         ('expense_sheet_id', '=', False),
                         ('state', 'in', ['posted', 'sent', 'reconciled']),
                         ('agence_id', '=', self.agence_id.id)], order="date asc")


                partner = ""
                journal_src = ""
                journal_dest = ""
                for pay in expense_paiements:
                    if pay.journal_id.id == self.journal_id.id or pay.destination_journal_id.id == self.journal_id.id:
                        if pay.payment_type in ['inbound']:
                            debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                            credit += int(0)
                            balance += (debit - credit)
                            type = "client"
                            type_piece = "entrée"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['outbound']:
                            debit += int(0)
                            credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                            balance += (debit - credit)
                            type = "fournisseur"
                            type_piece = "sortie"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['transfer']:
                            if pay.journal_id.id == self.journal_id.id:
                                debit += int(0)
                                credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                                balance += (debit - credit)
                                type_piece = "transfer sortant"
                            if pay.destination_journal_id.id == self.journal_id.id:
                                debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                                credit += int(0)
                                balance += (debit - credit)
                                type_piece = "transfer entrant"

                            type = "fournisseur"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name
                            journal_dest = pay.destination_journal_id.name

                        solde += int(balance)
                        if balance != 0:
                            beneficiare = ""
                            date_expense = pay.date.strftime('%d-%m-%Y')
                            expense = self.get_expense_payment(pay)
                            if expense:
                                beneficiare = expense.beneficiary
                                date_expense = expense.date.strftime('%d-%m-%Y')

                            if pay.expense_sheet_id:
                                beneficiare = pay.expense_sheet_id.beneficiary
                                # date_expense = pay.expense_sheet_id.date_expense.strftime('%d-%m-%Y')
                                date_expense = self.get_expense_sheet_date(pay.expense_sheet_id)

                            ref = pay.ref
                            # if ref and len(ref) > 150:
                            #     ref = ref[0:32]
                            ligne = {'partner': partner,
                                     'journal': pay.journal_id.name,
                                     'libelle': pay.name,
                                     'ref': ref,
                                     'type': type,
                                     'user': pay.create_uid.partner_id.name,
                                     'beneficiare':beneficiare,
                                     'type_piece': type_piece,
                                     'journal_src':journal_src,
                                     'journal_dest':journal_dest,
                                     'date': date_expense,
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde,
                                     'id':pay.id}
                            total_solde += solde
                            list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0

                #Paiement fournisseur
                for pay in paiements:

                    if pay.journal_id.id == self.journal_id.id or pay.destination_journal_id.id == self.journal_id.id:
                        if pay.payment_type in ['inbound']:
                            debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                            credit += int(0)
                            balance += (debit - credit)
                            type = "client"
                            type_piece = "entrée"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['outbound']:
                            debit += int(0)
                            credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                            balance += (debit - credit)
                            type = "fournisseur"
                            type_piece = "sortie"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name

                        if pay.payment_type in ['transfer']:
                            if pay.journal_id.id == self.journal_id.id:
                                debit += int(0)
                                credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                                balance += (debit - credit)
                                type_piece = "transfer sortant"
                            if pay.destination_journal_id.id == self.journal_id.id:
                                debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                                credit += int(0)
                                balance += (debit - credit)
                                type_piece = "transfer entrant"

                            type = "fournisseur"
                            partner = pay.partner_id.name
                            journal_src = pay.journal_id.name
                            journal_dest = pay.destination_journal_id.name

                        solde += int(balance)
                        if balance != 0:
                            beneficiare = ""
                            expense = self.get_expense_payment(pay)
                            if expense:
                                beneficiare = expense.beneficiary
                            if pay.expense_sheet_id:
                                beneficiare = pay.expense_sheet_id.beneficiary

                            ref = pay.ref
                            if ref and len(ref) > 150:
                                ref = ref[0:32]
                            ligne = {'partner': partner,
                                     'journal': pay.journal_id.name,
                                     'libelle': pay.name,
                                     'ref': ref,
                                     'type': type,
                                     'user': pay.create_uid.partner_id.name,
                                     'beneficiare':beneficiare,
                                     'type_piece': type_piece,
                                     'journal_src':journal_src,
                                     'journal_dest':journal_dest,
                                     'date': pay.date.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde,
                                     'id':pay.id}
                            total_solde += solde
                            list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0


                data_move_piece = self.get_move_payment_by_piece(j,self.journal_id,solde)
                if len(data_move_piece) != 0:
                    for dd in data_move_piece:
                        list.append(dd)
                        solde += dd.get('solde_get')
                        total_solde += dd.get('solde_get')

                #Update bs

                # if not self.agence_id and (self.date_start.strftime("%Y-%m-%d") == dte_deb_year or (self.date_start - timedelta(days=1)).strftime("%Y-%m-%d") == dte_deb_year):
                #     bs = self.env['caisse.solde.init.backup'].search([('journal_id','=',self.journal_id.id),
                #                                                       ('date','=',j)], order="id asc")
                #     for b in bs:
                #         b.write({'solde_courant': solde })


            list_all.append({'list': list,'caisse_name':caisse_name,'report_type':report_type,
                             'total_solde': int(solde),
                             })

        # self.data_report = self.list_to_data_json(list_all)
        return list_all


    def get_brouillard_de_caisse(self):
        list_day = []
        dte_deb_year = str(self.date_start.year) + "-01-01"
        if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
            list_day = self.get_list_day(self.date_start + timedelta(days=1), self.date_end)
        else:
            list_day = self.get_list_day(self.date_start, self.date_end)
        list = []
        list_all = []
        report_nouveau = []
        total_debit = 0
        total_credit = 0
        caisse_name = ""
        report_type = ""
        type_piece = ""
        type = ""
        solde_report = 0
        total_solde = 0
        solde = 0
        balance = 0
        credit = 0
        debit = 0
        if self.journal_id:
            report_type = "one"
            caisse_name = self.journal_id.name
            account_id = self.journal_id.default_debit_account_id.id
            solde = 0

            # Solde initial (dernier solde)
            dte_deb_year = str(self.date_start.year) + "-01-01"
            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                last_day = self.date_start + timedelta(days=0)
            else:
                last_day = self.date_start - timedelta(days=1)
            last_solde = 0

            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                self.date_start = self.date_start + timedelta(days=1)

            # if self.date_start.strftime("%Y-%m-%d") != dte_deb_year:
            back_solde = self.env['caisse.solde.init.backup'].search(
                [('date', '=', datetime.strptime(last_day.strftime("%Y-%m-%d"), "%Y-%m-%d")),
                 ('journal_id', '=', self.journal_id.id)])
            for back_s in back_solde:
                back_s.update_solde_caisse()
                ligne = {'partner': "",
                         'journal': "",
                         'libelle': 'Dernier Solde',
                         'ref': "",
                         "id":"",
                         'origin': "",
                         'user': "",
                         'user_expense': "",
                         'beneficiare': "",
                         'type': "",
                         'type_piece': "",
                         'date': back_s.date.strftime('%d-%m-%Y'),
                         'debit': 0,
                         'credit': 0,
                         'solde': int(back_s.solde_courant)}
                list.append(ligne)
                total_solde += int(back_s.solde)
                solde += int(back_s.solde_courant)
                break

            for j in list_day:

                move_line_report = self.env['account.move.line'].search(
                    [('company_id', '=', self.env.user.company_id.id),
                     ('account_id', 'in', [self.journal_id.default_debit_account_id.id]),
                     ('date', '>=', j), ('date', '<=', j),
                     ])  # ('journal_id', '=', caisse.id)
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
                        user_expense = ""
                        beneficiare = ""
                        libelle = m_line.name
                        id = ""
                        ref = m_line.move_id.name
                        if m_line.expense_id:
                            user_expense = m_line.expense_id.beneficiary
                            beneficiare = user_expense
                        else:
                            if m_line.payment_id:
                                user_expense = m_line.payment_id.create_uid.partner_id.name
                                id = m_line.payment_id.id
                                libelle = m_line.payment_id.name
                                ref = m_line.payment_id.ref
                            else:
                                user_expense = m_line.create_uid.partner_id.name
                        if balance != 0:
                            ligne = {'partner': partner,
                                     'journal': m_line.journal_id.name,
                                     'libelle': libelle,
                                     'ref': ref,
                                     'type': "",
                                     "id":id,
                                     'user': user_expense,
                                     'user_expense': user_expense,
                                     'beneficiare': beneficiare,
                                     'type_piece': type_piece,
                                     'date': m_line.date.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            total_solde += solde
                            total_debit += debit
                            total_credit += credit
                            list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0
            list_all.append({'list': list, 'caisse_name': caisse_name, 'report_type': report_type,
                             'total_solde': int(solde),
                             'total_debit': int(total_debit),
                             'total_credit': int(total_credit),
                             })
        return list_all


    def print_brouillard_de_caisse2(self):
        # self.get_brouillard_de_caisse()
        return self.env.ref('school.brouillard_caisse_report2').report_action(self.id)

    def print_brouillard_de_caisse(self):
        # self.get_brouillard_de_caisse()
        return self.env.ref('school.brouillard_caisse_report').report_action(self.id)

    def get_brouillard_de_caisse_bilan(self):
        data_journal = []
        if len(self.journal_ids) != 0:
            for journal in self.journal_ids:
                self.journal_id = journal
                dd = self.get_brouillard_de_caisse()[0]
                data_journal.append({'journal': journal.name,
                                     'total_solde': dd.get('total_solde'),
                                     'total_debit': dd.get('total_debit'),
                                     'total_credit': dd.get('total_credit'),
                                     'list':dd.get('list'),
                                     })
        else:
            raise ValidationError("Attention, vous devriez choisir au moins une caisse ")
        return data_journal

    def print_brouillard_de_caisse_bilan(self):
        return self.env.ref('school.brouillard_caisse_bilan_report').report_action(self.id)


    def set_ch_fr_eng(self,a):
        a = str(a)
        a = a.replace('é', 'e')
        a = a.replace('à', 'a')
        a = a.replace('è', 'e')
        a = a.replace('ù', 'u')
        a = a.replace('â', 'a')
        a = a.replace('ê', 'e')
        a = a.replace('î', 'i')
        a = a.replace('ô', 'o')
        a = a.replace('û', 'u')
        a = a.replace('ç', 'c')
        a = a.replace(';', ',')
        a = a.replace('°', 'o')
        return a

    def get_brouillard_de_caisse_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_brouillard_de_caisse()

        file_name = "brouillard_de_caisse_"+(self.journal_id.name or "")+"_"+self.date_start.strftime('%d-%m-%Y')+"_"+self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
            u'Date;Partenaire;User;Beneficiaire;libelle;ref;Nature;Debit;Credit;Solde'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get("list")
        for line in data_line_value:
            file_line =(
                str(self.set_ch_fr_eng(line['date'] or ""))+";"+
                str(self.set_ch_fr_eng(line['partner'] or ""))+";"+
                str(self.set_ch_fr_eng(line['user'] or ""))+";"+
                str(self.set_ch_fr_eng(line['beneficiare'] or ""))+";"+
                str(self.set_ch_fr_eng(line['libelle'] or ""))+";"+
                str(self.set_ch_fr_eng(line['ref'] or ""))+";"+
                str(self.set_ch_fr_eng(line['type_piece'] or ""))+";"+
                str(self.set_ch_fr_eng(line['debit'] or ""))+";"+
                str(self.set_ch_fr_eng(line['credit'] or ""))+";"+
                str(self.set_ch_fr_eng(line['solde'] or ""))+"\n"

            )
            full_doc.write(file_line)

        # ADD TOTAL LINE SECTION
        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total_solde') or "") + "\n"
        )
        full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'brouillard caisse',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }


    def get_grand_livre_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_grand_livre_tiers()
        data = self.report_data_json_to_list()

        file_name = "grand_livre_" + self.date_start.strftime(
            '%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Partenaire;Solde Init;Debit;Credit;Solde' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data[0].get("list")
        for line in data_line_value:
            file_line = (
                    str(self.set_ch_fr_eng(line['partner'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['solde_report'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['debit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['credit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['solde'] or "")) + "\n"

            )
            full_doc.write(file_line)

        # ADD TOTAL LINE SECTION
        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total_solde') or "") + "\n"
        )
        full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'grand livre',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def get_livre_tiers_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_livre_des_tiers()
        data = self.report_data_json_to_list()

        file_name = "livre_des_tiers" + self.date_start.strftime(
            '%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Date;libelle;Ref;Client;Nature;Debit;Credit;Solde' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data[0].get("list")
        for line in data_line_value:
            file_line = (
                    str(self.set_ch_fr_eng(line['date'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['libelle'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['type_piece'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['debit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['credit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['solde'] or "")) + "\n"
            )
            full_doc.write(file_line)

        # ADD TOTAL LINE SECTION
        file_line = (
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(data[0].get('total_solde') or "") + "\n"
        )

        full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'livre des tiers',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }
