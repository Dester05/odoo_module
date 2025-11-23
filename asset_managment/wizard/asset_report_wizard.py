# -*- coding: utf-8 -*-

'''
Created on 15 Nov. 2022

@author: DESTER
'''
import base64
import xlrd
import xlwt
from io import BytesIO
from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser, relativedelta
from odoo import exceptions
from odoo.exceptions import *
#import pandas as pd

import logging
import json
_logger = logging.getLogger(__name__)


class AssetReportWizard(models.TransientModel):
    """This wizard can be launched from an he.expense (an expense line)
    or from an hr.expense.sheet (En expense report)
    'hr_expense_refuse_model' must be passed in the context to differentiate
    the right model to use.
    """

    _name = "asset.report.wizard"
    _description = "Asset Report Wizard"

    current_year = time.localtime().tm_year

    LISTE_YEARS = [
        (str(current_year - 10), str(current_year - 10)),
        (str(current_year - 9), str(current_year - 9)),
        (str(current_year - 8), str(current_year - 8)),
        (str(current_year - 7), str(current_year - 7)),
        (str(current_year - 6), str(current_year - 6)),
        (str(current_year - 5), str(current_year - 5)),
        (str(current_year - 4), str(current_year - 4)),
        (str(current_year - 3), str(current_year - 3)),
        (str(current_year - 2), str(current_year - 2)),
        (str(current_year - 1), str(current_year - 1)),
        (str(current_year), str(current_year)),
        (str(current_year + 1), str(current_year + 1)),
        (str(current_year + 2), str(current_year + 2)),
        (str(current_year + 3), str(current_year + 3)),
        (str(current_year + 4), str(current_year + 4)),
        (str(current_year + 5), str(current_year + 5)),
        (str(current_year + 6), str(current_year + 6)),
        (str(current_year + 7), str(current_year + 7)),
        (str(current_year + 8), str(current_year + 8)),
        (str(current_year + 9), str(current_year + 9)),
        (str(current_year + 10), str(current_year + 10)),
    ]

    def _default_name(self):
        return "Report Asset "

    name = fields.Char(string=_("Nom"), default=_default_name, index=True)
    categ_parent_id = fields.Many2one("asset.managment.category", string=_("Famille Mère"))
    category_ids = fields.Many2many("asset.managment.category", string=_("Famille"))
    date_start = fields.Date(string=_("Date début Exercice"), required=True, help=u"")
    date_start_next = fields.Date(string=_("Date début Exercice Anterieur"),  help=u"")
    date_close = fields.Date(string=_("Date fin Exercice"), help=u"")
    date_close_next = fields.Date(string=_("Date fin Exercice Anterieur"),  help=u"")
    year = fields.Selection(LISTE_YEARS, string=_("Année"), default=str(current_year - 1),help=u"Indique l'année N de l'année fiscale")
    account_asset_id = fields.Many2one("account.asset", string=_("Immobilisation"))
    move_type = fields.Selection([('move_acquisition',"Ecriture d'acquisition"),
                                  ('move_dotation', 'Ecriture de Dotation'),
                                  ('move_cession',"Ecriture de cession")], default="move_dotation", string=_("Type d'écriture"))
    move_export_type = fields.Selection([('export_periodic','Export Périodic'),
                                         ('export_all','Exporter Tous')], default="export_all", string=_("Periode d'Export"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id,help=u"")
    report_data = fields.Char(string=_("Data"), help="")
    file_name = fields.Binary('Télécharger Fichier ', readonly=True)
    summary_data = fields.Char('Name', size=256)

    delegation_id = fields.Many2one("asset.place.delegation", string=_("Delegation"))
    sector_id = fields.Many2one("asset.place.sector", string=_("Secteur"))
    antenna_id = fields.Many2many("asset.place.antenna", string=_("Antenne"))
    location_id = fields.Many2one("stock.location", string=_("Magasin"))


    @api.onchange('delegation_id')
    def onchange_delegation_id(self):
        sector_lines = None
        sector_lines = self.env['asset.place.sector'].search(
            [('delegation_id', '=', self.delegation_id.id)])
        return {'domain': {'sector_id': [('id', 'in', sector_lines.ids)]}}


    @api.onchange('delegation_id', 'sector_id')
    def onchange_sector_id(self):
        antenna_lines = None
        antenna_lines = self.env['asset.place.antenna'].search(
            [('sector_id', '=', self.sector_id.id)])
        return {'domain': {'antenna_id': [('id', 'in', antenna_lines.ids)]}}

    def set_ch_fr_eng(self, a):
        a = str(a)
        a = a.replace('é', 'e')
        a = a.replace('É', 'E')
        a = a.replace('è', 'e')
        a = a.replace('È', 'E')
        a = a.replace('ê', 'e')
        a = a.replace('Ê', 'E')

        a = a.replace('â', 'a')
        a = a.replace('Â', 'A')
        a = a.replace('à', 'a')
        a = a.replace('À', 'A')
        a = a.replace('Ã', 'A')
        a = a.replace('aÂ', 'A')

        a = a.replace('ù', 'u')
        a = a.replace('Ù', 'U')
        a = a.replace('û', 'u')
        a = a.replace('Û', 'U')

        a = a.replace('î', 'i')
        a = a.replace('Î', 'I')
        a = a.replace('ï', 'i')
        a = a.replace('Ï', 'I')
        a = a.replace('ô', 'o')
        a = a.replace('Ô', 'O')
        a = a.replace('°', 'o')
        a = a.replace('ç', 'c')
        a = a.replace('Ç', 'C')
        a = a.replace(u'\xa0', u'')
        return str(a)

    @api.onchange("categ_parent_id")
    def onchange_categ_parent_id(self):
        categ_res_lines = None
        value = []
        categ_res_lines = self.env['asset.managment.category'].search([('parent_id', '=', self.categ_parent_id.id)])
        for ob in categ_res_lines:
            value.append(
                (4, ob.id)
            )
        self.write({'category_ids': [(5,0)]})
        self.write({'category_ids': value})
        return {'domain': {'category_ids': [('id', 'in', categ_res_lines.ids)]}}

    @api.onchange('delegation_id', 'sector_id')
    def onchange_sector_id(self):
        antenna_lines = None
        value = []
        antenna_lines = self.env['asset.place.antenna'].search(
            [('sector_id', '=', self.sector_id.id)])
        for ob in antenna_lines:
            value.append(
                (4, ob.id)
            )
        self.write({'antenna_id': [(5, 0)]})
        self.write({'antenna_id': value})
        return {'domain': {'antenna_id': [('id', 'in', antenna_lines.ids)]}}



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



    @api.onchange("name", "year")
    def onchange_name(self):
        month_last_year_fiscal_setting = 12
        day_last_year_fiscal_setting = 31
        self.date_close = str(self.year) + "-" + str(month_last_year_fiscal_setting) + "-" + str(day_last_year_fiscal_setting)

        if self.bissextile(int(self.year)):
            self.date_start = (parser.parse(self.date_close.strftime('%Y-%m-%d')) - timedelta(days=(365))).strftime('%Y-%m-%d')
            self.date_close_next = (parser.parse(self.date_close.strftime('%Y-%m-%d')) - timedelta(days=(366))).strftime('%Y-%m-%d')
            self.date_start_next = (parser.parse(self.date_start.strftime('%Y-%m-%d')) - timedelta(days=(365))).strftime('%Y-%m-%d')

        else:
            self.date_start = (parser.parse(self.date_close.strftime('%Y-%m-%d')) - timedelta(days=(364))).strftime('%Y-%m-%d')
            self.date_close_next = (parser.parse(self.date_close.strftime('%Y-%m-%d')) - timedelta(days=(365))).strftime('%Y-%m-%d')
            self.date_start_next = (parser.parse(self.date_start.strftime('%Y-%m-%d')) - timedelta(days=(364))).strftime('%Y-%m-%d')


    def separateur_millier(self, n, sep=" "):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep=" "):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    #Imprimer fiche immobilisation
    def print_fiche_asset(self):
        for rec in self:
            if rec.account_asset_id:
                rec.account_asset_id.year_exercice = self.year
                rec.account_asset_id.get_value_amort()
                return self.env.ref('asset_managment.tableau_amor_report').report_action(rec.account_asset_id.id)
            else:
                raise Warning("Attention, vous devriez selectionner une immobilisation !!!")

    def generate_report_list_asset(self):
        ligne_detail = []
        ligne_categ = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],order="code_account_asset asc")

            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id','=',categ.id),('acquisition_date','!=',False)])
                for asset in asset_magnt:
                    if asset.is_account_asset:
                        account_assets = self.env['account.asset'].search([('asset_managment_id','=',asset.id),
                                                                           ('state','in',['draft','open','paused','close']),
                                                                           ('status', 'in', ['open']),
                                                                           ])


                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code

                                if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= rec.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if asset.status in ['to_scrap'] :
                                    cession_value += line.original_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id','=',line.id),
                                                                             # ('date','>=',rec.date_start),
                                                                               ('date','=',rec.date_close),
                                                                               ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                if line.new_amort_anterieur_value ==0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','<',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value


                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100/taux)
                                    taux_chn = line.get_method_period()

                                total_imo += original_value + original_value_next - cession_value
                                total_amort += amort_value + amort_value_next - cession_value_next

                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','>',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += total_imo - total_amort

                                # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                ligne_detail.append({'category':categ.name,
                                                     'asset':asset.name,
                                                     'asset_original_value':self.separateur_millier_with_vide(line.old_original_value),
                                                     'asset_new_original_value':self.separateur_millier_with_vide(line.new_original_value),
                                                     'date_acquisition':asset.acquisition_date.strftime('%d-%m-%Y'),
                                                     'immo_value':self.separateur_millier_with_vide(original_value),
                                                     'immo_value_next':self.separateur_millier_with_vide(original_value_next),
                                                     'immo_value_cession':self.separateur_millier_with_vide(cession_value),
                                                     'total_imo':self.separateur_millier_with_vide(total_imo),
                                                     'compte_amort':compte_amort,
                                                     'taux': taux,
                                                     'taux_chn': taux_chn,
                                                     'amort_value_exo': self.separateur_millier_with_vide(line.amort_value_exo),
                                                     'amort_anterieur_value': self.separateur_millier_with_vide(line.amort_anterieur_value),
                                                     'new_amort_anterieur_value': self.separateur_millier_with_vide(line.new_amort_anterieur_value),
                                                     'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                     'amort_value':self.separateur_millier_with_vide(amort_value),
                                                     'amort_value_cession':self.separateur_millier_with_vide(cession_value_next),
                                                     'total_amort':self.separateur_millier_with_vide(total_amort),
                                                     'residual_value':self.separateur_millier_with_vide(residual_value)
                                                     })
                                total_original_value += original_value
                                total_vo += line.old_original_value
                                total_new_vo += line.new_original_value
                                total_original_value_next += original_value_next
                                total_cession_value += cession_value
                                total_cession_value_next += cession_value_next
                                total_amort_value += amort_value
                                total_amort_value_next += amort_value_next
                                total_total_imo += total_imo
                                total_total_amort += total_amort
                                total_residual_value += residual_value
                                total_amort_anterieur_value += line.amort_anterieur_value
                                total_amort_value_exo += line.amort_value_exo

                                #Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                original_value_exo = 0
                                new_original_value = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                                new_residual_value = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                           ('state', 'not in', ['cancel']),
                                                                           ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code

                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value
                                else:
                                    if line.date_open <= rec.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value


                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                                if categ.id == 65:
                                    total_imo += original_value + original_value_exo - cession_value
                                else:
                                    total_imo += new_original_value + original_value_exo - cession_value
                                total_amort += 0

                                if categ.id == 65:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                         })
                                    total_original_value += 0
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += 0
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)
                                else:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                         })
                                    total_original_value += original_value
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += new_original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)

                                # Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                new_original_value = 0
                                original_value_exo = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ':categ.name,
                                        'categ_id': categ.id,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_vo':total_vo,
                                        'total_new_vo':total_new_vo,
                                        'total_immo_value':total_original_value,
                                        'total_immo_value_exo':total_original_value_exo,
                                        'total_new_immo_value':total_new_original_value,
                                        'total_immo_value_next':total_original_value_next,
                                        'total_immo_value_cession':total_cession_value,
                                        'total_total_imo':total_total_imo,
                                        'total_amort_value_next':total_amort_value_next,
                                        'total_amort_value':total_amort_value,
                                        'total_immo_value_cession_next':total_cession_value_next,
                                        'total_total_amort':total_total_amort,
                                        'total_residual_value':total_residual_value,
                                        'total_amort_anterieur_value':total_amort_anterieur_value,
                                        'total_amort_value_exo':total_amort_value_exo,
                                        })

                #Reset value
                ligne_detail = []
                total_vo = 0
                total_original_value = 0
                total_new_vo = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_new_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0
                total_amort_anterieur_value = 0
                total_amort_value_exo = 0

        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ

    def generate_report_list_asset_synthese_synthese(self):
        ligne_detail = []
        ligne_categ = []
        ligne_categ_parent = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        original_value_exo = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_next = 0
        total_amort_value_exo = 0
        p_total_original_value = 0
        p_total_original_value_exo = 0
        p_total_new_original_value = 0
        p_total_original_value_next = 0
        p_total_cession_value = 0
        p_total_total_imo = 0
        p_total_amort_value_next = 0
        p_total_amort_value = 0
        p_total_total_amort = 0
        p_total_residual_value = 0

        total_new_original_value_next = 0

        compte_amort = ""
        taux_chn = ""

        categ_parents = self.env['asset.managment.category'].search([('is_parent', '=', True)], order="code_account_asset asc")

        for p_categ in categ_parents:
            p_categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('parent_id', '=', p_categ.id)])
            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id','=',categ.id),('acquisition_date','!=',False)])
                for asset in asset_magnt:
                    if asset.is_account_asset and asset.category_id.id != 60:#Batiment en cours
                        account_assets = self.env['account.asset'].search([('asset_managment_id','=',asset.id),
                                                                           ('state','in',['draft','open','paused','close']),
                                                                           ('status', 'in', ['open']),
                                                                           ])
                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code
                                if line.acquisition_date >= self.date_start and line.acquisition_date <= self.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= self.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id','=',line.id),
                                                                             # ('date','>=',self.date_start),
                                                                               ('date','=',self.date_close),
                                                                               ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                # moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                #                                          ('date','<',self.date_close),
                                #                                          # ('date', '=', self.date_close),
                                #                                          ])
                                # for mv in moves_next:
                                #     amort_value_next += mv.amount_total

                                if line.new_amort_anterieur_value ==0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','<',self.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value

                                # moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                #                                          ('date','>',self.date_close),
                                #                                          # ('date', '=', self.date_close),
                                #                                          ])
                                # for mv in moves_residual:
                                #     residual_value += mv.amount_total

                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100/taux)
                                    taux_chn = line.get_method_period()


                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','>',self.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += (original_value + original_value_next - cession_value) - (amort_value + amort_value_next - cession_value_next)



                        total_imo += original_value + original_value_next - cession_value
                        total_amort += amort_value + amort_value_next - cession_value_next

                        ligne_detail.append({'category':categ.name,
                                             'asset':asset.name,
                                             'date_acquisition':asset.acquisition_date.strftime('%d-%m-%Y'),
                                             'immo_value':self.separateur_millier_with_vide(original_value),
                                             'immo_value_next':self.separateur_millier_with_vide(original_value_next),
                                             'immo_value_cession':self.separateur_millier_with_vide(cession_value),
                                             'total_imo':self.separateur_millier_with_vide(total_imo),
                                             'compte_amort':compte_amort,
                                             'taux': taux,
                                             'taux_chn': taux_chn,
                                             'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                             'amort_value':self.separateur_millier_with_vide(amort_value),
                                             'total_amort':self.separateur_millier_with_vide(total_amort),
                                             'residual_value':self.separateur_millier_with_vide(residual_value)
                                             })
                        total_original_value += original_value
                        total_original_value_next += original_value_next
                        total_cession_value += cession_value
                        total_cession_value_next += cession_value_next
                        total_amort_value += amort_value
                        total_amort_value_next += amort_value_next
                        total_total_imo += total_imo
                        total_total_amort += total_amort
                        total_residual_value += residual_value

                        #Reset value
                        amort_value = 0
                        amort_value_next = 0
                        original_value = 0
                        new_original_value = 0
                        original_value_next = 0
                        cession_value = 0
                        cession_value_next = 0
                        total_imo = 0
                        total_amort = 0
                        residual_value = 0
                        new_residual_value = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                           ('state', 'not in', ['cancel']),
                                                                           ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code
                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= self.date_start and line.date_open <= self.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value

                                else:
                                    if line.date_open <= self.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value


                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                        total_imo += new_original_value + original_value_exo - cession_value
                        total_amort += 0

                        if categ.id == 65:
                            acquisition_date = ""
                            if asset.acquisition_date:
                                acquisition_date = asset.acquisition_date.strftime('%d-%m-%Y')
                            ligne_detail.append({'category': categ.name,
                                                 'asset': asset.name,
                                                 'date_acquisition': acquisition_date,
                                                 'immo_value': self.separateur_millier_with_vide(original_value),
                                                 'new_immo_value': self.separateur_millier_with_vide(
                                                     new_original_value),
                                                 'immo_value_exo': self.separateur_millier_with_vide(
                                                     original_value_exo),
                                                 'immo_value_next': self.separateur_millier_with_vide(
                                                     original_value_next),
                                                 'new_immo_value_next': self.separateur_millier_with_vide(
                                                     new_original_value_next),
                                                 'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                 'total_imo': self.separateur_millier_with_vide(total_imo),
                                                 'compte_amort': compte_amort,
                                                 'taux': taux,
                                                 'taux_chn': taux_chn,
                                                 'amort_value_next': self.separateur_millier_with_vide(
                                                     amort_value_next),
                                                 'amort_value': self.separateur_millier_with_vide(amort_value),
                                                 'amort_value_cession': self.separateur_millier_with_vide(
                                                     cession_value_next),
                                                 'total_amort': self.separateur_millier_with_vide(total_amort),
                                                 'residual_value': self.separateur_millier_with_vide(
                                                     total_imo - total_amort),
                                                 })
                            total_original_value += 0
                            total_original_value_exo += original_value_exo
                            total_new_original_value += new_original_value
                            total_original_value_next += original_value_next
                            total_new_original_value_next += 0
                            total_cession_value += cession_value
                            total_cession_value_next += cession_value_next
                            total_amort_value += amort_value
                            total_amort_value_next += amort_value_next
                            total_total_imo += total_imo
                            total_total_amort += total_amort
                            total_residual_value += (total_imo - total_amort)
                        else:
                            ligne_detail.append({'category': categ.name,
                                                 'asset': asset.name,
                                                 'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                 'immo_value': self.separateur_millier_with_vide(original_value),
                                                 'new_immo_value': self.separateur_millier_with_vide(
                                                     new_original_value),
                                                 'immo_value_exo': self.separateur_millier_with_vide(
                                                     original_value_exo),
                                                 'immo_value_next': self.separateur_millier_with_vide(
                                                     original_value_next),
                                                 'new_immo_value_next': self.separateur_millier_with_vide(
                                                     new_original_value_next),
                                                 'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                 'total_imo': self.separateur_millier_with_vide(total_imo),
                                                 'compte_amort': compte_amort,
                                                 'taux': taux,
                                                 'taux_chn': taux_chn,
                                                 'amort_value_next': self.separateur_millier_with_vide(
                                                     amort_value_next),
                                                 'amort_value': self.separateur_millier_with_vide(amort_value),
                                                 'amort_value_cession': self.separateur_millier_with_vide(
                                                     cession_value_next),
                                                 'total_amort': self.separateur_millier_with_vide(total_amort),
                                                 'residual_value': self.separateur_millier_with_vide(
                                                     total_imo - total_amort),
                                                 })
                            total_original_value += original_value
                            total_original_value_exo += original_value_exo
                            total_new_original_value += new_original_value
                            total_original_value_next += original_value_next
                            total_new_original_value_next += new_original_value_next
                            total_cession_value += cession_value
                            total_cession_value_next += cession_value_next
                            total_amort_value += amort_value
                            total_amort_value_next += amort_value_next
                            total_total_imo += total_imo
                            total_total_amort += total_amort
                            total_residual_value += (total_imo - total_amort)

                        # Reset value
                        amort_value = 0
                        amort_value_next = 0
                        original_value = 0
                        new_original_value = 0
                        original_value_exo = 0
                        original_value_next = 0
                        new_original_value_next = 0
                        cession_value = 0
                        cession_value_next = 0
                        total_imo = 0
                        total_amort = 0
                        residual_value = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ':categ.name,
                                        'categ_id': categ.id,
                                        'p_categ': p_categ.name,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_immo_value':total_original_value,
                                        'total_immo_value_exo':total_original_value_exo,
                                        'total_new_immo_value':total_new_original_value,
                                        'total_immo_value_next':total_original_value_next,
                                        'total_immo_value_cession':total_cession_value,
                                        'total_total_imo':total_total_imo,
                                        'total_amort_value_next':total_amort_value_next,
                                        'total_amort_value':total_amort_value,
                                        'total_total_amort':total_total_amort,
                                        'total_residual_value':total_residual_value,
                                        })

                    p_total_original_value += total_original_value
                    p_total_original_value_exo += total_original_value_exo
                    p_total_new_original_value += total_new_original_value
                    p_total_original_value_next += total_original_value_next
                    p_total_cession_value += total_cession_value
                    p_total_total_imo += total_total_imo
                    p_total_amort_value_next += total_amort_value_next
                    p_total_amort_value += total_amort_value
                    p_total_total_amort += total_total_amort
                    p_total_residual_value += total_residual_value


                #Reset value
                ligne_detail = []
                total_original_value = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0

            ligne_categ_parent.append({'p_categ': p_categ.name,
                                       'code':p_categ.code_account_asset,
                                'ligne_categ': ligne_categ,
                                'ligne_detail': ligne_detail,
                                'categ_compte': categ_compte,
                                'categ_compte_3': p_categ.code_account_asset,
                                'total_new_immo_value': p_total_new_original_value,
                                'total_immo_value': p_total_original_value,
                                'total_immo_value_exo': p_total_original_value_exo,
                                'total_immo_value_next': p_total_original_value_next,
                                'total_immo_value_cession': p_total_cession_value,
                                'total_total_imo': p_total_total_imo,
                                'total_amort_value_next': p_total_amort_value_next,
                                'total_amort_value': p_total_amort_value,
                                'total_total_amort': p_total_total_amort,
                                'total_residual_value': p_total_residual_value,
                                })
            p_total_original_value = 0
            p_total_new_original_value = 0
            p_total_original_value_exo = 0
            p_total_original_value_next = 0
            p_total_cession_value = 0
            p_total_total_imo = 0
            p_total_amort_value_next = 0
            p_total_amort_value = 0
            p_total_total_amort = 0
            p_total_residual_value = 0
        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ_parent


    ##Generer liste des immobilisations
    def print_report_list_asset(self):

        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")
        if self.categ_parent_id.code_account_asset == "21": #Immo incorporel
            return self.env.ref('asset_managment.list_amor_report_21').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22": #Terrain
                return self.env.ref('asset_managment.list_amor_run_report').report_action(self.id)
            else:
                if self.categ_parent_id.code_account_asset == "23": #Batiment
                    return self.env.ref('asset_managment.list_amor_report_23').report_action(self.id)
                else:
                    if self.categ_parent_id.code_account_asset == "24": #Mobilier
                        return self.env.ref('asset_managment.list_amor_report_24').report_action(self.id)
                    else: #Autre
                        return self.env.ref('asset_managment.list_amor_report').report_action(self.id)


    def print_report_list_asset_sector(self):
        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")
        if self.categ_parent_id.code_account_asset == "21": #Immo incorporel
            return self.env.ref('asset_managment.list_amor_report_sector_21').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22": #Terrain
                return self.env.ref('asset_managment.list_amor_run_report_sector').report_action(self.id)
            else:
                if self.categ_parent_id.code_account_asset == "23": #Batiment
                    return self.env.ref('asset_managment.list_amor_report_sector_23').report_action(self.id)
                else:
                    if self.categ_parent_id.code_account_asset == "24": #Mobilier
                        return self.env.ref('asset_managment.list_amor_report_sector_24').report_action(self.id)
                    else: #Autre
                        return self.env.ref('asset_managment.list_amor_report').report_action(self.id)


    #Generer liste synthèse famille immobilisations
    def print_report_list_synthese_famile_asset(self):
        return self.env.ref('asset_managment.list_synthese2_amor_report').report_action(self.id)

    #Generer liste synthèse des immobilisations
    def print_report_list_synthese_asset(self):
        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")

        if self.categ_parent_id.code_account_asset != "22":
            return self.env.ref('asset_managment.list_synthese_amor_report').report_action(self.id)
        else:
            return self.env.ref('asset_managment.list_synthese_amor_run_report').report_action(self.id)


    def generate_report_list_asset_sector(self):
        ligne_detail = []
        ligne_detail_antenne = []
        ligne_categ = []
        list_all = []
        ligne_categ_antenne = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],order="code_account_asset asc")

            for categ in categs:
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code

                asset_magnt = self.env['asset.managment'].search([('category_id','=',categ.id),('acquisition_date','!=',False)])
                if self.delegation_id:
                    asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id),
                                                                      ('delegation_id','=',self.delegation_id.id),
                                                                      ('acquisition_date', '!=', False),])

                if self.sector_id:
                    asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id),
                                                                      ('delegation_id', '=', self.delegation_id.id),
                                                                      ('sector_id', '=', self.sector_id.id),
                                                                      ('acquisition_date', '!=', False),
                                                                      ])
                if len(self.antenna_id) != 0:
                    for ant in self.antenna_id:
                        asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id),
                                                                      ('delegation_id', '=', self.delegation_id.id),
                                                                      ('sector_id', '=', self.sector_id.id),
                                                                          ('acquisition_date', '!=', False),
                                                                          ('antenna_id', '=', ant.id)])
                        for asset in asset_magnt:
                            if asset.is_account_asset:
                                account_assets = self.env['account.asset'].search([('asset_managment_id','=',asset.id),
                                                                                   ('state','in',['draft','open','paused','close']),

                                                                                   ])


                                if account_assets or len(account_assets) != 0:
                                    for line in account_assets:
                                        compte_amort = line.account_depreciation_id.code

                                        if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                            original_value += line.original_value
                                        else:
                                            if line.acquisition_date <= rec.date_start:
                                                original_value_next += line.original_value

                                        if line.state in ['close'] and line.value_residual != 0:
                                            cession_value += line.book_value

                                        if asset.status in ['to_scrap'] :
                                            cession_value += line.original_value

                                        if line.new_amort_anterieur_value == 0:
                                            moves = self.env['account.move'].search([('asset_id','=',line.id),
                                                                                     # ('date','>=',rec.date_start),
                                                                                       ('date','=',rec.date_close),
                                                                                       ])
                                            for mv in moves:
                                                amort_value += mv.amount_total
                                        else:
                                            amort_value += line.amort_value_exo

                                        if line.new_amort_anterieur_value ==0:
                                            moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                     ('date','<',rec.date_close),
                                                                                     # ('date', '=', rec.date_close),
                                                                                     ])
                                            for mv in moves_next:
                                                amort_value_next += mv.amount_total

                                        else:
                                            amort_value_next += line.new_amort_anterieur_value


                                        taux = 0
                                        taux_chn = ""
                                        if line.original_value != 0:
                                            taux = line.method_number
                                            if taux != 0:
                                                taux = (100/taux)
                                            taux_chn = line.get_method_period()

                                        total_imo += original_value + original_value_next - cession_value
                                        total_amort += amort_value + amort_value_next - cession_value_next

                                        if line.new_amort_anterieur_value == 0:
                                            moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                     ('date','>',rec.date_close),
                                                                                     # ('date', '=', rec.date_close),
                                                                                     ])
                                            for mv in moves_residual:
                                                residual_value += mv.amount_total
                                        else:
                                            residual_value += total_imo - total_amort

                                        # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))

                                        ligne_detail_antenne.append({'category':categ.name,
                                                             'asset':asset.name,
                                                             'ant':ant.name,
                                                             'asset_original_value':self.separateur_millier_with_vide(line.old_original_value),
                                                             'asset_new_original_value':self.separateur_millier_with_vide(line.new_original_value),
                                                             'date_acquisition':asset.acquisition_date.strftime('%d-%m-%Y'),
                                                             'immo_value':self.separateur_millier_with_vide(original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(line.new_original_value),
                                                             'immo_value_next':self.separateur_millier_with_vide(original_value_next),
                                                             'immo_value_exo': self.separateur_millier_with_vide(original_value),
                                                             'immo_value_cession':self.separateur_millier_with_vide(cession_value),
                                                             'total_imo':self.separateur_millier_with_vide(total_imo),
                                                             'compte_amort':compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_exo': self.separateur_millier_with_vide(line.amort_value_exo),
                                                             'amort_anterieur_value': self.separateur_millier_with_vide(line.amort_anterieur_value),
                                                             'new_amort_anterieur_value': self.separateur_millier_with_vide(line.new_amort_anterieur_value),
                                                             'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                             'amort_value':self.separateur_millier_with_vide(amort_value),
                                                             'amort_value_cession':self.separateur_millier_with_vide(cession_value_next),
                                                             'total_amort':self.separateur_millier_with_vide(total_amort),
                                                             'residual_value':self.separateur_millier_with_vide(residual_value)
                                                             })
                                        total_original_value += original_value
                                        total_vo += line.old_original_value
                                        total_new_vo += line.new_original_value
                                        total_original_value_next += original_value_next
                                        total_cession_value += cession_value
                                        total_cession_value_next += cession_value_next
                                        total_amort_value += amort_value
                                        total_amort_value_next += amort_value_next
                                        total_total_imo += total_imo
                                        total_total_amort += total_amort
                                        total_residual_value += residual_value
                                        total_amort_anterieur_value += line.amort_anterieur_value
                                        total_amort_value_exo += line.amort_value_exo

                                        #Reset value
                                        amort_value = 0
                                        amort_value_next = 0
                                        original_value = 0
                                        original_value_exo = 0
                                        new_original_value = 0
                                        original_value_next = 0
                                        new_original_value_next = 0
                                        cession_value = 0
                                        cession_value_next = 0
                                        total_imo = 0
                                        total_amort = 0
                                        residual_value = 0
                                        new_residual_value = 0
                            else:
                                assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                                   ('state', 'not in', ['cancel']),
                                                                                  ('antenna_id','=',ant.id)
                                                                                   ])
                                if assets_runing or len(assets_runing) != 0:
                                    for line in assets_runing:
                                        compte_amort = line.asset_id.category_id.account_asset_id.code

                                        original_value += line.original_value
                                        new_original_value += line.new_original_value

                                        if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                            original_value_exo += line.original_value
                                            original_value -= line.original_value
                                        else:
                                            if line.date_open <= rec.date_start:
                                                original_value_next += line.original_value
                                                new_original_value_next += line.new_original_value


                                        residual_value += line.new_original_value
                                        new_residual_value += line.new_original_value
                                        if line.new_original_value == 0:
                                            residual_value += line.original_value

                                        taux = 0
                                        taux_chn = ""

                                        if categ.id == 65:
                                            total_imo += original_value + original_value_exo - cession_value
                                        else:
                                            total_imo += new_original_value + original_value_exo - cession_value
                                        total_amort += 0

                                        if categ.id == 65:
                                            ligne_detail_antenne.append({'category': categ.name,
                                                                 'asset': asset.name,
                                                                 'ant': ant.name,
                                                                 'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                                 'immo_value': self.separateur_millier_with_vide(original_value),
                                                                 'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                                 'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                                 'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                                 'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                                 'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                                 'total_imo': self.separateur_millier_with_vide(total_imo),
                                                                 'compte_amort': compte_amort,
                                                                 'taux': taux,
                                                                 'taux_chn': taux_chn,
                                                                 'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                                 'amort_value': self.separateur_millier_with_vide(amort_value),
                                                                 'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                                 'total_amort': self.separateur_millier_with_vide(total_amort),
                                                                 'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                                         'asset_original_value': self.separateur_millier_with_vide(original_value),
                                                                         'asset_new_original_value': self.separateur_millier_with_vide(new_original_value),
                                                                         'amort_anterieur_value': 0,
                                                                         'new_amort_anterieur_value': 0,

                                                                         })
                                            total_original_value += 0
                                            total_original_value_exo += original_value_exo
                                            total_new_original_value += new_original_value
                                            total_original_value_next += original_value_next
                                            total_new_original_value_next += 0
                                            total_cession_value += cession_value
                                            total_cession_value_next += cession_value_next
                                            total_amort_value += amort_value
                                            total_amort_value_next += amort_value_next
                                            total_total_imo += total_imo
                                            total_total_amort += total_amort
                                            total_residual_value += (total_imo - total_amort)
                                        else:
                                            ligne_detail_antenne.append({'category': categ.name,
                                                                 'asset': asset.name,
                                                                 'ant': ant.name,
                                                                 'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                                 'immo_value': self.separateur_millier_with_vide(original_value),
                                                                 'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                                 'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                                 'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                                 'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                                 'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                                 'total_imo': self.separateur_millier_with_vide(total_imo),
                                                                 'compte_amort': compte_amort,
                                                                 'taux': taux,
                                                                 'taux_chn': taux_chn,
                                                                 'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                                 'amort_value': self.separateur_millier_with_vide(amort_value),
                                                                 'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                                 'total_amort': self.separateur_millier_with_vide(total_amort),
                                                                 'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                                         'asset_original_value': self.separateur_millier_with_vide(original_value),
                                                                         'asset_new_original_value': self.separateur_millier_with_vide(new_original_value),
                                                                         'amort_anterieur_value': 0,
                                                                         'new_amort_anterieur_value': 0,
                                                                         })
                                            total_original_value += original_value
                                            total_original_value_exo += original_value_exo
                                            total_new_original_value += new_original_value
                                            total_original_value_next += original_value_next
                                            total_new_original_value_next += new_original_value_next
                                            total_cession_value += cession_value
                                            total_cession_value_next += cession_value_next
                                            total_amort_value += amort_value
                                            total_amort_value_next += amort_value_next
                                            total_total_imo += total_imo
                                            total_total_amort += total_amort
                                            total_residual_value += (total_imo - total_amort)

                                        # Reset value
                                        amort_value = 0
                                        amort_value_next = 0
                                        original_value = 0
                                        new_original_value = 0
                                        original_value_exo = 0
                                        original_value_next = 0
                                        new_original_value_next = 0
                                        cession_value = 0
                                        cession_value_next = 0
                                        total_imo = 0
                                        total_amort = 0
                                        residual_value = 0

                        if len(ligne_detail_antenne) != 0:
                            ligne_categ_antenne.append({'categ': categ.name,
                                                    'categ_id': categ.id,
                                                    'ant': ant.name,
                                                    'ligne_detail_antenne': ligne_detail_antenne,
                                                        'categ_compte': categ_compte,
                                                        'categ_compte_3': categ_compte[0:6],
                                                })
                            ligne_detail_antenne = []

                    categ_compte = ""
                    if categ.account_asset_id:
                        categ_compte = categ.account_asset_id.code
                    else:
                        categ_compte = self.categ_parent_id.account_asset_id.code
                    if total_original_value != 0 or total_original_value_next != 0:
                        ligne_categ.append({'categ':categ.name,
                                            'categ_id': categ.id,
                                            'ant':ant.name,
                                            'ligne_categ_antenne': ligne_categ_antenne,
                                            'categ_compte': categ_compte,
                                            'categ_compte_3': categ_compte[0:6],
                                            'total_vo':total_vo,
                                            'total_new_vo':total_new_vo,
                                            'total_immo_value':total_original_value,
                                            'total_immo_value_exo':total_original_value_exo,
                                            'total_new_immo_value':total_new_original_value,
                                            'total_immo_value_next':total_original_value_next,
                                            'total_immo_value_cession':total_cession_value,
                                            'total_total_imo':total_total_imo,
                                            'total_amort_value_next':total_amort_value_next,
                                            'total_amort_value':total_amort_value,
                                            'total_immo_value_cession_next':total_cession_value_next,
                                            'total_total_amort':total_total_amort,
                                            'total_residual_value':total_residual_value,
                                            'total_amort_anterieur_value':total_amort_anterieur_value,
                                            'total_amort_value_exo':total_amort_value_exo,
                                            })

                    #Reset value
                    ligne_detail_antenne = []
                    total_vo = 0
                    total_original_value = 0
                    total_new_vo = 0
                    total_new_original_value = 0
                    total_original_value_exo = 0
                    total_original_value_next = 0
                    total_new_original_value_next = 0
                    total_cession_value = 0
                    total_cession_value_next = 0
                    total_total_imo = 0
                    total_total_amort = 0
                    total_residual_value = 0
                    total_amort_value = 0
                    total_amort_value_next = 0
                    total_amort_anterieur_value = 0
                    total_amort_value_exo = 0
                else:
                    for asset in asset_magnt:
                        if asset.is_account_asset:
                            account_assets = self.env['account.asset'].search([('asset_managment_id', '=', asset.id),
                                                                               ('state', 'in',
                                                                                ['draft', 'open', 'paused', 'close']),
                                                                               ])

                            if account_assets or len(account_assets) != 0:
                                for line in account_assets:
                                    compte_amort = line.account_depreciation_id.code

                                    if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                        original_value += line.original_value
                                    else:
                                        if line.acquisition_date <= rec.date_start:
                                            original_value_next += line.original_value

                                    if line.state in ['close'] and line.value_residual != 0:
                                        cession_value += line.book_value

                                    if asset.status in ['to_scrap']:
                                        cession_value += line.original_value

                                    if line.new_amort_anterieur_value == 0:
                                        moves = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                 # ('date','>=',rec.date_start),
                                                                                 ('date', '=', rec.date_close),
                                                                                 ])
                                        for mv in moves:
                                            amort_value += mv.amount_total
                                    else:
                                        amort_value += line.amort_value_exo

                                    if line.new_amort_anterieur_value == 0:
                                        moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                      ('date', '<', rec.date_close),
                                                                                      # ('date', '=', rec.date_close),
                                                                                      ])
                                        for mv in moves_next:
                                            amort_value_next += mv.amount_total

                                    else:
                                        amort_value_next += line.new_amort_anterieur_value

                                    taux = 0
                                    taux_chn = ""
                                    if line.original_value != 0:
                                        taux = line.method_number
                                        if taux != 0:
                                            taux = (100 / taux)
                                        taux_chn = line.get_method_period()

                                    total_imo += original_value + original_value_next - cession_value
                                    total_amort += amort_value + amort_value_next - cession_value_next

                                    if line.new_amort_anterieur_value == 0:
                                        moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                          ('date', '>', rec.date_close),
                                                                                          # ('date', '=', rec.date_close),
                                                                                          ])
                                        for mv in moves_residual:
                                            residual_value += mv.amount_total
                                    else:
                                        residual_value += total_imo - total_amort

                                    # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'asset_original_value': self.separateur_millier_with_vide(
                                                             line.old_original_value),
                                                         'asset_new_original_value': self.separateur_millier_with_vide(
                                                             line.new_original_value),
                                                         'date_acquisition': asset.acquisition_date.strftime(
                                                             '%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(
                                                             original_value),
                                                         'immo_value_next': self.separateur_millier_with_vide(
                                                             original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(
                                                             cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_exo': self.separateur_millier_with_vide(
                                                             line.amort_value_exo),
                                                         'amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.amort_anterieur_value),
                                                         'new_amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.new_amort_anterieur_value),
                                                         'amort_value_next': self.separateur_millier_with_vide(
                                                             amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(
                                                             cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(
                                                             residual_value)
                                                         })
                                    total_original_value += original_value
                                    total_vo += line.old_original_value
                                    total_new_vo += line.new_original_value
                                    total_original_value_next += original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += residual_value
                                    total_amort_anterieur_value += line.amort_anterieur_value
                                    total_amort_value_exo += line.amort_value_exo

                                    # Reset value
                                    amort_value = 0
                                    amort_value_next = 0
                                    original_value = 0
                                    original_value_exo = 0
                                    new_original_value = 0
                                    original_value_next = 0
                                    new_original_value_next = 0
                                    cession_value = 0
                                    cession_value_next = 0
                                    total_imo = 0
                                    total_amort = 0
                                    residual_value = 0
                                    new_residual_value = 0
                        else:
                            assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                              ('state', 'not in', ['cancel']),
                                                                              ])
                            if assets_runing or len(assets_runing) != 0:
                                for line in assets_runing:
                                    compte_amort = line.asset_id.category_id.account_asset_id.code

                                    original_value += line.original_value
                                    new_original_value += line.new_original_value

                                    if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                        original_value_exo += line.original_value
                                        original_value -= line.original_value
                                    else:
                                        if line.date_open <= rec.date_start:
                                            original_value_next += line.original_value
                                            new_original_value_next += line.new_original_value

                                    residual_value += line.new_original_value
                                    new_residual_value += line.new_original_value
                                    if line.new_original_value == 0:
                                        residual_value += line.original_value

                                    taux = 0
                                    taux_chn = ""

                                    if categ.id == 65:
                                        total_imo += original_value + original_value_exo - cession_value
                                    else:
                                        total_imo += new_original_value + original_value_exo - cession_value
                                    total_amort += 0

                                    if categ.id == 65:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             })
                                        total_original_value += 0
                                        total_original_value_exo += original_value_exo
                                        total_new_original_value += new_original_value
                                        total_original_value_next += original_value_next
                                        total_new_original_value_next += 0
                                        total_cession_value += cession_value
                                        total_cession_value_next += cession_value_next
                                        total_amort_value += amort_value
                                        total_amort_value_next += amort_value_next
                                        total_total_imo += total_imo
                                        total_total_amort += total_amort
                                        total_residual_value += (total_imo - total_amort)
                                    else:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             })
                                        total_original_value += original_value
                                        total_original_value_exo += original_value_exo
                                        total_new_original_value += new_original_value
                                        total_original_value_next += original_value_next
                                        total_new_original_value_next += new_original_value_next
                                        total_cession_value += cession_value
                                        total_cession_value_next += cession_value_next
                                        total_amort_value += amort_value
                                        total_amort_value_next += amort_value_next
                                        total_total_imo += total_imo
                                        total_total_amort += total_amort
                                        total_residual_value += (total_imo - total_amort)

                                    # Reset value
                                    amort_value = 0
                                    amort_value_next = 0
                                    original_value = 0
                                    new_original_value = 0
                                    original_value_exo = 0
                                    original_value_next = 0
                                    new_original_value_next = 0
                                    cession_value = 0
                                    cession_value_next = 0
                                    total_imo = 0
                                    total_amort = 0
                                    residual_value = 0
                    categ_compte = ""
                    if categ.account_asset_id:
                        categ_compte = categ.account_asset_id.code
                    else:
                        categ_compte = self.categ_parent_id.account_asset_id.code
                    if total_original_value != 0 or total_original_value_next != 0:
                        ligne_categ.append({'categ': categ.name,
                                            'categ_id': categ.id,
                                            'ligne_detail': ligne_detail,
                                            'categ_compte': categ_compte,
                                            'categ_compte_3': categ_compte[0:6],
                                            'total_vo': total_vo,
                                            'total_new_vo': total_new_vo,
                                            'total_immo_value': total_original_value,
                                            'total_immo_value_exo': total_original_value_exo,
                                            'total_new_immo_value': total_new_original_value,
                                            'total_immo_value_next': total_original_value_next,
                                            'total_immo_value_cession': total_cession_value,
                                            'total_total_imo': total_total_imo,
                                            'total_amort_value_next': total_amort_value_next,
                                            'total_amort_value': total_amort_value,
                                            'total_immo_value_cession_next': total_cession_value_next,
                                            'total_total_amort': total_total_amort,
                                            'total_residual_value': total_residual_value,
                                            'total_amort_anterieur_value': total_amort_anterieur_value,
                                            'total_amort_value_exo': total_amort_value_exo,
                                            })

                    # Reset value
                    ligne_detail = []
                    total_vo = 0
                    total_original_value = 0
                    total_new_vo = 0
                    total_new_original_value = 0
                    total_original_value_exo = 0
                    total_original_value_next = 0
                    total_new_original_value_next = 0
                    total_cession_value = 0
                    total_cession_value_next = 0
                    total_total_imo = 0
                    total_total_amort = 0
                    total_residual_value = 0
                    total_amort_value = 0
                    total_amort_value_next = 0
                    total_amort_anterieur_value = 0
                    total_amort_value_exo = 0


        _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ


    #Generer monotoring contrat assurance
    def print_report_list_asset_insurance(self):
        return self.env.ref('asset_managment.list_asset_insurance_report').report_action(self.id)

    #Liste des acquisition sur periode
    def generate_report_list_asset_acquisition(self):
        ligne_detail = []
        ligne_categ = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],order="code_account_asset asc")

            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id','=',categ.id),
                                                                  ('acquisition_date', '>=', rec.date_start),
                                                                  ('acquisition_date', '<=', rec.date_close),
                                                                  ('acquisition_date', '!=', False),
                                                                  ])
                for asset in asset_magnt:
                    if asset.is_account_asset:
                        account_assets = self.env['account.asset'].search([('asset_managment_id','=',asset.id),
                                                                           ('state','in',['draft','open','paused','close']),
                                                                           ('status', 'in', ['open']),
                                                                           ('acquisition_date','>=',rec.date_start),
                                                                           ('acquisition_date','<=',rec.date_close),
                                                                           ])


                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code
                                if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= rec.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if asset.status in ['to_scrap'] :
                                    cession_value += line.original_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id','=',line.id),
                                                                             # ('date','>=',rec.date_start),
                                                                               ('date','=',rec.date_close),
                                                                               ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                if line.new_amort_anterieur_value ==0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','<',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value


                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100/taux)
                                    taux_chn = line.get_method_period()

                                total_imo += original_value + original_value_next - cession_value
                                total_amort += amort_value + amort_value_next - cession_value_next

                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','>',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += total_imo - total_amort

                                # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                ligne_detail.append({'category':categ.name,
                                                     'asset':asset.name,
                                                     'asset_original_value':self.separateur_millier_with_vide(line.old_original_value),
                                                     'asset_new_original_value':self.separateur_millier_with_vide(line.new_original_value),
                                                     'date_acquisition':asset.acquisition_date.strftime('%d-%m-%Y'),
                                                     'immo_value':self.separateur_millier_with_vide(original_value),
                                                     'immo_value_next':self.separateur_millier_with_vide(original_value_next),
                                                     'immo_value_cession':self.separateur_millier_with_vide(cession_value),
                                                     'total_imo':self.separateur_millier_with_vide(total_imo),
                                                     'compte_amort':compte_amort,
                                                     'taux': taux,
                                                     'taux_chn': taux_chn,
                                                     'amort_value_exo': self.separateur_millier_with_vide(line.amort_value_exo),
                                                     'amort_anterieur_value': self.separateur_millier_with_vide(line.amort_anterieur_value),
                                                     'new_amort_anterieur_value': self.separateur_millier_with_vide(line.new_amort_anterieur_value),
                                                     'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                     'amort_value':self.separateur_millier_with_vide(amort_value),
                                                     'amort_value_cession':self.separateur_millier_with_vide(cession_value_next),
                                                     'total_amort':self.separateur_millier_with_vide(total_amort),
                                                     'residual_value':self.separateur_millier_with_vide(residual_value)
                                                     })
                                total_original_value += original_value
                                total_vo += line.old_original_value
                                total_new_vo += line.new_original_value
                                total_original_value_next += original_value_next
                                total_cession_value += cession_value
                                total_cession_value_next += cession_value_next
                                total_amort_value += amort_value
                                total_amort_value_next += amort_value_next
                                total_total_imo += total_imo
                                total_total_amort += total_amort
                                total_residual_value += residual_value
                                total_amort_anterieur_value += line.amort_anterieur_value
                                total_amort_value_exo += line.amort_value_exo

                                #Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                original_value_exo = 0
                                new_original_value = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                                new_residual_value = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                           ('state', 'not in', ['cancel']),
                                                                           ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code

                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value
                                else:
                                    if line.date_open <= rec.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value


                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                                if categ.id == 65:
                                    total_imo += original_value + original_value_exo - cession_value
                                else:
                                    total_imo += new_original_value + original_value_exo - cession_value
                                total_amort += 0

                                if categ.id == 65:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                         })
                                    total_original_value += 0
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += 0
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)
                                else:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                         })
                                    total_original_value += original_value
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += new_original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)

                                # Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                new_original_value = 0
                                original_value_exo = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ':categ.name,
                                        'categ_id': categ.id,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_vo':total_vo,
                                        'total_new_vo':total_new_vo,
                                        'total_immo_value':total_original_value,
                                        'total_immo_value_exo':total_original_value_exo,
                                        'total_new_immo_value':total_new_original_value,
                                        'total_immo_value_next':total_original_value_next,
                                        'total_immo_value_cession':total_cession_value,
                                        'total_total_imo':total_total_imo,
                                        'total_amort_value_next':total_amort_value_next,
                                        'total_amort_value':total_amort_value,
                                        'total_immo_value_cession_next':total_cession_value_next,
                                        'total_total_amort':total_total_amort,
                                        'total_residual_value':total_residual_value,
                                        'total_amort_anterieur_value':total_amort_anterieur_value,
                                        'total_amort_value_exo':total_amort_value_exo,
                                        })

                #Reset value
                ligne_detail = []
                total_vo = 0
                total_original_value = 0
                total_new_vo = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_new_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0
                total_amort_anterieur_value = 0
                total_amort_value_exo = 0

        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ

    #Liste des actifs Cedes
    def generate_report_list_asset_to_scrap(self):
        ligne_detail = []
        ligne_categ = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_plus_value = 0
        total_amount_profit = 0
        total_amount_perte = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],order="code_account_asset asc")

            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id','=',categ.id),
                                                                  ('acquisition_date', '>=', rec.date_start),
                                                                  ('acquisition_date', '<=', rec.date_close),
                                                                  ('status','not in',['to_scrap']),
                                                                  ('acquisition_date', '!=', False),
                                                                  ])
                _logger.info("categ........asset_magnt..."+str(asset_magnt))
                for asset in asset_magnt:
                    if asset.is_account_asset:
                        account_assets = self.env['account.asset'].search([('asset_managment_id','=',asset.id),
                                                                           ('state','in',['close']),
                                                                           ('status','in',['sell','dispose']),
                                                                           ('acquisition_date','>=',rec.date_start),
                                                                           ('acquisition_date','<=',rec.date_close),
                                                                           ])

                        _logger.info("categ........account_assets..." + str(account_assets))

                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code
                                if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= rec.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if asset.status in ['to_sell'] :
                                    cession_value += line.original_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id','=',line.id),
                                                                             # ('date','>=',rec.date_start),
                                                                               ('date','=',rec.date_close),
                                                                               ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                if line.new_amort_anterieur_value ==0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','<',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value


                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100/taux)
                                    taux_chn = line.get_method_period()

                                total_imo += original_value + original_value_next - cession_value
                                total_amort += amort_value + amort_value_next - cession_value_next

                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             ('date','>',rec.date_close),
                                                                             # ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += total_imo - total_amort

                                amount_profit = 0
                                amount_perte = 0

                                if line.invoice_cession_id:
                                    cession_value = line.invoice_cession_id.amount_untaxed
                                    moves_dep = self.env['account.move'].search([('asset_id', '=', line.id)])
                                    som = 0
                                    for mv in moves_dep:
                                        if 'Vente' not in mv.ref:
                                            som += mv.amount_total

                                    residual_value = line.original_value - som
                                    amount_profit = max(cession_value - residual_value, 0)
                                    amount_perte = max(residual_value - cession_value, 0)

                                    if residual_value == 0 or residual_value == -1 or residual_value == -2:
                                        amount_profit = line.invoice_cession_id.amount_untaxed
                                        amount_perte = 0
                                #Plus ou moins value



                                # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                ligne_detail.append({'category':categ.name,
                                                     'asset':asset.name,
                                                     'asset_original_value':self.separateur_millier_with_vide(line.old_original_value),
                                                     'asset_new_original_value':self.separateur_millier_with_vide(line.new_original_value),
                                                     'date_acquisition':asset.acquisition_date.strftime('%d-%m-%Y'),
                                                     'immo_value':self.separateur_millier_with_vide(original_value),
                                                     'immo_value_next':self.separateur_millier_with_vide(original_value_next),
                                                     'immo_value_cession':self.separateur_millier_with_vide(cession_value),
                                                     'total_imo':self.separateur_millier_with_vide(total_imo),
                                                     'compte_amort':compte_amort,
                                                     'taux': taux,
                                                     'taux_chn': taux_chn,
                                                     'amort_value_exo': self.separateur_millier_with_vide(line.amort_value_exo),
                                                     'amort_anterieur_value': self.separateur_millier_with_vide(line.amort_anterieur_value),
                                                     'new_amort_anterieur_value': self.separateur_millier_with_vide(line.new_amort_anterieur_value),
                                                     'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                     'amort_value':self.separateur_millier_with_vide(amort_value),
                                                     'amort_value_cession':self.separateur_millier_with_vide(cession_value_next),
                                                     'total_amort':self.separateur_millier_with_vide(total_amort),
                                                     'residual_value':self.separateur_millier_with_vide(residual_value),
                                                     'amount_profit':self.separateur_millier_with_vide(amount_profit),
                                                     'amount_perte':self.separateur_millier_with_vide(amount_perte),
                                                     })
                                total_original_value += original_value
                                total_vo += line.old_original_value
                                total_new_vo += line.new_original_value
                                total_original_value_next += original_value_next
                                total_cession_value += cession_value
                                total_cession_value_next += cession_value_next
                                total_amort_value += amort_value
                                total_amort_value_next += amort_value_next
                                total_total_imo += total_imo
                                total_total_amort += total_amort
                                total_residual_value += residual_value
                                total_amort_anterieur_value += line.amort_anterieur_value
                                total_amort_value_exo += line.amort_value_exo
                                total_amount_profit += amount_profit
                                total_amount_perte += amount_perte

                                #Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                original_value_exo = 0
                                new_original_value = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                                new_residual_value = 0
                                plus_value = 0
                                amount_perte = 0
                                amount_profit = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                           ('state', 'not in', ['cancel']),
                                                                           ('status', 'in', ['to_sell']),
                                                                           ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code

                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value
                                else:
                                    if line.date_open <= rec.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value


                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                                if categ.id == 65:
                                    total_imo += original_value + original_value_exo - cession_value
                                else:
                                    total_imo += new_original_value + original_value_exo - cession_value
                                total_amort += 0

                                plus_value = 0
                                amount_profit = 0
                                amount_perte = 0
                                # Plus ou moins value

                                # if line.move_acquisition_id:
                                #     price_achat = line.move_acquisition_id.amount_total
                                #     plus_value = price_achat - (total_imo - total_amort)


                                if categ.id == 65:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),
                                                         'plus_value': self.separateur_millier_with_vide(plus_value),
                                                         'amount_profit': self.separateur_millier_with_vide(amount_profit),
                                                         'amount_perte': self.separateur_millier_with_vide(amount_perte),
                                                         })
                                    total_original_value += 0
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += 0
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)
                                    total_amount_profit += amount_profit
                                    total_amount_perte += amount_perte
                                else:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'date_acquisition': asset.acquisition_date.strftime('%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(original_value),
                                                         'new_immo_value': self.separateur_millier_with_vide(new_original_value),
                                                         'immo_value_exo': self.separateur_millier_with_vide(original_value_exo),
                                                         'immo_value_next': self.separateur_millier_with_vide(original_value_next),
                                                         'new_immo_value_next': self.separateur_millier_with_vide(new_original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_next': self.separateur_millier_with_vide(amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(total_imo - total_amort),

                                                         'amount_profit': self.separateur_millier_with_vide(
                                                             amount_profit),
                                                         'amount_perte': self.separateur_millier_with_vide(
                                                             amount_perte),
                                                         })
                                    total_original_value += original_value
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += new_original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)

                                    total_amount_profit += amount_profit
                                    total_amount_perte += amount_perte

                                # Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                new_original_value = 0
                                original_value_exo = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                                amount_perte = 0
                                amount_profit = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ':categ.name,
                                        'categ_id': categ.id,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_vo':total_vo,
                                        'total_new_vo':total_new_vo,
                                        'total_immo_value':total_original_value,
                                        'total_immo_value_exo':total_original_value_exo,
                                        'total_new_immo_value':total_new_original_value,
                                        'total_immo_value_next':total_original_value_next,
                                        'total_immo_value_cession':total_cession_value,
                                        'total_total_imo':total_total_imo,
                                        'total_amort_value_next':total_amort_value_next,
                                        'total_amort_value':total_amort_value,
                                        'total_immo_value_cession_next':total_cession_value_next,
                                        'total_total_amort':total_total_amort,
                                        'total_residual_value':total_residual_value,
                                        'total_amort_anterieur_value':total_amort_anterieur_value,
                                        'total_amort_value_exo':total_amort_value_exo,
                                        'total_amount_perte':total_amount_perte,
                                        'total_amount_profit':total_amount_profit,
                                        })

                #Reset value
                ligne_detail = []
                total_vo = 0
                total_original_value = 0
                total_new_vo = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_new_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0
                total_amort_anterieur_value = 0
                total_amort_value_exo = 0

        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ

    # Liste des patrimoines completement amortis
    def generate_report_list_asset_amortis(self):
        ligne_detail = []
        ligne_categ = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        dte = date.today()
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                                 order="code_account_asset asc")

            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id),
                                                                  ('acquisition_date', '>=', rec.date_start),
                                                                  ('acquisition_date', '<=', rec.date_close),
                                                                  ('acquisition_date', '!=', False),
                                                                  ])
                for asset in asset_magnt:
                    if asset.is_account_asset:
                        account_assets = self.env['account.asset'].search([('asset_managment_id', '=', asset.id),
                                                                           ('state', 'in',['draft', 'open', 'paused', 'close']),
                                                                           ('status', 'in',['open']),
                                                                           ('acquisition_date', '>=',
                                                                            rec.date_start),
                                                                           ('acquisition_date', '<=',
                                                                            rec.date_close),
                                                                           ])

                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code
                                if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= rec.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if asset.status in ['to_scrap']:
                                    cession_value += line.original_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             # ('date','>=',rec.date_start),
                                                                             ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                if line.new_amort_anterieur_value == 0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                  ('date', '<', rec.date_close),
                                                                                  # ('date', '=', rec.date_close),
                                                                                  ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value

                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100 / taux)
                                    taux_chn = line.get_method_period()

                                total_imo += original_value + original_value_next - cession_value
                                total_amort += amort_value + amort_value_next - cession_value_next

                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                      ('date', '>', rec.date_close),
                                                                                      # ('date', '=', rec.date_close),
                                                                                      ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += total_imo - total_amort

                                # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                last_year = ""
                                duration_since_last_year = 0
                                if residual_value == 0:
                                    last_move = line.get_last_move_depreciation_board_asset()
                                    if last_move:
                                        last_year = last_move.date.year
                                        # duration_since_last_year = relativedelta.relativedelta(dte - last_move.date).years
                                        duration_since_last_year = max((dte.year - last_move.date.year), 0)

                                if residual_value == 0:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'asset_original_value': self.separateur_millier_with_vide(
                                                             line.old_original_value),
                                                         'asset_new_original_value': self.separateur_millier_with_vide(
                                                             line.new_original_value),
                                                         'date_acquisition': asset.acquisition_date.strftime(
                                                             '%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(
                                                             original_value),
                                                         'immo_value_next': self.separateur_millier_with_vide(
                                                             original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(
                                                             cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_exo': self.separateur_millier_with_vide(
                                                             line.amort_value_exo),
                                                         'amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.amort_anterieur_value),
                                                         'new_amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.new_amort_anterieur_value),
                                                         'amort_value_next': self.separateur_millier_with_vide(
                                                             amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(
                                                             cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(
                                                             residual_value),
                                                         'last_year':last_year,
                                                         'duration_since_last_year': duration_since_last_year,
                                                         })
                                    total_original_value += original_value
                                    total_vo += line.old_original_value
                                    total_new_vo += line.new_original_value
                                    total_original_value_next += original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += residual_value
                                    total_amort_anterieur_value += line.amort_anterieur_value
                                    total_amort_value_exo += line.amort_value_exo

                                    # Reset value
                                    amort_value = 0
                                    amort_value_next = 0
                                    original_value = 0
                                    original_value_exo = 0
                                    new_original_value = 0
                                    original_value_next = 0
                                    new_original_value_next = 0
                                    cession_value = 0
                                    cession_value_next = 0
                                    total_imo = 0
                                    total_amort = 0
                                    residual_value = 0
                                    new_residual_value = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                          ('state', 'not in', ['cancel']),
                                                                          ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code

                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value
                                else:
                                    if line.date_open <= rec.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value

                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                                if categ.id == 65:
                                    total_imo += original_value + original_value_exo - cession_value
                                else:
                                    total_imo += new_original_value + original_value_exo - cession_value
                                total_amort += 0

                                if categ.id == 65:
                                    if (total_imo - total_amort) == 0:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             'last_year': "",
                                                             'duration_since_last_year': 0,
                                                             })
                                        total_original_value += 0
                                        total_original_value_exo += original_value_exo
                                        total_new_original_value += new_original_value
                                        total_original_value_next += original_value_next
                                        total_new_original_value_next += 0
                                        total_cession_value += cession_value
                                        total_cession_value_next += cession_value_next
                                        total_amort_value += amort_value
                                        total_amort_value_next += amort_value_next
                                        total_total_imo += total_imo
                                        total_total_amort += total_amort
                                        total_residual_value += (total_imo - total_amort)
                                else:
                                    if (total_imo - total_amort) == 0:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             'last_year': "",
                                                             'duration_since_last_year': 0,
                                                             })
                                        total_original_value += original_value
                                        total_original_value_exo += original_value_exo
                                        total_new_original_value += new_original_value
                                        total_original_value_next += original_value_next
                                        total_new_original_value_next += new_original_value_next
                                        total_cession_value += cession_value
                                        total_cession_value_next += cession_value_next
                                        total_amort_value += amort_value
                                        total_amort_value_next += amort_value_next
                                        total_total_imo += total_imo
                                        total_total_amort += total_amort
                                        total_residual_value += (total_imo - total_amort)

                                # Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                new_original_value = 0
                                original_value_exo = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ': categ.name,
                                        'categ_id': categ.id,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_vo': total_vo,
                                        'total_new_vo': total_new_vo,
                                        'total_immo_value': total_original_value,
                                        'total_immo_value_exo': total_original_value_exo,
                                        'total_new_immo_value': total_new_original_value,
                                        'total_immo_value_next': total_original_value_next,
                                        'total_immo_value_cession': total_cession_value,
                                        'total_total_imo': total_total_imo,
                                        'total_amort_value_next': total_amort_value_next,
                                        'total_amort_value': total_amort_value,
                                        'total_immo_value_cession_next': total_cession_value_next,
                                        'total_total_amort': total_total_amort,
                                        'total_residual_value': total_residual_value,
                                        'total_amort_anterieur_value': total_amort_anterieur_value,
                                        'total_amort_value_exo': total_amort_value_exo,
                                        })

                # Reset value
                ligne_detail = []
                total_vo = 0
                total_original_value = 0
                total_new_vo = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_new_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0
                total_amort_anterieur_value = 0
                total_amort_value_exo = 0

        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ

    # Liste des patrimoines en cours d'amortissement
    def generate_report_list_asset_non_amortis(self):
        ligne_detail = []
        ligne_categ = []
        list_all = []
        amort_value = 0
        amort_value_next = 0

        original_value = 0
        new_original_value = 0
        original_value_next = 0
        new_original_value_next = 0
        cession_value = 0
        cession_value_next = 0
        total_imo = 0
        total_amort = 0
        residual_value = 0
        new_residual_value = 0
        original_value_exo = 0
        taux = 0
        total_original_value = 0
        total_original_value_exo = 0
        total_new_original_value = 0
        total_original_value_next = 0
        total_new_original_value_next = 0
        total_cession_value = 0
        total_cession_value_next = 0
        total_total_imo = 0
        total_total_amort = 0
        total_residual_value = 0
        total_amort_value = 0
        total_amort_value_exo = 0
        total_amort_value_next = 0
        total_amort_anterieur_value = 0
        total_vo = 0
        total_new_vo = 0
        compte_amort = ""
        taux_chn = ""
        dte = date.today()
        for rec in self:
            list_cat = []
            for categ in rec.category_ids:
                list_cat.append(categ.id)
                categ._compute_code_account_asset()
            categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                                 order="code_account_asset asc")

            for categ in categs:
                asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id),
                                                                  ('acquisition_date', '>=', rec.date_start),
                                                                  ('acquisition_date', '<=', rec.date_close),
                                                                  ('acquisition_date', '!=', False),
                                                                  ])
                for asset in asset_magnt:
                    if asset.is_account_asset:
                        account_assets = self.env['account.asset'].search([('asset_managment_id', '=', asset.id),
                                                                           ('state', 'in',
                                                                            ['draft', 'open', 'paused', 'close']),
                                                                           ('status', 'in', ['open']),
                                                                           ('acquisition_date', '>=',
                                                                            rec.date_start),
                                                                           ('acquisition_date', '<=',
                                                                            rec.date_close),
                                                                           ])

                        if account_assets or len(account_assets) != 0:
                            for line in account_assets:
                                compte_amort = line.account_depreciation_id.code
                                if line.acquisition_date >= rec.date_start and line.acquisition_date <= rec.date_close:
                                    original_value += line.original_value
                                else:
                                    if line.acquisition_date <= rec.date_start:
                                        original_value_next += line.original_value

                                if line.state in ['close'] and line.value_residual != 0:
                                    cession_value += line.book_value

                                if asset.status in ['to_scrap']:
                                    cession_value += line.original_value

                                if line.new_amort_anterieur_value == 0:
                                    moves = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                             # ('date','>=',rec.date_start),
                                                                             ('date', '=', rec.date_close),
                                                                             ])
                                    for mv in moves:
                                        amort_value += mv.amount_total
                                else:
                                    amort_value += line.amort_value_exo

                                if line.new_amort_anterieur_value == 0:
                                    moves_next = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                  ('date', '<', rec.date_close),
                                                                                  # ('date', '=', rec.date_close),
                                                                                  ])
                                    for mv in moves_next:
                                        amort_value_next += mv.amount_total

                                else:
                                    amort_value_next += line.new_amort_anterieur_value

                                taux = 0
                                taux_chn = ""
                                if line.original_value != 0:
                                    taux = line.method_number
                                    if taux != 0:
                                        taux = (100 / taux)
                                    taux_chn = line.get_method_period()

                                total_imo += original_value + original_value_next - cession_value
                                total_amort += amort_value + amort_value_next - cession_value_next

                                if line.new_amort_anterieur_value == 0:
                                    moves_residual = self.env['account.move'].search([('asset_id', '=', line.id),
                                                                                      ('date', '>', rec.date_close),
                                                                                      # ('date', '=', rec.date_close),
                                                                                      ])
                                    for mv in moves_residual:
                                        residual_value += mv.amount_total
                                else:
                                    residual_value += total_imo - total_amort

                                # _logger.info("LINE......XXXXXXXXXXX........"+str(asset.name)+"........."+str(line.old_original_value)+"......"+str(line.new_original_value))
                                last_year = ""
                                duration_since_last_year = 0
                                if residual_value == 0:
                                    last_move = line.get_last_move_depreciation_board_asset()
                                    if last_move:
                                        last_year = last_move.date.year
                                        # duration_since_last_year = relativedelta.relativedelta(dte - last_move.date).year
                                        duration_since_last_year = max((dte.year - last_move.date.year), 0)

                                if residual_value != 0:
                                    ligne_detail.append({'category': categ.name,
                                                         'asset': asset.name,
                                                         'asset_original_value': self.separateur_millier_with_vide(
                                                             line.old_original_value),
                                                         'asset_new_original_value': self.separateur_millier_with_vide(
                                                             line.new_original_value),
                                                         'date_acquisition': asset.acquisition_date.strftime(
                                                             '%d-%m-%Y'),
                                                         'immo_value': self.separateur_millier_with_vide(
                                                             original_value),
                                                         'immo_value_next': self.separateur_millier_with_vide(
                                                             original_value_next),
                                                         'immo_value_cession': self.separateur_millier_with_vide(
                                                             cession_value),
                                                         'total_imo': self.separateur_millier_with_vide(total_imo),
                                                         'compte_amort': compte_amort,
                                                         'taux': taux,
                                                         'taux_chn': taux_chn,
                                                         'amort_value_exo': self.separateur_millier_with_vide(
                                                             line.amort_value_exo),
                                                         'amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.amort_anterieur_value),
                                                         'new_amort_anterieur_value': self.separateur_millier_with_vide(
                                                             line.new_amort_anterieur_value),
                                                         'amort_value_next': self.separateur_millier_with_vide(
                                                             amort_value_next),
                                                         'amort_value': self.separateur_millier_with_vide(amort_value),
                                                         'amort_value_cession': self.separateur_millier_with_vide(
                                                             cession_value_next),
                                                         'total_amort': self.separateur_millier_with_vide(total_amort),
                                                         'residual_value': self.separateur_millier_with_vide(
                                                             residual_value),
                                                         'last_year': last_year,
                                                         'duration_since_last_year': duration_since_last_year,
                                                         })
                                    total_original_value += original_value
                                    total_vo += line.old_original_value
                                    total_new_vo += line.new_original_value
                                    total_original_value_next += original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += residual_value
                                    total_amort_anterieur_value += line.amort_anterieur_value
                                    total_amort_value_exo += line.amort_value_exo

                                    # Reset value
                                    amort_value = 0
                                    amort_value_next = 0
                                    original_value = 0
                                    original_value_exo = 0
                                    new_original_value = 0
                                    original_value_next = 0
                                    new_original_value_next = 0
                                    cession_value = 0
                                    cession_value_next = 0
                                    total_imo = 0
                                    total_amort = 0
                                    residual_value = 0
                                    new_residual_value = 0
                    else:
                        assets_runing = self.env['asset.running'].search([('asset_id', '=', asset.id),
                                                                          ('state', 'not in', ['cancel']),
                                                                          ])
                        if assets_runing or len(assets_runing) != 0:
                            for line in assets_runing:
                                compte_amort = line.asset_id.category_id.account_asset_id.code

                                original_value += line.original_value
                                new_original_value += line.new_original_value

                                if line.date_open >= rec.date_start and line.date_open <= rec.date_close:
                                    original_value_exo += line.original_value
                                    original_value -= line.original_value
                                else:
                                    if line.date_open <= rec.date_start:
                                        original_value_next += line.original_value
                                        new_original_value_next += line.new_original_value

                                residual_value += line.new_original_value
                                new_residual_value += line.new_original_value
                                if line.new_original_value == 0:
                                    residual_value += line.original_value

                                taux = 0
                                taux_chn = ""

                                if categ.id == 65:
                                    total_imo += original_value + original_value_exo - cession_value
                                else:
                                    total_imo += new_original_value + original_value_exo - cession_value
                                total_amort += 0

                                if categ.id == 65:
                                    if (total_imo - total_amort) != 0:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(
                                                                 total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             'last_year': "",
                                                             'duration_since_last_year': 0,
                                                             })
                                    total_original_value += 0
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += 0
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)
                                else:
                                    if (total_imo - total_amort) != 0:
                                        ligne_detail.append({'category': categ.name,
                                                             'asset': asset.name,
                                                             'date_acquisition': asset.acquisition_date.strftime(
                                                                 '%d-%m-%Y'),
                                                             'immo_value': self.separateur_millier_with_vide(
                                                                 original_value),
                                                             'new_immo_value': self.separateur_millier_with_vide(
                                                                 new_original_value),
                                                             'immo_value_exo': self.separateur_millier_with_vide(
                                                                 original_value_exo),
                                                             'immo_value_next': self.separateur_millier_with_vide(
                                                                 original_value_next),
                                                             'new_immo_value_next': self.separateur_millier_with_vide(
                                                                 new_original_value_next),
                                                             'immo_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value),
                                                             'total_imo': self.separateur_millier_with_vide(
                                                                 total_imo),
                                                             'compte_amort': compte_amort,
                                                             'taux': taux,
                                                             'taux_chn': taux_chn,
                                                             'amort_value_next': self.separateur_millier_with_vide(
                                                                 amort_value_next),
                                                             'amort_value': self.separateur_millier_with_vide(
                                                                 amort_value),
                                                             'amort_value_cession': self.separateur_millier_with_vide(
                                                                 cession_value_next),
                                                             'total_amort': self.separateur_millier_with_vide(
                                                                 total_amort),
                                                             'residual_value': self.separateur_millier_with_vide(
                                                                 total_imo - total_amort),
                                                             'last_year': "",
                                                             'duration_since_last_year': 0,
                                                             })
                                    total_original_value += original_value
                                    total_original_value_exo += original_value_exo
                                    total_new_original_value += new_original_value
                                    total_original_value_next += original_value_next
                                    total_new_original_value_next += new_original_value_next
                                    total_cession_value += cession_value
                                    total_cession_value_next += cession_value_next
                                    total_amort_value += amort_value
                                    total_amort_value_next += amort_value_next
                                    total_total_imo += total_imo
                                    total_total_amort += total_amort
                                    total_residual_value += (total_imo - total_amort)

                                # Reset value
                                amort_value = 0
                                amort_value_next = 0
                                original_value = 0
                                new_original_value = 0
                                original_value_exo = 0
                                original_value_next = 0
                                new_original_value_next = 0
                                cession_value = 0
                                cession_value_next = 0
                                total_imo = 0
                                total_amort = 0
                                residual_value = 0
                categ_compte = ""
                if categ.account_asset_id:
                    categ_compte = categ.account_asset_id.code
                else:
                    categ_compte = self.categ_parent_id.account_asset_id.code
                if total_original_value != 0 or total_original_value_next != 0:
                    ligne_categ.append({'categ': categ.name,
                                        'categ_id': categ.id,
                                        'ligne_detail': ligne_detail,
                                        'categ_compte': categ_compte,
                                        'categ_compte_3': categ_compte[0:6],
                                        'total_vo': total_vo,
                                        'total_new_vo': total_new_vo,
                                        'total_immo_value': total_original_value,
                                        'total_immo_value_exo': total_original_value_exo,
                                        'total_new_immo_value': total_new_original_value,
                                        'total_immo_value_next': total_original_value_next,
                                        'total_immo_value_cession': total_cession_value,
                                        'total_total_imo': total_total_imo,
                                        'total_amort_value_next': total_amort_value_next,
                                        'total_amort_value': total_amort_value,
                                        'total_immo_value_cession_next': total_cession_value_next,
                                        'total_total_amort': total_total_amort,
                                        'total_residual_value': total_residual_value,
                                        'total_amort_anterieur_value': total_amort_anterieur_value,
                                        'total_amort_value_exo': total_amort_value_exo,
                                        })

                # Reset value
                ligne_detail = []
                total_vo = 0
                total_original_value = 0
                total_new_vo = 0
                total_new_original_value = 0
                total_original_value_exo = 0
                total_original_value_next = 0
                total_new_original_value_next = 0
                total_cession_value = 0
                total_cession_value_next = 0
                total_total_imo = 0
                total_total_amort = 0
                total_residual_value = 0
                total_amort_value = 0
                total_amort_value_next = 0
                total_amort_anterieur_value = 0
                total_amort_value_exo = 0

        # _logger.info("LIST..........AL........"+str(ligne_categ))
        return ligne_categ

    #Imprimer list acquisition
    def print_report_list_asset_acquisition(self):

        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")

        if self.categ_parent_id.code_account_asset in ["21","23","24"]: #Immo incorporel
            return self.env.ref('asset_managment.list_asset_acquisition_report').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22": #Terrain
                return self.env.ref('asset_managment.list_asset_acquisition_run_report').report_action(self.id)
        return self.env.ref('asset_managment.list_asset_acquisition_report').report_action(self.id)

    # Imprimer list des actifs cedes
    def print_report_list_asset_ceder(self):

        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")

        if self.categ_parent_id.code_account_asset in ["21", "23", "24"]:  # Immo incorporel
            return self.env.ref('asset_managment.list_asset_ceder_report').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22":  # Terrain
                return self.env.ref('asset_managment.list_asset_ceder_run_report').report_action(self.id)
        return self.env.ref('asset_managment.list_asset_ceder_report').report_action(self.id)

    # Imprimer list des actifs completement amortis
    def print_report_list_deja_amortis(self):

        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")

        if self.categ_parent_id.code_account_asset in ["21", "23", "24"]:  # Immo incorporel
            return self.env.ref('asset_managment.list_asset_deja_amortis_report').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22":  # Terrain
                return self.env.ref('asset_managment.list_asset_deja_amortis_report').report_action(self.id)
        return self.env.ref('asset_managment.list_asset_deja_amortis_report').report_action(self.id)

    # Imprimer list des actifs completement amortis
    def print_report_list_non_amortis(self):

        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles d'immobilisations")

        if self.categ_parent_id.code_account_asset in ["21", "23", "24"]:  # Immo incorporel
            return self.env.ref('asset_managment.list_asset_non_amortis_report').report_action(self.id)
        else:
            if self.categ_parent_id.code_account_asset == "22":  # Terrain
                return self.env.ref('asset_managment.list_asset_non_amortis_report').report_action(self.id)
        return self.env.ref('asset_managment.list_asset_non_amortis_report').report_action(self.id)

    def get_list_asset_insurance(self):
        list_all = []
        ligne_type = []
        ligne = []
        list_type_insurance = ['auto','rcce','mrb','vol','tri','maladie','mrh']
        for type in list_type_insurance:
            insurances = self.env['asset.insurance'].search([('type_insurance','=', type)])
            for ins in insurances:
                list_asset = ""
                for line in ins.asset_ids:
                    list_asset = list_asset+line.name+"/"
                date_effet = ""
                date_expiration = ""
                date_paiement_prime = ""
                if ins.date_start:
                    date_effet = ins.date_start.strftime('%d-%m-%Y')
                if ins.date_end:
                    date_expiration = ins.date_end.strftime('%d-%m-%Y')
                if ins.date_paiement_prime:
                    date_paiement_prime = ins.date_paiement_prime.strftime('%d-%m-%Y')
                ligne.append({'name': ins.name,
                                   'list_pat_assure': list_asset,
                                   'imat': ins.vh_immatriculation,
                                   'chassis': ins.vh_chassis,
                                   'vh_new_value': ins.vh_new_value,
                                   'vh_venal_value': ins.vh_venal_value,
                                   'affectation': ins.vh_attrib_id.name or "",
                                   'contrat': ins.contrat_number,
                                   'duree': ins.duration,
                                   'date_effet': date_effet,
                                   'date_expiration': date_expiration,
                                   'montant_prime': ins.amount_prime,
                                   'date_paiement_prime': date_paiement_prime,
                                   'garantie': ins.garantie,
                                   'franchise':ins.franchise,
                                   'exclusion':ins.exclusion,
                                   'delais_notification_sinistre': ins.delais_notification_sinistre,
                                   'delais_notification_realisation': ins.delais_notification_realisation,
                                   'frequence_maj':ins.frequence_maj
                                   })
            if len(ligne) != 0:
                ligne_type.append({'type': type, 'ligne': ligne})
                ligne = []

        list_all.append({'ligne_type':ligne_type})
        return list_all


    def get_list_synthese_insur_fol(self):
        list_all = []
        suivi_insurance = self.env['asset.insurance.followup'].search([('date_occurence','>=',self.date_start),
                                                                       ('date_occurence','<=',self.date_close),
                                                                       ])
        for line in suivi_insurance:
            dte_recoved = ""
            if line.date_recovered:
                dte_recoved = line.date_recovered.strftime('%d-%m-%Y')
            list_all.append({'sinister_nature': line.sinister_nature,
                             'date_occurence': line.date_occurence.strftime('%d-%m-%Y'),
                             'date_period_occurrence': line.date_period_occurrence,
                             'procedure_level': line.procedure_level,
                             'amount_ttc_recovered': line.amount_ttc_recovered,
                             'date_recovered': dte_recoved,
                             'observation': line.observation,
                             })
        return list_all

    #Generer synthese sinistre et indemnisation
    def print_report_list_synthese_insur_fol(self):
        return self.env.ref('asset_managment.list_asset_insurance_synthese_report').report_action(self.id)



    def get_list_asset_single(self):
        list_all = []
        ligne = []
        ligne_categ = []
        total_amount = 0
        asset_magnt = self.env['account.asset'].search([('id', '=', self.account_asset_id.id)])
        for asset in asset_magnt:
            asset_name = asset.name
            if asset.asset_managment_id and asset.asset_managment_id.equipment_id:
                list_requests = self.env['maintenance.request'].search(
                    [('equipment_id', '=', asset.asset_managment_id.equipment_id.id),
                     ('request_date', '>=', self.date_start),
                     ('request_date', '<=', self.date_close),
                     ])
                for req in list_requests:
                    ligne.append({'asset': asset.name,
                                  'date_request': req.request_date.strftime('%d-%m-%Y'),
                                  'user': req.employee_id.name,
                                  'service': asset.asset_managment_id.service_id.name,
                                  'department': asset.asset_managment_id.department_id.name,
                                  'name': req.name,
                                  'amount': req.amount_maintenance,
                                  'prestataire': req.prestataire_id.name or "",
                                  'mode': req.mode,
                                  'nature': req.nature_entretien,
                                  'name': req.name,

                                  })
                    total_amount += req.amount_maintenance

        if len(ligne) != 0:
            ligne_categ.append({'asset':asset_name, 'ligne': ligne, 'total': total_amount})
            ligne = []
            total_amount = 0

        list_all.append({"ligne_categ": ligne_categ})
        _logger.info("all.............."+str(list_all))
        return list_all

    #Generer fiche entretien patrimoine
    def print_report_list_asset_single(self):
        if not self.account_asset_id:
            raise Warning(_("Attention, vous devriez selectionner un patrimoine"))
        return self.env.ref('asset_managment.fiche_asset_maintenance_report').report_action(self.id)


    def get_list_asset_maintenance_categ(self):
        list_all = []
        ligne = []
        ligne_categ = []
        total_amount = 0
        for categ in self.category_ids:
            asset_magnt = self.env['asset.managment'].search([('category_id', '=', categ.id)])
            for asset in asset_magnt:
                # if asset.asset_managment_id and asset.asset_managment_id.equipment_id:
                list_requests = self.env['maintenance.request'].search([('equipment_id','=',asset.equipment_id.id),
                                                                        ('request_date', '>=', self.date_start),
                                                                        ('request_date', '<=', self.date_close),
                                                                        ])
                for req in list_requests:

                    ligne.append({'asset':asset.name,
                                        'date_request': req.request_date.strftime('%d-%m-%Y'),
                                        'user': req.employee_id.name,
                                        'service': asset.service_id.name,
                                        'department': asset.department_id.name,
                                        'name': req.name,
                                        'amount': req.amount_maintenance,
                                        'prestataire': req.prestataire_id.name or "",
                                        'mode': req.mode,
                                        'nature': req.nature_entretien,
                                  'name':req.name,

                                        })
                    total_amount += req.amount_maintenance

            if len(ligne) != 0:
                ligne_categ.append({'categ': categ.name,'ligne': ligne,'total': total_amount})
                ligne = []
                total_amount = 0

        list_all.append({"ligne_categ": ligne_categ})
        # _logger.info("ALL..............."+str(list_all))
        return list_all

    #Generer liste entretien patrimoine par famille
    def print_report_list_asset_maintenance_categ(self):
        if len(self.category_ids) == 0:
            raise Warning("Vous devriez choisir une ou plusieurs familles")
        return self.env.ref('asset_managment.list_asset_maintenance_report').report_action(self.id)


    def get_move_asset_data(self):
        list_data = []
        for rec in self:
            if rec.move_type == "move_acquisition":
                list_cat = []
                for categ in rec.category_ids:
                    list_cat.append(categ.id)
                    categ._compute_code_account_asset()
                categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                                     order="code_account_asset asc")

                if self.categ_parent_id.code_account_asset in ["21", "23", "24"]:
                    for categ in categs:

                        account_assets = self.env['account.asset'].search(
                            [('category_id', '=', categ.id),
                             ('state', 'in', ['draft', 'open', 'paused', 'close']),
                             ], order="acquisition_date asc")

                        for asset in account_assets:
                            line = False
                            if rec.move_export_type == "export_periodic":
                                line = self.env['account.move.line'].search(
                                    [('asset_id', '=', asset.id),('date', '>=', rec.date_start),
                                     ('date', '<=', rec.date_close),
                                     ('account_id', '=', asset.account_asset_id.id)], limit=1)
                            else:
                                line = self.env['account.move.line'].search(
                                    [('asset_id', '=', asset.id), ('account_id', '=', asset.account_asset_id.id)], limit=1)

                            if line:
                                move_acq = line.move_id
                                compte_tier = ""
                                move_date_format = ""
                                invoice_date_format = ""
                                for m_line in move_acq.line_ids:
                                    compte_tier = ""
                                    invoice_date = ""
                                    if m_line.partner_id:
                                        compte_tier = m_line.partner_id.property_account_payable_id.code

                                    day = str(move_acq.date.day)
                                    month = str(move_acq.date.month)
                                    year = str(move_acq.date.year)
                                    if len(day) == 1:
                                        day = "0" + day
                                    if len(month) == 1:
                                        month = "0" + month
                                    if len(year) == 2:
                                        year = "20" + year

                                    move_date_format = day + month + year[2:4]
                                    if move_acq.invoice_date:
                                        invoice_date = move_acq.invoice_date.strftime('%d/%m/%Y')
                                        day = str(move_acq.invoice_date.day)
                                        month = str(move_acq.invoice_date.month)
                                        year = str(move_acq.invoice_date.year)
                                        if len(day) == 1:
                                            day = "0" + day
                                        if len(month) == 1:
                                            month = "0" + month
                                        if len(year) == 2:
                                            year = "20" + year
                                        invoice_date_format = day+month+year[2:4]

                                    if m_line.account_id.code[0:1] != '4':
                                        list_data.append({'move_id':move_acq.id,
                                                           'asset_name':asset.name,
                                                           'asset_categ':asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                           'move_name':move_acq.name,
                                                           'move_ref':move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                           'move_date':move_acq.date.strftime('%d/%m/%Y'),
                                                           'move_date_format':move_date_format,
                                                           'invoice_date': invoice_date,
                                                           'invoice_date_format': invoice_date_format,
                                                           'move_journal': move_acq.journal_id.name,
                                                           'name': m_line.name,
                                                           'partner': m_line.partner_id.name or "",
                                                           'compte_tier': str(compte_tier),
                                                           'account': str(m_line.account_id.code),
                                                           'account_name': m_line.account_id.name,
                                                           'account_analytic': asset.account_analytic_id.code,
                                                           'account_analytic_name': asset.account_analytic_id.name,
                                                           'debit': m_line.debit,
                                                           'credit': m_line.credit,
                                                          'type_ecriture':'G',
                                                          'n_section':'0',
                                                          })
                                        list_data.append({'move_id': move_acq.id,
                                                          'asset_name': asset.name,
                                                          'asset_categ': asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                          'move_name': move_acq.name,
                                                          'move_ref': move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                          'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                          'move_date_format': move_date_format,
                                                          'invoice_date': invoice_date,
                                                          'invoice_date_format': invoice_date_format,
                                                          'move_journal': move_acq.journal_id.name,
                                                          'name': m_line.name,
                                                          'partner': m_line.partner_id.name or "",
                                                          'compte_tier': str(compte_tier),
                                                          'account': str(m_line.account_id.code),
                                                          'account_name': m_line.account_id.name,
                                                          'account_analytic': "",
                                                          'account_analytic_name': "",
                                                          'debit': m_line.debit,
                                                          'credit': m_line.credit,
                                                          'type_ecriture': 'A',
                                                          'n_section': '1',
                                                          })
                                    else:
                                        list_data.append({'move_id': move_acq.id,
                                                          'asset_name': asset.name,
                                                          'asset_categ': asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                          'move_name': move_acq.name,
                                                          'move_ref': move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                          'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                          'move_date_format': move_date_format,
                                                          'invoice_date': invoice_date,
                                                          'invoice_date_format': invoice_date_format,
                                                          'move_journal': move_acq.journal_id.name,
                                                          'name': m_line.name,
                                                          'partner': m_line.partner_id.name or "",
                                                          'compte_tier': str(compte_tier),
                                                          'account': str(m_line.account_id.code),
                                                          'account_name': m_line.account_id.name,
                                                          'account_analytic': "",
                                                          'account_analytic_name': "",
                                                          'debit': m_line.debit,
                                                          'credit': m_line.credit,
                                                          'type_ecriture': 'G',
                                                          'n_section': '0',
                                                          })
                else:# 22 TERRAINS
                    for categ in categs:
                        asset_runing = []
                        if rec.move_export_type == "export_periodic":
                            asset_runing = self.env['asset.running'].search(
                                [('category_id', '=', categ.id),
                                 ('state', 'not in', ['cancel']),
                                 ('date_open', '>=', rec.date_start),
                                 ('date_open', '<=', rec.date_close),
                                 ])
                        else:
                            asset_runing = self.env['asset.running'].search(
                                [('category_id', '=', categ.id),
                                 ('state', 'not in', ['cancel']),
                                 ])

                        for asset in asset_runing:
                            move_acq = asset.move_acquisition_id
                            if move_acq:
                                for m_line in move_acq.line_ids:
                                    compte_tier = ""
                                    invoice_date = ""
                                    move_date_format =  ";"
                                    invoice_date_format = ";"
                                    day = str(move_acq.date.day)
                                    month = str(move_acq.date.month)
                                    year = str(move_acq.date.year)
                                    if len(day) == 1:
                                        day = "0" + day
                                    if len(month) == 1:
                                        month = "0" + month
                                    if len(year) == 2:
                                        year = "20" + year
                                    move_date_format = day + month + year[2:4]

                                    if m_line.partner_id:
                                        compte_tier = m_line.partner_id.property_account_payable_id.code
                                    if move_acq.invoice_date:
                                        invoice_date = move_acq.invoice_date.strftime('%d/%m/%Y')
                                        day = str(move_acq.invoice_date.day)
                                        month = str(move_acq.invoice_date.month)
                                        year = str(move_acq.invoice_date.year)
                                        if len(day) == 1:
                                            day = "0" + day
                                        if len(month) == 1:
                                            month = "0" + month
                                        if len(year) == 2:
                                            year = "20" + year
                                        invoice_date_format = day + month + year[2:4]
                                    if m_line.account_id.code[0:1] != '4':
                                        list_data.append({'move_id': move_acq.id,
                                                          'asset_name': asset.name,
                                                          'asset_categ': asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                          'move_name': move_acq.name,
                                                          'move_ref': move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                          'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                          'move_date_format':move_date_format,
                                                          'invoice_date':invoice_date,
                                                          'invoice_date_format':invoice_date_format,
                                                          'move_journal': move_acq.journal_id.name,
                                                          'name': m_line.name,
                                                          'partner': m_line.partner_id.name or ";"  ,
                                                          'compte_tier': str(compte_tier),
                                                          'account': str(m_line.account_id.code),
                                                          'account_name': m_line.account_id.name,
                                                          'debit': m_line.debit,
                                                          'credit': m_line.credit,
                                                          'account_analytic': asset.account_analytic_id.code or "",
                                                          'account_analytic_name': asset.account_analytic_id.name or "",
                                                          'type_ecriture': 'G',
                                                          'n_section': '0',
                                                          })
                                        list_data.append({'move_id': move_acq.id,
                                                          'asset_name': asset.name,
                                                          'asset_categ': asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                          'move_name': move_acq.name,
                                                          'move_ref': move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                          'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                          'move_date_format': move_date_format,
                                                          'invoice_date': invoice_date,
                                                          'invoice_date_format': invoice_date_format,
                                                          'move_journal': move_acq.journal_id.name,
                                                          'name': m_line.name,
                                                          'partner': m_line.partner_id.name or ";",
                                                          'compte_tier': str(compte_tier),
                                                          'account': str(m_line.account_id.code),
                                                          'account_name': m_line.account_id.name,
                                                          'debit': m_line.debit,
                                                          'credit': m_line.credit,
                                                          'account_analytic': asset.account_analytic_id.code or "",
                                                          'account_analytic_name': asset.account_analytic_id.name or "",
                                                          'type_ecriture': 'A',
                                                          'n_section': '1',
                                                          })
                                    else:
                                        list_data.append({'move_id': move_acq.id,
                                                          'asset_name': asset.name,
                                                          'asset_categ': asset.category_id.name,
                                                          'asset_categ_id': asset.category_id.id,
                                                          'move_name': move_acq.name,
                                                          'move_ref': move_acq.ref,
                                                          'move_line_ref': m_line.name,
                                                          'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                          'move_date_format': move_date_format,
                                                          'invoice_date': invoice_date,
                                                          'invoice_date_format': invoice_date_format,
                                                          'move_journal': move_acq.journal_id.name,
                                                          'name': m_line.name,
                                                          'partner': m_line.partner_id.name or ";",
                                                          'compte_tier': str(compte_tier),
                                                          'account': str(m_line.account_id.code),
                                                          'account_name': m_line.account_id.name,
                                                          'debit': m_line.debit,
                                                          'credit': m_line.credit,
                                                          'account_analytic': asset.account_analytic_id.code or "",
                                                          'account_analytic_name': asset.account_analytic_id.name or "",
                                                          'type_ecriture': 'G',
                                                          'n_section': '0',
                                                          })

            if rec.move_type == "move_dotation":
                list_cat = []
                for categ in rec.category_ids:
                    list_cat.append(categ.id)
                    categ._compute_code_account_asset()
                categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                                     order="code_account_asset asc")

                for categ in categs:
                    account_assets = []
                    if rec.move_export_type == "export_periodic":
                        account_assets = self.env['account.asset'].search(
                            [('category_id', '=', categ.id),
                             ('state', 'in', ['draft', 'open', 'paused', 'close']),
                             ('acquisition_date', '>=', rec.date_start),
                             ('acquisition_date', '<=', rec.date_close),
                             ], order="acquisition_date asc")
                    else:
                        account_assets = self.env['account.asset'].search(
                            [('category_id', '=', categ.id),
                             ('state', 'in', ['draft', 'open', 'paused', 'close']),
                             ], order="acquisition_date asc")
                    for asset in account_assets:
                        for mv in asset.depreciation_move_ids:
                            if mv.state in ['posted']:
                                move_acq = mv
                                for m_line in move_acq.line_ids:
                                    compte_tier = ""
                                    move_date_format = ";"
                                    invoice_date_format = ";"
                                    day = str(move_acq.date.day)
                                    month = str(move_acq.date.month)
                                    year = str(move_acq.date.year)
                                    if len(day) == 1:
                                        day = "0" + day
                                    if len(month) == 1:
                                        month = "0" + month
                                    if len(year) == 2:
                                        year = "20" + year

                                    move_date_format = day + month + year[2:4]

                                    if m_line.partner_id:
                                        compte_tier = m_line.partner_id.property_account_payable_id.code

                                    if m_line.account_id.id in [asset.account_depreciation_id.id,asset.account_depreciation_expense_id.id]:
                                        if m_line.account_id.code[0:1] != '4':
                                            list_data.append({'move_id': move_acq.id,
                                                              'asset_name': asset.name,
                                                              'asset_categ': asset.category_id.name,
                                                              'asset_categ_id': asset.category_id.id,
                                                              'move_name': move_acq.name,
                                                              'move_ref': move_acq.ref,
                                                              'move_line_ref': m_line.name,
                                                              'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'move_date_format':move_date_format,
                                                              'invoice_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'invoice_date_format':invoice_date_format,
                                                              'move_journal': move_acq.journal_id.name,
                                                              'name': m_line.name,
                                                              'partner': m_line.partner_id.name or ";",
                                                              'compte_tier': str(compte_tier),
                                                              'account': str(m_line.account_id.code),
                                                              'account_name': m_line.account_id.name,
                                                              'debit': m_line.debit,
                                                              'credit': m_line.credit,
                                                              'account_analytic': asset.account_analytic_id.code or "",
                                                              'account_analytic_name': asset.account_analytic_id.name or "",
                                                              'type_ecriture': 'G',
                                                              'n_section': '0',
                                                              })
                                            list_data.append({'move_id': move_acq.id,
                                                              'asset_name': asset.name,
                                                              'asset_categ': asset.category_id.name,
                                                              'asset_categ_id': asset.category_id.id,
                                                              'move_name': move_acq.name,
                                                              'move_ref': move_acq.ref,
                                                              'move_line_ref': m_line.name,
                                                              'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'move_date_format': move_date_format,
                                                              'invoice_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'invoice_date_format': invoice_date_format,
                                                              'move_journal': move_acq.journal_id.name,
                                                              'name': m_line.name,
                                                              'partner': m_line.partner_id.name or ";",
                                                              'compte_tier': str(compte_tier),
                                                              'account': str(m_line.account_id.code),
                                                              'account_name': m_line.account_id.name,
                                                              'debit': m_line.debit,
                                                              'credit': m_line.credit,
                                                              'account_analytic': asset.account_analytic_id.code or "",
                                                              'account_analytic_name': asset.account_analytic_id.name or "",
                                                              'type_ecriture': 'A',
                                                              'n_section': '1',
                                                              })
                                        else:
                                            list_data.append({'move_id': move_acq.id,
                                                              'asset_name': asset.name,
                                                              'asset_categ': asset.category_id.name,
                                                              'asset_categ_id': asset.category_id.id,
                                                              'move_name': move_acq.name,
                                                              'move_ref': move_acq.ref,
                                                              'move_line_ref': m_line.name,
                                                              'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'move_date_format': move_date_format,
                                                              'invoice_date': move_acq.date.strftime('%d/%m/%Y'),
                                                              'invoice_date_format': invoice_date_format,
                                                              'move_journal': move_acq.journal_id.name,
                                                              'name': m_line.name,
                                                              'partner': m_line.partner_id.name or ";",
                                                              'compte_tier': str(compte_tier),
                                                              'account': str(m_line.account_id.code),
                                                              'account_name': m_line.account_id.name,
                                                              'debit': m_line.debit,
                                                              'credit': m_line.credit,
                                                              'account_analytic': asset.account_analytic_id.code or "",
                                                              'account_analytic_name': asset.account_analytic_id.name or "",
                                                              'type_ecriture': 'G',
                                                              'n_section': '0',
                                                              })

            if rec.move_type == "move_cession":
                list_cat = []
                for categ in rec.category_ids:
                    list_cat.append(categ.id)
                    categ._compute_code_account_asset()
                categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                                     order="code_account_asset asc")

                for categ in categs:
                    account_assets = self.env['account.asset'].search(
                        [('category_id', '=', categ.id),
                         ('state', 'in', ['draft', 'open', 'paused', 'close']),
                         ], order="acquisition_date asc")
                    for asset in account_assets:
                        line = False
                        code1 = "8%"
                        code2 = "9%"
                        list_account_rebut = self.env['account.account'].search(['|',('code','=ilike',code1),
                                                                                 ('code','=ilike',code2),
                                                                                 ('deprecated', '=', False),
                                                                                 ('company_id', '=', rec.company_id.id)])
                        if rec.move_export_type == "export_periodic":
                            line = self.env['account.move.line'].search(
                                [('asset_id', '=', asset.id), ('date', '>=', rec.date_start),
                                 ('date', '<=', rec.date_close), ('account_id', 'in', list_account_rebut.ids)],
                                limit=1)
                        else:
                            line = self.env['account.move.line'].search(
                                [('asset_id', '=', asset.id), ('account_id', 'in', list_account_rebut.ids)],limit=1)

                        if line:
                            move_acq = line.move_id
                            for m_line in move_acq.line_ids:
                                compte_tier = ""
                                if m_line.partner_id:
                                    compte_tier = m_line.partner_id.property_account_payable_id.code

                                list_data.append({'move_id': move_acq.id,
                                                  'asset_name': asset.name,
                                                  'asset_categ': asset.category_id.name,
                                                  'asset_categ_id': asset.category_id.id,
                                                  'move_name': move_acq.name,
                                                  'move_ref': move_acq.ref,
                                                  'move_date': move_acq.date.strftime('%d/%m/%Y'),
                                                  'invoice_date': move_acq.date.strftime('%d/%m/%Y'),
                                                  'move_journal': move_acq.journal_id.name,
                                                  'name': m_line.name,
                                                  'partner': m_line.partner_id.name or ";" ,
                                                  'compte_tier': str( compte_tier),
                                                  'account': str( m_line.account_id.code),
                                                  'account_name': m_line.account_id.name,
                                                  'debit': m_line.debit,
                                                  'credit': m_line.credit,
                                                  'account_analytic': asset.account_analytic_id.code or "",
                                                  'account_analytic_name': asset.account_analytic_id.name or "",

                                                  })

        return list_data


    def get_move_asset_category_data(self):
        list_data = []
        list_categ_data = []
        total_debit_A = 0
        total_debit_G = 0
        total_credit_A = 0
        total_credit_G = 0


        dday = str(date.today().day)
        dmonth = str(date.today().month)
        dyear = str(date.today().year)
        if len(dday) == 1:
            dday = "0" + dday
        if len(dmonth) == 1:
            dmonth = "0" + dmonth
        if len(dyear) == 2:
            dyear = "20" + dyear
        d_date_format = dday + dmonth + dyear[2:4]

        list_cat = []
        for categ in self.category_ids:
            list_cat.append(categ.id)

        data_asset = self.get_move_asset_data()
        categs = self.env['asset.managment.category'].search([('id', 'in', list_cat)],
                                                             order="code_account_asset asc")
        for categ in categs:
            compte_credit_A = ""
            compte_credit_G = ""
            compte_debit_A = ""
            compte_debit_G = ""

            compte_credit_name_A = ""
            compte_credit_name_G = ""
            compte_debit_name_A = ""
            compte_debit_name_G = ""
            for line in data_asset:
                if line.get('asset_categ_id') == categ.id:
                    if line.get('type_ecriture') == 'A':
                        total_debit_A += line.get('debit')
                        total_credit_A += line.get('credit')
                        if line.get('debit') != 0:
                            compte_debit_A = line.get('account')
                            compte_debit_name_A = line.get('account_name')
                        if line.get('credit') != 0:
                            compte_credit_A = line.get('account')
                            compte_credit_name_A = line.get('account_name')


                    if line.get('type_ecriture') == 'G':
                        total_debit_G += line.get('debit')
                        total_credit_G += line.get('credit')

                        if line.get('debit') != 0:
                            compte_debit_G = line.get('account')
                            compte_debit_name_G = line.get('account_name')
                        if line.get('credit') != 0:
                            compte_credit_G = line.get('account')
                            compte_credit_name_G = line.get('account_name')

            #DEBIT G
            list_categ_data.append({'asset_categ': categ.name,
                                    'move_name': categ.name,
                                    'move_ref': categ.code,
                                    'move_line_ref': categ.name,
                                    'move_date': date.today().strftime('%d/%m/%Y'),
                                    'move_date_format': d_date_format,
                                    'invoice_date': date.today().strftime('%d/%m/%Y'),
                                    'invoice_date_format': d_date_format,
                                    'move_journal': "ACHT",
                                    'name': categ.name,
                                    'partner': "",
                                    'compte_tier': "",
                                    'account': compte_debit_G,
                                    'account_name': compte_debit_name_G,
                                    'account_analytic': "",
                                    'account_analytic_name': "",
                                    'debit': total_debit_G,
                                    'credit': 0,
                                    'type_ecriture': 'G',
                                    'n_section': '0',
                                    })
            #dEBIT A
            list_categ_data.append({'asset_categ': categ.name,
                                    'move_name': categ.name,
                                    'move_ref': categ.code,
                                    'move_line_ref': categ.name,
                                    'move_date': date.today().strftime('%d/%m/%Y'),
                                    'move_date_format': d_date_format,
                                    'invoice_date': date.today().strftime('%d/%m/%Y'),
                                    'invoice_date_format': d_date_format,
                                    'move_journal': "ACHT",
                                    'name': categ.name,
                                    'partner': "",
                                    'compte_tier': "",
                                    'account': compte_debit_A,
                                    'account_name': compte_debit_name_A,
                                    'account_analytic': "",
                                    'account_analytic_name': "",
                                    'debit': total_debit_A,
                                    'credit': 0,
                                    'type_ecriture': 'A',
                                    'n_section': '1',
                                    })
            #credit G
            list_categ_data.append({'asset_categ': categ.name,
                                    'move_name': categ.name,
                                    'move_ref': categ.code,
                                    'move_line_ref': categ.name,
                                    'move_date': date.today().strftime('%d/%m/%Y'),
                                    'move_date_format': d_date_format,
                                    'invoice_date': date.today().strftime('%d/%m/%Y'),
                                    'invoice_date_format': d_date_format,
                                    'move_journal': "ACHT",
                                    'name': categ.name,
                                    'partner': "",
                                    'compte_tier': "",
                                    'account': compte_credit_G,
                                    'account_name': compte_credit_name_G,
                                    'account_analytic': "",
                                    'account_analytic_name': "",
                                    'debit': 0,
                                    'credit': total_credit_G,
                                    'type_ecriture': 'G',
                                    'n_section': '0',
                                    })
            #Credit A
            list_categ_data.append({'asset_categ': categ.name,
                                    'move_name': categ.name,
                                    'move_ref': categ.code,
                                    'move_line_ref': categ.name,
                                    'move_date': date.today().strftime('%d/%m/%Y'),
                                    'move_date_format': d_date_format,
                                    'invoice_date': date.today().strftime('%d/%m/%Y'),
                                    'invoice_date_format': d_date_format,
                                    'move_journal': "ACHT",
                                    'name': categ.name,
                                    'partner': "",
                                    'compte_tier': "",
                                    'account': compte_credit_A,
                                    'account_name': compte_credit_name_A,
                                    'account_analytic': "",
                                    'account_analytic_name': "",
                                    'debit': 0,
                                    'credit': total_credit_A,
                                    'type_ecriture': 'A',
                                    'n_section': '1',
                                    })

            total_debit_A = 0
            total_debit_G = 0
            total_credit_A = 0
            total_credit_G = 0

        return list_categ_data


    def get_move_asset_data_file_csv(self):
        if self.move_type == 'move_acquisition':
            return self.get_move_asset_data_csv()
        else:
            return self.get_move_asset_data_other_csv()

    def get_move_asset_data_file_txt(self):
        if self.move_type == 'move_acquisition':
            return self.get_move_asset_data_txt()
        else:
            return self.get_move_asset_data_other_txt()

    #Exporter Fichier
    def get_move_asset_data_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_move_asset_data()

        file_name = "ecriture_compta_"+(self.move_type or "")+"_"+(self.categ_parent_id.name or "")

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        # tilte = ['Date', 'No Piece', 'No Facture', 'No Compte General', 'No Compte Tier', "Libelle d'écriture",
        #          "Date Echeance", "Position Journal", 'Debit', 'Credit']
        # file_line = (
        #         u'Journal;Date;No Piece;No Facture;Ref Piece;No Compte General;No Compte Tier;Libelle ecriture;Date Echeance;Position Journal;Debit;Credit' + "\n"
        # )

        # full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            file_line =(
                str("ACHYDE") + ";" +
                str(self.set_ch_fr_eng(line['move_date_format'] or ""))+";"+
                str(self.set_ch_fr_eng(line['move_name'] or ""))+";"+
                str(self.set_ch_fr_eng(line['move_name'] or ""))+";"+
                str(self.set_ch_fr_eng(line['move_ref'] or ""))+";"+
                str(self.set_ch_fr_eng(line['account'] or ""))+";"+
                str(self.set_ch_fr_eng(line['partner'] or ""))+";"+
                str(self.set_ch_fr_eng(line['account_analytic'] or ""))+";"+
                str(self.set_ch_fr_eng(line['account_analytic_name'] or ""))+";"+
                str(self.set_ch_fr_eng(line['move_line_ref'] or "")) + ";" +
                str(self.set_ch_fr_eng(line['invoice_date_format'] or "")) + ";" +
                str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";" +
                str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',') + "\n"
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
            'name': 'ecriture_compta',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }

    # Exporter Fichier
    def get_move_asset_data_txt(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "txt" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_move_asset_data()

        file_name = "ecriture_compta_" + (self.move_type or "") + "_" + (self.categ_parent_id.name or "")

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        # tilte = ['Date', 'No Piece', 'No Facture', 'No Compte General', 'No Compte Tier', "Libelle d'écriture",
        #          "Date Echeance", "Position Journal", 'Debit', 'Credit']
        # file_line = (
        #         u'DateNo Piece    No Facture    No Compte General    No Compte Tier    Libelle ecriture    Date Echeance    Position Journal    Debit    Credit' + "\n"
        # )
        #
        # full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            file_line = (
                    str("ACHYDE") + ";"  +
                    str(self.set_ch_fr_eng(line['move_date_format'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['move_ref'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['account'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['partner'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['account_analytic'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['account_analytic_name'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['move_line_ref'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['invoice_date_format'] or "")) + ";"  +
                    str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";"  +
                    str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',')   + "\n"
            )
            full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".txt"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()

        # read_file = pd.read_csv(file_name + ".txt")
        # read_file.to_csv(file_name + ".csv", index=None)
        return {
            'type': 'ir.actions.act_url',
            'name': 'ecriture_compta',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.txt?download=true' % (attachment.id, file_name),
        }

    def get_move_asset_data_excel(self):
        workbook = xlwt.Workbook(encoding="UTF-8")
        worksheet = workbook.add_sheet('DATA_MOVE', cell_overwrite_ok=True)
        style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        # Add Titre



        tilte = ['Type', 'Journal', 'Date', 'No Piece', 'No Facture','Ref  Piece', 'No Compte General', 'No Compte Tier','Compte Analytic','No section' , "Libelle d'écriture",
                 "Date Echeance",'Debit', 'Credit']

        code_journal = "OD"
        if self.move_type == 'move_acquisition':
            code_journal = "ACHYDE"

        col_width = 128 * 30
        col = 0
        for tl in tilte:
            worksheet.write(0, col, tl, style_text_wrap_font_bold_black_color)
            worksheet.col(col).width = col_width
            col +=1
        # Format Date

        style0 = xlwt.easyxf(num_format_str="Text")

        style1 = xlwt.XFStyle()
        style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = xlwt.XFStyle()
        style2.num_format_str = '$#,##0.00'

        # Format Float
        style3 = xlwt.XFStyle()
        style3.num_format_str = '0.00'

        # Add Data body content
        row = 1
        data_value = self.get_move_asset_data()

        for line in data_value:
            worksheet.write(row, 0, line['type_ecriture'],style0)
            worksheet.write(row, 1, code_journal,style0)
            worksheet.write(row, 2, line['move_date_format'] or "",style0)
            worksheet.write(row, 3, line['move_name'] or "",style0)
            worksheet.write(row, 4, line['move_name'] or "",style0)
            worksheet.write(row, 5, line['move_ref'] or "",style0)
            worksheet.write(row, 6, line['account'] or "",style0)
            worksheet.write(row, 7, line['partner'] or "",style0)
            worksheet.write(row, 8, line['account_analytic'] or "",style0)
            worksheet.write(row, 9, line['n_section'] or "", style0)
            # worksheet.write(row, 7, line['account_analytic_name'] or "",style0)
            worksheet.write(row, 10, line['move_line_ref'] or "",style0)
            worksheet.write(row, 11, line['invoice_date_format'] or "",style0)
            worksheet.write(row, 12, str(line['debit'] or 0.0).replace('.', ','),style3)
            worksheet.write(row, 13, str(line['credit'] or 0.0).replace('.', ','),style3)
            row = row + 1

        fp = BytesIO()
        file_name = "ecriture_compta_" + (self.move_type or "") + "_" + (self.categ_parent_id.name or "")+".xls"
        workbook.save(fp)
        self.write({'file_name': base64.encodestring(fp.getvalue()),
                    'summary_data': file_name})
        fp.close()

        view_ref = self.env['ir.model.data'].get_object_reference('asset_managment', 'asset_wizard_export_move_line_view_form')

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'view_type': 'form',
            'res_id': self.id,
            'view_id': view_ref and view_ref[1] or False,
            'target': 'new',
        }


    def get_move_asset_category_data_excel(self):
        workbook = xlwt.Workbook(encoding="UTF-8")
        worksheet = workbook.add_sheet('DATA_MOVE', cell_overwrite_ok=True)
        style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        # Add Titre



        tilte = ['Type', 'Journal', 'Date', 'No Piece', 'No Facture','Ref  Piece', 'No Compte General', 'No Compte Tier','Compte Analytic','No section' , "Libelle d'écriture",
                 "Date Echeance",'Debit', 'Credit']

        code_journal = "OD"
        if self.move_type == 'move_acquisition':
            code_journal = "ACHYDE"

        col_width = 128 * 30
        col = 0
        for tl in tilte:
            worksheet.write(0, col, tl, style_text_wrap_font_bold_black_color)
            worksheet.col(col).width = col_width
            col +=1
        # Format Date

        style0 = xlwt.easyxf(num_format_str="Text")

        style1 = xlwt.XFStyle()
        style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = xlwt.XFStyle()
        style2.num_format_str = '$#,##0.00'

        # Format Float
        style3 = xlwt.XFStyle()
        style3.num_format_str = '0.00'

        # Add Data body content
        row = 1
        data_value = self.get_move_asset_category_data()

        for line in data_value:
            worksheet.write(row, 0, line['type_ecriture'],style0)
            worksheet.write(row, 1, code_journal,style0)
            worksheet.write(row, 2, line['move_date_format'] or "",style0)
            worksheet.write(row, 3, line['move_name'] or "",style0)
            worksheet.write(row, 4, line['move_name'] or "",style0)
            worksheet.write(row, 5, line['move_ref'] or "",style0)
            worksheet.write(row, 6, line['account'] or "",style0)
            worksheet.write(row, 7, line['partner'] or "",style0)
            worksheet.write(row, 8, line['account_analytic'] or "",style0)
            worksheet.write(row, 9, line['n_section'] or "", style0)
            # worksheet.write(row, 7, line['account_analytic_name'] or "",style0)
            worksheet.write(row, 10, line['move_line_ref'] or "",style0)
            worksheet.write(row, 11, line['invoice_date_format'] or "",style0)
            worksheet.write(row, 12, str(line['debit'] or 0.0).replace('.', ','),style3)
            worksheet.write(row, 13, str(line['credit'] or 0.0).replace('.', ','),style3)
            row = row + 1

        fp = BytesIO()
        file_name = "ecriture_compta_" + (self.move_type or "") + "_" + (self.categ_parent_id.name or "")+".xls"
        workbook.save(fp)
        self.write({'file_name': base64.encodestring(fp.getvalue()),
                    'summary_data': file_name})
        fp.close()

        view_ref = self.env['ir.model.data'].get_object_reference('asset_managment', 'asset_wizard_export_move_line_view_form')

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'view_type': 'form',
            'res_id': self.id,
            'view_id': view_ref and view_ref[1] or False,
            'target': 'new',
        }

    def get_move_asset_data_other_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_move_asset_data()

        file_name = "ecriture_compta_" + (self.move_type or "") + "_" + (self.categ_parent_id.name or "")

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        tilte = ['Date', 'Categorie', 'Journal', 'No Piece', 'No Compte General', 'Compte General', 'Partenaire',
                 "Libelle d'ecriture",
                 "Actif liee", 'Debit', 'Credit']

        # file_line = (
        #         u'Date;Categorie;Journal;No Piece;No Compte General;Compte General;Partenaire;Libelle ecriture;Actif liee;Debit;Credit' + "\n"
        # )
        #
        # full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            file_line = (
                    # str(self.set_ch_fr_eng(line['move_date'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['asset_categ'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['move_journal'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['move_name'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['account'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['account_name'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['partner'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['move_ref'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['asset_name'] or "")) + ";" +
                    # str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";" +
                    # str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',')  + "\n"
                    str("OD") + ";" +
                    str(self.set_ch_fr_eng(line['move_date_format'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['account'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['partner'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['account_analytic_name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_line_ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['invoice_date_format'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',') + "\n"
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
            'name': 'ecriture_compta',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    # Exporter Fichier
    def get_move_asset_data_other_txt(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "txt" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_move_asset_data()

        file_name = "ecriture_compta_" + (self.move_type or "") + "_" + (self.categ_parent_id.name or "")

        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'Date  Categorie   Journal No Piece    No Compte General   Compte General  Partenaire  Libelle ecriture    Actif liee  Debit   Credit' + "\n"
        )

        full_doc.write(file_line)

        # ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            file_line = (
                    # str(self.set_ch_fr_eng(line['move_date'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['asset_categ'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['move_journal'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['move_name'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['account'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['account_name'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['partner'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['move_ref'] or "")) + ";"  +
                    # str(self.set_ch_fr_eng(line['asset_name'] or "")) + "   " +
                    # str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";"  +
                    # str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',')   + "\n"

                    str("OD") + ";" +
                    str(self.set_ch_fr_eng(line['move_date_format'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_name'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['account'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['partner'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['move_line_ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['invoice_date_format'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['debit'] or 0.0)).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['credit'] or 0.0)).replace('.', ',') + "\n"
            )
            full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".txt"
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
            'name': 'ecriture_compta',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.txt?download=true' % (attachment.id, file_name),
        }



    def get_asset_valisation_data(self):
        list_all = []
        ligne = []
        list_cat = []
        list_categ = []
        total = 0
        total_categ = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',self.location_id.id)])
        for st in stock_quant:
            asset_magnt = self.env['asset.managment'].search([('product_id', '=', st.product_id.id)], limit=1)
            for asset in asset_magnt:
                original_value = 0
                if asset.original_value != 0:
                    original_value = asset.original_value
                else:
                    if asset.new_original_value != 0:
                        original_value = asset.new_original_value
                        
                ligne.append({'asset': asset.name,
                                 'qty': asset.qty_available,
                                 'original_value': original_value,
                                 'valeur': asset.qty_available * original_value})
                total += asset.qty_available * original_value

        list_all.append({'ligne': ligne,
                           'total': total})
        return list_all

    def print_valeur_stock_actual(self):
        return self.env.ref('asset_managment.fiche_stock_valor_report').report_action(self.id)

