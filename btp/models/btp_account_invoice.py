# -*- coding: utf-8 -*-

'''
Created on 14 Juin. 2018

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import logging
from . import integerToWord
_logger = logging.getLogger(__name__)

class BTPAccountInvoice(models.Model):
    """

    """

    # _inherit = "account.invoice"
    _inherit = "account.move"


    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                     translate=True, help="") #readonly=False, store=True,
    task_decompte_id = fields.Many2one("project.task", string=_("Tâche Decompte"), help="")
    activity_decompte_id = fields.Many2one("project.activity", string=_("Activité Decompte"), help="")
    decompte_number = fields.Char(string=_("Numero décompte"), help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé"), default=0, compute="compute_rate_decompte_advance", store=True, help="")
    decompte_id = fields.Many2one("decompte.invoice", string=_("Décompte"), help="")
    type_decompte_generate = fields.Selection([('single', 'Decompte Partielle'),
                                              ('global', 'Decompte global')], string=_("Type Facture decompte généré"),
                                             default="single", help="")

    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),
                                store=True, help="Indique le budget lié au projet")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la position budgetaire")


    def get_amount_untaxed_without_coef_eloigment(self):
        total = 0
        for line in self.invoice_line_ids:
            if line.product_id.id != self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                total += line.price_subtotal
        return total

    
    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(self.amount_total))
        chn = chn + " FRANCS " + symbol
        self.amount_ttc_letter = chn

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + " FRANCS " + symbol
        return chn


    def compute_rate_decompte_advance(self):
        total_decompte = 0
        decomptes = self.env['decompte.invoice'].search([('project_id','=',self.project_id.id),('state','=','close')])
        for dec in decomptes:
            total_decompte = total_decompte + dec.amount_advance_actual
        if self.project_id.sale_order_id and  self.project_id.sale_order_id.amount_untexed != 0:
            self.rate_decompte_advance = total_decompte/self.project_id.sale_order_id.amount_untexed * 100

    def get_line_retenus_in_decompte(self):
        ligne = []
        list_all = []
        total = 0
        test_ret = False
        for line in self.decompte_id.decompte_retenus_ids:
            ligne.append({'name':line.name,'description':line.description,'amount':line.amount,'paiement':line.caution_id.account_payment_id.name,'date':line.caution_id.account_payment_id.date.strftime('%d-%m-%Y')})
            total = total + line.amount
        if total != 0:
            test_ret = True
        list_all.append({'ligne':ligne,'total_ret':int(total),'total_net':int(self.amount_total-total),'test_ret':True})
        return list_all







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

    def tax_value_filter(self, value):
        return value[0:len(value)-5]


    def button_print_invoice(self):
        return self.env.ref('btp.btp_invoice_report').report_action(self.id)

    def button_print_decompte_invoice(self):
        if self.decompte_id:
            return self.env.ref('btp.btp_decompte_report').report_action(self.decompte_id.id)

    def button_print_invoice_purchase(self):
        return self.env.ref('btp.btp_purchase_report').report_action(self.id)

    def button_print_decompte_invoice(self):
        return self.env.ref('btp.btp_decompte_invoice_report').report_action(self.id)


    def action_post(self):
        res = super(BTPAccountInvoice, self).action_post()
        # for line in self.invoice_line_ids:
        #     if line.sale_line_id.task_id:
        #         line.sale_line_id.task_id.write({'rate_decompte_advance': line.sale_line_id.task_id.rate_decompte_advance + self.rate_decompte_advance})
        if self.project_id and self.type in ['out_invoice']:
            for activity in self.project_id.activity_ids:
                activity.compute_rate_decompte_advance()
            self.project_id.compute_rate_decompte_advance()
        return res

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id




class BTPAccountInvoiceLine(models.Model):
    """

    """

    # _inherit = "account.invoice.line"
    _inherit = "account.move.line"

    sale_line_id = fields.Many2one("sale.order.line", string=_("ligne commande"), help="")
    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    rate = fields.Float(string=_("Taux"), default=0, help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé"), help="")
    decompte_line_id = fields.Many2one("decompte.invoice.line", string=_("Ligne décompte"), help="")
    is_line_retenu = fields.Boolean(default=False)

    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),
                                store=True, help="Indique le budget lié au projet")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la position budgetaire")


    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id




class AccountPayment(models.Model):
    """ """
    _inherit = "account.payment"

    project_id = fields.Many2one("project.project", string=_("Projet"), help="Indique le projet par rapport auquel on fait le payment")


class AccountBudgetLine(models.Model):
    """"""
    _inherit = "crossovered.budget.lines"

    m_prac_amount = fields.Float(string=_("Real Montant"), help="")


class AccountBudgetPost(models.Model):
    """"""
    _inherit = "account.budget.post"


    def actual_list_account_by_radical(self):
        def _check_dynamic_account(self):
            final_accounts = list()
            for rec in self:

                final_accounts.extend(rec.add_account_ids.ids)

                for incl_selector in rec.incl_account_selector_ids:
                    final_accounts.extend(self.env['account.account'].sudo().search(
                        [('code', '=like', incl_selector.account_prefix + "%"),
                         ('company_id', '=', self.env.user.company_id.id)
                         ]).ids)

                for excl_selector in rec.excl_account_selector_ids:
                    ids_to_remove = self.env['account.account'].sudo().search(
                        [('code', '=like', excl_selector.account_prefix + "%"),
                         ('company_id', '=', self.env.user.company_id.id)
                         ]).ids
                    for c_id in ids_to_remove:
                        final_accounts.remove(c_id)

                if len(final_accounts) == 0:
                    raise ValidationError(_('Your selection have no provided accounts'))

                rec.with_context(is_dynamic_account_budget=True).write({'account_ids': [(6, 0, final_accounts)]})

                final_accounts.clear()



class AccountAcount(models.Model):
    """"""
    _inherit = "account.account"

    def add_len_code_account(self):
        accounts = self.env['account.account'].search([])
        print("GGGGGGGGG..........."+str(len(accounts)))
        for ac in accounts:
            if len(ac.code) <= 6:
                ac.write({'code':ac.code+"00"})
                print("ACCOUNT......."+str(ac.code))
        self.env.cr.commit()
        return {}