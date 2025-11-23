# -*- coding: utf-8 -*-

'''
Created on 12 Avril. 2019

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from .function import *
import logging
import json

_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class SaleMajOrder(models.Model):
    """

    """
    _inherit = "sale.order"

    def _default_stock_location(self):
        locations = self.env['stock.location'].search([('usage','in',['internal']),('work_place_id','=',self.env.user.branch_id.id)])
        for loc in locations:
            return loc.id
        return False


    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    sale_number = fields.Char(string=("Commande N°"), store=True, readonly=True,
                              help="Indique le numero d'un bon d'achat fournisseur")
    date_validate_sale = fields.Date(string=_("Date validation"), store=True,
                                     readonly=False, help="Indique la date a laquelle on a valider la commande")
    phone_partner = fields.Char(string=_("Téléphone Client"), help="")
    validate_user_id = fields.Many2one("res.users", string=_(u"Validé par"),
                                       help=u"Personne ayant validé le devis")
    objet = fields.Text(string=_("Objet"), help="")
    memo = fields.Char(string=_("Mémo"), help="donner une indication sur l'origine de la commande")

    stock_location_id = fields.Many2one("stock.location", string=_("Magasin/Dépot"), default=_default_stock_location,
                                        help="")

    report_deb_date = fields.Date()
    report_end_date = fields.Date()
    partner_filter_id = fields.Integer(default=0)

    status = fields.Selection([
        ('deliver', 'Livré payé'),
        ('deliver_not_paid', 'Livré non payé'),
        ('sale', 'Sale'),
    ], string='Status', readonly=True, copy=False, index=True, tracking=True, track_sequence=3,
        default='sale')

    data_report = fields.Char()

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)

    # group de visibilité
    visibly_group_id = fields.Many2one("group.category.visibly",
                                       copy=True, string=_("Groupe d'accès"))
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)
    signature_auto = fields.Boolean(default=False)

    @api.depends("visibly_group_id", "name", "amount_total")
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
        sales = self.env['sale.order'].search([])
        for s in sales:
            s.write({'visibly_group_id': False})
            s.compute_group_doc()

    # Fonction transformant les données json (chaine de caractère) en list ou dictionnaire

    def report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.data_report)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)

    def list_to_data_json(self, list_value):
        return json.dumps(list_value)

    def set_deliver(self):
        stock = self.env['stock.picking'].search([('origin', '=', self.name)])
        if stock:
            for s in stock:
                if s.state not in ['done', 'cancel']:
                    for line in s.move_ids_without_package:
                        line.write({'quantity_done': line.product_uom_qty})
                    s.button_validate()
        self.write({'status': 'deliver_not_paid'})

    def update_invoice_paid(self):
        sales = self.env['sale.order'].search([('state', '=', 'deliver')])
        for s in sales:
            invoices = self.env['account.move'].search([('origin', '=', s.name)])
            for inv in invoices:
                if inv.state == 'open':
                    inv.get_payment_invoice()

    def set_deliver_invoice(self):
        stock = self.env['stock.picking'].search([('origin', '=', self.name)])
        if stock:
            for s in stock:
                if s.state not in ['done', 'cancel']:
                    for line in s.move_ids_without_package:
                        line.write({'quantity_done': line.product_uom_qty})
                    s.button_validate()
        self.write({'status': 'deliver'})

    def set_sale(self):
        self.write({'state': 'sale'})

    def get_state(self):
        etat = "non livré"
        if self.status == "deliver":
            etat = "livré"
        if self.status == "not_deliver":
            etat = "non livré"
        if self.state == "sale":
            etat = "bon commande"
        if self.state == "draft":
            etat = "facture proforma"
        return etat

    def separateur_millier(self, n, sep="."):
        s = str(n)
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




    @api.onchange("partner_id")
    def onchange_partner_____id(self):
        self.phone_partner = self.partner_id.phone

    def button_print_quotation(self):
        return self.env.ref('sale_hotel.sale_maj2_report').report_action(self.id)

    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            rec.amount_ttc_letter = ""
            # if rec.amount_total != None and rec.amount_total != "" and rec.amount_total != False and rec.amount_total != "None":
            #     chn = ""
            #     symbol = ""
            #     if rec.currency_id.symbol:
            #         symbol = rec.currency_id.symbol
            #     chn = integerToWord.printer(int(rec.amount_total))
            #     chn = chn + " " + symbol
            #     rec.amount_ttc_letter = chn


    def action_confirm(self):
        # for order in self.order_line:
        #     if (order.price_unit/order.product_uom.factor_inv) < order.product_id.price_unit_limit or ((order.price_unit/order.product_uom.factor_inv - order.price_unit*order.discount/100) < order.product_id.price_unit_limit ):
        #         raise ValidationError(_("Attention le prix unitaire de l'article "+str(order.product_id.name or "")+" est inférieur au prix limit autorisé, veuillez modifier le prix unitaire ou la remise"))
        self.date_validate_sale = date.today()
        self.validate_user_id = self.env.user.id
        sequence_so_number = self.env['ir.sequence'].next_by_code('sale.maj.order')
        self.sale_number = sequence_so_number

        res = super(SaleMajOrder, self).action_confirm()

        picking = self.env['stock.picking'].search([('origin', '=', self.name)])
        for pick in picking:
            pick.write({'state':'draft'})
            if self.stock_location_id:
                picking_type = self.env['stock.picking.type'].search([('code','in',['outgoing']),('default_location_src_id','=', self.stock_location_id.id)])
                for p in picking_type:
                    pick.write({'picking_type_id': p.id})
                pick.write({'location_id': self.stock_location_id.id})
                pick.write({'state': 'assigned'})
                for line in pick.move_ids_without_package:
                    line.write({'location_id':self.stock_location_id.id})
                for line in pick.move_line_ids_without_package:
                    line.write({'location_id':self.stock_location_id.id})

        return res

    # Permet d'obtenir la liste des ventes des / d'un client
    def get_operation_sale_customer(self):

        partner_name = "ALL"

        if self.partner_filter_id != 0:
            partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
            partner_name = partner_obj.name
            sale = self.env['sale.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['sale', 'deliver', 'deliver_not_paid']), ('partner_id', '=', self.partner_filter_id)])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])

        else:
            sale = self.env['sale.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])

        list = []
        list_all = []
        som = 0
        for s in sale:
            list_art = []
            sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
            for l in sl:
                list_art.append({'produit': l.product_id.name, 'qty': l.product_uom_qty, 'unite': l.product_uom.name,
                                 'prix_unitaire': l.price_unit})
            som += s.amount_total

            list.append(
                {'client': s.partner_id.name, 'article': list_art, 'vente': s.name, 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        som = 0
        for s in pos:
            list_art = []
            sl = self.env['pos.order.line'].search([('order_id', '=', s.id)])
            for l in sl:
                list_art.append({'produit': l.product_id.name, 'qty': l.qty, 'unite': l.product_uom_id.name,
                                 'prix_unitaire': l.price_unit})
            som += s.amount_total

            list.append(
                {'client': (s.partner_id.name or "Client POS"), 'article': list_art, 'vente': s.name,
                 'montant': int(s.amount_total),
                 'date_vente': s.date_order.strftime('%d-%m-%Y'),
                 'time': str(s.date_order.hour) + ":" + str(s.date_order.minute)})

        list_all.append({'list': list, 'total': int(som), 'partner': partner_name})
        return list_all

    def get_list_invoices_customer(self):

        list_day = self.get_list_day(self.report_deb_date, self.report_end_date)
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
        pos = None
        for j in list_day:

            if self.partner_filter_id != 0:
                partner_type = "one"
                partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
                partner_name = partner_obj.name
                sale = self.env['sale.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                     ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

                pos = self.env['pos.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                     ('state', 'in', ['paid', 'done', 'invoiced'])])

                payment_circulation = self.env['account.payment'].get_paiement_circulation_partner_day(
                    self.partner_filter_id, j)
                total_payment_circulation = total_payment_circulation + payment_circulation

            else:
                partner_type = "all"
                sale = self.env['sale.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

                pos = self.env['pos.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['paid', 'done', 'invoiced'])])

                # GET SOLDE PAIEMENT CIRCULATION
                partners = self.env['res.partner'].search([])
                somme = 0
                for p in partners:
                    somme = self.env['account.payment'].get_paiement_circulation_partner_day(p.id, j)
                    total_payment_circulation += somme

            ligne = {'client': partner_name, 'facture': '',
                     'total': 0, 'avance': 0,
                     'reste': 0,
                     'date': parser.parse(j).strftime('%d-%m-%Y'),
                     'origin': '',
                     'etat': '',
                     'total_vente': 0,
                     'paiement': int(payment_circulation)}

            for s in sale:
                total_vente += int(s.amount_total)
                somme_vente += total_vente
                invoices = self.env['account.move'].search([('invoice_origin', '=', s.name)])
                list_art = []

                for inv in invoices:
                    if not inv.is_invoice_cancel():
                        somme_total += inv.amount_total_signed
                        somme_rest += inv.get_reste()
                        somme_avance += inv.get_avance()
                        ligne.update({'client': inv.partner_id.name, 'facture': inv.name,
                                      'total': int(inv.amount_total), 'avance': int(inv.get_avance()),
                                      'reste': int(inv.get_reste()),
                                      'date': parser.parse(j).strftime('%d-%m-%Y'), 'origin': inv.invoice_origin,
                                      'etat': inv.state, 'total_vente': int(total_vente),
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
                                 'etat': '',
                                 'total_vente': 0,
                                 'paiement': 0}

            # POS
            for s in pos:
                total_vente += int(s.amount_total)
                somme_vente += total_vente
                invoices = self.env['account.move'].search([('invoice_origin', '=', s.name)])
                list_art = []

                for inv in invoices:
                    if not inv.is_invoice_cancel():
                        somme_total += inv.amount_total_signed
                        somme_rest += inv.get_reste()
                        somme_avance += inv.get_avance()
                        ligne.update({'client': inv.partner_id.name, 'facture': inv.name,
                                      'total': int(inv.amount_total), 'avance': int(inv.get_avance()),
                                      'reste': int(inv.get_reste()),
                                      'date': parser.parse(j).strftime('%d-%m-%Y'), 'origin': inv.invoice_origin,
                                      'etat': inv.state, 'total_vente': int(total_vente),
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
                                 'etat': '',
                                 'total_vente': 0,
                                 'paiement': 0}

            if ligne.get('paiement') != 0 or ligne.get('total_vente') != 0 or ligne.get('total') != 0 or ligne.get(
                    'avance') != 0 or ligne.get('reste') != 0:
                list.append(ligne)

        list_all.append({'list': list, 'somme_vente': int(somme_vente), 'somme_total': int(somme_total),
                         'somme_avance': int(somme_avance), 'somme_reste': int(somme_rest),
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'depot': int(total_payment_circulation),
                         'solde': int(somme_rest - total_payment_circulation),
                         })

        self.data_report = self.list_to_data_json(list_all)

        return {}

    # Permet d'obtenir la liste des factures de chaque client ou des clients, solde aussi
    def get_operation_invoices_customer(self):

        partner_name = "ALL"
        partner_type = "one"
        total_payment_circulation = 0
        pos = None
        if self.partner_filter_id != 0:
            partner_type = "one"
            partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
            partner_name = partner_obj.name
            sale = self.env['sale.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                 ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])

            total_payment_circulation = \
                self.env['account.payment'].get_paiement_circulation_partner(self.partner_filter_id)[0]

        else:
            partner_type = "all"
            sale = self.env['sale.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])

            pos = self.env['pos.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['paid', 'done', 'invoiced'])])
            # GET SOLDE PAIEMENT CIRCULATION
            partners = self.env['res.partner'].search([])
            somme = 0
            for p in partners:
                somme = self.env['account.payment'].get_paiement_circulation_partner(p.id)[0]
                total_payment_circulation += somme

        list = []
        list_all = []
        total_vente = 0
        somme_total = 0
        somme_avance = 0
        somme_rest = 0
        somme_vente = 0
        for s in sale:
            total_vente += int(s.amount_total)
            somme_vente += total_vente
            invoices = self.env['account.move'].search([('invoice_origin', '=', s.name)])
            list_art = []
            for inv in invoices:
                if not inv.is_invoice_cancel():
                    sl = self.env['account.move.line'].search([('move_id', '=', inv.id)])
                    for l in sl:
                        list_art.append({'produit': l.product_id.name, 'qty': l.quantity, 'unite': l.uom_id.name,
                                         'prix_unitaire': l.price_unit, 'subtotal': l.price_subtotal})
                    somme_total += inv.amount_total_signed
                    somme_rest += inv.get_reste()
                    somme_avance += inv.get_avance()

                    list.append({'client': inv.partner_id.name, 'article': list_art, 'facture': inv.name,
                                 'total': int(inv.amount_total), 'avance': int(inv.get_avance()),
                                 'reste': int(inv.get_reste()),
                                 'date_facture': inv.date_invoice.strftime('%d-%m-%Y'), 'origin': inv.invoice_origin,
                                 'etat': inv.state, 'total_vente': int(
                            total_vente)})  # 'time':str(s.date_invoice.hour)+":"+str(s.date_invoice.minute)
                    total_vente = 0

        total_vente = 0
        somme_total = 0
        somme_avance = 0
        somme_rest = 0
        somme_vente = 0
        for s in pos:
            total_vente += int(s.amount_total)
            somme_vente += total_vente
            invoices = self.env['account.move'].search([('invoice_origin', '=', s.name)])
            list_art = []
            for inv in invoices:
                if not inv.is_invoice_cancel():
                    sl = self.env['account.move.line'].search([('move_id', '=', inv.id)])
                    for l in sl:
                        list_art.append({'produit': l.product_id.name, 'qty': l.quantity, 'unite': l.uom_id.name,
                                         'prix_unitaire': l.price_unit, 'subtotal': l.price_subtotal})
                    somme_total += inv.amount_total_signed
                    somme_rest += inv.get_reste()
                    somme_avance += inv.get_avance()

                    list.append({'client': inv.partner_id.name, 'article': list_art, 'facture': inv.name,
                                 'total': int(inv.amount_total), 'avance': int(inv.get_avance()),
                                 'reste': int(inv.get_reste()),
                                 'date_facture': inv.date_invoice.strftime('%d-%m-%Y'), 'origin': inv.invoice_origin,
                                 'etat': inv.state, 'total_vente': int(
                            total_vente)})  # 'time':str(s.date_invoice.hour)+":"+str(s.date_invoice.minute)
                    total_vente = 0

        list_all.append({'list': list, 'somme_vente': int(somme_vente), 'somme_total': int(somme_total),
                         'somme_avance': int(somme_avance), 'somme_reste': int(somme_rest),
                         'partner_name': partner_name, 'partner_type': partner_type,
                         'depot': int(total_payment_circulation), 'solde': int(somme_rest - total_payment_circulation)})
        return list_all

    # Permet d'obtenir la liste des paiement en circulation
    def get_list_paiement_in_circulant_partner(self):
        list_all = []
        list = []
        list_payment_circulation = []
        partner_name = "ALL"
        partner_type = "one"
        total_payment_circulation = 0
        total = 0
        if self.partner_filter_id != 0:
            partner_type = "one"
            partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
            partner_name = partner_obj.name
            total_payment_circulation = self.env['account.payment'].get_paiement_circulation_partner(
                self.partner_filter_id)[0]
            if total_payment_circulation != 0:
                list.append({'partner': partner_obj.name, 'solde_in_circut': int(total_payment_circulation)})
                total += total_payment_circulation
            list_payment_circulation = self.env['account.payment'].get_list_paiement_circulation_partner(
                self.partner_filter_id)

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
                    list.append({'partner': p.name, 'solde_in_circut': int(somme), 'partner_type': part_type,'paiement':part_description})
                    total += somme

        list_all.append(
            {'list': list, 'total': int(total), 'partner_type': partner_type, 'partner_name': partner_name,
             'list_payment_circulation': list_payment_circulation})
        self.data_report = self.list_to_data_json(list_all)

        return {}

    def get_month(self):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[date.today().month - 1]
        return m + ' ' + str(date.today().year) + '  ' + str2charNumber(
            datetime.datetime.today().hour + 1) + 'H' + str2charNumber(datetime.datetime.today().minute)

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

    def print_operation_sale_customer(self):
        return self.env.ref('sale_hotel.sale_etat_list_report').report_action(self.id)

    def print_operation_invoice_customer(self):
        self.get_list_invoices_customer()
        return self.env.ref('sale_hotel.invoice_list_detail_report').report_action(self.id)

    def print_paiement_circulation_partner(self):
        self.get_list_paiement_in_circulant_partner()
        return self.env.ref('sale_hotel.paiement_circut_report').report_action(self.id)

    def print_operation_sale_customer_detail(self):
        return self.env.ref('sale_hotel.sale_etat_list_detail_report').report_action(self.id)

    def print_operation_sale_customer_detail_p(self, partner_id):
        self = self.with_context(partner=(partner_id))
        return self.env.ref('sale_hotel.sale_etat_list_detail_report').report_action(self.id)

    @api.model  # fonction pour rappel popup des vente non entièrement payé notify_info
    def cron_task_sale_order_amount_alert_msg(self):
        message = "Ces clients vous doivent: \n <br/>"
        title = "ATTENTION - PAIEMENT CLIENTS"
        partner_custom = self.env['res.partner'].search([])
        total = 0
        for p in partner_custom:
            total = 0
            sales = self.env['sale.order'].search(
                [('partner_id', '=', p.id), ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])
            test_file = False
            for s in sales:
                if s.get_reste() != 0:
                    test_file = True
                    total += s.get_reste()

            if test_file:
                message = message + "" + p.name + " / Montant " + str(
                    self.separateur_millier_with_vide(total, ' ')) + str(
                    self.currency_id.symbol or "FCFA") + "\n<br/>"
        self.env.user.notify_info(message=message, title=title, sticky="red")  # Envoie notification popup
        return True

    def get_avance(self):
        invoices = self.env['account.move'].search([('invoice_origin', '=', self.name)])
        avance = 0
        residual = 0
        total = 0
        if invoices:
            for inv in invoices:
                if inv.state == 'posted':  # inv.amount_residual == 0:  and inv.invoice_payment_state == "paid"
                    total += inv.amount_total_signed
                    residual += inv.amount_residual
            # reste = total - residual

            avance = self.amount_total - residual
        else:
            avance = 0
        return avance

    def get_reste(self):
        invoices = self.env['account.move'].search([('invoice_origin', '=', self.name)])
        reste = 0
        residual = 0
        total = 0
        if invoices:
            for inv in invoices:
                if inv.state == 'posted':  # inv.amount_residual == 0:  and inv.invoice_payment_state == "paid"
                    total += inv.amount_total_signed
                    residual += inv.amount_residual
            reste = residual
        else:
            reste = self.amount_total
        return reste

    total_amount = fields.Float(string=_("Total Vente"), help="")
    sale_discount = fields.Float(string=_("Remise"), digits=dp.get_precision('sale_hotel'), default=0, help="")
    amount_to_get = fields.Float(string=_("Montant visé"), default=0, help="")

    @api.onchange("order_line", "amount_total")
    def onchange_order_line(self):
        som = 0
        amount_tax = 0
        for order in self.order_line:
            som += order.product_uom_qty * order.price_unit
            for od in order.tax_id:
                amount_tax += order.price_unit * order.product_uom_qty * od.amount / 100
        self.total_amount = som + amount_tax

    @api.onchange("sale_discount", "amount_total")
    def onchange_sale_discount(self):
        self.amount_to_get = self.total_amount - round(self.total_amount * self.sale_discount / 100, 2)

    @api.onchange("amount_to_get", "amount_total")
    def onchange_amount_to_get(self):
        if self.amount_total != 0 and self.total_amount:
            self.sale_discount = ((self.total_amount - self.amount_to_get) * 100) / self.total_amount

    def update_sale_discount(self):
        if self.amount_total != 0:
            for order in self.order_line:
                if (
                        order.price_unit - order.price_unit * self.sale_discount / 100) >= order.product_id.price_unit_limit:
                    order.write({'discount': self.sale_discount})
                else:
                    self.env.user.notify_info(
                        message="Attention Cette remise induit le prix unitaire de vente de l'article " + (
                                order.product_id.name or "") + " inférieur au prix limit autorisé",
                        title="PRIX LIMIT",
                        sticky="red")
                    raise ValidationError(_("Attention cette remise induit le prix unitaire de l'article " + str(
                        order.product_id.name or "") + " inférieur au prix limit autorisé, veuillez modifier"))

    def set_sale_cancel(self):
        som = 0
        for rec in self:
            invoices = self.env['account.move'].search([('invoice_origin','=',rec.name)])
            for inv in invoices:
                som += inv.amount_total_signed
            if som == 0:
                rec.write({'state': 'cancel','status':'sale'})
            else:
                raise Warning(_("Attention, vous devriez d'abord inverser les factures lié à cette vente et vous essurez que le stock est retourné avant d'annuler la vente"))


    # @api.model
    def verif_invoice_paid(self):
        sales = self.env['sale.order'].search([('status', 'in', ['deliver_not_paid', 'sale'])])
        total = 0
        for s in sales:
            invoices = self.env['account.move'].search(
                [('invoice_origin', '=', s.name), ('type', 'in', ['out_invoice', 'out_refund'])])
            for inv in invoices:
                if inv.state == 'posted' and inv.invoice_payment_state == "paid":  # inv.amount_residual == 0:
                    total += inv.amount_total_signed

            if total == 0:
                s.write({'status': 'deliver_not_paid'})
            else:
                s.write({'status': 'deliver'})
            total = 0
        return {}

    # avoir le details des ventes et versement d'un un client
    def get_operation_sale_payment_customer_partner(self):
        partners = self.env['res.partner'].search([])
        list = []
        list_partner = []
        for p in partners:
            sale = self.env['sale.order'].search([('partner_id', '=', p.id)])
            list_vente = []
            for s in sale:
                list_art = []
                sl = self.env['sale.order.line'].search([('order_id', '=', s.id)])
                for l in sl:
                    list_art.append(
                        {'produit': l.product_id.name, 'qty': l.product_uom_qty, 'unite': l.product_uom.name,
                         'prix_unitaire': l.price_unit})

                list_vente.append(
                    {'client': s.partner_id.name, 'article': list_art, 'vente': s.name, 'montant': s.amount_total,
                     'date_vente': parser.parse(s.date_order).strftime('%Y-%m-%d'),
                     'time': s.date_order[11:16]})

            list_partner.append({'partner': p.name, 'liste_vente': list_vente})
        list.append({'list_partner': list_partner})
        return list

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


class SaleOrderLine(models.Model):
    """
    """
    _inherit = "sale.order.line"

    # @api.model
    # def create(self, vals):
    #     res = super(SaleOrderLine, self).create(vals)
    #     if res.product_id.type == "product" and self.get_product_qty(res.order_id.stock_location_id.id,
    #                                                                  res.product_id.id) - res.product_uom_qty <= 0:
    #         raise Warning(_("Stock " + res.product_id.name + " insuffisant. Stock disponible: " + str(
    #             self.get_product_qty(res.order_id.stock_location_id.id, res.product_id.id))))
    #     return res

    # @api.onchange("price_unit")
    # def onchange_product_id(self):
    #     if self.product_id and self.price_unit < self.product_id.price_unit_limit:
    #         self.env.user.notify_info(message="Attention le prix unitaire de vente de l'article " + (
    #                 self.product_id.name or "") + " est inférieur au prix limit autorisé", title="PRIX LIMIT",
    #                                   sticky="red")

    discount = fields.Float(string='Discount (%)', digits=dp.get_precision('sale_hotel'), default=0.0)

    status = fields.Selection([
        ('deliver', 'Livré payé'),
        ('deliver_not_paid', 'Livré non payé'),
        ('sale', 'sale'),
        ('not_delived_not_paid', 'Non Livré non payé'),
        ('cancel', 'Annuler'),
    ], string='Status', related="order_id.status", store=True,
        default='sale')

    # work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
    #                                 related="order_id.work_place_id", store=True, help="")

    # @api.onchange("product_id")
    # def onchange_pricelist(self):
    #     if self.order_id.pricelist_id:
    #         for line in self.order_id.pricelist_id.item_ids:
    #             if self.product_id.product_tmpl_id.id == line.product_tmpl_id.id:
    #                 self.price_unit = line.fixed_price
    #

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)