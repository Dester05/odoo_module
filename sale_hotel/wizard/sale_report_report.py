#  -*- coding: utf-8 -*-

'''
Created on 05 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
import json
_logger = logging.getLogger(__name__)


class SogediReportWizard(models.TransientModel):
    """

    """
    _name = "sale.report.wizard"

    @api.model
    def _default_date_in(self):
        return parser.parse(str(date.today().year) + "-" + str('01') + "-01").strftime('%Y-%m-%d')

    @api.model
    def _default_res_partner_id(self):
        if self.env.context.get('operation',None) in ["fiche_client","payment_detail","payment_detail_four","fiche_fournisseur"]:
            return self.env.context.get('active_id', None)

    date_in = fields.Date(string=_("Date Début"), default=_default_date_in, help="")
    date_off = fields.Date(string=_("Date Fin"), default=date.today(), help="")
    res_partner_id = fields.Many2one("res.partner", string=_("Partenaire"), default=_default_res_partner_id, help="")
    partner_type = fields.Selection([('customer', 'Client'),
                                     ('supplier', 'Fournisseur')], default="customer", string=_("Type Partenaire"),
                                    help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, )

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    data_report = fields.Char()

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
        m = mois[date.today().month-1]
        return m+' '+str(date.today().year)+'  '+ self.str2charNumber(datetime.datetime.today().hour+1)+'H'+self.str2charNumber(datetime.datetime.today().minute)


    def report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.data_report)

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

    def button_validaded(self):
        operation =  self.env.context.get('operation',None)
        model_active = self.env.context.get('active_model',None)
        id_active  = self.env.context.get('active_id',None)
        self = self.with_context(partner=(self.res_partner_id.id or False))

        self.env.context = dict(self.env.context)
        self.env.context.update({'partner': (self.res_partner_id.id or False),'date_from':self.date_in,'date_to':self.date_off})

        if self.res_partner_id:
            partner_filter_id = self.res_partner_id.id
        else:
            partner_filter_id = 0

        if operation == "list_sale":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off,'partner_filter_id':partner_filter_id})
            return obj.print_operation_sale_customer()

        if operation == "list_sale_detail":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off, 'partner_filter_id':partner_filter_id})
            return obj.print_operation_sale_customer_detail()

        if operation == "list_invoice":
            return self.print_operation_invoice_customer()

        if operation == "list_invoice_suppliers":
            return self.print_operation_invoice_suppliers()

        if operation == "list_payment_circut":
            return self.print_paiement_circulation_partner()


        if operation == "etat_caisse":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_caisse_detail()

        if operation == "etat_ca":
            obj = self.env[model_active].browse(id_active)
            obj.write({'report_deb_date': self.date_in, 'report_end_date': self.date_off})
            return obj.print_chiffre_affaire()

        return {}

    def button_print_stat_product(self):
        return self.env['product.template'].browse(1).print_benefice_produit()

    def print_stock_produit(self):
        return self.env['product.template'].browse(1).print_stock_produit()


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

        if self.date_in.month == 1 and self.date_in.day == 1:

            move_line = self.env['account.move.line'].search([('account_id', 'in', [33, 6712])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)

                for move in moves:
                    move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                             ('company_id', '=',
                                                                              self.env.user.company_id.id),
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

    def get_report_a_nouveau_caisse(self, caisse):
        list = []
        test_in = False
        type = ""
        type_piece = ""
        balance = 0
        solde = 0
        debit = 0
        credit = 0

        if self.date_in.month == 1 and self.date_in.day == 1:

            move_line = self.env['account.move.line'].search([('account_id', 'in', [33, 6712])])
            for m_line in move_line:
                moves = self.env['account.move'].browse(m_line.move_id.id)

                for move in moves:
                    move_line_report = self.env['account.move.line'].search([('move_id', '=', move.id),
                                                                             ('company_id', '=',
                                                                              self.env.user.company_id.id),
                                                                             ('journal_id', '=', caisse.id)])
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


    def get_client_folio(self,move):
        if move.folio_id:
            return move.folio_id.partner_id.name
        return move.partner_id.name or ""


    def get_list_invoices_supplier(self):
        list_day = self.get_list_day(self.date_in, self.date_off)
        total_payment_circulation = 0
        payment_circulation = 0
        list = []
        list_all = []
        total_vente = 0
        somme_total = 0
        somme_avance = 0
        somme_rest = 0
        somme_vente = 0
        list_payment_circulation = []
        partner_name = "ALL"
        partner_type = "one"
        type_invoice = "normal"
        pos = None
        if self.res_partner_id:
            # Get report a nouveau
            report_nouveau = self.get_report_nouveau(self.res_partner_id)

            if len(report_nouveau) != 0:
                list.append(report_nouveau[0])
                somme_rest += report_nouveau[0].get('solde')
                somme_rest += report_nouveau[0].get('solde')

        if somme_rest != 0 and self.res_partner_id:
            ligne = {'partner': self.res_partner_id.name, 'facture': 'Report à nouveau',
                     'total': 0, 'avance': 0,
                     'reste': int(somme_rest),
                     'date': '01-01-2021',
                     'origin': move.name,
                     'type': '',
                     'etat': '',
                     'total_vente': 0,
                     'paiement': int(0)}
            list.append(ligne)

        for j in list_day:

            if self.res_partner_id:
                partner_type = "one"
                partner_obj = self.res_partner_id
                partner_name = partner_obj.name

                invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                            ('company_id', '=', self.env.user.company_id.id),
                                                            ('partner_id', '=', self.res_partner_id.id),
                                                            ('state', 'in', ['posted']),
                                                            ('type', 'in', ['in_invoice', 'in_refund'])])

                payment_circulation = self.env['account.payment'].get_paiement_circulation_partner_day(
                    self.res_partner_id.id, j)
                total_payment_circulation = total_payment_circulation + payment_circulation

            else:
                partner_type = "all"

                invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                            ('company_id', '=', self.env.user.company_id.id),
                                                            ('state', 'in', ['posted']),
                                                            ('type', 'in', ['in_invoice', 'in_refund'])])



            ligne = {'partner': partner_name, 'facture': '',
                     'total': 0, 'avance': 0,
                     'reste': 0,
                     'date': parser.parse(j).strftime('%d-%m-%Y'),
                     'origin': '',
                     'type': '',
                     'etat': '',
                     'partner_folio': '',
                     'total_vente': 0,
                     'paiement': int(payment_circulation)}

            for inv in invoices:
                type_invoice = 'normal'
                total_vente += int(inv.amount_total_signed)
                somme_vente += total_vente
                list_art = []

                if inv.type in ['in_refund']:
                    type_invoice = "retour"

                somme_total += inv.amount_total_signed
                somme_rest += inv.get_reste()
                somme_avance += inv.get_avance()
                if inv.get_avance() != 0:
                    ligne.update({'partner': inv.partner_id.name, 'facture': inv.name,
                                  'total': int(inv.amount_total), 'avance': int(inv.get_avance()),
                                  'reste': int(inv.get_reste()),
                                  'date': parser.parse(j).strftime('%d-%m-%Y'),
                                  'origin': inv.invoice_origin,
                                  'type': type_invoice,
                                  'etat': inv.state,
                                  'partner_folio': self.get_client_folio(inv),
                                  'total_vente': int(total_vente),
                                  })

                total_vente = 0
                payment_circulation = 0

                if ligne.get('paiement') != 0 or ligne.get('total_vente') != 0 or ligne.get(
                        'total') != 0 or ligne.get('avance') != 0 or ligne.get('reste') != 0:
                    list.append(ligne)
                    ligne = {'partner': '', 'facture': '',
                             'total': 0, 'avance': 0,
                             'reste': 0,
                             'date': '',
                             'origin': '',
                             'type': '',
                             'etat': '',
                             'total_vente': 0,
                             'paiement': 0}

        list_all.append({'list': list, 'somme_vente': int(somme_vente), 'somme_total': int(somme_total),
                         'somme_avance': int(somme_avance), 'somme_reste': int(somme_rest),
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'depot': int(total_payment_circulation),
                         'solde': int(somme_rest + total_payment_circulation),
                         })

        self.data_report = self.list_to_data_json(list_all)

        return {}


    def print_operation_invoice_suppliers(self):
        self.get_list_invoices_supplier()
        return self.env.ref('sale_hotel.invoice_supplier_list_detail_report').report_action(self.id)


    def get_list_invoices_customer(self):

        list_day = self.get_list_day(self.date_in, self.date_off)
        total_payment_circulation = 0
        payment_circulation = 0
        list = []
        list_all = []
        total_vente = 0
        somme_total = 0
        somme_avance = 0
        somme_rest = 0
        somme_vente = 0
        list_payment_circulation = []
        partner_name = "ALL"
        partner_type = "one"
        type_invoice = "normal"
        pos = None
        if self.res_partner_id:
            # Get report a nouveau
            report_nouveau = self.get_report_nouveau(self.res_partner_id)

            if len(report_nouveau) != 0:
                list.append(report_nouveau[0])
                somme_rest += report_nouveau[0].get('solde')
                somme_rest += report_nouveau[0].get('solde')


        if somme_rest != 0 and self.res_partner_id:
            ligne = {'client': self.res_partner_id.name, 'facture': 'Report à nouveau',
                     'total': 0, 'avance': 0,
                     'reste': int(somme_rest),
                     'date': '01-01-2021',
                     'origin': move.name,
                     'type': '',
                     'etat': '',
                     'total_vente': 0,
                     'paiement': int(0)}
            list.append(ligne)

        for j in list_day:

            if self.res_partner_id:
                partner_type = "one"
                partner_obj = self.res_partner_id
                partner_name = partner_obj.name

                invoices = self.env['account.move'].search( [('invoice_date', '>=', j), ('invoice_date', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.res_partner_id.id),
                     ('state', 'in', ['posted']),('type','in',['out_invoice','out_refund'])])

                payment_circulation = self.env['account.payment'].get_paiement_circulation_partner_day(
                    self.res_partner_id.id, j)
                total_payment_circulation = total_payment_circulation + payment_circulation

            else:
                partner_type = "all"

                invoices = self.env['account.move'].search([('invoice_date', '>=', j), ('invoice_date', '<=', j),
                                                            ('company_id', '=', self.env.user.company_id.id),
                                                            ('state', 'in', ['posted']),
                                                            ('type', 'in', ['out_invoice', 'out_refund'])])



            ligne = {'client': partner_name, 'facture': '',
                     'total': 0, 'avance': 0,
                     'reste': 0,
                     'date': parser.parse(j).strftime('%d-%m-%Y'),
                     'origin': '',
                     'type': '',
                     'etat': '',
                     'partner_folio':'',
                     'total_vente': 0,
                     'paiement': int(payment_circulation)}

            for inv in invoices:
                type_invoice = 'normal'
                total_vente += int(inv.amount_total_signed)
                somme_vente += total_vente
                list_art = []

                if inv.type in ['out_refund']:
                    type_invoice = "retour"

                somme_total += inv.amount_total_signed
                somme_rest += inv.get_reste()
                somme_avance += inv.get_avance()
                if inv.get_reste() != 0:
                    ligne.update({'client': inv.partner_id.name, 'facture': inv.name,
                                  'total': int(inv.amount_total_signed), 'avance': int(inv.get_avance()),
                                  'reste': int(inv.get_reste()),
                                  'date': parser.parse(j).strftime('%d-%m-%Y'),
                                  'origin': inv.invoice_origin,
                                  'type':type_invoice,
                                  'etat': inv.state,
                                  'partner_folio': self.get_client_folio(inv),
                                  'total_vente': int(total_vente),
                                  })

                total_vente = 0
                payment_circulation = 0

                if ligne.get('paiement') != 0 or ligne.get('total_vente') != 0 or ligne.get(
                        'total') != 0 or ligne.get('avance') != 0 or ligne.get('reste') != 0:
                    list.append(ligne)
                    ligne = {'client': '', 'facture': '',
                             'total': 0, 'avance': 0,
                             'reste': 0,
                             'date': '',
                             'origin': '',
                             'type': '',
                             'etat': '',
                             'total_vente': 0,
                             'paiement': 0}


        list_all.append({'list': list, 'somme_vente': int(somme_vente), 'somme_total': int(somme_total),
                         'somme_avance': int(somme_avance), 'somme_reste': int(somme_rest),
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'depot': int(total_payment_circulation),
                         'solde': int(somme_rest - total_payment_circulation),
                         })

        self.data_report = self.list_to_data_json(list_all)

        return {}

    def print_operation_invoice_customer(self):
        self.get_list_invoices_customer()
        return self.env.ref('sale_hotel.invoice_list_detail_report').report_action(self.id)

    # Permet d'obtenir la liste des paiement en circulation
    def get_list_paiement_in_circulant_partner(self):
        list_all = []
        list = []
        list_payment_circulation = []
        partner_name = "ALL"
        partner_type = "one"
        total_payment_circulation = 0
        total = 0
        if self.res_partner_id:
            partner_type = "one"
            partner_obj = self.res_partner_id
            partner_name = partner_obj.name
            total_payment_circulation = self.env['account.payment'].get_paiement_circulation_partner(
                self.res_partner_id.id)[0]
            if total_payment_circulation != 0:
                list.append({'partner': partner_obj.name, 'solde_in_circut': int(total_payment_circulation)})
                total += total_payment_circulation
            list_payment_circulation = self.env['account.payment'].get_list_paiement_circulation_partner(
                self.res_partner_id.id)

        else:
            partner_type = "all"
            part_type = ""
            partners = self.env['res.partner'].search([])
            for p in partners:
                payments = self.env['account.payment'].get_paiement_circulation_partner(p.id)
                somme = payments[0]
                part_type = payments[1]
                part_description = payments[2]
                if somme != 0:
                    list.append({'partner': p.name, 'solde_in_circut': int(somme), 'partner_type': part_type,
                                 'paiement': part_description,
                                 })
                    total += somme

        list_all.append(
            {'list': list, 'total': int(total), 'partner_type': partner_type, 'partner_name': partner_name,
             'list_payment_circulation': list_payment_circulation})
        self.data_report = self.list_to_data_json(list_all)
        return {}

    def print_paiement_circulation_partner(self):
        self.get_list_paiement_in_circulant_partner()
        return self.env.ref('sale_hotel.paiement_circut_report').report_action(self.id)



class SogediReportStatWizard(models.TransientModel):
    """

    """
    _name = "sale.report.stat.wizard"
    _description = "sale report stat wizard"

    @api.model
    def _default_date_in(self):
        return parser.parse(str(date.today().year) + "-" + str(date.today().month) + "-01").strftime('%Y-%m-%d')


    name = fields.Char(string=_("nom"), default="Rapport statistique des opération")
    print_choice = fields.Selection([('list_select','Liste selectionné'),
                                         ('date_interval','Saisir Période')], string=_("Choix impression"), default="list_select")
    date_in = fields.Date(string=_("Date Début"), default=_default_date_in, help="")
    date_off = fields.Date(string=_("Date Fin"), default=date.today(), help="")

    def button_print_list_stat_interval(self):
        stat = self.env['statistic.sale.products'].search([('date_stat','>=',self.date_in.strftime('%Y-%m-%d')),('date_stat','<=',self.date_off.strftime('%Y-%m-%d'))])
        if len(stat) != 0:
            self.env['statistic.sale.products'].browse(stat.ids[0]).get_list_data_tree_stat(stat.ids)
            return self.env.ref('sale_hotel.sale_stat_report').report_action(stat.ids[0])

    def button_print_list_stat(self):
        active_ids = self.env.context.get('active_ids', [])
        self.env['statistic.sale.products'].browse(active_ids[0]).get_list_data_tree_stat(active_ids)
        return self.env.ref('sale_hotel.sale_stat_report').report_action(active_ids[0])


    def button_update_list_stat(self):
        self.env['statistic.sale.products'].update_stat_day()
        return {}



class ReportStatWizard(models.TransientModel):
    """

    """
    _name = "product.statistique.wizard"
    _description = "Product Statistique wizard"

    date_in = fields.Date(string=_("Date Début"),  help="")
    date_off = fields.Date(string=_("Date Fin"), default=date.today(), help="")

    def button_generate(self):
        if self.date_in and self.date_off:
            self.env['product.statistique'].generate_product_stat_periode(self.date_in, self.date_off)


