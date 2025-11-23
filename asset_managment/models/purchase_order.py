# -*- coding: utf-8 -*-

'''
Created on 12 Octobre. 2022

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    """ """
    _inherit = "purchase.order"

    request_need_ids = fields.Many2many("request.need.asset", string=_("Besoins"), help="")
    acquisition_acte = fields.Selection([('purchase_order',"Bon de commande"),
                                         ('direct_purchase',"Achat direct"),
                                         ('market',"Marché")], default="purchase_order",  string=_("Type Acte d'acquisition"), help="")
    reference_acte = fields.Char(string=_("Reference Acte"), help="")

    tax_ir_ids = fields.Many2many("account.tax", string=_("Taxes IR/IS"))

    department_id = fields.Many2one("hr.department", string=_("Direction"), index=True)
    service_id = fields.Many2one("hr.service", string=_("Structure"), index=True)

    regime_id = fields.Many2one("partner.regime", string=_("Regime"), help="")
    move_acquisition_id = fields.Many2one("account.move", string=_("Pièce Comptable acquisition"))

    amount_tax_ir = fields.Float(string=_("Taxe IR"), compute="_compute_tax_ir", store=True)
    net_to_paid = fields.Float(string=_("Net à Percevoir"), compute="_compute_tax_ir", store=True)



    def get_tax_ir(self):
        som = 0
        for rec in self:
            for line in rec.tax_ir_ids:
                som += line.amount * rec.amount_untaxed / 100
        if som == 0:
            return self.get_tax_ir2()
        return round(som)

    def get_tax_ir2(self):
        som = 0
        for rec in self:
            for order in rec.order_line:
                for line in order.tax_ir_ids:
                    som += line.amount * order.price_subtotal / 100
        return round(som)

    @api.depends("amount_total", "amount_untaxed", "order_line.price_subtotal", "write_date")
    def _compute_tax_ir(self):
        for rec in self:
            rec.amount_tax_ir = rec.get_tax_ir()
            if rec.get_tax_ir() == 0:
                rec.net_to_paid = rec.amount_total
            else:
                rec.net_to_paid = rec.amount_untaxed - rec.get_tax_ir()


    def get_tax_ir_name(self):
        nom = ""
        check = False
        if len(self.tax_ir_ids) != 0:
            for rec in self:
                for line in rec.tax_ir_ids:
                    nom += line.name
            return nom
        else:
            for rec in self:
                for order in rec.order_line:
                    for line in order.tax_ir_ids:
                        nom += line.name
                        check = True
                        break
                    if check:
                        break
                return nom
        return nom

    def get_tax_tva(self):
        som = 0
        for rec in self:
            for order in rec.order_line:
                for line in order.taxes_id:
                    som += line.amount * order.price_subtotal / 100
        return round(som)


    @api.onchange("partner_id")
    def onchange_partner_regime(self):
        if self.partner_id.regime_id:
            self.regime_id = self.partner_id.regime_id.id


    def button_confirm(self):
        if self.request_need_ids:
            for line in self.request_need_ids:
                line.action_close()

        self.generate_patrimoine()
        return super(PurchaseOrder, self).button_confirm()

    def generate_patrimoine(self):
        for rec in self:
            for line in rec.order_line:
                cpt = 1
                categ = self.env['asset.managment.category'].search([('categ_id', '=', line.product_id.categ_id.id)],
                                                                    limit=1)
                if line.product_id.type == 'product' and categ:
                    patrimoine = self.env['asset.managment'].create({'product_id':line.product_id.id,
                                                                     'name': line.product_id.name + str(cpt),
                                                                     'status':'good',
                                                                     'type': line.product_id.type,
                                                                     'category_id':categ.id,
                                                                     'original_value': line.price_subtotal,
                                                                     'acquisition_date': rec.date_order.strftime('%Y-%m-%d'),
                                                                     'commissioning_date': rec.date_order.strftime('%Y-%m-%d'),
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     })
                    cpt += 1
        return {}
    
    def button_print_quotation_mercurial(self):
        return self.env.ref('asset_managment.purchase_mercurial_report').report_action(self.id)

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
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

    def generate_move_line_acquisition(self):
        if self.get_tax_ir() == 0:
            self.action_create_invoice()
        else:
            for rec in self:
                journal_domain = [
                    ('type', '=', 'purchase'),
                    ('company_id', '=', self.company_id.id),
                ]
                move_acq = False
                # if rec.move_acquisition_id:
                # account_asset = rec.account_asset_id
                account_suplier_vendor_id = self.env['account.account'].search([('code','ilike','4011%')], limit=1)
                account_tva_recuperable_sur_immo_id = self.env['account.account'].search([('code','ilike','4451%')], limit=1)
                account_tva_retenu_src_immo_id = self.env['account.account'].search([('code','ilike','447810%')], limit=1)
                account_air_prestation_id = self.env['account.account'].search([('code','ilike','4478211%')], limit=1)
                default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)

                # line = self.env['account.move.line'].search(
                #     [('asset_id', '=', rec.id), ('account_id', '=', account_asset.id)], limit=1)
                account_analytic_id = False
                amount_credit = self.amount_untaxed
                value = []
                if not rec.move_acquisition_id:
                    # if rec.account_analytic_id:
                        # account_analytic_id = rec.account_analytic_id.id
                    move_acq = self.env['account.move'].create({'ref':"ACQUISITION "+rec.name,
                                                                'date':rec.date_order,
                                                                # 'type':'in_invoice',
                                                                'invoice_date':rec.date_order,
                                                                'journal_id': default_journal_id.id,
                                                                'currency_id': rec.company_id.currency_id.id,
                                                                # 'partner_id': 56,
                                                                })

                    for line in self.order_line:
                        expense_account = False
                        account_analytic_id = False
                        if line.product_id.property_account_expense_id:
                            expense_account = line.product_id.property_account_expense_id.id
                        else:
                            expense_account = line.product_id.categ_id.property_account_expense_categ_id.id
                        if line.account_analytic_id:
                            account_analytic_id = line.account_analytic_id.id
                        value.append((0, 0, {'account_id': expense_account, 'analytic_account_id': account_analytic_id,
                                             'name': line.order_id.name + " " + (line.name), 'debit': line.price_subtotal,
                                             }))

                    if self.amount_tax != 0:
                        value.append((0, 0, {'account_id': account_tva_recuperable_sur_immo_id.id,
                                             'name': account_tva_recuperable_sur_immo_id.name,
                                             'debit': self.amount_tax,
                                             }))
                        value.append((0, 0, {'account_id': account_tva_retenu_src_immo_id.id,
                                             'name': account_tva_retenu_src_immo_id.name,
                                             'credit': self.amount_tax,
                                             }))

                    if self.amount_tax_ir != 0:
                        value.append((0, 0, {'account_id': account_air_prestation_id.id,
                                             'name': account_air_prestation_id.name,
                                             'credit': self.amount_tax_ir,
                                             }))
                        amount_credit = amount_credit - self.amount_tax_ir


                    value.append((0, 0, {'account_id': account_suplier_vendor_id.id, 'name': rec.partner_id.name, 'credit': amount_credit}))

                    _logger.info("value........"+str(value))

                    move_acq.write({'line_ids': value})
                    move_acq._compute_amount()
                    # move_acq.action_post()
                    rec.move_acquisition_id = move_acq
                else:
                    move_acq = rec.move_acquisition_id
                    move_acq.write({'line_ids':[((5, 0))]})
                    for line in self.order_line:
                        expense_account = False
                        account_analytic_id = False
                        if line.product_id.property_account_expense_id:
                            expense_account = line.product_id.property_account_expense_id.id
                        else:
                            expense_account = line.product_id.categ_id.property_account_expense_categ_id.id
                        if line.account_analytic_id:
                            account_analytic_id = line.account_analytic_id.id
                        value.append((0, 0, {'account_id': expense_account, 'analytic_account_id': account_analytic_id,
                                             'name': line.order_id.name + " " + (line.name), 'debit': line.price_subtotal,
                                             }))

                    if self.amount_tax != 0:
                        value.append((0, 0, {'account_id': account_tva_recuperable_sur_immo_id.id,
                                             'name': account_tva_recuperable_sur_immo_id.name,
                                             'debit': self.amount_tax,
                                             }))
                        value.append((0, 0, {'account_id': account_tva_retenu_src_immo_id.id,
                                             'name': account_tva_retenu_src_immo_id.name,
                                             'credit': self.amount_tax,
                                             }))
                    if self.amount_tax_ir != 0:
                        value.append((0, 0, {'account_id': account_air_prestation_id.id,
                                             'name': account_air_prestation_id.name,
                                             'credit': self.amount_tax_ir,
                                             }))
                        amount_credit = amount_credit - self.amount_tax_ir

                    value.append((0, 0, {'account_id': account_suplier_vendor_id.id, 'name': rec.partner_id.name, 'credit': amount_credit}))

                    move_acq.write({'line_ids': value})
                    move_acq._compute_amount()


                action_vals = {
                    'name': _('Ecriture Achat'),
                    'domain': [('id', 'in', rec.move_acquisition_id.ids)],
                    'res_model': 'account.move',
                    'view_id': False,
                    'type': 'ir.actions.act_window',
                }
                if len(move_acq) == 1:
                    action_vals.update({'res_id': rec.move_acquisition_id.id, 'view_mode': 'form'})
                else:
                    action_vals['view_mode'] = 'tree,form'
                return action_vals


class PurcharseOrderLine(models.Model):
    """

    """
    _inherit = "purchase.order.line"

    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    ref_mercurial = fields.Char(string=_("Ref Mercurial"), index=True)


    @api.onchange("product_id")
    def onchange__prod(self):
        for rec in self:
            rec.ref_mercurial = rec.product_id.default_code
