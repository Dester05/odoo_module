# -*- coding: utf-8 -*-

'''
Created on 10 Mai. 2019

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser, relativedelta
from odoo.exceptions import *
import logging
import json
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class AccountAssert(models.Model):
    """ """
    _inherit = "account.asset"

    @api.model
    def create(self, vals):
        res = super(AccountAssert, self).create(vals)
        # if res.asset_managment_id:
        #     # seq = "IMMO" + res.account_asset_id.code[0:3] + self.env["ir.sequence"].next_by_code("assert.assert.number")
        #     seq = res.account_asset_id.code[0:4]+ "/" + res.asset_managment_id.department_id.code + "/" + res.asset_managment_id.service_id.code + "/" + \
        #           self.env["ir.sequence"].next_by_code("assert.assert.number")
        #     res.asset_managment_id.account_asset_ref = seq
        #     res.asset_managment_id.generate_qr_code()
        #     res.write({'ref': seq})
        # else:
        #     seq = "IMMO" + res.account_asset_id.code[0:3] + self.env["ir.sequence"].next_by_code("assert.assert.number")
        #     res.write({'ref': seq})
        res.asset_managment_id.compute_is_asset()
        return res


    ref = fields.Char(string=_("Réference"), related="asset_managment_id.account_asset_ref", store=True, index=True)
    observation = fields.Char(string=_("Observation"),)
    piece_number = fields.Char(string=_("N° Piece"), )
    partner_id = fields.Many2one("res.partner", string=_("Propriétaire"))
    is_import = fields.Boolean(default=False)
    asset_managment_id = fields.Many2one("asset.managment", string=_("Patrimoine lié"), help="")
    old_ref = fields.Char(string=_("Ref Manuel"), related="asset_managment_id.old_ref", store=True)
    category_id = fields.Many2one("asset.managment.category",string=_("Famille"), related="asset_managment_id.category_id", store=True)

    old_original_value = fields.Float(string=_("VO"), default=0, help="")
    new_original_value = fields.Float(string=_("VO reevalué"), default=0, help="")
    amort_anterieur_value = fields.Float(string=_("Amort Antérieur"), default=0, help="")
    new_amort_anterieur_value = fields.Float(string=_("Amort Antérieur Reevalué"), default=0, help="")
    duree_restante = fields.Float(string=_("Durée Restante"), help="")
    amort_value_exo = fields.Float(string=_("Valeur Exercice"), help="")

    delegation_id = fields.Many2one("asset.place.delegation", string=_("Delegation"))
    direction_id = fields.Many2one("asset.place.direction", string=_("Direction"))
    sector_id = fields.Many2one("asset.place.sector", string=_("Secteur"))
    antenna_id = fields.Many2one("asset.place.antenna", string=_("Antenne"))
    status = fields.Selection([('open','Encours'),
                               ('dispose','Cedé'),
                               ('sell','vendu')],default="open", string=_("Status"))
    invoice_cession_id = fields.Many2one("account.move", string=_("Facture Vente"))

    @api.onchange("account_asset_id","state")
    def onchange_asset_manag_id(self):
        for rec in self:
            rec.direction_id = rec.asset_managment_id.direction_id.id
            rec.sector_id = rec.asset_managment_id.sector_id.id
            rec.delegation_id = rec.asset_managment_id.delegation_id.id
            rec.antenna_id = rec.asset_managment_id.antenna_id.id



    def compute_depreciation_board(self):
        self.onchange_original_value()
        res = super(AccountAssert, self).compute_depreciation_board()
        self.compute_depreciation_board_asset()
        return res


    def get_last_move_depreciation_board_asset(self):
        m = False
        for rec in self:
            moves = self.env['account.move'].search([('asset_id','=',rec.id)], order="date desc")
            for mv in moves:
                m = mv
                break
        return m


    def compute_depreciation_board_asset(self):
        return {}
        # if self.prorata and self.method == "linear" and self.method_period == "12":
        #     last_chn = str(self.method_number)+"/"+str(self.method_number)
        #     fist_chn = "1/"+str(self.method_number)
        #     move_prorata = self.env['account.move'].search([('ref','like','prorata'),('asset_id','=',self.id)], limit=1)
        #     move_last = self.env['account.move'].search([('ref','like',last_chn),('asset_id','=',self.id)], limit=1)
        #     move_first = self.env['account.move'].search([('ref','like',fist_chn),('asset_id','=',self.id)], limit=1)
        #
        #     dte_15_year = str(self.prorata_date.year)
        #     dte_15_month = str(self.prorata_date.month)
        #     if len(dte_15_month) == 1:
        #         dte_15_month = "0"+dte_15_month
        #     dte_15_day = str(15)
        #     if len(dte_15_day) == 1:
        #         dte_15_day = "0"+dte_15_day
        #     dte_15 = dte_15_year+"-"+dte_15_month+"-"+dte_15_day
        #
        #     dte_15 = datetime.strptime(dte_15, "%Y-%m-%d")
        #     prorata_date = datetime.strptime(self.prorata_date.strftime('%Y-%m-%d'), "%Y-%m-%d")
        #
        #     r = relativedelta.relativedelta(self.first_depreciation_date, self.prorata_date)
        #
        #     if prorata_date >= dte_15:
        #         month_prorata = r.months
        #     else:
        #         month_prorata = r.months + 1
        #
        #     amount_year = move_first.amount_total
        #     amount_month = round(move_first.amount_total / 12)
        #     amount_prorata = round( (move_first.amount_total / 12) * month_prorata)
        #     amount_last = round(amount_year - amount_prorata)
        #
        #     value = []
        #     compte_deb = False
        #     compte_cre = False
        #     name_deb = ""
        #     name_cre = ""
        #     for line in move_prorata.line_ids:
        #         if line.debit != 0:
        #             compte_deb = line.account_id.id
        #             name_deb = line.name
        #         if line.credit != 0:
        #             compte_cre = line.account_id.id
        #             name_cre = line.name
        #     move_prorata.write({'line_ids':[(5, 0)]})
        #     value = []
        #
        #     value.append((0,0,{'account_id':compte_deb,'name':name_deb,'debit':amount_prorata}))
        #     value.append((0,0,{'account_id':compte_cre,'name':name_cre,'credit':amount_prorata}))
        #
        #     move_prorata.write({'line_ids': value})
        #
        #     move_prorata._compute_amount()
        #     move_prorata.write({'asset_depreciated_value':amount_prorata,'asset_remaining_value': self.original_value - amount_prorata})
        #
        #     compte_deb = False
        #     compte_cre = False
        #     name_deb = ""
        #     name_cre = ""
        #     for line in move_last.line_ids:
        #         if line.debit != 0:
        #             compte_deb = line.account_id.id
        #             name_deb = line.name
        #         if line.credit != 0:
        #             compte_cre = line.account_id.id
        #             name_cre = line.name
        #
        #     move_last.write({'line_ids': [(5, 0)]})
        #     value = []
        #
        #     value.append((0, 0, {'account_id': compte_deb, 'name': name_deb, 'debit': amount_last}))
        #     value.append((0, 0, {'account_id': compte_cre, 'name': name_cre, 'credit': amount_last}))
        #
        #     move_last.write({'line_ids':  value})
        #
        #     move_last._compute_amount()
        #     move_last.write({'asset_depreciated_value': self.original_value,
        #                         'asset_remaining_value': 0})


    def generate_move_line_acquisition(self):
        for rec in self:
            journal_domain = [
                ('type', '=', 'purchase'),
                ('company_id', '=', self.company_id.id),
            ]
            move_acq = False
            account_asset = rec.account_asset_id
            account_suplier_vendor_id = self.env['account.account'].search([('code','ilike','4011%')], limit=1)
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)

            line = self.env['account.move.line'].search(
                [('asset_id', '=', rec.id), ('account_id', '=', account_asset.id)], limit=1)
            account_analytic_id = False
            if not line:
                if rec.account_analytic_id:
                    account_analytic_id = rec.account_analytic_id.id
                move_acq = self.env['account.move'].create({'ref':"ACQUISITION "+rec.name +" "+(rec.ref or rec.old_ref),
                                                            'date':rec.acquisition_date,
                                                            # 'type':'in_invoice',
                                                            'invoice_date':rec.acquisition_date,
                                                            'journal_id': default_journal_id.id,
                                                            'currency_id': rec.company_id.currency_id.id,
                                                            # 'partner_id': 56,
                                                            })
                value = []
                value.append((0, 0, {'account_id': account_asset.id, 'account_analytic_id':account_analytic_id, 'name': rec.name +" "+(rec.ref or rec.old_ref), 'debit': rec.original_value, 'asset_id':rec.id}))
                value.append((0, 0, {'account_id': account_suplier_vendor_id.id,'account_analytic_id':account_analytic_id, 'name': account_suplier_vendor_id.name, 'credit': rec.original_value}))

                move_acq.write({'line_ids': value})
                move_acq._compute_amount()
                move_acq.action_post()

            else:
                move_acq = line.move_id

            action_vals = {
                'name': _('Facture Achat'),
                'domain': [('id', 'in', move_acq.ids)],
                'res_model': 'account.move',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(move_acq) == 1:
                action_vals.update({'res_id': move_acq[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals



    def generate_move_line_acquisition_import(self):
        for rec in self:
            journal_domain = [
                ('type', '=', 'purchase'),
                ('company_id', '=', self.company_id.id),
            ]

            move_acq = False
            account_asset = rec.account_asset_id
            account_suplier_vendor_id = self.env['account.account'].search([('code','ilike','4011%')], limit=1)
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)

            line = self.env['account.move.line'].search(
                [('asset_id', '=', rec.id), ('account_id', '=', account_asset.id)], limit=1)
            if not line:
                move_acq = self.env['account.move'].create({'ref':"ACQUISITION "+rec.name +" "+(rec.ref or rec.old_ref),
                                                            'date':rec.acquisition_date,
                                                            # 'type':'in_invoice',
                                                            'invoice_date':rec.acquisition_date,
                                                            'journal_id': default_journal_id.id,
                                                            'currency_id': rec.company_id.currency_id.id,
                                                            'partner_id': 56,
                                                            })
                value = []
                value.append((0, 0, {'account_id': account_asset.id, 'name': rec.name +" "+(rec.ref or rec.old_ref), 'debit': rec.original_value, 'asset_id':rec.id}))
                value.append((0, 0, {'account_id': account_suplier_vendor_id.id,'partner_id':56, 'name': account_suplier_vendor_id.name, 'credit': rec.original_value}))
                move_acq.write({'line_ids': value})
                move_acq._compute_amount()
                move_acq.action_post()

            else:
                move_acq = line.move_id

        return {}

    @api.onchange("original_value")
    def onchange_original_value(self):
        for rec in self:
            # if rec.original_value <= 500000:
            #     rec.method_number = 1
            #     rec.prorata = False
            rec.prorata_date = rec.acquisition_date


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

    def get_method_period(self):
        for rec in self:
            if rec.method_period and rec.method_period == "1":
                return "Mois"
            if rec.method_period and rec.method_period == "12":
                return "Année(s)"
            return ""

    report_data = fields.Char(string=_("Data"), help="")
    def get_report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.report_data)


    year_exercice = fields.Char(string=_("Année Exercice"),default=str(date.today().year),  help="")

    def get_value_amort(self):
        residual_value = 0
        original_value = 0
        original_value_next = 0
        amort_value = 0
        amort_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        for rec in self:
            account_assets = self.env['account.asset'].search([('id', '=', rec.id) ])
            month_last_year_fiscal_setting = 12
            day_last_year_fiscal_setting = 31
            year = rec.year_exercice

            asset = rec.asset_managment_id

            date_close = str(year) + "-" + str(month_last_year_fiscal_setting) + "-" + str(day_last_year_fiscal_setting)

            if self.bissextile(int(year)):
                date_start = (parser.parse(date_close) - timedelta(days=(365))).strftime('%Y-%m-%d')

            else:
                date_start = (parser.parse(date_close) - timedelta(days=(364))).strftime('%Y-%m-%d')

            if account_assets or len(account_assets) != 0:
                for line in account_assets:

                    if datetime.strptime(line.acquisition_date.strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M") >= datetime.strptime(date_start + str(" 01:00"), "%Y-%m-%d %H:%M") and datetime.strptime(line.acquisition_date.strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M") <=  datetime.strptime(date_close + str(" 01:00"), "%Y-%m-%d %H:%M"):
                        original_value += line.original_value
                    else:
                        if datetime.strptime(line.acquisition_date.strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M") <=  datetime.strptime(date_start + str(" 01:00"), "%Y-%m-%d %H:%M"):
                            original_value_next += line.original_value

                    if line.state in ['close'] and line.value_residual != 0:
                        cession_value += line.book_value

                    if asset.status in ['to_scrap']:
                        cession_value += line.original_value

                    if line.new_amort_anterieur_value == 0:
                        moves = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                 ('date', '=', date_close),
                                                                 ])
                        for mv in moves:
                            amort_value += mv.amount_total
                    else:
                        amort_value += line.amort_value_exo

                    if line.new_amort_anterieur_value == 0:
                        moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                      ('date', '<', date_close),
                                                                      ])
                        for mv in moves_next:
                            amort_value_next += mv.amount_total

                    else:
                        amort_value_next += line.new_amort_anterieur_value


                    total_imo += original_value + original_value_next - cession_value
                    total_amort += amort_value + amort_value_next - cession_value_next

                    # if line.new_amort_anterieur_value == 0:
                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                      ('date', '=', date_close),
                                                                      ])
                    for mv in moves_residual:
                        residual_value += mv.asset_remaining_value
                    # else:
                    #     residual_value += total_imo - total_amort

        self.report_data = json.dumps((residual_value,cession_value))
        return (residual_value,cession_value)


    def confirm_import_asset(self):
        assets = self.env['account.asset'].browse(self.id)   #search([('is_import','=',True),('state','=','draft')])
        cpt = 1
        for ass in assets:
            ass.validate()
            for line in ass.depreciation_move_ids:
                today = date.today().strftime('%Y-%m-%d')
                if datetime.strptime(line.date.strftime('%Y-%m-%d'), '%Y-%m-%d') <= datetime.strptime(today, '%Y-%m-%d') :
                    line.action_post()
            self.env.cr.commit()
        return {}

    def set_draft_with_remove_accountant_line_data(self):
        for rec in self:
            for line in rec.depreciation_move_ids:
                if line.state in ['posted']:
                    line.button_draft()
                    line.write({'name': "/"})
                    line.write({'line_ids': [(5, 0)]})
                    line.button_cancel()
                    line.sudo().unlink()
                else:
                    line.button_draft()
                    line.write({'name': "/"})
                    line.write({'line_ids': [(5, 0)]})
                    line.sudo().unlink()
            rec.write({'state': 'draft'})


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

    def get_data_depreciation_move_ids(self):
        list = []
        for rec in self:
            moves = self.env['account.move'].search([('asset_id','=',rec.id)], order="date asc")
            for mv in moves:
                list.append(mv)
        return list

    def button_print_asset_move(self):
        self.year_exercice = date.today().year
        self.get_value_amort()
        return self.env.ref('asset_managment.tableau_amor_report').report_action(self.id)


class AccountMove(models.Model):

    _inherit = "account.move"

    to_delete = fields.Boolean(default=False)