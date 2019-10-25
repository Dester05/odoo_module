# -*- coding: utf-8 -*-

# -*- coding: utf-8 -*-

'''
Created on 04 Sep. 2019

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from . funtions import *
import json
import logging

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    """
        Class Dry Cleaning
    """

    _inherit = "sale.order"

    @api.model
    def create(self, vals_list):
        res = super(ResPartner, self).create(vals_list)
        if res.partner_id.phone == False or len(res.partner_id.phone) == 0:
            res.partner_id.write({'phone':res.phone_partner})
        num_ticket = self.env['ir.sequence'].next_by_code('drycleaning.sale.number')
        res.write({'ticket_number':num_ticket})
        return res

    report_deb_date = fields.Date()
    report_end_date = fields.Date()
    ticket_number = fields.Char(string=_("N° Ticket"), help="")
    phone_partner = fields.Char(string=_("Téléphone Client"), help="")

    state = fields.Selection([
        ('draft', 'Quotation'),
        ('sent', 'Quotation Sent'),
        ('sale', 'Sales Order'),
        ('done', 'Locked'),
        ('deliver', 'Livré'),
        ('cancel', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, track_visibility='onchange', track_sequence=3,
        default='draft')


    @api.onchange("partner_id")
    def onchange_partner_id(self):
        self.phone_partner = self.partner_id.phone
        self.partner_invoice_id = self.partner_id.id
        self.partner_shipping_id = self.partner_id.id
        self.pricelist_id = self.env.ref('product.list0').id

    def set_deliver(self):
        self.write({'state':'deliver'})


    def set_sale(self):
        self.write({'state':'sale'})

    # avoir le details des ventes dans une periode
    def get_operation_sale_customer(self):
        sale = self.env['sale.order'].search([('date_order', '>=', self.report_deb_date),('date_order','<=',self.report_end_date),('company_id','=', self.env.user.company_id.id),('state','in',['sale','deliver'])])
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

            list.append({'client': s.partner_id.name, 'article': list_art, 'vente': s.name, 'montant': s.amount_total,
                         'date_vente': s.date_order.strftime('%d-%m-%Y'),'time':str(s.date_order.hour)+":"+str(s.date_order.minute)})
        list_all.append({'list':list,'total':som})
        return list_all


    def print_operation_sale_customer(self):
        return self.env.ref('drycleaning.drycleaning_etat_sale_list').report_action(self.id)


    def print_operation_sale_customer_detail(self):
        return self.env.ref('drycleaning.drycleaning_etat_sale_list_detail').report_action(self.id)

    def print_ticket(self):
        # return self.env.ref('drycleaning.drycleaning_sale_ticket_report').report_action(self.id)
        return self.env.ref('drycleaning.drycleaning_sale_ticket_report2').report_action(self.id)

    @api.model  # fonction pour rappel popup des vente non entièrement payé notify_info
    def cron_task_sale_order_amount_alert_msg(self):
        message = "Ces clients vous doivent: \n <br/>"
        title = "ATTENTION - PAIEMENT CLIENTS"
        sales = self.env['sale.order'].search([('state', 'in', ['sent','sale'])])
        test_file = False
        for s in sales:
            # if t.date_deadline and (parser.parse(date.today().strftime('%Y-%m-%d')) >= (
            #         parser.parse(t.date_deadline.strftime('%Y-%m-%d')) - timedelta(days=5))) and (
            #         t.date_deadline >= date.today()):
            if s.get_reste() != 0:
                message = message + "" + s.partner_id.name + " / Montant " + str(self.separateur_millier_with_vide(s.get_reste(), ' ')) +"FCFA\n<br/>"
                test_file = True
        if test_file:
            self.env.user.notify_info(message=message, title=title, sticky="red")  # Envoie notification popup
        return True

    @api.model  # fonction pour rappel popup des vente à écheance dépassé notify_info
    def cron_task_sale_order_date_alert_msg(self):
        message = "Ces clients ont des vêtements à écheance arrivé ou dépassé : \n <br/>"
        title = "ATTENTION - ECHEANCE VENTE"
        sales = self.env['sale.order'].search([('state', 'in', ['sent', 'sale'])])
        test_file = False
        for s in sales:
            if s.validity_date  <= date.today():
            # if s.get_reste() != 0: (parser.parse(date.today().strftime('%Y-%m-%d')) self.separateur_millier_with_vide(s.amount_total,' ')
                message = message + "" + s.partner_id.name + " / Vente " + s.name+ " / Echeance "+ str(s.validity_date.strftime('%d-%m-%Y')) + "\n<br/>"
                test_file = True
        if test_file:
            self.env.user.notify_info(message=message, title=title, sticky="red")  # Envoie notification popup
        return True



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


    def get_avance(self):
        invoices = self.env['account.invoice'].search([('origin','=',self.name)])
        avance = 0
        residual = 0
        for inv in invoices:
            residual += inv.residual
        avance = self.amount_total - residual
        return avance

    def get_reste(self):
        invoices = self.env['account.invoice'].search([('origin', '=', self.name)])
        reste = 0
        residual = 0
        for inv in invoices:
            residual += inv.residual
        reste = residual
        return reste


    def action_confirm(self):
        res = super(ResPartner, self).action_confirm()
        # invoice_action = self.env.ref('sale.action_view_sale_advance_payment_inv')
        # action = invoice_action.read()[0]
        invoice = self.env['account.invoice'].create({'partner_id':self.partner_id.id,
                                                      'date_invoice':self.date_order.strftime('%Y-%m-%d'),
                                                      'date_due':self.validity_date,
                                                      'currency_id':self.currency_id.id,
                                                      'origin':self.name,
                                                      'type': 'out_invoice',
                                                      'journal_id':self.env['account.invoice'].default_get(['journal_id'])['journal_id'],
                                                      'company_id':self.company_id.id,
                                                      'account_id': self.partner_invoice_id.property_account_receivable_id.id})
        for line in self.order_line:
            invoice_line = self.env['account.invoice.line'].create({'product_id':line.product_id.id,
                                                                    'name':line.name,
                                                                    'quantity':line.product_uom_qty,
                                                                    'price_unit':line.price_unit,
                                                                    'discount':line.discount,
                                                                    'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                    'invoice_id':invoice.id})
        self.write({'invoice_status': 'invoiced'})
        invoice.action_invoice_open()
        return self.action_view_invoice()

    total_amount = fields.Float(string=_("Total Vente"), help="")
    sale_discount = fields.Float(string=_("Remise"), default=0, help="")
    amount_to_get = fields.Float(string=_("Montant visé"), default=0, help="")


    @api.onchange("order_line")
    def onchange_order_line(self):
        som = 0
        for order in self.order_line:
            som += order.product_uom_qty * order.price_unit
        self.total_amount = som


    @api.onchange("sale_discount")
    def onchange_sale_discount(self):
        self.amount_to_get = self.total_amount - round(self.total_amount * self.sale_discount/100, 2)


    @api.onchange("amount_to_get")
    def onchange_amount_to_get(self):
        if self.amount_total != 0:
            self.sale_discount = ((self.total_amount - self.amount_to_get) * 100)/self.total_amount


    def update_sale_discount(self):
        for order in self.order_line:
            order.write({'discount': self.sale_discount})





class DrycleaningSaleOrderLine(models.Model):
    """

    """
    _inherit = "sale.order.line"


    @api.onchange("product_id")
    def onchange_product_id(self):
        self.price_unit = self.product_id.list_price
