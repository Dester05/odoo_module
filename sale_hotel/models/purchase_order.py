# -*- coding: utf-8 -*-

'''
Created on 10 Mai. 2019

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . function import *
import logging
import json
_logger = logging.getLogger(__name__)

class SaleMajPurchase(models.Model):
    """
    """
    _inherit = "purchase.order"

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    readonly=False, store=True, translate=True, help="")
    purchase_number = fields.Char(string=("Commande N°"), readonly=True,
                                  help="Indique le numero d'un bon d'achat fournisseur")
    date_validate_purchase = fields.Date(string=_("Date Bon d'Achat"),
                                         readonly=False, help="Indique la date a laquelle on a valider la commande")

    user_id = fields.Many2one("res.users", string=_("Suivi par"), default=lambda self: self.env.user,
                              help="Personne qui suit la commande")
    validate_user_id = fields.Many2one("res.users", string=_(u"Validé par"),
                                       help=u"Personne ayant validé la demande de prix en bon d'achat")
    memo = fields.Char(string=_("Mémo"), help="donner une indication sur l'origine de la commande")
    
    report_deb_date = fields.Date()
    report_end_date = fields.Date()

    partner_filter_id = fields.Integer(default=0)

    status = fields.Selection([
        ('deliver', 'Livré payé'),
        ('deliver_not_paid', 'Livré non payé'),
        ('purchase', 'Purchase')
    ], string='Status', readonly=True, index=True, copy=False, default='purchase', tracking=True)

    data_report = fields.Char()

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)

    # Fonction transformant les données json (chaine de caractère) en list ou dictionnaire
    
    def report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.data_report)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)
    
    def list_to_data_json(self, list_value):
        return json.dumps(list_value)


    
    def button_confirm(self):
        self.validate_user_id = self.env.user.id
        self.date_validate_purchase = date.today()
        sequence_po_number = self.env['ir.sequence'].next_by_code('purchase.maj.order')
        self.purchase_number = sequence_po_number

        # for line in self.order_line:
        #     line.product_id.write({'price_unit_limit':line.price_unit + line.price_unit*line.product_id.coefficient_margin/100,
        #                            'last_date_maj_price_limit':date.today(),
        #                            }) #'list_price':(line.price_unit + line.price_unit*line.product_id.coefficient_margin/100)*1.05

        res_users = self.env['res.users'].search([])
        try:
            partner_to_subscribe = set()
            for rs in res_users:
                if self.env.ref("sale_hotel.group_manager").id in rs.groups_id.ids or self.env.ref(
                        "sale_hotel.group_financial").id in rs.groups_id.ids or self.env.ref(
                    "sale_hotel.group_dg").id in rs.groups_id.ids:
                    partner_to_subscribe.add(rs.partner_id.id)

            self.message_subscribe(partner_ids=list(partner_to_subscribe))

            self.message_post_with_view('sale_hotel.lgd_purchase_approbation_template',
                                        values={'purchase_name': self.name,
                                                'project': (self.project_id.name or ""),
                                                'user': (self.user_id.name or ""),
                                                'date': self.date_order.strftime('%d-%m-%Y')})

        except:
            _logger.warning(
                _("Impossible d'envoyer la notification aus responsables Projet Pour approbation !"))

        return super(SaleMajPurchase, self).button_confirm()

    def button_print_quotation(self):
        return self.env.ref('sale_hotel.sale_maj_purchase_report').report_action(self.id)

    
    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            chn = ""
            chn = integerToWord.printer(int(rec.amount_total))
            chn = chn + " " + rec.currency_id.symbol
            rec.amount_ttc_letter = chn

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
        return m+' '+str(date.today().year)+'  '+ str2charNumber(datetime.datetime.today().hour+1)+'H'+str2charNumber(datetime.datetime.today().minute)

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

    def set_deliver(self):
        stock = self.env['stock.picking'].search([('origin','=',self.name)])
        if stock:
            for s in stock:
                if s.state not in ['done']:
                    for line in s.move_ids_without_package:
                        line.write({'quantity_done':line.product_uom_qty})
                    s.button_validate()
        self.write({'status': 'deliver'})

    def set_deliver_not_paid(self):
        stock = self.env['stock.picking'].search([('origin', '=', self.name)])
        if stock:
            for s in stock:
                if s.state not in ['done']:
                    for line in s.move_ids_without_package:
                        line.write({'quantity_done': line.product_uom_qty})
                    s.button_validate()
        self.write({'status': 'deliver_not_paid'})

    @api.model  # fonction pour rappel popup des vente non entièrement payé notify_info
    def cron_task_purchase_order_amount_alert_msg(self):
        message = "Ces Fournisseurs sont en attente de leur paiement: \n <br/>"
        title = "ATTENTION - PAIEMENT FOURNISSEUR"
        partner_custom = self.env['res.partner'].search([])
        for p in partner_custom:
            total = 0
            purchase = self.env['purchase.order'].search(
                [('partner_id', '=', p.id), ('state', 'in', ['sent', 'purchase', 'deliver', 'deliver_not_paid'])])
            test_file = False
            for pur in purchase:
                invoices = self.env['account.invoice'].search([('origin', '=', pur.name)])
                for iv in invoices:
                    if iv.state in ['open', 'in_payment']:
                        test_file = True
                        total += iv.amount_total
            if test_file:
                message = message + "" + p.name + " / Montant " + str(
                    self.separateur_millier_with_vide(total, ' ')) + str(
                    self.currency_id.symbol or "FCFA") + "\n<br/>"
        self.env.user.notify_info(message=message, title=title, sticky="red")  # Envoie notification popup
        return True


    def get_reste(self):
        invoices = self.env['account.move'].search([('invoice_origin', '=', self.name)])
        reste = 0
        residual = 0
        if invoices:
            for inv in invoices:
                residual += inv.residual
            reste = residual
        else:
            reste = self.amount_total
        return reste

    def update_price_unit_limit(self):
        for line in self.order_line:
            line.product_id.write({'price_unit_limit':line.price_unit + line.price_unit*line.product_id.coefficient_margin/100,
                                   'last_date_maj_price_limit':date.today(),
                                   })
        # self.env['product.template'].update_price_unit_limit()


    # Permet d'obtenir la liste des achat des / d'un fournisseur
    def get_operation_purchase_supplier(self):

        partner_name = "ALL"
        purchase = None
        if self.partner_filter_id != 0:
            partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
            partner_name = partner_obj.name
            purchase = self.env['purchase.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid']),
                 ('partner_id', '=', self.partner_filter_id)])
        else:
            purchase = self.env['purchase.order'].search(
                [('date_order', '>=', self.report_deb_date), ('date_order', '<=', self.report_end_date),
                 ('company_id', '=', self.env.user.company_id.id),
                 ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid'])])
        list = []
        list_all = []
        som = 0
        for p in purchase:
            list_art = []
            sl = self.env['purchase.order.line'].search([('order_id', '=', p.id)])
            for l in sl:
                list_art.append(
                    {'produit': l.product_id.name, 'qty': l.product_qty, 'unite': l.product_uom.name,
                     'prix_unitaire': l.price_unit})
            som += p.amount_total

            list.append(
                {'client': p.partner_id.name, 'article': list_art, 'vente': p.name, 'montant': int(p.amount_total),
                 'date_vente': p.date_order.strftime('%d-%m-%Y'),
                 'time': str(p.date_order.hour) + ":" + str(p.date_order.minute)})
        list_all.append({'list': list, 'total': int(som), 'partner': partner_name})
        return list_all


    def get_list_invoices_supplier(self):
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

        for j in list_day:
            if self.partner_filter_id != 0:
                partner_type = "one"
                partner_obj = self.env['res.partner'].browse(self.partner_filter_id)
                partner_name = partner_obj.name
                purchase = self.env['purchase.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id), ('partner_id', '=', self.partner_filter_id),
                     ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])
                payment_circulation = self.env['account.payment'].get_paiement_circulation_partner_day(
                    self.partner_filter_id, j)
                total_payment_circulation = total_payment_circulation + payment_circulation

            else:
                partner_type = "all"
                purchase = self.env['purchase.order'].search(
                    [('date_order', '>=', j), ('date_order', '<=', j),
                     ('company_id', '=', self.env.user.company_id.id),
                     ('state', 'in', ['sale', 'deliver', 'deliver_not_paid'])])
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

            for p in purchase:
                total_vente += int(p.amount_total)
                somme_vente += total_vente
                invoices = self.env['account.move'].search([('invoice_origin', '=', p.name)])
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
                                      'paiement': int(
                                          payment_circulation)})  # 'time':str(p.date_invoice.hour)+":"+str(p.date_invoice.minute)

                        total_vente = 0
                        payment_circulation = 0

                    if ligne.get('paiement') != 0 or ligne.get('total_vente') != 0 or ligne.get('total') != 0 or ligne.get('avance') != 0 or ligne.get('reste') != 0:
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

    def print_operation_purchase_supplier_detail(self):
        return self.env.ref('sale_hotel.purchase_etat_list_detail_report').report_action(self.id)

    def print_operation_invoice_suppliers(self):
        self.get_list_invoices_supplier()
        return self.env.ref('sale_hotel.invoice_supplier_list_detail_report').report_action(self.id)

    def set_purchase_cancel(self):
        som = 0
        for rec in self:
            invoices = self.env['account.move'].search([('invoice_origin', '=', rec.name)])
            for inv in invoices:
                som += inv.amount_total_signed
            if som == 0:
                rec.write({'state': 'cancel', 'status': 'cancel'})
            else:
                raise UserWarning(_(
                    "Attention, vous devriez d'abord inverser les factures lié à cet achat et vous essurez que le stock est retourné avant d'annuler l'achat"))
