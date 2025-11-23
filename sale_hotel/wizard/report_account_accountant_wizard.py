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

    @api.model
    def _default_partner_type(self):
        context = dict(self._context or {})
        partner_type = context.get('partner_type', False)
        return partner_type

    def _default_journal(self):
        if self.env.user.branch_id.id == 1:
            return 36
        if self.env.user.branch_id.id == 2:
            return 38
        return False

    name = fields.Char(string=_("Nom"), default="Report account accountant", help="")
    date_start = fields.Date(string=_("Date début"), default=_default_date_start)
    date_end = fields.Date(string=_("Date fin"), default=date.today())
    journal_id = fields.Many2one("account.journal", default=_default_journal, string=_("Journal/Caisse"), help="")
    journal_ids = fields.Many2many("account.journal", string=_("Liste Caisse"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"))
    employee_id = fields.Many2one("hr.employee", compute="_compute_employee_id", store=True, string=_("Employee"))
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                     help="")#default=lambda self: self.env.user.work_place_id,
    partner_type = fields.Selection([('client', 'Client'),
                                     ('fournisseur', 'Fournisseur'),
                                     ('employee', 'Employee'),
                                     ], default=_default_partner_type, string=_("Type Partenaire"),
                                    help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, )

    agence_id = fields.Many2one("res.branch", string=_("Agence"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    data_report = fields.Char()

    account_crediteur_id = fields.Many2one("account.account", default=34, string=_("Compte Crediteur"))
    account_debiteur_id = fields.Many2one("account.account", default = 34, string=_("Compte Débiteur"))

    def get_partner_name(self):
        if self.partner_id:
            return self.partner_id.name
        return ""

    def get_periode(self):
        if self.date_start and self.date_end:
            return self.date_start.strftime('%d-%m-%Y')+" - "+self.date_end.strftime('%d-%m-%Y')
        return ""




    @api.depends("partner_type", "date_start", "date_end","partner_id")
    def _compute_employee_id(self):
        for rec in self:
            employee = self.env['hr.employee'].search([('address_id','=',rec.partner_id.id)])
            for emp in employee:
                rec.employee_id = emp.id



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
        fin = dat_fin
        jour = dat_deb
        list = []
        while (jour <= fin):
            j = self.str2charNumber(jour.year) + '-' + self.str2charNumber(jour.month) + '-' + self.str2charNumber(jour.day)
            list.append(j)
            jour = jour + timedelta(days=1) #.strftime('%Y-%m-%d')
        return list



    #Retourne le solde initial ou le report à nouveau
    def get_report_nouveau(self,partner,agence,work_place):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0
        dte_next = str(self.date_start.year)+"-12-31"
        dte_next = parser.parse(dte_next)
        dte = str(self.date_start.year)+"-01-01"
        dte = parser.parse(dte)

        if self.date_start.month == 1 and self.date_start.day == 1:

            move_line = self.env['account.move.line'].search([('account_id','in',[34]),('date','>=',dte),('date','<=',dte_next)])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id) #search([('agence_id','=',partner.agence_id.id),('id','=',m_line.move_id.id)])
                if agence:
                    moves = self.env['account.move'].search([('agence_id','=',agence.id),('id','=',m_line.move_id.id)])

                if work_place:
                    moves = self.env['account.move'].search([('work_place_id','=',work_place.id),('id','=',m_line.move_id.id)])

                for move in moves:
                    if move.state not in ['cancel','draft'] and move.date >= self.date_start:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.env.user.company_id.id),
                                                                                 ('partner_id', '=', partner.id)])
                        for line in move_line_report:
                            debit += int(line.debit)
                            credit += int(line.credit)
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

                # if test_in:
                #     break

        return list

    def get_report_nouveau_separed(self,partner,agence,work_place):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0

        account_report_list = [34]
        if self.partner_type == "client":
            account_report_list = [34]
        if self.partner_type == "fournisseur":
            account_report_list = [3279]

        if self.date_start.month == 1 and self.date_start.day == 1:

            move_line = self.env['account.move.line'].search([('account_id','in',account_report_list)])
            for m_line in move_line:

                moves = self.env['account.move'].browse(m_line.move_id.id) #search([('agence_id','=',partner.agence_id.id),('id','=',m_line.move_id.id)])
                if agence:
                    moves = self.env['account.move'].search([('agence_id','=',agence.id),('id','=',m_line.move_id.id)])
                if work_place:
                    moves = self.env['account.move'].search([('work_place_id','=',work_place.id),('id','=',m_line.move_id.id)])

                for move in moves:
                    if move.state not in ['cancel','draft'] and move.date >= self.date_start:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.env.user.company_id.id),
                                                                                 ('partner_id', '=', partner.id)])
                        for line in move_line_report:
                            debit += int(line.debit)
                            credit += int(line.credit)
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

        if self.date_start.month == 1 and self.date_start.day == 1:
            move_line = self.env['account.move.line'].search([('account_id', 'in', [34,3279])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)
                for move in moves:
                    if  move.date >= self.date_start:
                        move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                                 ('company_id', '=',self.env.user.company_id.id),
                                                                                 ('account_id', 'in', [caisse.default_debit_account_id.id]),
                                                                                 ]) #('journal_id', '=', caisse.id)
                        for line in move_line_report:
                            debit += int(line.debit)
                            credit += int(line.credit)
                            balance += (debit - credit)
                            move = line.move_id
                            test_in = True

                        if balance != 0:
                            solde = int(balance)
                            ligne = {'partner': "",
                                     'journal': move.name,
                                     'libelle': 'Report à nouveau',
                                     'ref': move.ref,
                                     'origin': move.invoice_origin,
                                     'type': "",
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

    def get_payment_ref(self, payment):
        chn = ""
        for invoice in payment.reconciled_invoice_ids:
            sale = self.env['sale.order'].search([('name','=',invoice.invoice_origin)])
            purchase = self.env['purchase.order'].search([('name','=',invoice.invoice_origin)])
            for s in sale:
                chn = chn + s.name + "-"
            for p in purchase:
                chn = chn + p.name + "-"
            return chn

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
            if self.partner_id.is_employee and self.env.ref("myrapayroll.group_manager").id not in self.env.user.groups_id.ids:
                raise UserError(_("Vous devriez avoir un accès GRH Manager pour pouvoir consulter ce grand livre !!"))
            partner_type = "one"
            partner_name = self.partner_id.name
            report_nouveau = self.get_report_nouveau(self.partner_id,self.agence_id,self.work_place_id)

            if len(report_nouveau) != 0:
                list.append(report_nouveau[0])
                total_solde += report_nouveau[0].get('solde')
                solde += report_nouveau[0].get('solde')
                solde_report = report_nouveau[0].get('solde')

            #Salaires
            payslips = self.env['hr.payslip'].sudo().search( [('date_from', '>=', self.date_start), ('date_from', '<=', self.date_end),
                                                       ('company_id', '=', self.env.user.company_id.id),
                                                       ('employee_id', '=', self.employee_id.id),
                                                       ('state', 'in', ['done','verify'])], order="date_from asc")
            if self.agence_id:
                payslips = self.env['hr.payslip'].sudo().search( [('date_from', '>=', self.date_start), ('date_from', '<=', self.date_end),
                                                           ('company_id', '=', self.env.user.company_id.id),
                                                           ('employee_id', '=', self.employee_id.id),
                                                           ('agence_id', '=', self.agence_id.id),
                                                           ('state', 'in', ['done','verify'])], order="date_from asc")
            # somme_loan_emp = 0
            # somme_accompte = 0
            # date_pret = ""
            # ref_loan = ""
            # date_accompte = ""
            # ref_accompte = ""
            # loan_hr = self.env["hr.bankloan.repayment.line"].search([('employee_id','=',self.employee_id.id),
            #                                                          ('test_compute','=',False)])
            # accompte_hr = self.env["hr.down.payment"].search([('employee_id', '=', self.employee_id.id),
            #                                                          ('test_compute', '=', False),('state','in',['done','post'])])
            # for hl in loan_hr:
            #     if hl.hr_bank_loan_id.state in ['open','post','done']:
            #         somme_loan_emp += hl.amount_month
            #         date_pret += hl.hr_bank_loan_id.date_loan.strftime('%d-%m-%Y')+"/"
            #         ref_loan += hl.hr_bank_loan_id.name+"/"
            # for hd in accompte_hr:
            #     somme_accompte += hd.amount
            #     date_accompte += hd.date_from.strftime('%d-%m-%Y')+"/"
            #     ref_accompte += hd.name+"/"

            for payslip in payslips:
                for line in payslip.line_ids:
                    # if line.category_id.id == self.env.ref('myrapayroll.T_BRUT_GLO').id:
                    if line.category_id.id == self.env.ref('myrapayroll.T_BASE').id:
                        credit += int(line.total)
                        debit += 0
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"
                        if balance != 0:
                            ligne = {'partner': self.partner_id.name,
                                     'journal': payslip.journal_id.name,
                                     'libelle': line.name,
                                     'ref': payslip.number,
                                     'agence': payslip.agence_id.name,
                                     'origin': payslip.payslip_run_id.name,
                                     'type': type,
                                     'type_piece': type_piece,
                                     'date': payslip.date_from.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            total_solde += solde
                            list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0

                    if line.category_id.id == self.env.ref('myrapayroll.DED_S').id or line.code in ['SANCT','SANCT1','SANCT2','SANCT3','SANCT4','SANCT5','ABSCENJ']:#Retenus sur salaire (sanction)
                        # if not payslip.is_paid:
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"
                        if balance != 0:
                            ligne = {'partner': self.partner_id.name,
                                     'journal': payslip.journal_id.name,
                                     'libelle': line.salary_rule_id.name,
                                     'ref': payslip.number,
                                     'agence': payslip.agence_id.name,
                                     'origin': payslip.payslip_run_id.name,
                                     'type': type,
                                     'type_piece': type_piece,
                                     'date': payslip.date_from.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            total_solde += solde
                            list.append(ligne)


                    if line.category_id.id == self.env.ref('myrapayroll.RETENUES').id:#Retenus sur salaire (cot, impot)
                        # if not payslip.is_paid:
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"
                        if balance != 0:
                            ligne = {'partner': self.partner_id.name,
                                     'journal': payslip.journal_id.name,
                                     'libelle': line.salary_rule_id.name,
                                     'ref': payslip.number,
                                     'agence': payslip.agence_id.name,
                                     'origin': payslip.payslip_run_id.name,
                                     'type': type,
                                     'type_piece': type_piece,
                                     'date': payslip.date_from.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            total_solde += solde
                            list.append(ligne)

                    if line.category_id.id == self.env.ref('myrapayroll.ACPTE').id:  # Deduction sur salaire (pret, accompte)
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"
                        if balance != 0:
                            ligne = {'partner': self.partner_id.name,
                                     'journal': payslip.journal_id.name,
                                     'libelle': line.name,
                                     'ref': payslip.number,
                                     'agence': payslip.agence_id.name,
                                     'origin': payslip.payslip_run_id.name,
                                     'type': type,
                                     'type_piece': type_piece,
                                     'date': payslip.date_from.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde}
                            total_solde += solde
                            list.append(ligne)



                    if line.category_id.id == self.env.ref('myrapayroll.PRET').id:  # Deduction sur salaire (pret, accompte)
                        if not payslip.is_paid:
                            credit += 0
                            debit += int(line.total)
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"
                            if balance != 0:
                                ligne = {'partner': self.partner_id.name,
                                         'journal': payslip.journal_id.name,
                                         'libelle': line.name,
                                         'ref': payslip.number,
                                         'agence': payslip.agence_id.name,
                                         'origin': payslip.payslip_run_id.name,
                                         'type': type,
                                         'type_piece': type_piece,
                                         'date': payslip.date_from.strftime('%d-%m-%Y'),
                                         'debit': debit,
                                         'credit': credit,
                                         'solde': solde}
                                total_solde += solde
                                list.append(ligne)

                        if payslip.is_paid:
                            credit += 0
                            debit += int(line.total)
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"
                            if balance != 0:
                                ligne = {'partner': self.partner_id.name,
                                         'journal': payslip.journal_id.name,
                                         'libelle': line.name,
                                         'ref': payslip.number,
                                         'agence': payslip.agence_id.name,
                                         'origin': payslip.payslip_run_id.name,
                                         'type': type,
                                         'type_piece': type_piece,
                                         'date': payslip.date_from.strftime('%d-%m-%Y'),
                                         'debit': debit,
                                         'credit': credit,
                                         'solde': solde}
                                total_solde += solde
                                list.append(ligne)

                            debit = 0
                            credit = 0
                            balance = 0

                            credit += int(line.total)
                            debit += 0
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"
                            if balance != 0:
                                ligne = {'partner': self.partner_id.name,
                                         'journal': payslip.journal_id.name,
                                         'libelle': line.name,
                                         'ref': payslip.number,
                                         'agence': payslip.agence_id.name,
                                         'origin': payslip.payslip_run_id.name,
                                         'type': type,
                                         'type_piece': type_piece,
                                         'date': payslip.date_from.strftime('%d-%m-%Y'),
                                         'debit': debit,
                                         'credit': credit,
                                         'solde': solde}
                                total_solde += solde
                                list.append(ligne)


                        debit = 0
                        credit = 0
                        balance = 0

                    if line.category_id.id == self.env.ref('hr_payroll.NET').id:
                        # credit += payslip.get_net_a_payer()
                        if  payslip.is_paid:
                            credit += 0
                            debit += int(payslip.get_net_a_payer())
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"
                            if balance != 0:
                                ligne = {'partner': self.partner_id.name,
                                         'journal': payslip.journal_id.name,
                                         'libelle': line.name,
                                         'ref': payslip.number,
                                         'agence': payslip.agence_id.name,
                                         'origin': payslip.payslip_run_id.name,
                                         'type': type,
                                         'type_piece': type_piece,
                                         'date': payslip.date_from.strftime('%d-%m-%Y'),
                                         'debit': debit,
                                         'credit': credit,
                                         'solde': solde}
                                total_solde += solde
                                list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0

                    debit = 0
                    credit = 0
                    balance = 0


            #gest accompte et pret
            # if somme_accompte != 0:
            #     credit += int(somme_accompte)
            #     debit += 0
            #     balance += (debit - credit)
            #     solde += int(balance)
            #     type = "fournisseur"
            #     type_piece = "paie"
            #     if balance != 0:
            #         ligne = {'partner': self.partner_id.name,
            #                  'journal': "",
            #                  'libelle': "Accompte En Cours",
            #                  'ref': ref_accompte,
            #                  'agence': "",
            #                  'origin': "ACCOMPTE EMPLOYEE",
            #                  'type': type,
            #                  'type_piece': type_piece,
            #                  'date': date_accompte,
            #                  'debit': debit,
            #                  'credit': credit,
            #                  'solde': solde}
            #         total_solde += solde
            #         list.append(ligne)
            #
            #     debit = 0
            #     credit = 0
            #     balance = 0

            # # gest accompte et pret
            # if somme_loan_emp != 0:
            #     credit += int(somme_loan_emp)
            #     debit += 0
            #     balance += (debit - credit)
            #     solde += int(balance)
            #     type = "fournisseur"
            #     type_piece = "paie"
            #     if balance != 0:
            #         ligne = {'partner': self.partner_id.name,
            #                  'journal': "",
            #                  'libelle': "Pret En Cours",
            #                  'ref': ref_loan,
            #                  'agence': "",
            #                  'origin': "PRET EMPLOYEE",
            #                  'type': type,
            #                  'type_piece': type_piece,
            #                  'date': date_pret,
            #                  'debit': debit,
            #                  'credit': credit,
            #                  'solde': solde}
            #         total_solde += solde
            #         list.append(ligne)
            #
            #     debit = 0
            #     credit = 0
            #     balance = 0

            for j in list_day:
                type = ""
                type_piece = ""

                #Paiement
                paiements = self.env['account.payment'].search([('payment_date', '>=', j),
                                                                ('payment_date', '<=', j),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted','sent','reconciled'])])
                if self.agence_id:
                    paiements = self.env['account.payment'].search(
                        [('payment_date', '>=', j), ('payment_date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id),
                         ('partner_id', '=', self.partner_id.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),
                         ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    paiements = self.env['account.payment'].search(
                        [('payment_date', '>=', j), ('payment_date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id),
                         ('partner_id', '=', self.partner_id.id),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),
                         ('work_place_id','=',self.work_place_id.id)])

                # _logger.info("PYMENT........"+str(paiements))

                for pay in paiements:
                    if pay.payment_type in ['inbound']:
                        debit += int(0)
                        credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False))#int(pay.amount)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "entrée"

                    if pay.payment_type in ['outbound'] :
                        # and pay.communication and 'SLIP' not in pay.communication and 'Acompte' not in pay.communication
                        debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False))#int(pay.amount)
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
                                 'ref': self.get_payment_ref(pay),
                                 'agence': pay.agence_id.name,
                                 'origin': pay.communication,
                                 'type': type,
                                 'type_piece': type_piece,
                                 'date': pay.payment_date.strftime('%d-%m-%Y'),
                                 'debit': debit,
                                 'credit': credit,
                                 'solde': solde}
                        total_solde += solde
                        list.append(ligne)

                    debit = 0
                    credit = 0
                    balance = 0

                #Ventes/Factures
                invoices = self.env['account.move'].search( [('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                             ('company_id', '=', self.env.user.company_id.id),
                                                             ('partner_id', '=', self.partner_id.id),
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
                                                                ('work_place_id','=',self.work_place_id.id)])


                for move in invoices:
                    if move.type in ['out_invoice']:
                        debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False))#int(move.amount_total)
                        credit += int(0)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "normal"

                    else:
                        if move.type in ['out_refund']:
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False))#int(move.amount_total)
                            balance += (debit - credit)
                            type_piece = "retour"
                            type = "client"
                        else:
                            if move.type in ['in_invoice']:
                                type = "fournisseur"
                                type_piece = "normal"
                                debit += int(0)
                                credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False))# int(move.amount_total)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                            else:
                                if move.type in ['in_refund']:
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
                                 'agence': move.agence_id.name,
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



            list_all.append({'list': list,
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'total_solde': int(solde),
                         })

        self.data_report = self.list_to_data_json(list_all)
        return {}


    def get_livre_des_tiers_separed(self):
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
        type_move = ['out_invoice', 'out_refund','in_invoice', 'in_refund']
        type_payment = ['inbound','outbound']

        if self.partner_type == "client":
            type_move = ['out_invoice','out_refund']
            type_payment = ['inbound']

        if self.partner_type == "fournisseur":
            type_move = ['in_invoice', 'in_refund']
            type_payment = ['outbound']

        if self.partner_id:
            partner_type = "one"
            partner_name = self.partner_id.name
            report_nouveau = self.get_report_nouveau_separed(self.partner_id,self.agence_id,self.work_place_id)

            if len(report_nouveau) != 0:
                list.append(report_nouveau[0])
                total_solde += report_nouveau[0].get('solde')
                solde += report_nouveau[0].get('solde')
                solde_report = report_nouveau[0].get('solde')
            for j in list_day:
                type = ""
                type_piece = ""
                invoices = self.env['account.move'].search( [('invoice_date', '>=', j), ('invoice_date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),('type', 'in', type_move),
                                                             ('partner_id', '=', self.partner_id.id),
                     ('state', 'in', ['posted'])])

                if self.agence_id:
                    invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted']),
                                                                ('type', 'in', type_move),
                                                                ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted']),
                                                                ('type', 'in', type_move),
                                                                ('work_place_id','=',self.work_place_id.id)])


                for move in invoices:
                    if move.type in ['out_invoice']:
                        debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                        credit += int(0)
                        balance += (debit - credit)
                        type = "client"
                        type_piece = "normal"

                    else:
                        if move.type in ['out_refund']:
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                            balance += (debit - credit)
                            type_piece = "retour"
                            type = "client"
                        else:
                            if move.type in ['in_invoice']:
                                type = "fournisseur"
                                type_piece = "normal"
                                debit += int(0)
                                credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                            else:
                                if move.type in ['in_refund']:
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
                                 'agence': move.agence_id.name,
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
                paiements = self.env['account.payment'].search([('payment_date', '>=', j),
                                                                ('payment_date', '<=', j),
                                                                ('payment_type', 'in', type_payment),
                                                                ('company_id', '=', self.env.user.company_id.id),
                                                                ('partner_id', '=', self.partner_id.id),
                                                                ('state', 'in', ['posted','sent','reconciled'])])
                if self.agence_id:
                    paiements = self.env['account.payment'].search(
                        [('payment_date', '>=', j), ('payment_date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id),
                         ('partner_id', '=', self.partner_id.id),('payment_type','in',type_payment),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),
                         ('agence_id', '=', self.agence_id.id)])

                if self.work_place_id:
                    paiements = self.env['account.payment'].search(
                        [('payment_date', '>=', j), ('payment_date', '<=', j),
                          ('company_id', '=', self.env.user.company_id.id),
                         ('partner_id', '=', self.partner_id.id),('payment_type','in',type_payment),
                          ('state', 'in', ['posted', 'sent', 'reconciled']),
                         ('work_place_id','=',self.work_place_id.id)])

                # _logger.info("PYMENT........"+str(paiements))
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
                    if balance != 0:
                        ligne = {'partner': self.partner_id.name,
                                 'journal': pay.journal_id.name,
                                 'libelle': pay.name,
                                 'ref': pay.communication,
                                 'agence': pay.agence_id.name,
                                 'origin': pay.communication,
                                 'type': type,
                                 'type_piece': type_piece,
                                 'date': pay.payment_date.strftime('%d-%m-%Y'),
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

        self.data_report = self.list_to_data_json(list_all)

        return {}


    def print_livre_des_tiers(self):
        if not self.partner_id or len(self.partner_id) == 0:
            raise UserWarning(_("Veuillez renseigné un partenaire tiers !!!"))

        self.get_livre_des_tiers()
        return self.env.ref('sale_hotel.livre_tiers_report').report_action(self.id)

    def print_livre_des_tiers_separed(self):
        if not self.partner_id or len(self.partner_id) == 0:
            raise UserWarning(_("Veuillez renseigné un partenaire tiers !!!"))

        self.get_livre_des_tiers_separed()
        return self.env.ref('sale_hotel.livre_tiers_report').report_action(self.id)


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

        #Client
        if self.partner_type == "client":
            partners = self.env['res.partner'].search([('customer', '=', True)], order="name asc")

        #Fournisseur
        if self.partner_type == "fournisseur":
            partners = self.env['res.partner'].search([('supplier', '=', True)], order="name asc")


        if self.partner_type == "employee":
            partners = self.env['res.partner'].search([('is_employee', '=', True)], order="name asc")

        test_in = False
        for p in partners:

            debit = 0
            credit = 0
            balance = 0
            solde = 0
            solde_report = 0
            report_nouveau = self.get_report_nouveau(p,self.agence_id,self.work_place_id)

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


            if self.agence_id:
                invoices = self.env['account.move'].search(
                    [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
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
                     ('work_place_id', '=', self.work_place_id.id)])#('agence_id', '=', self.agence_id.id),


            for move in invoices:

                if move.type in ['out_invoice']:
                    type = "client"
                    type_piece = "normal"
                    debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                    credit += int(0)
                    balance += (debit - credit)
                    test_in = True
                else:
                    if move.type in ['out_refund']:
                        type_piece = "retour"
                        type = "client"
                        debit += int(0)
                        credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                        balance += (debit - credit)
                        test_in = True
                    else:
                        if move.type in ['in_invoice']:
                            type = "fournisseur"
                            type_piece = "normal"
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                            # balance += (credit - debit)
                            balance += (debit - credit)
                            test_in = True
                        else:
                            if move.type in ['in_refund']:
                                type_piece = "retour"
                                type = "fournisseur"
                                debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                credit += int(0)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                                test_in = True

            # Paiements
            paiements = self.env['account.payment'].search(
                [('payment_date', '>=', self.date_start),
                 ('payment_date', '<=', self.date_end),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('partner_id', '=', p.id),
                 ('state', 'in', ['posted', 'sent', 'reconciled'])])
            if self.agence_id:
                paiements = self.env['account.payment'].search(
                    [('payment_date', '>=', self.date_start),
                     ('payment_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled']),
                     ('agence_id', '=', self.agence_id.id)])

            if self.work_place_id:
                paiements = self.env['account.payment'].search(
                    [('payment_date', '>=', self.date_start),
                     ('payment_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled']),
                     ('work_place_id', '=', self.work_place_id.id)]) #('agence_id', '=', self.agence_id.id),

            for pay in paiements:
                if pay.payment_type in ['inbound']:
                    debit += int(0)
                    credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    balance += (debit - credit)
                    type = "client"
                    type_piece = "entrée"
                    test_in = True
                if pay.payment_type in ['outbound'] :
                    # and pay.communication and 'SLIP' not in pay.communication and 'Acompte' not in pay.communication
                    debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    credit += int(0)
                    # balance += (credit - debit)
                    balance += (debit - credit)
                    type = "fournisseur"
                    type_piece = "sortie"
                    test_in = True


            #Salaires
            employee = False
            employees = self.env['hr.employee'].search([('address_id','=',p.id),('active','=',True)])
            for emp in employees:
                employee = emp.id

            if not self.agence_id:
                payslips = self.env['hr.payslip'].sudo().search( [('date_from', '>=', self.date_start), ('date_from', '<=', self.date_end),
                                                       ('company_id', '=', self.env.user.company_id.id),
                                                       ('employee_id', '=', employee),
                                                       ('state', 'in', ['done','verify'])], order="date_from asc")
            if self.agence_id:
                payslips = self.env['hr.payslip'].sudo().search( [('date_from', '>=', self.date_start), ('date_from', '<=', self.date_end),
                                                           ('company_id', '=', self.env.user.company_id.id),
                                                           ('employee_id', '=', employee),
                                                           ('agence_id', '=', self.agence_id.id),
                                                           ('state', 'in', ['done','verify'])], order="date_from asc")


            for payslip in payslips:
                for line in payslip.line_ids:
                    # if line.category_id.id == self.env.ref('myrapayroll.T_BRUT_GLO').id:
                    if line.category_id.id == self.env.ref('myrapayroll.T_BASE').id:
                        # if not payslip.is_paid:
                        credit += int(line.total)
                        debit += 0
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"

                    if line.category_id.id == self.env.ref('myrapayroll.DED_S').id or line.code in ['SANCT', 'SANCT1',
                                                                                                    'SANCT2', 'SANCT3',
                                                                                                    'SANCT4', 'SANCT5',
                                                                                                    'ABSCENJ']:  # Retenus sur salaire (sanction):#Retenus sur salaire (cot, impot)
                        # if not payslip.is_paid:
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"

                    if line.category_id.id == self.env.ref('myrapayroll.RETENUES').id:#Retenus sur salaire (cot, impot)
                        # if not payslip.is_paid:
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"

                    if line.category_id.id == self.env.ref('myrapayroll.ACPTE').id:  # Deduction sur salaire (pret, accompte)
                        # if not payslip.is_paid:
                        credit += 0
                        debit += int(line.total)
                        balance += (debit - credit)
                        solde += int(balance)
                        type = "fournisseur"
                        type_piece = "paie"


                    if  line.category_id.id == self.env.ref('myrapayroll.PRET').id:  # Deduction sur salaire (pret, accompte)
                        if not payslip.is_paid:
                            credit += 0
                            debit += int(line.total)
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"

                        if payslip.is_paid:
                            credit += 0
                            debit += int(line.total)
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"

                            # debit = 0
                            # credit = 0
                            # balance = 0

                            credit += int(line.total)
                            debit += 0
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"


                    if line.category_id.id == self.env.ref('hr_payroll.NET').id:# salaire net
                        if payslip.is_paid:
                            credit += 0
                            debit += int(line.total)
                            balance += (debit - credit)
                            solde += int(balance)
                            type = "fournisseur"
                            type_piece = "paie"



            solde = debit - credit + solde_report
            # solde = balance + solde_report
            total_solde += solde
            solde_debit = 0
            solde_credit = 0
            if solde < 0:
                solde_debit = 0
                solde_credit = -1 * solde
            else:
                solde_debit = solde
                solde_credit = 0



            if solde != 0:
                list.append({'bloc_partner': bloc_partner,
                             'debit':debit,'credit':credit,
                             'solde_report':solde_report,
                             'solde_debit': solde_debit,
                             'solde_credit': solde_credit,
                             'solde': solde,
                             'partner': p.name,
                             'partner_id':p.id})
                solde = 0
                debit = 0
                credit = 0
                balance = 0
                test_in = False

            bloc_partner = []

        list_all.append({'list': list,
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'total_solde': int(total_solde),
                         })
        self.data_report = self.list_to_data_json(list_all)
        return {}


    def get_grand_livre_tiers_separed(self):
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

        type_move = ['out_invoice', 'out_refund', 'in_invoice', 'in_refund']
        type_payment = ['inbound', 'outbound']

        #Client
        if self.partner_type == "client":
            partners = self.env['res.partner'].search([('customer', '=', True)], order="name asc")
            type_move = ['out_invoice', 'out_refund']
            type_payment = ['inbound']

        #Fournisseur
        if self.partner_type == "fournisseur":
            partners = self.env['res.partner'].search([('supplier', '=', True)], order="name asc")
            type_move = ['in_invoice', 'in_refund']
            type_payment = ['outbound']


        if self.partner_type == "employee":
            partners = self.env['res.partner'].search([('is_employee', '=', True)], order="name asc")

        test_in = False
        for p in partners:

            debit = 0
            credit = 0
            balance = 0
            solde = 0
            solde_report = 0
            report_nouveau = self.get_report_nouveau_separed(p,self.agence_id,self.work_place_id)

            if len(report_nouveau) != 0:
                bloc_partner.append(report_nouveau[0])
                solde = report_nouveau[0].get('solde')
                total_solde += report_nouveau[0].get('solde')
                solde_report = solde
            # Invoices
            invoices = self.env['account.move'].search(
                [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('partner_id', '=', p.id),('type','in',type_move),
                 ('state', 'in', ['posted'])])


            if self.agence_id:
                invoices = self.env['account.move'].search(
                    [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('state', 'in', ['posted']),
                     ('type', 'in', type_move),
                     ('agence_id', '=', self.agence_id.id)])

            if self.work_place_id:
                invoices = self.env['account.move'].search(
                    [('invoice_date', '>=', self.date_start), ('invoice_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('state', 'in', ['posted']),
                     ('type', 'in', type_move),
                     ('work_place_id', '=', self.work_place_id.id)])#('agence_id', '=', self.agence_id.id),


            for move in invoices:

                if move.type in ['out_invoice']:
                    type = "client"
                    type_piece = "normal"
                    debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                    credit += int(0)
                    balance += (debit - credit)
                    test_in = True
                else:
                    if move.type in ['out_refund']:
                        type_piece = "retour"
                        type = "client"
                        debit += int(0)
                        credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                        balance += (debit - credit)
                        test_in = True
                    else:
                        if move.type in ['in_invoice']:
                            type = "fournisseur"
                            type_piece = "normal"
                            debit += int(0)
                            credit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                            # balance += (credit - debit)
                            balance += (debit - credit)
                            test_in = True
                        else:
                            if move.type in ['in_refund']:
                                type_piece = "retour"
                                type = "fournisseur"
                                debit += int(move.currency_id._convert(move.amount_total,move.company_id.currency_id,move.company_id,self.date_start,False)) #int(move.amount_total)
                                credit += int(0)
                                # balance += (credit - debit)
                                balance += (debit - credit)
                                test_in = True



            # Paiements
            paiements = self.env['account.payment'].search(
                [('payment_date', '>=', self.date_start),
                 ('payment_date', '<=', self.date_end),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('partner_id', '=', p.id),
                 ('payment_type', 'in', type_payment),
                 ('state', 'in', ['posted', 'sent', 'reconciled'])])
            if self.agence_id:
                paiements = self.env['account.payment'].search(
                    [('payment_date', '>=', self.date_start),
                     ('payment_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('payment_type', 'in', type_payment),
                     ('state', 'in', ['posted', 'sent', 'reconciled']),
                     ('agence_id', '=', self.agence_id.id)])

            if self.work_place_id:
                paiements = self.env['account.payment'].search(
                    [('payment_date', '>=', self.date_start),
                     ('payment_date', '<=', self.date_end),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('partner_id', '=', p.id),
                     ('payment_type','in',type_payment),
                     ('state', 'in', ['posted', 'sent', 'reconciled']),
                     ('work_place_id', '=', self.work_place_id.id)]) #('agence_id', '=', self.agence_id.id),

            for pay in paiements:

                if pay.payment_type in ['inbound']:
                    debit += int(0)
                    credit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    balance += (debit - credit)
                    type = "client"
                    type_piece = "entrée"
                    test_in = True
                if pay.payment_type in ['outbound']:
                    debit += int(pay.currency_id._convert(pay.amount,pay.company_id.currency_id,pay.company_id,self.date_start,False)) #int(pay.amount)
                    credit += int(0)
                    # balance += (credit - debit)
                    balance += (debit - credit)
                    type = "fournisseur"
                    type_piece = "sortie"
                    test_in = True



            solde = debit - credit + solde_report
            total_solde += solde
            solde_debit = 0
            solde_credit = 0
            if solde < 0:
                solde_debit = 0
                solde_credit = -1 * solde
            else:
                solde_debit = solde
                solde_credit = 0

            if solde != 0:
                list.append({'bloc_partner': bloc_partner,
                             'debit':debit,'credit':credit,
                             'solde_report':solde_report,
                             'solde_debit': solde_debit,
                             'solde_credit': solde_credit,
                             'solde': solde,
                             'partner': p.name})
                solde = 0
                debit = 0
                credit = 0
                balance = 0
                test_in = False

            bloc_partner = []

        list_all.append({'list': list,
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'total_solde': int(total_solde),
                         })
        self.data_report = self.list_to_data_json(list_all)
        return {}



    def print_grand_livre_des_tiers_client(self):
        self.get_grand_livre_tiers()
        return self.env.ref('sale_hotel.grand_livre_tiers_report').report_action(self.id)

    def print_grand_livre_des_tiers_client_separed(self):
        self.get_grand_livre_tiers_separed()
        return self.env.ref('sale_hotel.grand_livre_tiers_report').report_action(self.id)

    def print_grand_livre_des_tiers_fournisseur(self):
        self.get_grand_livre_tiers()
        return self.env.ref('sale_hotel.grand_livre_tiers_report').report_action(self.id)


    def print_grand_livre_des_tiers_fournisseur_separed(self):
        self.get_grand_livre_tiers_separed()
        return self.env.ref('sale_hotel.grand_livre_tiers_report').report_action(self.id)



    def get_brouillard_de_caisse_old(self):
        list_day = []
        dte_deb_year = str(self.date_start.year) + "-01-01"
        if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
            list_day = self.get_list_day(self.date_start + timedelta(days=1), self.date_end)
        else:
            list_day = self.get_list_day(self.date_start, self.date_end)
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
            back_solde = self.env['caisse.solde.init.backup'].sudo().search(
                [('date', '=', last_day.strftime("%Y-%m-%d")),
                 ('journal_id', '=', self.journal_id.id)])

            for back_s in back_solde:
                back_s.update_solde_caisse()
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

            for j in list_day:
                type = ""
                type_piece = ""
                paiements = self.env['account.payment'].sudo().search(
                    [('payment_date', '>=', j), ('payment_date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['posted', 'sent', 'reconciled'])], order="payment_date asc")
                if self.agence_id:
                    paiements = self.env['account.payment'].sudo().search(
                        [('payment_date', '>=', j), ('payment_date', '<=', j),
                         ('company_id', '=', self.env.user.company_id.id),
                         ('state', 'in', ['posted', 'sent', 'reconciled']), ('agence_id', '=', self.agence_id.id)], order="payment_date asc")

                partner = ""
                journal_src = ""
                journal_dest = ""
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
                            ligne = {'partner': partner,
                                     'journal': pay.journal_id.name,
                                     'libelle': pay.name,
                                     'ref': pay.communication,
                                     'type': type,
                                     'user': pay.create_uid.partner_id.name,
                                     'type_piece': type_piece,
                                     'journal_src':journal_src,
                                     'journal_dest':journal_dest,
                                     'date': pay.payment_date.strftime('%d-%m-%Y'),
                                     'debit': debit,
                                     'credit': credit,
                                     'solde': solde,
                                     'id':pay.id}
                            total_solde += solde
                            list.append(ligne)

                        debit = 0
                        credit = 0
                        balance = 0

            list_all.append({'list': list,'caisse_name':caisse_name,'report_type':report_type,
                             'total_solde': int(solde),
                             })

        # self.data_report = self.list_to_data_json(list_all)
        return list_all


    def get_move_line_account(self, expense):
        sheet = expense.sheet_id
        if sheet.account_move_id:
            for line in sheet.account_move_id.line_ids:
                if line.debit != 0:
                    return line
        return False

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
        detail_entree = []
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
            account_id = self.journal_id.default_account_id.id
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
                         'journal_id': "",
                         'journal_dest_id': "",
                         'libelle': 'Dernier Solde',
                         'ref': "",
                         'move': "",
                         'product_id': 0,
                         'account': '',
                         'account_anal': '',
                         'account_name': '',
                         "id": "",
                         'origin': "",
                         'user': "",
                         'user_expense': "",
                         'beneficiare': "",
                         'type': "",
                         'type_piece': "",
                         'date': back_s.date.strftime('%d-%m-%Y'),
                         'detail_entree':[],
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
                     ('account_id', 'in', [self.journal_id.default_account_id.id]),
                     ('date', '>=', j), ('date', '<=', j),
                     ], order="date asc")  # ('journal_id', '=', caisse.id)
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
                        line_detail_contrepartie = []
                        id = ""
                        ref = m_line.move_id.ref
                        libelle = m_line.name
                        account_code = m_line.account_id.code
                        account_name = m_line.account_id.name
                        move_name = m_line.move_id.name
                        journal_name = m_line.move_id.journal_id.name
                        journal_dest_id = 0
                        account_anal = ""
                        product_id = 0

                        if m_line.move_id.expense_sheet_id:
                            for exp_line in m_line.move_id.expense_sheet_id.expense_line_ids:
                                product_id = exp_line.product_id.id

                        if m_line.expense_id:
                            line_move = self.get_move_line_account(m_line.expense_id)
                            product_id = m_line.expense_id.product_id.id
                            if line_move:
                                account_code = line_move.account_id.code
                                account_name = line_move.account_id.name
                                move_name = line_move.move_id.name
                                ref = m_line.expense_id.ref_expense or line_move.move_id.ref
                                journal_name = line_move.move_id.journal_id.name
                                libelle = line_move.name

                            # account_anal = m_line.expense_id.analytic_account_id.name
                            user_expense = m_line.expense_id.employee_id.name
                            beneficiare = m_line.expense_id.beneficiary
                        else:
                            if m_line.payment_id:
                                user_expense = m_line.payment_id.create_uid.partner_id.name
                                beneficiare = m_line.payment_id.partner_id.name
                                id = m_line.payment_id.id
                                ref = m_line.payment_id.ref
                                libelle = m_line.move_id.ref
                                journal_dest_id = m_line.payment_id.destination_journal_id.id

                                list_pay_detail = []
                                list_pay_detail.append(m_line.payment_id.id)
                                pay_paired = self.env['account.payment'].search([('paired_internal_transfer_payment_id','=',m_line.payment_id.id)])
                                for pp in pay_paired:
                                    list_pay_detail.append(pp.id)

                                approvs = self.env['caisse.approv'].search([('payment_id','in',list_pay_detail),
                                                                            ('journal_dest_id','=',self.journal_id.id)])
                                for ap in approvs:
                                    check_in = False
                                    for apline in ap.line_ids:
                                        if apline.amount != 0:
                                            for vals in detail_entree:
                                                if apline.categ_stat_id.id == vals.get('id_cat'):
                                                    vals.update({'amount': int(apline.amount + vals.get('amount'))})
                                                    check_in = True

                                            if not check_in:
                                                detail_entree.append({'libelle': apline.categ_stat_id.name or "AUTRES",
                                                                      'id_cat':apline.categ_stat_id.id,
                                                                      'description':apline.description,
                                                                      'amount':int(apline.amount)})
                                                check_in = False


                                if m_line.payment_id.expense_sheet_id:
                                    user_expense = m_line.payment_id.expense_sheet_id.employee_id.name
                                    beneficiare = m_line.payment_id.expense_sheet_id.beneficiary
                            else:
                                user_expense = m_line.create_uid.partner_id.name
                                beneficiare = m_line.create_uid.partner_id.name

                        if not m_line.payment_id and not m_line.expense_id:
                            for mline in m_line.move_id.line_ids:
                                if mline.id != m_line.id:
                                    line_detail_contrepartie.append({'m_line': mline,
                                                                     'account_code': mline.account_id.code,
                                                                     'account_name': mline.account_id.name,
                                                                     'libelle': mline.name,
                                                                     'debit': mline.debit,
                                                                     'credit': mline.credit,
                                                                     })

                        if balance != 0:
                            ligne = {'partner': partner,
                                     'journal': journal_name,
                                     'journal_id': m_line.journal_id.id,
                                     'journal_dest_id':journal_dest_id,
                                     'libelle': libelle,
                                     'ref': ref,
                                     'move': move_name,
                                     'account': account_code,
                                     'account_anal': account_anal,
                                     'account_name': account_name,
                                     'type': "",
                                     "id": id,
                                     "product_id": product_id,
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
            list_all.append({'list': list,
                             'caisse_name': caisse_name,
                             'report_type': report_type,
                             'total_solde': int(solde),
                             'total_debit': int(total_debit),
                             'total_credit': int(total_credit),
                             'detail_entree':detail_entree,
                             })
        # _logger.info("DDDDDDDDD..........list_all....."+str(list_all))
        return list_all


    def print_brouillard_de_caisse(self):
        return self.env.ref('sale_hotel.brouillard_caisse_report').report_action(self.id)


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
            u'ID;Date;Partenaire;N° Piece;Memo;Nature;Debit;Credit;Solde'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get("list")
        for line in data_line_value:
            file_line =(
                str(self.set_ch_fr_eng(line['id'] or ""))+";"+
                str(self.set_ch_fr_eng(line['date'] or ""))+";"+
                str(self.set_ch_fr_eng(line['partner'] or ""))+";"+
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



    def get_brouillard_all(self):
        journals = self.journal_ids # self.env['account.journal'].search([('type','in',['bank','cash']),
                                                       # ('active','in',[True]),
                                                       # ('id','in',[7])])
        list_day = []
        dte_deb_year = str(self.date_start.year) + "-01-01"
        if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
            list_day = self.get_list_day(self.date_start + timedelta(days=1), self.date_end)
        else:
            list_day = self.get_list_day(self.date_start, self.date_end)
        list = []
        list_all = []
        list_journal = []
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

        context = dict(self._context or {})
        data_update = context.get('data_update', True)


        for journal in journals:
            report_type = 'one'
            caisse_name = journal.name
            account_id = journal.default_account_id.id
            solde = 0

            # Solde initial (dernier solde)
            dte_deb_year = str(self.date_start.year) + "-01-01"
            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year:
                last_day = self.date_start + timedelta(days=0)
            else:
                last_day = self.date_start - timedelta(days=1)
            last_solde = 0

            if self.date_start.strftime("%Y-%m-%d") == dte_deb_year and data_update:
                self.date_start = self.date_start + timedelta(days=1)

            # if self.date_start.strftime("%Y-%m-%d") != dte_deb_year:
            back_solde = self.env['caisse.solde.init.backup'].search(
                [('date', '=', datetime.strptime(last_day.strftime("%Y-%m-%d"), "%Y-%m-%d")),
                 ('journal_id', '=', journal.id)])
            for back_s in back_solde:
                back_s.update_solde_caisse()
                ligne = {'partner': "",
                         'journal': "",
                         'libelle': 'Dernier Solde',
                         'ref': "",
                         'origin': "",
                         'user': "",
                         'user_expense': "",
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

            if solde < 0:
                total_credit += solde
            else:
                total_debit += solde
            for j in list_day:

                move_line_report = self.env['account.move.line'].search(
                    [('company_id', '=', self.env.user.company_id.id),
                     ('account_id', 'in', [journal.default_account_id.id]),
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
                    ref = m_line.move_id.name
                    if m_line.expense_id:
                        user_expense = m_line.expense_id.beneficiary
                    else:
                        if m_line.payment_id:
                            user_expense = m_line.payment_id.create_uid.partner_id.name
                            ref = m_line.payment_id.ref
                        else:
                            user_expense = m_line.create_uid.partner_id.name
                    if balance != 0:
                        ligne = {'partner': partner,
                                 'journal': m_line.journal_id.name,
                                 'libelle': m_line.name,
                                 'ref': ref,
                                 'type': "",
                                 'user': user_expense,
                                 'user_expense': user_expense,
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
            list_journal.append({'journal': journal.name,
                            'list': list,
                             'caisse_name': caisse_name,
                             'report_type': report_type,
                             'total_solde': int(solde),
                             'total_debit': int(total_debit),
                             'total_credit': int(total_credit),
                             })
            total_debit = 0
            total_credit = 0
            total_solde = 0
            solde = 0
            list = []
        list_all.append({'list_journal':list_journal})
        return list_all

    def print_brouillard_de_caisse_all(self):
        return self.env.ref('sale_hotel.brouillard_caisse_all_report').report_action(self.id)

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

        file_name = "grand_livre_" +(self.agence_id.name or " ")+"_"+ (self.work_place_id.name or "")+"_" +self.date_start.strftime(
            '%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Partenaire;Solde Init;Debit;Credit;Solde Debit;Solde Credit' + "\n"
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
                    str(self.set_ch_fr_eng(line['solde_debit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['solde_credit'] or "")) + "\n"
                    # str(self.set_ch_fr_eng(line['solde'] or "")) + "\n"

            )
            full_doc.write(file_line)

        # ADD TOTAL LINE SECTION
        # file_line = (
        #         "Total Solde" +
        #         ";" +
        #         ";" +
        #         ";" +
        #         ";" +
        #         str(data[0].get('total_solde') or "") + "\n"
        # )
        # full_doc.write(file_line)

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


    def get_grand_livre_csv_separed(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        self.get_grand_livre_tiers_separed()
        data = self.report_data_json_to_list()

        file_name = "grand_livre_" +(self.agence_id.name or " ")+"_"+ (self.work_place_id.name or "")+"_" +self.date_start.strftime(
            '%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Partenaire;Solde Init;Debit;Credit;Solde Debit;Solde Credit' + "\n"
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
                    str(self.set_ch_fr_eng(line['solde_debit'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['solde_credit'] or "")) + "\n"
                    # str(self.set_ch_fr_eng(line['solde'] or "")) + "\n"

            )
            full_doc.write(file_line)

        # ADD TOTAL LINE SECTION
        # file_line = (
        #         "Total Solde" +
        #         ";" +
        #         ";" +
        #         ";" +
        #         ";" +
        #         str(data[0].get('total_solde') or "") + "\n"
        # )
        # full_doc.write(file_line)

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

        if not self.partner_id or len(self.partner_id) == 0:
            raise UserWarning(_("Veuillez renseigné un partenaire tiers !!!"))

        self.get_livre_des_tiers()
        data = self.report_data_json_to_list()

        file_name = "livre_des_tiers_" +(self.partner_id.name or "")+"_"+ self.date_start.strftime(
            '%d-%m-%Y') + "_" + self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Date;libelle;Ref;Nature;Origin;Debit;Credit;Solde' + "\n"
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
                    str(self.set_ch_fr_eng(line['origin'] or "")) + ";" +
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


    def get_livre_tiers_csv_separed(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        if not self.partner_id or len(self.partner_id) == 0:
            raise UserWarning(_("Veuillez renseigné un partenaire tiers !!!"))

        self.get_livre_des_tiers_separed()
        data = self.report_data_json_to_list()

        file_name = "livre_des_tiers_" +(self.partner_id.name or "")+"_"+ self.date_start.strftime(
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

    def generate_report_nouvo_partner(self):
        self.get_grand_livre_tiers()
        data = self.report_data_json_to_list()

        if self.partner_type == "client":
            piece_compta_debit = self.env['account.move'].create({'ref':'RAN-CLIENT2024-DEBITEUR',
                                                                  'date':'2024-01-01',
                                                                  'journal_id':3,
                                                                  'agence_id': self.agence_id.id,
                                                                  'branch_id': self.agence_id.id,
                                                                  'work_place_id': self.work_place_id.id,
                                                                  'is_import': True,
                                                                  })
            piece_compta_credit = self.env['account.move'].create({'ref':'RAN-CLIENT2021-CREDITEUR',
                                                                   'date':'2024-01-01',
                                                                   'journal_id':3,
                                                                   'agence_id': self.agence_id.id,
                                                                   'branch_id': self.agence_id.id,
                                                                   'work_place_id': self.work_place_id.id,
                                                                   'is_import': True,
                                                                   })
            data_line_value = data[0].get("list")
            somme_debit = 0
            somme_credit = 0
            value_debit = []
            value_credit = []

            for line in data_line_value:
                if int(line.get('solde_debit')) != 0:#SOLDE DEBITEUR
                    partner_id = line.get('partner_id')
                    partner = self.env['res.partner'].browse(partner_id)
                    value_debit.append((0,0,{'account_id': partner.property_account_receivable_id.id,
                                             'name':'RAN-CLIENT-2024',
                                             'partner_id':partner.id,
                                             'debit': int(line.get('solde_debit'))}
                                        ))
                    somme_credit = somme_credit + int(line.get("solde_debit"))

                if int(line.get('solde_credit')) != 0:#SOLDE CREDITEUR
                    partner_id = line.get('partner_id')
                    partner = self.env['res.partner'].browse(partner_id)
                    value_credit.append((0,0,{'account_id': partner.property_account_receivable_id.id,
                                              'name':'RAN-CLIENT-2024',
                                              'partner_id':partner.id,
                                              'credit': int(line.get('solde_credit'))}
                                         ))
                    somme_debit = somme_debit + int(line.get("solde_credit"))

            value_debit.append((0, 0, {'account_id': self.account_crediteur_id.id,
                                 'name': 'Report à nouveau debiteur 2024',
                                 'credit': somme_credit}))
            value_credit.append((0, 0, {'account_id': self.account_debiteur_id.id,
                                       'name': 'Report à nouveau crediteur 2024',
                                       'debit': somme_debit}))

            piece_compta_debit.write({'line_ids': value_debit})
            piece_compta_credit.write({'line_ids': value_credit})

            action_vals = {
                'name': _('Pieces Report'),
                'domain': [('id', 'in', [piece_compta_credit.id,piece_compta_debit.id])],
                'res_model': 'account.move',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            action_vals['view_mode'] = 'tree,form'
            return action_vals



        if self.partner_type == "fournisseur":
            piece_compta_debit = self.env['account.move'].create({'ref':'RAN-FOUR2024-DEBITEUR',
                                                                  'date':'2024-01-01',
                                                                  'journal_id':3,
                                                                  'agence_id': self.agence_id.id,
                                                                  'branch_id': self.agence_id.id,
                                                                  'work_place_id': self.work_place_id.id,
                                                                  'is_import': True,
                                                                  })
            piece_compta_credit = self.env['account.move'].create({'ref':'RAN-FOUR2021-CREDITEUR',
                                                                   'date':'2024-01-01',
                                                                   'journal_id':3,
                                                                   'agence_id': self.agence_id.id,
                                                                   'branch_id': self.agence_id.id,
                                                                   'work_place_id': self.work_place_id.id,
                                                                   'is_import': True,
                                                                   })

            data_line_value = data[0].get("list")
            somme_debit = 0
            somme_credit = 0
            value_debit = []
            value_credit = []

            for line in data_line_value:
                if int(line.get('solde_debit')) != 0:#SOLDE DEBITEUR
                    partner_id = line.get('partner_id')
                    partner = self.env['res.partner'].browse(partner_id)
                    value_debit.append((0,0,{'account_id': partner.property_account_payable_id.id,
                                             'name':'RAN-FOUR-2024',
                                             'partner_id':partner.id,
                                             'debit': int(line.get('solde_debit'))}
                                        ))
                    somme_credit = somme_credit + int(line.get("solde_debit"))

                if int(line.get('solde_credit')) != 0:#SOLDE CREDITEUR
                    partner_id = line.get('partner_id')
                    partner = self.env['res.partner'].browse(partner_id)
                    value_credit.append((0,0,{'account_id': partner.property_account_payable_id.id,
                                              'name':'RAN-FOUR-2024',
                                              'partner_id':partner.id,
                                              'credit': int(line.get('solde_credit'))}
                                         ))
                    somme_debit = somme_debit + int(line.get("solde_credit"))

            value_debit.append((0, 0, {'account_id': self.account_crediteur_id.id,
                                       'name': 'Report à nouveau debiteur 2024',
                                       'credit': somme_credit}))
            value_credit.append((0, 0, {'account_id': self.account_debiteur_id.id,
                                        'name': 'Report à nouveau crediteur 2024',
                                        'debit': somme_debit}))

            piece_compta_debit.write({'line_ids': value_debit})
            piece_compta_credit.write({'line_ids': value_credit})

            action_vals = {
                'name': _('Pieces Report'),
                'domain': [('id', 'in', [piece_compta_credit.id,piece_compta_debit.id])],
                'res_model': 'account.move',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            action_vals['view_mode'] = 'tree,form'
            return action_vals


        if self.partner_type == "employee":
            account_report_list = [34]
            piece_compta_debit = self.env['account.move'].create({'ref':'RAN-EMPLOY2024-DEBITEUR',
                                                                  'date':'2024-01-01',
                                                                  'journal_id':3,
                                                                  'agence_id': self.agence_id.id,
                                                                  'branch_id': self.agence_id.id,
                                                                  'work_place_id': self.work_place_id.id,
                                                                  'is_import': True,
                                                                  })
            piece_compta_credit = self.env['account.move'].create({'ref':'RAN-EMPLOY2024-CREDITEUR',
                                                                   'date':'2024-01-01',
                                                                   'journal_id':3,
                                                                   'agence_id': self.agence_id.id,
                                                                   'branch_id': self.agence_id.id,
                                                                   'work_place_id': self.work_place_id.id,
                                                                   'is_import': True,
                                                                   })


        return {}





