# -*- coding: utf-8 -*-

'''
Created on 14 Juin. 2018

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, _
from datetime import date, timedelta, datetime
from time import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import json
import uuid
import logging
import qrcode
import base64
import io
from io import BytesIO

import xlrd
import xlwt
import xlsxwriter
from odoo.tools import date_utils

from odoo.addons import decimal_precision as dp
from . import integerToWord

_logger = logging.getLogger(__name__)


class BTPSiteConstruction(models.Model):
    """
    Class BTP Site Construction
    """

    _inherit = "project.project"

    _description = "BTP Site Construction"
    _order = "btp_site_construction_number asc"

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspended', "Suspendu"),
        ('blocked', "Bloqué"),
        ('close', "Fermé"),
        ('finished', "Terminé"),
    ]

    @api.model
    def create(self, vals):

        res = super(BTPSiteConstruction, self).create(vals)

        self.env.ref("btp.project_stage_data_draft").write({'project_ids': [(4, res.id)]})
        self.env.ref("btp.project_stage_data_run").write({'project_ids': [(4, res.id)]})
        self.env.ref("btp.project_stage_data_suspend").write({'project_ids': [(4, res.id)]})
        self.env.ref("btp.project_stage_data_terminated").write({'project_ids': [(4, res.id)]})
        self.env.ref("btp.project_stage_data_closed").write({'project_ids': [(4, res.id)]})

        budget = self.env['crossovered.budget'].create({'name': 'Budget ' + str(res.name),
                                                        'user_id': self.env.user.id,
                                                        'date_from': res.date_open,
                                                        'date_to': res.date_previsional_close,
                                                        'state': 'draft'})
        res.budget_id = budget.id
        # if res.budget_id and res.budget_id.state in ['draft', 'check']:
        #     # self.env.user.notify_warning(message=_(u"Le Budget attaché à ce projet n'est pas encore validé !"),
        #     #                              title="INFOS", sticky="red")
        #     _logger.ValidationError("Le Budget attaché à ce projet n'est pas encore validé !")
            
        
        config = self.env['project.config.settings'].create({'project_id': res.id,
                                                             'guarantee_deposit_rate': 5})
        res.config_project_id = config

        if res.is_btp:
            sequence_btp_number = self.env['ir.sequence'].next_by_code('btp.site.construction.number')
            res.write({'color': 3, 'btp_site_construction_number': sequence_btp_number})

            res.create_emplacement_stock_projet()
            res.create_type_operation_recep_project()
            res.project_token_identify = uuid.uuid4().hex
        return res

    @api.model
    def _default_project_group_id(self):
        return self.env.ref('btp.group_visibly_single').id

    # Zone chantier
    activities_ids = fields.One2many("project.activity", "project_id", string=_("Activité"), help="")
    lot_ids = fields.One2many("btp.project.lot.section", "project_id", string=_("Section/Lot"), help="")
    task_ids = fields.One2many('project.task', 'project_id', copy=True, string='Tâches', ondelete='cascade',
                               domain=['|', ('stage_id.fold', '=', False), ('stage_id', '=', False)])
    user_id = fields.Many2one('res.users', string=_('Responsable Projet'), default=lambda self: self.env.user,
                              tracking=True)
    parent_id = fields.Many2one('project.task', string=_('TAche Parent'), index=True)
    project_parent_id = fields.Many2one('project.task', string=_('Projet Parent'), index=True)
    partner_id = fields.Many2one('res.partner', string=_("Maitre d'ouvrage"), auto_join=True,
                                 tracking=True)
    name = fields.Char(string=_("Nom"), index=True, required=True, tracking=True)
    btp_site_construction_number = fields.Char(string=_("Numéro Projet"), help="Indique le numéro de projet")
    project_number = fields.Char(string=_(" Projet Number"), help="Indique le numéro de Projet")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")
    date_close = fields.Date(string=_("Date Fin réelle"), help="")
    date_start_execution = fields.Date(string=_("Date Début exécution"), help="")
    date_validity_sale = fields.Date(string=_("Date Validité de l'offre"), help="")
    delay_execution = fields.Char(string=_("Délais exécution "), help="")
    validity_date = fields.Date(string=_("Date validité "), help="")
    previsional_duration = fields.Float(string=_("Durée prévue"), compute="_compute_previsional_duration", store=True)
    real_duration = fields.Float(string=_("Durée réelle"), compute="_compute_real_duration", store=True)
    description = fields.Text(string=_("Description"), translate=True)
    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),
                                help="Indique le budget lié au projet")
    budget_line_ids = fields.One2many("crossovered.budget.lines",
                                      string=_("Ligne Budgetaire"), related="budget_id.crossovered_budget_line", copy=True,
                                      help="Indique les differentes lignes budgetaires") #related="budget_id.crossovered_budget_line",
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")

    # === Analytic fields === #
    analytic_line_ids = fields.One2many(
        comodel_name='account.analytic.line', inverse_name='move_line_id',
        string='Ligne Analityc',
    )
    analytic_distribution = fields.Json(
    )  # # add the inverse function used to trigger the creation/update of the analytic lines accordingly (field originally defined in the analytic mixin)


    state = fields.Selection(STATES, string=_("Etat"), default="draft", readonly=True, copy=False, tracking=True,
                             help="")
    reason_blocking = fields.Text(string=_("Raison blocage"), help="")
    date_blocking = fields.Date(string=_("Date Blockage"), help="Indique la date de blockage")
    is_btp = fields.Boolean(string=_("Est un projet btp"), index=True, help=u"")
    payment_term_id = fields.Many2one("account.payment.term", string=_("Condition de paiement"), help="")

    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    project_type = fields.Selection([('particular', 'Particulier'),
                                     ('administration', 'Administration')], string=_("Type projet"), help="")
    financial_type = fields.Selection([('particular', 'Particulier'),
                                       ('country_budget', "Budget de l'Etat"),
                                       ('funder', "Bailleur de fonds"),
                                       ('company_prived', 'Société Privée')], string=_("Type de Financement"), help="")
    funder_partner_id = fields.Many2one("res.partner", string=_("Bailleur de fonds"), help="")
    ministry_tutel_id = fields.Many2one("res.partner", string=_("Ministère de tutel"), help="")

    project_nature_id = fields.Many2one("btp.project.nature", string=_("Nature Projet"), help="")
    project_programme_id = fields.Many2one("btp.project.programme", string=_("Programme Projet"), help="")
    object = fields.Text(string=_("Objet"), help="")
    task_number = fields.Integer(string=_("Nb Tâches"), compute="_compute_task_number", store=True)
    activity_number = fields.Integer(string=_("Nb Activité"), compute="_compute_activity_number", store=True)
    task_child_number = fields.Integer(string=_("Nb Tâches "), compute="_compute_task_child_count", store=True)
    purchase_number = fields.Integer(string=_("Nb Achat"), compute="_compute_purchase_number", help="")
    sale_number = fields.Integer(string=_("Nb Vente"), compute="_compute_sale_number", help="")
    invoice_number = fields.Integer(string=_("Nb Facture Clt"), compute="_compute_invoice_number", help="")
    invoice_number_supplier = fields.Integer(string=_("Nb Facture Four"), compute="_compute_invoice_number_supplier",
                                             help="")
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")
    decompte_count = fields.Integer(string=_("Decompte"), compute="_compute_invoice_number", help="")
    decompte_ids = fields.One2many("decompte.invoice", "project_id", string=_("Décomptes"),
                                   help="Indique la liste des décompte projet")
    # Partner project
    architect_id = fields.Many2one("res.partner", string=_("Architecte"),
                                   help="Indique le partenaire architecte du projet")
    office_studies_id = fields.Many2one("res.partner", string=_("Bureau Etude "),
                                        help="Indique le partenaire bureau d'étude du projet")
    office_control_id = fields.Many2one("res.partner", string=_("Bureau de contrôle "),
                                        help="Indique le partenaire bureau de contrôle du projet")
    master_of_work_id = fields.Many2one("res.partner", string=_("Maitre d’ouvrage (MOA) "),
                                        help="Indique le partenaire Maitre d’ouvrage  du projet")
    project_manager_id = fields.Many2one("res.partner", string=_("Maitre d'oeuvre"),
                                         compute="_compute_project_manager_id", store=True, help="")

    # Zone DAO aboutissant au chantier
    sale_order_id = fields.Many2one("sale.order",string=_("Cotation"),
                                    help="Indique le devis généré du projet")
    sale_id = fields.Integer(string=_("Offre Commerciale"),
                                   help="Indique le devis généré du projet")
    date_cmd = fields.Date(string=_("Date Commande"), help="Indique la date de commande ou du DAO")
    cmd_number = fields.Char(string=_("Numéro Offre"), help="Indique le numéro commande")
    amount_ht_cmd = fields.Float(string=_("Montant HT"))
    coef_eloigment = fields.Float(string=_("Coefficient d'éloignement"), digits='btp_coef', default=0,
                                  help="")
    fee_supervisor_rate = fields.Float(string=_("Taux Frais Supervision"), digits='btp_coef',
                                       default=0, help="")
    dao_market_ids = fields.One2many("dao.market", "project_id", string=_("Marché(s)"), help="")
    is_dao_market_generate = fields.Boolean(default=False)
    budget_line_market_number = fields.Char(string=_("N° Ligne de budget du marché"))
    service_order_market_number = fields.Char(string=_("N° d'ordre de service du marché"))

    # Invoices sale order
    account_invoice_ids = fields.One2many("account.move", "project_id", string=_("Factures"), help="")
    account_invoice_id = fields.Many2one("account.move", string=_("Decompte"), copy=False, help="")

    # Config setting
    config_project_id = fields.Many2one("project.config.settings", string=_("Configuration Projet"), help=u"")
    detail_price_ids = fields.One2many("project.price.detail", "project_id", string=_("Détail de Prix"),
                                       help=u"")

    # Caution soumission

    caution_ids = fields.One2many("btp.caution", "project_id", string=_("Caution"), help="")

    soumission_deposit = fields.Float(string=_("Caution de soumission"), help="")
    soumission_deposit_rate = fields.Float(string=_("Taux Caution de soumission"), compute="_compute_caution_rate",
                                           store=True, help="")
    soumission_deposit_start_date = fields.Date(string=_("Date début caution soumission"))
    soumission_deposit_end_date = fields.Date(string=_("Date fin caution soumission"))
    soumission_deposit_duration = fields.Date(string=_("Durée caution soumission"))

    # Caution avance demarrage
    advance_deposit = fields.Float(string=_("Avance Caution démarrage"), related="config_project_id.advance_deposit",
                                   store=True, help="")
    advance_deposit_rate = fields.Float(string=_("Taux Avance Caution démarrage"),
                                        related="config_project_id.advance_deposit_rate", store=True, help="")
    advance_deposit_start_date = fields.Date(string=_("Date début avance caution"),
                                             related="config_project_id.advance_deposit_start_date", store=True, )
    advance_deposit_end_date = fields.Date(string=_("Date fin avance caution"),
                                           related="config_project_id.advance_deposit_end_date", store=True, )
    advance_deposit_duration = fields.Date(string=_("Durée avance caution"),
                                           related="config_project_id.advance_deposit_duration", store=True, )

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), related="config_project_id.guarantee_deposit",
                                     store=True, help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"),
                                          related="config_project_id.guarantee_deposit_rate", store=True,
                                          help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_start_date = fields.Date(string=_("Date début caution garantie"),
                                               related="config_project_id.guarantee_deposit_start_date", store=True,
                                               help="")
    guarantee_deposit_end_date = fields.Date(string=_("Date fin caution garantie"),
                                             related="config_project_id.guarantee_deposit_end_date", store=True,
                                             help="")
    guarantee_deposit_duration = fields.Date(string=_("Durée caution garantie"),
                                             related="config_project_id.guarantee_deposit_duration", store=True,
                                             help="")

    # Sale Sheet
    btp_sale_sheet_ids = fields.One2many("btp.sale.sheet.margin", "project_id", string=_("Frais Généraux/Marge"),
                                         help="")  # related="config_project_id.fee_ids", store=True,
    margin_rate = fields.Float(string=_("Taux de Marge prévu"), compute="_compute_margin_rate",
                               digits='btp', store=True)  # compute="_compute_margin_rate",
    margin_rate_reel = fields.Float(string=_("Taux de Marge réel"),
                                    digits='btp')  # compute="_compute_margin_rate",
    coef_margin = fields.Float(string=_("Coef de marge(K)"), digits='btp',
                               compute="_compute_coef_margin", store=True, tracking=True, help="")
    fix_cost = fields.Float(string=_("Total Charge projet"), compute="_compute_fix_cost", store=True, help="")
    commune_cost = fields.Float(string=_("Charge Commune projet"), compute="_compute_fix_cost", store=True, help="")
    supervisor_cost = fields.Float(string=_("Supervision Projet"), compute="_compute_fix_cost", store=True, help="")

    prh = fields.Float(string=_("PRH"), help="")  # compute="_compute_prh", store=True,
    cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente HT"),
                                         help="Coût vente projet sans la marge")  # compute="_compute_cumul_res_sale_amount",  store=True,
    cumul_res_prev_amount = fields.Float(string=_("Total Prix prévu "), compute="_compute_cumul_res_prev_amount",
                                         store=True, help="Coût vente projet sans la marge")
    gross_margin = fields.Float(string=_("Marge Brute"), help="")  # compute="_compute_gross_margin",
    cumult_time_project = fields.Float(string=_("Durée prévu (heure)"), compute="get_cumul_time_project", store=True,
                                       help="")
    sale_order_amount_to_obtain = fields.Float(string=_("Total HT à Obtenir (NB. Valeur d'un lot ou du projet si pas de lot)"), help="")
    lot_for_net_to_obtain_id = fields.Many2one("btp.project.lot.section", string=_("Lot cible"), help="")

    coef_margin_to_use = fields.Float(string=_("Coef de marge(K) à utiliser "), digits='btp', help="")
    margin_rate_to_use = fields.Float(string=_("Taux de Marge à utiliser"),
                                      digits='btp')  # compute="_compute_margin_rate",
    taxes_ids = fields.Many2many("account.tax", string=_("Taxes Devis"), help="")

    # Ressource
    btp_resource_ids = fields.One2many("btp.task.resource", "project_id", string=_("Resources globales"), copy=True,
                                       domain=[('is_global_resource_project', '=', True)], help="")
    btp_supervisor_resource_ids = fields.One2many("btp.task.resource.supervisor", "project_id",
                                                  string=_("Supervision Resources"), copy=True, help="")
    # Decompte

    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), compute="compute_amount_decompte_total",
                                         store=True, default=0, help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0,
                                         help="")  # compute="compute_rate_decompte_advance",
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100,
                                      compute="_compute_rate_decompte_rest", store=True, help="")
    effective_hours = fields.Float(string=_("Durée réalisée"), compute="_compute_effective_hours_percent", store=True,
                                   help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"), compute="_compute_effective_hours_percent",
                                           store=True, tracking=True, help="")

    # Geolocalisation
    partner_locator_id = fields.Many2one("res.partner", string=_("partenaire localisation"))
    country_id = fields.Many2one("res.country", string=_("Pays"),
                                 default=lambda self: self.env.user.company_id.country_id)
    city = fields.Char(string=_("Ville"), default=lambda self: self.env.user.company_id.city,
                       help="Indique la ville ou se situe le chantier")
    region = fields.Char(string=_("Province/Région"), default=lambda self: self.env.user.company_id.x_region,
                         help="Indique la région ou se situe le chantier")
    departement = fields.Char(string=_("Département"), default=lambda self: self.env.user.company_id.x_departement,
                              help="Indique le departement ou se situe le chantier")
    place_of_execution = fields.Char(string=_("Lieu dit "), help="le lieu du quartier se situe le chantier")
    latitude = fields.Float(string=_("Latitude"), digits=(16, 5), help="Indique la latitude du lieu")
    longitude = fields.Float(string=_("Longitude"), digits=(16, 5), help="Indique la longitude du lieu")
    date_localization = fields.Date(string='Geolocation Date')

    # Project synchronize
    project_token_identify = fields.Char(string=_("token identify project"),
                                         help="Indique l'identification unique du projet coté MOA monotoring")
    # group de visibilité
    project_group_id = fields.Many2one("group.category.visibly", copy=True,
                                       string=_("Groupe d'accès"))  # default=_default_project_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    stock_location_id = fields.Many2one("stock.location", string=_("Magasin Projet"), help="")
    stock_picking_type_receip_id = fields.Many2one("stock.picking.type", string=_("Type Opération Reception"), help="")
    stock_picking_type_deliver_id = fields.Many2one("stock.picking.type", string=_("Type Opération Livraison"), help="")
    is_synchronized = fields.Boolean(string=_("Peut être envoyé sur un smartphone"), default=True,
                                     help="Indique si le produit peut être synchroniser sur un téléphone/Tablette pour travail à distance")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)
    alert_control_ids = fields.One2many("project.control.alert", "project_id", string=_("Liste Alerte du Contrôle"))
    signature_auto = fields.Boolean(default=True)
    paraphe_auto = fields.Boolean(default=True)
    verou_compute_amount = fields.Boolean(string=_("Vérouiller le calcul"), default=False)
    factor_qty_sale_order = fields.Float(string=_("Multiplicateur Nombre devis"), help="")

    @api.onchange("date_open", "name")
    def onchange_date_open(self):
        for rec in self:
            if rec.date_open:
                rec.date_validity_sale = rec.date_open + timedelta(days=120)


    def get_sale(self):
        if self.sale_id:
            return self.env['sale.order'].browse(self.sale_id)
        return False

    @api.onchange("sale_id","object")
    def onchange_sale_id(self):
        for rec in self:
            sale = self.env['sale.order'].browse(self.sale_id)
            rec.cmd_number = sale.name
            if rec.object:
                rec.object = rec.object.upper()

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(
            "Société: " + self.company_id.name + " \n - Projet: " + (self.name or "") + " \n - Code Projet: " + (
                        self.btp_site_construction_number or "") + " \n - Objet Projet: " + (
                        self.object or "") + " \n - Client: " + (self.partner_id.name or ""))
        qr.make(fit=True)
        img = qr.make_image(fill_color="#00a67e", back_color="white")
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def write(self, vals):
        if 'state' in vals:
            if vals.get('state') == "draft":  # jaune
                vals.update({'color': 3})
            if vals.get('state') == "open":  # verte
                vals.update({'color': 10})
            if vals.get('state') == "suspended":  # bleu
                vals.update({'color': 4})
            if vals.get('state') == "blocked":  # rouge
                vals.update({'color': 1})
            if vals.get('state') == "close":  # blanc
                vals.update({'color': 0})
            if vals.get('state') == "finished":  # violet
                vals.update({'color': 11})
        res = super(BTPSiteConstruction, self).write(vals)
        return res

    def create_default_budget_btp(self):
        if not self.budget_id:
            budget = self.env['crossovered.budget'].create({'name': 'Budget ' + str(self.name),
                                                            'user_id': self.env.user.id,
                                                            'date_from': self.date_open,
                                                            'date_to': self.date_close,
                                                            'state': 'draft'})
            self.budget_id = budget.id

    def set_end_planning_project(self):
        for rec in self:
            rec.write({'state': 'open'})
            for market in self.dao_market_ids:
                if market.state in ['draft', 'suspended', 'blocked']:
                    market.write({'state': 'open'})
            for activity in rec.activities_ids:
                activity.set_end_planning_project()
            for task in rec.task_ids:
                task.set_open()

    def set_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})
            for market in self.dao_market_ids:
                if market.state not in ['draft', 'close', 'finished']:
                    market.write({'state': 'draft'})
            for activity in rec.activities_ids:
                activity.set_draft()

    def set_suspend(self):
        for rec in self:
            rec.write({'state': 'suspended'})
            for market in self.dao_market_ids:
                if market.state == 'open':
                    market.write({'state': 'suspended'})
            for activity in rec.activities_ids:
                activity.set_suspend()

    def set_blocked(self):
        for rec in self:
            rec.write({'state': 'blocked'})
            for market in self.dao_market_ids:
                if market.state in ['open', 'suspended']:
                    market.write({'state': 'blocked'})

    def set_close(self):
        for rec in self:
            rec.write({'state': 'close'})
            for market in self.dao_market_ids:
                if market.state not in ['finished']:
                    market.write({'state': 'close'})
            for activity in rec.activities_ids:
                activity.set_close()

    def set_finished(self):
        for rec in self:
            rec.write({'state': 'finished'})
            for market in self.dao_market_ids:
                market.write({'state': 'close'})

    def get_open_date_market(self):
        market = self.env['dao.market'].search([('project_id', '=', self.id)], order="open_date desc", limit=1)
        for rec in market:
            if rec.open_date:
                return rec.open_date.strftime('%d-%m-%Y')
        return False



    @api.onchange("config_project_id")
    def onchange_config_project_id(self):
        for rec in self:
            rec.btp_sale_sheet_ids = rec.config_project_id.fee_ids.ids

    @api.onchange("date_start")
    def onchange_date_start(self):
        for rec in self:
            rec.date_open = rec.date_start

    def generate_new_coef_by_sale_order_amount_to_obtain(self):
        for rec in self:
            if self.lot_for_net_to_obtain_id:
                for task in rec.task_ids:
                    if self.lot_for_net_to_obtain_id:
                        if task.lot_id.id == self.lot_for_net_to_obtain_id.id:
                            task.generate_new_coef_by_sale_order_amount_to_obtain()
                            break
            if not self.lot_for_net_to_obtain_id:
                for task in rec.task_ids:
                    task.generate_new_coef_by_sale_order_amount_to_obtain()
                    break

    @api.depends("cumult_time_project", "cumul_res_prev_amount", "state")
    def _compute_prh(self):
        for rec in self:
            cumul_time = self.get_cumul_time_project()
            cumul_amount = self.get_cumul_amount_prev_resource()
            # _logger.info("cumul_time........"+str(cumul_time))
            # _logger.info("cumul_amount........"+str(cumul_amount))
            if cumul_time != 0:
                rec.prh = round(cumul_amount / cumul_time, 3)
            # self.get_cumul_amount_prev_by_categ()


    def get_prh(self):
        for rec in self:
            cumul_time = self.get_cumul_time_project()
            cumul_amount = self.get_cumul_amount_prev_resource()
            # if cumul_time != 0:
            #     rec.prh = round( cumul_amount / cumul_time , 3 )

    def update_uuid_code(self):
        if not self.project_token_identify:
            self.project_token_identify = uuid.uuid4().hex
        self.set_partner_locator_id()
        self.compute_project_effective_hours()
        self.compute_rate_decompte_advance()
        for act in self.activities_ids:
            act.compute_activity_effective_hours()
            act.compute_rate_decompte_advance()
        self.generate_qr_code()
        self._compute_task_number()
        self._compute_task_child_count()

    def create_emplacement_stock_projet(self):
        stock_loc = self.env['stock.location'].create({'name': self.name,
                                                       'location_id': self.env.ref('stock.stock_location_stock').id,
                                                       'usage': 'internal',
                                                       })  # 'partner_id':self.env.user.company_id.partner_id.id
        self.write({'stock_location_id': stock_loc.id})

    def create_type_operation_recep_project(self):
        type_op_deliver = self.env['stock.picking.type'].create({'name': 'Livraison-' + (self.name or ""),
                                                                 'sequence_id': self.env.ref(
                                                                     'btp.seq_project_wh_out').id,
                                                                 'barcode': 'WH-DELIVERY',
                                                                 'default_location_dest_id': self.env.ref(
                                                                     'stock.stock_location_stock').id,
                                                                 'default_location_src_id': self.stock_location_id.id,
                                                                 'code': 'outgoing',
                                                                 'sequence_code': 'OUT',
                                                                 'return_picking_type_id': False})

        type_op_receipt = self.env['stock.picking.type'].create({'name': 'Reception-' + (self.name or ""),
                                                                 'sequence_id': self.env.ref(
                                                                     'btp.seq_project_wh_in').id,
                                                                 'barcode': 'WH-RECEIPTS',
                                                                 'default_location_dest_id': self.stock_location_id.id,
                                                                 'code': 'incoming',
                                                                 'sequence_code': 'IN',
                                                                 'return_picking_type_id': type_op_deliver.id})
        type_op_deliver.write({'return_picking_type_id': type_op_receipt.id})

        self.write(
            {'stock_picking_type_receip_id': type_op_receipt.id, 'stock_picking_type_deliver_id': type_op_deliver.id})

    @api.depends("project_group_id")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.project_group_id.group_doc_ids.ids
            list_id.sort()
            if len(list_id) != 0:
                for d in list_id:
                    liste.append(d)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    @api.depends("task_ids.account_invoice_id", "account_invoice_id.state", "activities_ids.account_invoice_id")
    def compute_amount_decompte_total(self):
        for rec in self:
            total = 0
            decomptes_all = self.env['account.move'].search([('project_id', '=', rec.id)])
            for dec in decomptes_all:
                total += dec.amount_total
            rec.amount_decompte_total = total

    @api.depends("rate_decompte_advance")
    def _compute_rate_decompte_rest(self):
        for rec in self:
            rec.rate_decompte_rest = 100 - rec.rate_decompte_advance

    @api.depends("name")
    def _compute_project_manager_id(self):
        for rec in self:
            rec.project_manager_id = rec.env.user.company_id.partner_id.id

    def compute_project_effective_hours(self):
        total_effective = 0
        total = 0
        for task in self.task_ids:
            for time_sheet in task.timesheet_ids:
                total_effective += time_sheet.unit_amount
        self.write({'effective_hours': total_effective})
        return total_effective

    @api.depends("activities_ids.effective_hours", "activities_ids.task_planned_hours", "task_ids.effective_hours")
    def _compute_effective_hours_percent(self):
        for rec in self:
            total_effective = 0
            total_planed_hours = 0

            for task in rec.task_ids:
                total_effective += task.effective_hours
                total_planed_hours += task.resource_planned_hours
            rec.effective_hours = total_effective

            if total_planed_hours != 0:
                rec.effective_hours_percent = (total_effective / total_planed_hours) * 100

    @api.depends("date_open", "date_close", "date_previsional_close")
    def _compute_previsional_duration(self):
        for rec in self:
            if rec.id and rec.date_open and rec.date_previsional_close and rec.date_previsional_close >= rec.date_open:
                rec.previsional_duration = (
                            rec.date_previsional_close - rec.date_open).days  # * rec.env.ref("uom.product_uom_hour").factor

    @api.depends("date_open", "date_close", "date_previsional_close")
    def _compute_real_duration(self):
        for rec in self:
            if rec.id and rec.date_open and rec.date_close and rec.date_close >= rec.date_open:
                rec.real_duration = (rec.date_close - rec.date_open).days

    def set_partner_locator_id(self):
        if self.partner_locator_id:
            self.partner_locator_id.write({'name': self.name,
                                           'city': self.city,
                                           'street': self.place_of_execution,
                                           'country_id': self.country_id.id,
                                           'parent_id': self.partner_id.id,
                                           'type': 'other',
                                           'partner_latitude': self.latitude,
                                           'partner_longitude': self.longitude
                                           })
        else:
            partner = self.env['res.partner'].create({'name': self.name,
                                                      'city': self.city,
                                                      'street': self.place_of_execution,
                                                      'country_id': self.country_id.id,
                                                      'parent_id': self.partner_id.id,
                                                      'type': 'other',
                                                      'partner_latitude': self.latitude,
                                                      'partner_longitude': self.longitude
                                                      })
            self.write({'partner_locator_id': partner.id})

    def geo_localize(self):
        # We need country names in English below
        result = None
        if not self.partner_locator_id:
            self.set_partner_locator_id()
        for part in self.with_context(lang='en_US'):
            result = part.partner_locator_id._geo_localize(
                part.place_of_execution,
                "",
                part.city,
                part.country_id.name,
                part.country_id.name)

        if result:
            self.write({
                'latitude': result[0],
                'longitude': result[1],
                'date_localization': date.today()
            })

            if self.partner_locator_id:
                self.partner_locator_id.write({'partner_latitude': result[0],
                                               'partner_longitude': result[1],
                                               'name': self.name,
                                               'city': self.city,
                                               'street': self.place_of_execution,
                                               'country_id': self.country_id.id,
                                               'parent_id': self.partner_id.id,
                                               'type': 'other',
                                               })
            else:
                partner = self.env['res.partner'].create({'name': self.name,
                                                          'city': self.city,
                                                          'street': self.place_of_execution,
                                                          'country_id': self.country_id.id,
                                                          'parent_id': self.partner_id.id,
                                                          'type': 'other',
                                                          'partner_latitude': result[0],
                                                          'partner_longitude': result[1]
                                                          })
                self.write({'partner_locator_id': partner.id})
        return True

    #
    # @api.depends("task_ids.rate_decompte_advance")
    def compute_rate_decompte_advance(self):
        total_decompte = 0
        decomptes = self.env['decompte.invoice'].search([('project_id', '=', self.id), ('state', '=', 'close')])
        for dec in decomptes:
            total_decompte = total_decompte + dec.amount_advance_actual
        sale = self.env['sale.order'].browse(self.sale_id)
        if sale and sale.amount_untaxed != 0:
            self.rate_decompte_advance = total_decompte / sale.amount_untaxed * 100

    @api.depends("appeloffre_id.config_dao_id.soumission_deposit_rate",
                 "appeloffre_id.config_dao_id.advance_deposit_rate",
                 "appeloffre_id.config_dao_id.guarantee_deposit_rate")
    def _compute_caution_rate(self):
        for rec in self:
            rec.soumission_deposit_rate = rec.appeloffre_id.config_dao_id.soumission_deposit_rate
            rec.advance_deposit_rate = rec.appeloffre_id.config_dao_id.advance_deposit_rate
            rec.guarantee_deposit_rate = rec.appeloffre_id.config_dao_id.guarantee_deposit_rate

    @api.depends("btp_sale_sheet_ids.rate", "btp_sale_sheet_ids.amount")
    def _compute_margin_rate(self):
        for rec in self:
            som = 0
            for res in rec.btp_sale_sheet_ids:
                som += res.rate
            rec.margin_rate = som

    @api.depends("btp_sale_sheet_ids")
    def _compute_gross_margin(self):
        for rec in self:
            som = 0
            for t in rec.btp_sale_sheet_ids:
                som += t.amount
            rec.gross_margin = som

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name, 'default_document_nature': self.project_group_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)

    def btp_get_task_ressource_view(self):
        task_ressource_action = self.env.ref('btp.btp_task_resource_action')
        action = task_ressource_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'search_default_project': 1, 'search_default_category': 1,
                             'search_default_resource': 1, 'search_default_type': 1}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def btp_purchase_action(self):
        purchase_action = self.env.ref('purchase.purchase_form_action')
        action = purchase_action.read()[0]
        action['context'] = {'default_project_id': self.id,
                             'default_picking_type_id': self.stock_picking_type_receip_id.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def btp_sale_action(self):
        sale_action = self.env.ref('sale.action_quotations_with_onboarding')
        action = sale_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_partner_id': self.partner_id.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        sale = self.env['sale.order'].browse(self.sale_id)
        action['context'] = {'default_project_id': self.id, 'default_type': 'out_invoice',
                             'default_invoice_origin': sale.name}
        action['domain'] = str([('project_id', '=', self.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
        return action

    def btp_invoice_supplier_action(self):
        invoice_action = self.env.ref('account.action_move_in_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_type': 'in_invoice'}
        action['domain'] = str([('project_id', '=', self.id), ('move_type', 'in', ['in_invoice', 'in_refund'])])
        return action

    def get_dao_market_action_view(self):
        market_action = self.env.ref('appeldoffre.dao_market_action')
        action = market_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_appeloffre_id': self.appeloffre_id.id}
        action['domain'] = str([('project_id', '=', self.id), ('appeloffre_id', '=', self.appeloffre_id.id)])
        return action

    def action_get_hack_paiement_view(self):
        hack_action = self.env.ref('myrapayroll.hr_hack_payment_action')
        action = hack_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def action_get_settings_synchro_view(self):
        setting_synchro_action = self.env.ref('btp.btp_settings_synchronized_action')
        action = setting_synchro_action.read()[0]
        action['context'] = {'default_project_id': self.id,
                             'default_name': "Synchronisation serveur projet " + self.btp_site_construction_number}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def crm_project_repartition_action(self):
        expense_action = self.env.ref('btp.btp_finance_repartition_action')
        action = expense_action.read()[0]
        action['context'] = {'default_project_src_id': self.id}
        action['domain'] = str([('project_src_id', '=', self.id)])
        return action

    def btp_expense_action(self):
        expense_action = self.env.ref('hr_expense.hr_expense_actions_my_all')
        action = expense_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def btp_payment_action(self):
        payment_action = self.env.ref('account.action_account_payments')
        action = payment_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', 'in', self.ids)])
        return action

    @api.depends("task_ids")  # ('parent_id', '=', False)
    def _compute_task_number(self):
        task_data = self.env['project.task'].read_group(
            [('project_id', 'in', self.ids), '|', ('stage_id.fold', '=', False), ('stage_id', '=', False), ],
            ['project_id'], ['project_id'])
        result = dict((data['project_id'][0], data['project_id_count']) for data in task_data)
        for project in self:
            project.task_number = result.get(project.id, 0)

    @api.depends("task_ids", "activities_ids")
    def _compute_activity_number(self):
        for rec in self:
            activities = self.env['project.activity'].search([('project_id', '=', rec.id)])
            rec.activity_number = len(activities)

    def _compute_purchase_number(self):
        for rec in self:
            purchases = self.env['purchase.order'].search([('project_id', '=', rec.id)])
            rec.purchase_number = len(purchases)

    def _compute_sale_number(self):
        for rec in self:
            sales = self.env['sale.order'].search([('project_id', '=', rec.id)])
            rec.sale_number = len(sales)

    def _compute_invoice_number(self):
        for rec in self:
            decomptes = self.env['decompte.invoice'].search([('project_id', '=', rec.id)])
            rec.decompte_count = len(decomptes)
            invoices = self.env['account.move'].search(
                [('project_id', '=', rec.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
            rec.invoice_number = len(invoices)

    def _compute_invoice_number_supplier(self):
        for rec in self:
            invoices = self.env['account.move'].search(
                [('project_id', '=', rec.id), ('move_type', 'in', ['in_invoice'])])
            rec.invoice_number_supplier = len(invoices)

    def action_get_activity_tree_view(self):
        btp_activity_action = self.env.ref('btp.btp_project_activity_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_activity_group_id': self.project_group_id.id,
                             'default_responsible_id': self.user_id.id, 'search_default_state': 1,
                             'default_date_open': self.date_open, 'default_date_close': self.date_previsional_close}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def action_get_task_child_tree_view(self):
        btp_action = self.env.ref('btp.btp_tasks_action')
        action = btp_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_user_id': self.user_id.id}
        list_task_child = []
        tasks = self.env['project.task'].search([('project_id', '=', self.id)])
        for t in tasks:
            tasks_2 = self.env['project.task'].search([('project_id', '=', self.id), ('parent_id', '=', t.id)])
            if len(tasks_2) == 0:
                list_task_child.append(t.id)
        action['domain'] = str([('id', 'in', list_task_child), ('project_id', '=', self.id)])
        return action

    @api.depends("task_ids")  # ('parent_id', '=', False)
    def _compute_task_child_count(self):
        for rec in self:
            tasks = self.env['project.task'].search([('project_id', '=', rec.id)])
            list_task_child = []
            for t in tasks:
                tasks_2 = self.env['project.task'].search([('project_id', '=', rec.id), ('parent_id', '=', t.id)])
                if len(tasks_2) == 0:
                    list_task_child.append(t.id)
            rec.task_child_number = len(list_task_child)

    #
    # @api.depends("btp_sale_sheet_ids.rate")
    # def _compute_margin_rate(self):
    #     som = 0
    #     for t in self.btp_sale_sheet_ids:
    #         som += t.rate
    #     self.margin_rate = som

    @api.depends("margin_rate")
    def _compute_coef_margin(self):
        for rec in self:
            rec.coef_margin = round((100 / (100 - rec.margin_rate)), 4)

    @api.depends("btp_resource_ids.total_amount_prev", "btp_supervisor_resource_ids.amount")
    def _compute_fix_cost(self):
        for rec in self:
            som = 0
            som_supervisor = 0
            for fix_c in rec.btp_resource_ids:
                fix_c._compute_total_amount_prev()
                som += fix_c.total_amount_prev

            for sup in rec.btp_supervisor_resource_ids:
                som_supervisor += sup.amount

            rec.fix_cost = som + som_supervisor
            rec.supervisor_cost = som_supervisor
            rec.commune_cost = som

    def compute_fix_cost(self):
        for rec in self:
            som = 0
            som_supervisor = 0
            for fix_c in rec.btp_resource_ids:
                fix_c._compute_total_amount_prev()
                som += fix_c.total_amount_prev

            for sup in rec.btp_supervisor_resource_ids:
                # sup.get_resource_supervised_time()
                sup._compute_resource_time()
                sup._compute_amount()
                som_supervisor += sup.amount

            rec.fix_cost = som + som_supervisor
            rec.supervisor_cost = som_supervisor
            rec.commune_cost = som

    #
    # @api.depends("btp_resource_ids.total_amount_prev")
    # def _compute_fix_cost_not_disburse(self):
    #     som = 0
    #     for fix_c in self.btp_resource_ids:
    #         if not fix_c.resource_id.is_dry_disburse:
    #             som += fix_c.total_amount_prev
    #     self.fix_cost_not_disburse = som
    #     # return som

    @api.depends("coef_margin", "task_ids")
    def _compute_cumul_res_sale_amount(self):
        for rec in self:
            total = 0
            for rec in self:
                for task in rec.task_ids:
                    total += task.sale_amount
            rec.cumul_res_sale_amount = int(total)

    # @api.depends("task_ids.provisional_total_amount", "btp_sale_sheet_ids.rate")
    def _compute_cumul_res_prev_amount(self):
        for rec in self:
            som = 0
            for res in rec.btp_resource_ids:
                som += res.total_amount_prev
            for res in rec.btp_supervisor_resource_ids:
                som += res.amount
            for task in rec.task_ids:
                for res in task.btp_resource_ids:
                    if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id:
                        if res.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,self.env.ref('btp.resource_ctf_supervisor').id]:
                            som += res.total_amount_prev
            rec.cumul_res_prev_amount = som

    def get_cumul_res_sale_amount(self):
        total = 0
        for rec in self:
            for task in rec.task_ids:
                total += task.sale_amount
        rec.cumul_res_sale_amount = int(total)
        return total

    def get_cumul_res_prev_amount(self):
        som = 0
        for res in self.btp_resource_ids:
            som += res.total_amount_prev

        for res in self.btp_supervisor_resource_ids:
            som += res.amount

        for task in self.task_ids:
            for res in task.btp_resource_ids:
                if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id:
                    if res.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,
                                                  self.env.ref('btp.resource_ctf_project').id,
                                                  self.env.ref('btp.resource_ctf_supervisor').id]:
                        som += res.total_amount_prev
        return som

    # retourne le total des heure hors mis les heure des chauffeurs

    @api.depends("task_ids.resource_planned_hours", "task_ids.name")
    def get_cumul_time_project(self):
        for rec in self:
            total = 0
            # for task in rec.task_ids:
            #     for res in task.btp_resource_ids:
            #         if res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11,12] and res.resource_id.id not in [
            #             self.env.ref("btp.resource_chauffeur").id]:
            #             # Ne consideré que les ressources de type Main d'oeuvre ou supervision
            #             if res.resource_id.category_id.id in [self.env.ref('btp.btp_resource_cat_mc').id]:
            #                 # total += res.get_time_uom_hours(res.uom_id.id, res.total_resource_time_prev)
            #                 total += res.total_resource_time_prev
            #
            # for res in rec.btp_resource_ids:
            #     if res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11,12] and res.resource_id.id not in [self.env.ref("btp.resource_chauffeur").id]:
            #         if res.resource_id.category_id.id in [self.env.ref('btp.btp_resource_cat_mc').id]:
            #             # total += res.get_time_uom_hours(res.uom_id.id, res.total_resource_time_prev)
            #             total += res.total_resource_time_prev
            #
            # # for res in self.btp_supervisor_resource_ids:
            # #     total += res.resource_time

            for task in self.task_ids:
                total += task.get_amount_ressource_time_humain_task()

            rec.cumult_time_project = total

            if total == 0:
                return 1
            return total

    def get_cumul_amount_prev_resource(self):
        for rec in self:
            total = 0
            for task in rec.task_ids:
                # for res in task.btp_resource_ids:
                #     if res.category_id.id not in [1, self.env.ref("btp.btp_resource_cat_fo").id,
                #                                   self.env.ref("btp.btp_resource_cat_sc").id,
                #                                   self.env.ref("btp.btp_resource_cat_st").id]:
                #         total += res.total_amount_prev
                total += task.get_amount_ressource_material_task()

            # for res in rec.btp_resource_ids:
            #     if res.category_id.id not in [self.env.ref("btp.btp_resource_cat_fo").id]:
            #         total += res.total_amount_prev

            for res in self.btp_supervisor_resource_ids:
                total += res.amount
            for res in self.btp_resource_ids:
                total += res.total_amount_prev
            return total

    def get_cumul_amount_prev_by_categ(self):
        list_all = []
        categs = self.env['resource.category'].search([])
        for cat in categs:
            som_categ = 0
            for task in self.task_ids:
                for line in task.btp_resource_ids:
                    if line.resource_id.category_id.id == cat.id:
                        if line.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fg').id,
                                                                   self.env.ref('btp.btp_resource_cat_fo').id,
                                                                   self.env.ref('btp.btp_resource_cat_st').id] and line.resource_id.id not in [
                            self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
                            self.env.ref('btp.resource_ctf_supervisor').id]:

                            som_categ += line.total_amount_prev
            for line in self.btp_resource_ids:
                if line.resource_id.category_id.id == cat.id:
                    if line.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fg').id,
                                                               self.env.ref('btp.btp_resource_cat_fo').id,
                                                               self.env.ref('btp.btp_resource_cat_st').id] and line.resource_id.id not in [
                        self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
                        self.env.ref('btp.resource_ctf_supervisor').id]:

                        som_categ += line.total_amount_prev

            list_all.append({'categ':cat.name,'som':som_categ})
            _logger.info("list......all............."+str(list_all))
        return list_all


    def compute_sale_amount_with_qty_factor(self):
        for rec in self:
            if rec.factor_qty_sale_order <= 1:
                raise ValidationError("Attention, vous devriez indiquer une valeur supérieur à 1")

            for task in rec.task_ids:
                if not task.factor_qty_sale_order_check:
                    task.write({'quantity': task.quantity * rec.factor_qty_sale_order})
                    task.write({'factor_qty_sale_order_check': True})
                    self.env.cr.commit()
            rec.compute_sale_amount()

    def set_sale_amount_with_qty_factor(self):
        for rec in self:
            for task in rec.task_ids:
                if rec.factor_qty_sale_order != 0:
                    task.write({'quantity': task.quantity / rec.factor_qty_sale_order})
                    task.write({'factor_qty_sale_order_check': False})
                    self.env.cr.commit()
            rec.compute_sale_amount()


    def compute_sale_amount(self):
        if self.verou_compute_amount:
            raise ValidationError("Attention, le calcul sur ce projet est vérouiller, veuillez devérouiller avant de relancer le calcul")
        t1 = datetime.now()
        cpt = 1
        list_task_id = []

        self.compute_supervisor_value()
        self.compute_fix_cost()
        self._compute_prh()
        self.get_prh()
        _logger.info("STATE........." + str(self.state))

        for ch_com in self.btp_resource_ids:
            ch_com.resource_id.write({'category_id': self.env.ref('btp.btp_resource_cat_fix_cost').id})
        self.env.cr.commit()

        if self.state in ['draft']:
            for task in self.task_ids:
                task.compute_prev_amount()
                task.compute_sale_amount()
                # list_task_id.append(task.id)
                _logger.info("CPT....................."+str(cpt))
                cpt = cpt + 1

            # for id in list_task_id:
            #     task = self.env['project.task'].browse(id)
            #     task.compute_prev_amount()
            #     cpt += 1
            #
            # for id in list_task_id:
            #     task = self.env['project.task'].browse(id)
            #     task.compute_sale_amount()

            self.write({'soumission_deposit': self.soumission_deposit_rate * self.cumul_res_sale_amount / 100})
            self.write({'advance_deposit': self.advance_deposit_rate * self.cumul_res_sale_amount / 100})
            self.write({'guarantee_deposit': self.guarantee_deposit_rate * self.cumul_res_sale_amount / 100})

            for ms in self.btp_sale_sheet_ids:
                ms.write({'amount': ms.rate * self.get_cumul_res_sale_amount() / 100})
            self.env["project.activity"].compute_activity_effective_hours()

            t2 = datetime.now()
            _logger.info(_("AAAAAAA......Temps exécusion calcul sale amount: .......... ") + str(t2 - t1))

            self.compute_supervisor_value()
            self.compute_fix_cost()
            self._compute_cumul_res_prev_amount()
            self.get_prh()
            self.env.cr.commit()
        else:
            raise ValidationError(
                _("Attention, Projet déjà encours, modification de prix impossible, veuillez changer le status du projet pour continuer"))
        # self.generate_sale_order_project()
        t3 = datetime.now()
        _logger.info(_("AAAAAAA......Temps exécusion generate sale order: .......... ") + str(t3 - t2))


    def manual_compute_sale_amount(self,id_task):
        if self.verou_compute_amount:
            raise ValidationError("Attention, le calcul sur ce projet est vérouiller, veuillez devérouiller avant de relancer le calcul")
        t1 = datetime.now()
        cpt = 1
        list_task_id = []

        self.compute_supervisor_value()
        self.compute_fix_cost()
        self._compute_prh()
        self.get_prh()
        _logger.info("STATE........." + str(self.state))

        for ch_com in self.btp_resource_ids:
            ch_com.resource_id.write({'category_id': self.env.ref('btp.btp_resource_cat_fix_cost').id})
        self.env.cr.commit()

        if self.state in ['draft']:
            tasks = self.env['project.task'].search([('project_id','=',self.id),('id','>=', id_task)], order="id asc")
            for task in tasks:
                task.compute_prev_amount()
                task.compute_sale_amount()
                # list_task_id.append(task.id)
                _logger.info("CPT....................."+str(cpt))
                _logger.info("ID.......TASK.............."+str(task.id))
                cpt = cpt + 1
                self.env.cr.commit()

            self.write({'soumission_deposit': self.soumission_deposit_rate * self.cumul_res_sale_amount / 100})
            self.write({'advance_deposit': self.advance_deposit_rate * self.cumul_res_sale_amount / 100})
            self.write({'guarantee_deposit': self.guarantee_deposit_rate * self.cumul_res_sale_amount / 100})

            for ms in self.btp_sale_sheet_ids:
                ms.write({'amount': ms.rate * self.get_cumul_res_sale_amount() / 100})
            self.env["project.activity"].compute_activity_effective_hours()

            t2 = datetime.now()
            _logger.info(_("AAAAAAA......Temps exécusion calcul sale amount: .......... ") + str(t2 - t1))

            self.compute_supervisor_value()
            self.compute_fix_cost()
            self._compute_cumul_res_prev_amount()
            self.get_prh()
            self.env.cr.commit()
        else:
            raise ValidationError(
                _("Attention, Projet déjà encours, modification de prix impossible, veuillez changer le status du projet pour continuer"))
        # self.generate_sale_order_project()
        t3 = datetime.now()
        _logger.info(_("AAAAAAA......Temps exécusion generate sale order: .......... ") + str(t3 - t2))

    def update_amount_previsionnal_budget(self):
        somme = 0
        qte = 0
        self = self.with_context(budget_edition=True)
        for budget_line in self.budget_id.crossovered_budget_line:
            for task in self.task_ids:
                for res in task.btp_resource_ids:
                    if res.resource_id.account_budget_post_id.id == budget_line.general_budget_id.id:
                        somme += res.total_amount_prev
                        if res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                            qte += res.total_resource_time_prev
                        else:
                            qte += res.quantity
            if qte != 0 and somme > 0:
                budget_line.write({'unit_price': round(somme / qte, 3), 'planned_qty': qte})  # 'planned_qty':qte
            somme = 0
            qte = 0
        self.env["project.activity"].compute_activity_effective_hours()
        self.compute_project_effective_hours()
        return {}

    def update_amount_reel_budget(self):
        for rec in self:
            self.update_amount_previsionnal_budget()
            somme = 0
            for budget_line in rec.budget_id.crossovered_budget_line:  # Pour ligne budget du projet
                budget_line.write({'practical_amount': 0})
                # _logger.info("LINE....NAME....."+str(budget_line.general_budget_id.name))

                # purchases = self.env['purchase.order'].search([('project_id', '=', self.id), ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid'])])
                # for pur in purchases:
                #     invoices = self.env['account.move'].search([('invoice_origin', '=', pur.name), ('state', 'in', ['posted'])])
                #     for inv in invoices:
                #         for inv_line in inv.invoice_line_ids:
                #             if budget_line.general_budget_id.id == inv_line.budget_post_id.id:
                #                 somme += inv_line.price_subtotal

                purchases = self.env['purchase.order'].search(
                    [('project_id', '=', rec.id), ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid'])])
                for pur in purchases:
                    for pur_line in pur.order_line:
                        if budget_line.general_budget_id.id == pur_line.budget_post_id.id:
                            somme += pur_line.price_subtotal

                expenses = self.env['hr.expense'].search([('project_id', '=', rec.id)])
                for exp in expenses:
                    if budget_line.general_budget_id.id == exp.budget_post_id.id:
                        expenses_sheet = self.env['hr.expense.sheet'].search(
                            [('sheet_id', '=', exp.id), ('state', 'in', ['post', 'done'])])
                        for sheet in expenses_sheet:
                            somme += sheet.total_amount

                payslips = self.env['hr.payslip'].search([('project_id', '=', rec.id), ('state', 'in', ['done']),
                                                          ('budget_post_id', '=', budget_line.general_budget_id.id)])
                for pay in payslips:
                    somme += pay.get_net_a_payer()

                # _logger.info("BUDGET......LINE.........."+str(somme))
                budget_line.write({'m_prac_amount': somme})  # all_pratical_amount - somme
                # _logger.info("BUDGET......LINE.........." + str(budget_line.practical_amount))
                somme = 0

        self.env["project.activity"].compute_activity_effective_hours()
        self.compute_project_effective_hours()
        return {}

    def get_budget_reel_account_move_line(self, resource_object):
        budget = 0
        account_move_lines = self.env["account.move.line"].search(
            [('account_id', '=like', '6%')])
        for move_line in account_move_lines:
           for analytic_line in move_line.analytic_line_ids:
                if analytic_line.id  == resource_object.analytic_line_id.id:  # Si l'etiquette analytic de la ligne existe dans les etiquettes dans la ligne comptable
                    budget += (move_line.debit - move_line.credit)
        return budget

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

    btp_report_data = fields.Char(string=_("BTP Report Data"))

    # Fonction transformant les données json (chaine de caractère) en list ou dictionnaire

    def btp_report_data_json_to_list(self):
        self.ensure_one()
        return json.loads(self.btp_report_data)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)

    def list_to_data_json(self, list_value):
        return json.dumps(list_value)

    def get_sale_sheet_frais_generaux_data(self):
        data = []
        ligne = []
        bloc_cat_frais = []
        ligne_total_res = []
        total_som_qte = 0
        total_budget_prev = 0
        total_budget_reel = 0
        total_ecart = 0
        total_amount_sale = 0
        total_taux_frais = 0

        cat_ressources = self.env['resource.category'].search([('id', '=', self.env.ref("btp.btp_resource_cat_fg").id)])
        for c_cat in cat_ressources:
            ressources = self.env['resource.resource'].search([('category_id', '=', c_cat.id)])
            for res in ressources:
                pu_prev = 0
                budget_prev = 0
                taux_frais = 0
                type_ligne = ""
                task_ressources = self.env['btp.sale.sheet.margin'].search(
                    [('project_id', '=', self.id), ('resource_id', '=', res.id), ('resource_id', 'not in', [
                        self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
                        self.env.ref('btp.resource_ctf_supervisor').id]),
                     ('company_id', '=', self.company_id.id)])
                for t_res in task_ressources:
                    budget_prev = round(t_res.rate * self.get_cumul_res_sale_amount() / 100,
                                        3)  # t_res.total_amount_prev
                    pu_prev = t_res.amount
                    taux_frais = round(t_res.rate, 3)
                    ligne.append({'id': c_cat.id,
                                  'categorie': c_cat.name,
                                  'ressource': res.name,
                                  'pu_prev': pu_prev,
                                  'budget_prev': budget_prev,
                                  'taux_frais': taux_frais})
                    total_budget_prev += budget_prev
                    total_taux_frais += taux_frais
                    pu_prev = 0
                    budget_prev = 0
                    taux_frais = 0

            ligne_total_res.append({'name': 'Total ' + c_cat.name,
                                    'total_budget_prev': total_budget_prev,
                                    'total_taux_frais': total_taux_frais,
                                    })
            if total_taux_frais != 0:
                bloc_cat_frais.append({'name_cat': c_cat.name, 'ligne': ligne,
                                       'ligne_total_res': ligne_total_res})
        data.append({'bloc_cat_frais': bloc_cat_frais})
        return data

    def compute_supervisor_value(self):
        for rec in self:
            for supervisor in self.btp_supervisor_resource_ids:
                for task in rec.task_ids:
                    for line in task.btp_resource_ids:
                        if supervisor.resource_id.id == line.resource_id.id:
                            supervisor.write({
                                                 'resource_supervised_time': supervisor.resource_supervised_time + line.total_resource_time_prev})
                            # _logger.info("Supervisor..........." + str(supervisor.resource_id.name))
                            # _logger.info("Supervisor..........." + str(supervisor.resource_supervised_time))

    def get_sale_sheet_data(self):
        data = []
        ligne = []
        ligne_total_res = []
        ligne_total_global = []
        bloc_cat_ressource = []
        type_ligne = ""
        total_som_qte = 0
        total_budget_prev = 0
        total_budget_reel = 0
        total_ecart = 0
        total_amount_sale = 0
        total_taux_frais = 0
        global_total_som_qte = 0
        global_total_budget_prev = 0
        global_total_budget_reel = 0
        global_total_ecart = 0
        global_total_amount_sale = 0
        global_total_debourser = 0
        global_total_vente_ht = 0
        global_total_frais_generaux = 0
        line_display = "on"
        test_ressource_humain_base = False
        test_ressource_fourniture = False
        cat_ressources = self.env['resource.category'].search(
            [('id', 'not in', [self.env.ref("btp.btp_resource_cat_fg").id])], order="sequence asc") #Frais généraux
        for c_cat in cat_ressources:
            if c_cat.id == 1:  # self.env.ref('btp.btp_resource_cat_charge_sc').id: #Frais generaux
                for line in self.btp_supervisor_resource_ids:
                    ligne.append({'id': c_cat.id,
                                  'categorie': c_cat.name,
                                  'ressource': line.resource_id.name,
                                  'qty_prev': round(line.resource_time, 3),
                                  'pu_prev': line.price_unit,
                                  'pu_res': line.price_unit,
                                  'budget_prev': line.amount,
                                  'budget_reel': line.amount,
                                  'amount_sale': line.amount,
                                  'amount_sale_total': line.amount,
                                  'nb_res': 0,
                                  'nb_jours': 0,
                                  'ecart': 0,
                                  'taux_reel': 0,
                                  'pourcent_pr': 0,
                                  'type_ligne': type_ligne,
                                  'taux_frais': 0,
                                  'line_display': "on",
                                  'test_ressource_humain_base': True,
                                  'test_ressource_fourniture': False,
                                  })

                    total_som_qte += line.resource_time
                    total_budget_prev += line.amount
                    total_budget_reel += line.amount
                    total_ecart += 0
                    total_taux_frais += 0
                    total_amount_sale += line.amount

                global_total_som_qte += total_som_qte
                global_total_budget_prev += total_budget_prev
                global_total_budget_reel += total_budget_reel
                global_total_ecart += total_ecart
                global_total_amount_sale += total_amount_sale

                ligne_total_res.append({'name': 'Total ' + str(c_cat.name or ""),
                                        'total_som_qte': round(total_som_qte, 3),
                                        'total_budget_prev': total_budget_prev,
                                        'total_budget_reel': total_budget_reel,
                                        'total_ecart': total_ecart,
                                        'total_amount_sale': total_amount_sale,
                                        'total_taux_frais': total_taux_frais,
                                        'pourcent_pr': 0,
                                        'test_ressource_fourniture': False,
                                        })
                if total_som_qte != 0:
                    bloc_cat_ressource.append(
                        {'name_cat': c_cat.name, 'ligne': ligne, 'ligne_total_res': ligne_total_res})

                total_som_qte = 0
                total_budget_prev = 0
                total_budget_reel = 0
                total_ecart = 0
                total_taux_frais = 0
                total_amount_sale = 0
                line_display = "on"

                ligne = []
                ligne_total_res = []

            ressources = self.env['resource.resource'].search([('category_id', '=', c_cat.id), ('id', 'not in', [
                self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
                self.env.ref('btp.resource_ctf_supervisor').id])])
            for res in ressources:
                task_ressources = self.env['btp.task.resource'].search(
                    [('project_id', '=', self.id), ('resource_id', '=', res.id),
                     ('company_id', '=', self.company_id.id)])
                som_qte = 0
                pu_amount = 0
                pu_prev = 0
                budget_prev = 0
                budget_reel = 0
                pu_amount_sale = 0
                amount_sale_total = 0
                nb_res = 0
                nb_days = 0
                pourcent_pr = 0
                taux_frais = 0

                # Cumul des element d'une ressource
                for t_res in task_ressources:
                    if t_res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                        qte = t_res.get_time_uom_hours(t_res.uom_id.id, t_res.total_resource_time_prev)
                    else:
                        qte = t_res.quantity

                    som_qte += qte
                    budget_prev += t_res.total_amount_prev
                    budget_reel += t_res.total_amount_reel
                    if c_cat.id == self.env.ref("btp.btp_resource_cat_fg").id:
                        pu_prev += t_res.price_unit_prev
                        som_qte = 1
                    else:
                        pu_prev = t_res.price_unit_prev
                    pu_amount_sale = t_res.sale_amount
                    taux_frais += t_res.rate
                    amount_sale_total += t_res.total_sale_amount
                    nb_res += t_res.task_employee_number

                    # Conversion temps heure en jours
                    if t_res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12] and self.env.ref("uom.product_uom_hour").factor != 0:
                        # nb_days = som_qte / self.env.ref("uom.product_uom_hour").factor
                        nb_days = som_qte / 24

                ecart = budget_prev - budget_reel
                taux_reel = 0
                if budget_prev != 0:
                    taux_reel = ((ecart) / budget_prev) * 100

                # Test displayline
                if c_cat.id in [self.env.ref("btp.btp_resource_cat_fo").id, self.env.ref("btp.btp_resource_cat_st").id]:
                    line_display = 'off'

                test_ressource_humain_base = False
                test_ressource_fourniture = False
                # Test si ligne est une ressource humin de base (Ouvrier, Technicien, Maneoure)
                if res.id in [self.env.ref("btp.resource_ouvrier").id, self.env.ref("btp.resource_manoeuvre").id,
                              self.env.ref("btp.resource_technicien").id]:
                    test_ressource_humain_base = True

                # Test si ligne est une ressource fourniture
                if c_cat.id in [self.env.ref("btp.btp_resource_cat_fo").id]:
                    test_ressource_fourniture = True

                # Calcul prix unitaire de vente par moyen des prix
                if som_qte != 0:
                    amount_pu = amount_sale_total / som_qte
                else:
                    amount_pu = 0
                if som_qte != 0:
                    ligne.append({'id': c_cat.id,
                                  'categorie': c_cat.name,
                                  'ressource': res.name,
                                  'qty_prev': round(som_qte, 3),
                                  'pu_prev': pu_prev,
                                  'pu_res': res.price_unit,
                                  'budget_prev': budget_prev,
                                  'budget_reel': budget_reel,
                                  'amount_sale': amount_pu,
                                  'amount_sale_total': amount_sale_total,
                                  'nb_res': nb_res,
                                  'nb_jours': nb_days,
                                  'ecart': ecart,
                                  'taux_reel': taux_reel,
                                  'pourcent_pr': pourcent_pr,
                                  'type_ligne': type_ligne,
                                  'taux_frais': taux_frais,
                                  'line_display': line_display,
                                  'test_ressource_humain_base': test_ressource_humain_base,
                                  'test_ressource_fourniture': test_ressource_fourniture,
                                  })

                total_som_qte += som_qte
                total_budget_prev += budget_prev
                total_budget_reel += budget_reel
                total_ecart += ecart
                total_taux_frais += taux_frais
                total_amount_sale += amount_sale_total

            ligne_total_res.append({'name': 'Total ' + c_cat.name,
                                    'total_som_qte': round(total_som_qte, 3),
                                    'total_budget_prev': total_budget_prev,
                                    'total_budget_reel': total_budget_reel,
                                    'total_ecart': total_ecart,
                                    'total_amount_sale': total_amount_sale,
                                    'total_taux_frais': total_taux_frais,
                                    'pourcent_pr': 0,
                                    'test_ressource_fourniture': test_ressource_fourniture,
                                    })
            test_ressource_fourniture = False
            if total_som_qte != 0:
                bloc_cat_ressource.append({'name_cat': c_cat.name, 'ligne': ligne, 'ligne_total_res': ligne_total_res})

            global_total_som_qte += total_som_qte
            global_total_budget_prev += total_budget_prev
            global_total_budget_reel += total_budget_reel
            global_total_ecart += total_ecart
            global_total_amount_sale += total_amount_sale

            ligne = []
            ligne_total_res = []

            total_som_qte = 0
            total_budget_prev = 0
            total_budget_reel = 0
            total_ecart = 0
            total_taux_frais = 0
            total_amount_sale = 0
            line_display = "on"

        ################### LIGNE SANS CATEG  ##################

        ressources = self.env['resource.resource'].search([('category_id', '=', False), ('id', 'not in', [
            self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
            self.env.ref('btp.resource_ctf_supervisor').id])])
        for res in ressources:
            task_ressources = self.env['btp.task.resource'].search(
                [('project_id', '=', self.id), ('resource_id', '=', res.id),
                 ('company_id', '=', self.company_id.id)])
            som_qte = 0
            pu_amount = 0
            pu_prev = 0
            budget_prev = 0
            budget_reel = 0
            pu_amount_sale = 0
            amount_sale_total = 0
            nb_res = 0
            nb_days = 0
            pourcent_pr = 0
            taux_frais = 0

            # Cumul des element d'une ressource
            for t_res in task_ressources:
                if t_res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                    qte = t_res.get_time_uom_hours(t_res.uom_id.id, t_res.total_resource_time_prev)
                else:
                    qte = t_res.quantity

                som_qte += qte
                budget_prev += t_res.total_amount_prev
                budget_reel += t_res.total_amount_reel
                pu_prev = t_res.price_unit_prev
                pu_amount_sale = t_res.sale_amount
                taux_frais += t_res.rate
                amount_sale_total += t_res.total_sale_amount
                nb_res += t_res.task_employee_number

            ecart = budget_prev - budget_reel
            taux_reel = 0
            if budget_prev != 0:
                taux_reel = ((ecart) / budget_prev) * 100

            test_ressource_humain_base = False
            test_ressource_fourniture = False
            # Test si ligne est une ressource humin de base (Ouvrier, Technicien, Maneoure)
            if res.id in [self.env.ref("btp.resource_ouvrier").id, self.env.ref("btp.resource_manoeuvre").id,
                          self.env.ref("btp.resource_technicien").id]:
                test_ressource_humain_base = True

            # Calcul prix unitaire de vente par moyen des prix
            if som_qte != 0:
                amount_pu = amount_sale_total / som_qte
            else:
                amount_pu = 0
            if som_qte != 0:
                ligne.append({'id': 0,
                              'categorie': "Sans Categorie (à definir)",
                              'ressource': res.name,
                              'qty_prev': round(som_qte, 3),
                              'pu_prev': pu_prev,
                              'pu_res': res.price_unit,
                              'budget_prev': budget_prev,
                              'budget_reel': budget_reel,
                              'amount_sale': amount_pu,
                              'amount_sale_total': amount_sale_total,
                              'nb_res': nb_res,
                              'nb_jours': nb_days,
                              'ecart': ecart,
                              'taux_reel': taux_reel,
                              'pourcent_pr': pourcent_pr,
                              'type_ligne': type_ligne,
                              'taux_frais': taux_frais,
                              'line_display': line_display,
                              'test_ressource_humain_base': test_ressource_humain_base,
                              'test_ressource_fourniture': test_ressource_fourniture,
                              })

            total_som_qte += som_qte
            total_budget_prev += budget_prev
            total_budget_reel += budget_reel
            total_ecart += ecart
            total_taux_frais += taux_frais
            total_amount_sale += amount_sale_total

        ligne_total_res.append({'name': 'Total ' + "Sans Categorie",
                                'total_som_qte': round(total_som_qte, 3),
                                'total_budget_prev': total_budget_prev,
                                'total_budget_reel': total_budget_reel,
                                'total_ecart': total_ecart,
                                'total_amount_sale': total_amount_sale,
                                'total_taux_frais': total_taux_frais,
                                'pourcent_pr': 0,
                                'test_ressource_fourniture': test_ressource_fourniture,
                                })
        test_ressource_fourniture = False
        if total_som_qte != 0:
            bloc_cat_ressource.append({'name_cat': "Sans Categorie", 'ligne': ligne, 'ligne_total_res': ligne_total_res})

        global_total_som_qte += total_som_qte
        global_total_budget_prev += total_budget_prev
        global_total_budget_reel += total_budget_reel
        global_total_ecart += total_ecart
        global_total_amount_sale += total_amount_sale

        ligne = []
        ligne_total_res = []

        total_som_qte = 0
        total_budget_prev = 0
        total_budget_reel = 0
        total_ecart = 0
        total_taux_frais = 0
        total_amount_sale = 0
        line_display = "on"


        ############

        global_total_debourser = global_total_budget_prev
        # global_total_vente_ht = global_total_budget_prev * self.coef_margin
        global_total_vente_ht = self.get_cumul_res_sale_amount()
        debourser_sec = 0
        total_vente_2 = 0
        for task in self.task_ids:
            debourser_sec += task.provisional_total_amount # task.get_amount_ressource_material_task() + task.project_id.prh * task.get_amount_ressource_time_humain_task()
            total_vente_2 += task.sale_amount_generate

        ligne_total_global.append({'name': 'Total Général',
                                   'global_total_som_qte': round(global_total_som_qte, 3),
                                   'global_total_budget_prev': global_total_budget_prev,
                                   'global_total_budget_reel': global_total_budget_reel,
                                   'global_total_ecart': global_total_ecart,
                                   'global_total_amount_sale': global_total_amount_sale,
                                   'global_total_debourser': global_total_debourser,
                                   'global_total_debourser2': debourser_sec,
                                   'global_total_vente_ht': global_total_vente_ht,
                                   'global_total_vente_ht2': total_vente_2,
                                   # debourser_sec * self.coef_margin, #total_vente_2,
                                   'coef_margin': self.coef_margin
                                   })
        data.append({'bloc_cat_ressource': bloc_cat_ressource, 'ligne_total_global': ligne_total_global})

        # Update pourcentage des totaux
        for block in data:
            for dd in block['bloc_cat_ressource']:
                for value in dd['ligne_total_res']:
                    pourcent_pr = round((float(value.get('total_amount_sale')) / global_total_debourser) * 100, 3)
                    value.update({'pourcent_pr': pourcent_pr})

        self.btp_report_data = self.list_to_data_json(data)

        return data

    # Retourne le suivi budgetaire  d'un projet
    def get_budget_monitoring_data(self):

        data = []
        ligne = []
        ligne_total_res = []
        ligne_total_global = []
        bloc_cat_ressource = []
        type_ligne = ""
        total_som_qte = 0
        total_budget_prev = 0
        total_budget_reel = 0
        total_ecart = 0
        total_amount_sale = 0
        total_taux_frais = 0
        global_total_som_qte = 0
        global_total_budget_prev = 0
        global_total_budget_reel = 0
        global_total_ecart = 0
        global_total_amount_sale = 0
        global_total_debourser = 0
        global_total_vente_ht = 0
        global_total_frais_generaux = 0

        cat_ressources = self.env['resource.category'].search([])
        for c_cat in cat_ressources:
            ressources = self.env['resource.resource'].search([('category_id', '=', c_cat.id), ('id', 'not in', [
                self.env.ref('btp.resource_ctf_activite').id, self.env.ref('btp.resource_ctf_project').id,
                self.env.ref('btp.resource_ctf_supervisor').id])])
            for res in ressources:
                task_ressources = self.env['btp.task.resource'].search(
                    [('project_id', '=', self.id), ('resource_id', '=', res.id),
                     ('company_id', '=', self.company_id.id)])
                som_qte = 0
                pu_amount = 0
                pu_prev = 0
                budget_prev = 0
                budget_reel = 0
                pu_amount_sale = 0
                amount_sale_total = 0
                nb_res = 0
                nb_days = 0
                pourcent_pr = 0
                taux_frais = 0
                budget_reel += self.get_budget_reel_account_move_line(res)
                # Cumul des element d'une ressource
                for t_res in task_ressources:
                    if t_res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                        qte = t_res.get_time_uom_hours(t_res.uom_id.id, t_res.total_resource_time_prev)
                    else:
                        qte = t_res.quantity

                    som_qte += qte
                    budget_prev += t_res.total_amount_prev

                    if c_cat.id == self.env.ref("btp.btp_resource_cat_fg").id:
                        pu_prev += t_res.price_unit_prev
                        som_qte = 1
                    else:
                        pu_prev = t_res.price_unit_prev
                    pu_amount_sale = t_res.sale_amount
                    taux_frais += t_res.rate
                    amount_sale_total += t_res.total_sale_amount
                    nb_res += t_res.task_employee_number

                # Conversion temps heure en jours
                if self.env.ref("uom.product_uom_hour").factor != 0:
                    nb_days = som_qte / self.env.ref("uom.product_uom_hour").factor

                ecart = budget_prev - budget_reel
                taux_reel = 0
                if budget_prev != 0:
                    taux_reel = ((ecart) / budget_prev) * 100

                # Calcul prix unitaire par moyen des prix
                if som_qte != 0:
                    amount_pu_prev = budget_prev / som_qte
                else:
                    amount_pu_prev = 0
                if som_qte != 0:
                    ligne.append({'id': c_cat.id, 'categorie': c_cat.name, 'ressource': res.name,
                                  'qty_prev': round(som_qte, 3),
                                  'pu_prev': pu_prev,
                                  'budget_prev': budget_prev,
                                  'budget_reel': budget_reel,
                                  'amount_sale': pu_amount_sale,
                                  'amount_sale_total': amount_sale_total,
                                  'nb_res': nb_res,
                                  'nb_jours': nb_days,
                                  'ecart': ecart,
                                  'taux_reel': taux_reel,
                                  'pourcent_pr': pourcent_pr,
                                  'type_ligne': type_ligne,
                                  'taux_frais': taux_frais})

                    total_som_qte += som_qte
                    total_budget_prev += budget_prev
                    total_budget_reel += budget_reel
                    total_ecart += ecart
                    total_taux_frais += taux_frais
                    total_amount_sale += amount_sale_total

            ligne_total_res.append({'name': 'Total ' + c_cat.name,
                                    'total_som_qte': round(total_som_qte, 3),
                                    'total_budget_prev': total_budget_prev,
                                    'total_budget_reel': total_budget_reel,
                                    'total_ecart': total_ecart,
                                    'total_amount_sale': total_amount_sale,
                                    'total_taux_frais': total_taux_frais,
                                    'pourcent_pr': 0,
                                    })

            if total_som_qte != 0:
                bloc_cat_ressource.append({'name_cat': c_cat.name, 'ligne': ligne, 'ligne_total_res': ligne_total_res})

            global_total_som_qte += total_som_qte
            global_total_budget_prev += total_budget_prev
            global_total_budget_reel += total_budget_reel
            global_total_ecart += total_ecart
            global_total_amount_sale += total_amount_sale

            ligne = []
            ligne_total_res = []

            total_som_qte = 0
            total_budget_prev = 0
            total_budget_reel = 0
            total_ecart = 0
            total_taux_frais = 0

        global_total_debourser = global_total_amount_sale - global_total_frais_generaux
        global_total_vente_ht = global_total_amount_sale

        ligne_total_global.append({'name': 'Total Général',
                                   'global_total_som_qte': round(global_total_som_qte, 3),
                                   'global_total_budget_prev': global_total_budget_prev,
                                   'global_total_budget_reel': global_total_budget_reel,
                                   'global_total_ecart': global_total_ecart,
                                   'global_total_amount_sale': global_total_amount_sale,
                                   'global_total_debourser': global_total_debourser,
                                   'global_total_vente_ht': global_total_vente_ht
                                   })
        data.append({'bloc_cat_ressource': bloc_cat_ressource, 'ligne_total_global': ligne_total_global})

        self.btp_report_data = self.list_to_data_json(data)
        return data

    def print_get_budget_monitoring_data(self):
        return self.env.ref('btp.btp_budget_monitoring_report').report_action(self.id)

    def print_sale_sheet(self):
        # self.get_sale_sheet_supervisor_value()
        self._compute_prh()
        return self.env.ref('btp.btp_sale_sheet_report').report_action(self.id)

    def print_det_coef_margin(self):
        return self.env.ref('btp.project_det_coef_margin').report_action(self.id)

    def set_activity_sequence_order(self):
        self.env['project.activity'].update_child_count_all()
        # task_activities = self.env['project.activity'].search([('project_id', '=', self.id)],order="item asc")
        task_activities = self.env['project.activity'].search([('project_id', '=', self.id)], order="sequence asc")
        cpt = 1
        for activity in task_activities:
            activity._compute_task_count()
            activity.write({'item': cpt * 10})  # 'sequence': cpt*10
            cpt += 1
        return cpt

    def set_activity_sequence_order_by_lot(self, lot_id):
        self.env['project.activity'].update_child_count_all()
        # task_activities = self.env['project.activity'].search([('project_id', '=', self.id)],order="item asc")
        task_activities = self.env['project.activity'].search([('project_id', '=', self.id), ('lot_id', '=', lot_id)],
                                                              order="sequence asc")
        cpt = 1
        for activity in task_activities:
            activity._compute_task_count()
            activity.write({'item': cpt * 10})  # 'sequence': cpt*10
            cpt += 1
        return cpt

    def get_activity_fille(self):
        list_parent = []
        list_child = []
        task_activities = self.env['project.activity'].search(
            [('project_id', '=', self.id), ('parent_id', '!=', False)], order="sequence asc")
        for activity in task_activities:
            list_parent.append(activity.parent_id.id)
        task_activities_fille = self.env['project.activity'].search(
            [('project_id', '=', self.id), ('id', 'not in', list_parent)], order="sequence asc")
        for child in task_activities_fille:
            list_child.append(child.id)
        return list_child

    #Retourne le cumul des valeurs d'eloignement dans le devis principal
    def get_amount_cumul_coef_eloigment_all_lot(self):
        total = 0
        # return self.sale_id.amount_untaxed
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.product_id.id in [self.get_product_product(self.env.ref("btp.prod_c_e").id).id]:
                total += line.price_subtotal  # line.price_unit * line.product_uom_qty
        return total


    #Retourne le cumul des valeurs frais supervisions dans le devis principal
    def get_amount_cumul_frais_supervision_all_lot(self):
        total = 0
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.product_id.id in [self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id]:
                total += line.price_subtotal  # line.price_unit * line.product_uom_qty
        return total

    #Retourne le total d'un lot dans un devis
    def get_amount_subtotal_by_lot(self, lot):
        total = 0
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.lot_section_id.id == lot.id:
                total += line.price_subtotal
        return total

    #Retourne le total d'un lot dans un devis sans les valeurs d'eloignements de supervisions
    def get_amount_subtotal_by_lot_without_coef(self, lot):
        total = 0
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.lot_section_id.id == lot.id:
                if line.product_id.id not in [self.get_product_product(self.env.ref("btp.prod_c_e").id).id,self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id]:
                    total += line.price_subtotal
        return total

    #Retourne les valeurs de la ligne d'eloignement dans le devis
    def get_data_line_coef_eloignement_by_lot(self, lot):
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.lot_section_id.id == lot.id:
                if line.product_id.id in [self.get_product_product(self.env.ref("btp.prod_c_e").id).id]:
                    return (lot.coef_eloigment, line.price_subtotal)
        return (0,0)

    # Retourne les valeurs de la ligne de supervision dans le devis
    def get_data_line_fee_supervisor_by_lot(self, lot):
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.lot_section_id.id == lot.id:
                if line.product_id.id in [self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id]:
                    return (lot.fee_supervisor_rate , line.price_subtotal)
        return (0,0)

    #Retourne le montant hors taxe du devis principal sans les coef
    def get_amount_untaxed_without_coef_eloigment(self):
        total = 0
        # return self.sale_id.amount_untaxed
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.product_id.id not in [self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                                          self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id]:
                total += line.price_subtotal  # line.price_unit * line.product_uom_qty
        return total

    #Retourne le montant hors d'un sous devis pour un lot
    def get_amount_untaxed_without_coef_eloigment_by_lot(self, lot_id):
        total = 0
        # return self.sale_id.amount_untaxed
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.lot_section_id.id == lot_id:
                if line.product_id.id not in [self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                                              self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id]:
                    total += line.price_subtotal  # line.price_unit * line.product_uom_qty
        return total


    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id', '=', id_product_template)], limit=1)
        return product

    def add_coefficient_eloignement_by_lot(self, lot_id):
        for lot in self.lot_ids:
            if lot.id == lot_id:
                amount_total = self.get_amount_untaxed_without_coef_eloigment_by_lot(lot_id)
                item = self.set_activity_sequence_order_by_lot(lot.id) + 1
                test_exist = False
                line_objet = False
                list_tax = []
                list_tax = self.taxes_ids.ids
                sale = self.env['sale.order'].browse(self.sale_id)
                for line in sale.order_line:
                    if line.product_id.id == self.get_product_product(
                            self.env.ref("btp.prod_c_e").id).id and line.lot_section_id.id == lot.id:
                        test_exist = True
                        line_objet = line
                        break
                if test_exist and round(lot.coef_eloigment * amount_total / 100, 3) != 0:
                    line_objet.write({'name': self.env.ref("btp.prod_c_e").name + " " + str(lot.sequence),
                                      # str(str(self.coef_eloigment)+" % de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                                      'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                                      'product_uom_qty': 1,
                                      'product_uom': self.env.ref("uom.product_uom_unit").id,
                                      'price_unit': round(lot.coef_eloigment * amount_total / 100, 3),
                                      'order_id': sale.id,
                                      'item': (item + 1) * 10,
                                      'item_chn': str((item + 1) * 10),
                                      'project_id': self.id,
                                      'tax_id': [(6, 0, list_tax)],
                                      'lot_section_id': lot.id,
                                      })

                else:
                    if round(lot.coef_eloigment * amount_total / 100, 3) != 0:
                        order_line = self.env['sale.order.line'].create(
                            {'name': "COEFFICIENT D'ELOIGNEMENT " + str(lot.sequence), 'display_type': 'line_section',
                             'order_id': self.sale_id,
                             'item': item * 10,
                             'item_chn': str(item * 10),
                             'project_id': self.id,
                             'lot_section_id': lot.id, })
                        order_line = self.env['sale.order.line'].create(
                            {'name': self.env.ref("btp.prod_c_e").name + " " + str(lot.sequence),
                             # +str(str(self.coef_eloigment)+" % de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                             'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                             'product_uom_qty': 1,
                             'product_uom': self.env.ref("uom.product_uom_unit").id,
                             'price_unit': round(lot.coef_eloigment * amount_total / 100, 3),
                             'price_total': round(lot.coef_eloigment * amount_total / 100, 3),
                             'order_id': self.sale_id,
                             'item': (item + 1) * 10,
                             'item_chn': str((item + 1) * 10),
                             'project_id': self.id,
                             'tax_id': [(6, 0, list_tax)],
                             'lot_section_id': lot.id,
                             })

                # if self.fee_supervisor_rate > 0:
                amount_total = self.get_amount_untaxed_without_coef_eloigment_by_lot(lot.id)
                item = self.set_activity_sequence_order_by_lot(lot.id) + 2
                test_exist = False
                line_objet = False
                list_tax = []
                list_tax = self.taxes_ids.ids
                # frais supervisio,
                sale = self.env['sale.order'].browse(self.sale_id)
                for line in sale.order_line:
                    if line.product_id.id == self.get_product_product(
                            self.env.ref("btp.prod_f_supervisor").id).id and line.lot_section_id.id == lot.id:
                        test_exist = True
                        line_objet = line
                        break
                if test_exist and round(lot.fee_supervisor_rate * amount_total / 100, 3) != 0:

                    line_objet.write({'name': self.env.ref("btp.prod_f_supervisor").name + " " + str(lot.sequence),
                                      # str(str(self.fee_supervisor_rate)+" % de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                                      'product_id': self.get_product_product(
                                          self.env.ref("btp.prod_f_supervisor").id).id,
                                      'product_uom_qty': 1,
                                      'product_uom': self.env.ref("uom.product_uom_unit").id,
                                      'price_unit': round(lot.fee_supervisor_rate * amount_total / 100, 3),
                                      'order_id': self.sale_id,
                                      'item': (item + 1) * 10,
                                      'item_chn': str((item + 1) * 10),
                                      'project_id': self.id,
                                      'tax_id': [(6, 0, list_tax)],
                                      'lot_section_id': lot.id,
                                      })

                else:
                    if round(lot.fee_supervisor_rate * amount_total / 100, 3) != 0:
                        order_line = self.env['sale.order.line'].create(
                            {'name': "FRAIS SUPERVISION " + str(lot.sequence), 'display_type': 'line_section',
                             'order_id': self.sale_id,
                             'item': item * 10, 'item_chn': str(item * 10), 'project_id': self.id,
                             'lot_section_id': lot.id})

                        order_line = self.env['sale.order.line'].create(
                            {'name': self.env.ref("btp.prod_f_supervisor").name + " " + str(lot.sequence),
                             # str(str(self.fee_supervisor_rate)+" % de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                             'product_id': self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id,
                             'product_uom_qty': 1,
                             'product_uom': self.env.ref("uom.product_uom_unit").id,
                             'price_unit': round(lot.fee_supervisor_rate * amount_total / 100, 3),
                             'price_total': round(lot.fee_supervisor_rate * amount_total / 100, 3),
                             'order_id': self.sale_id,
                             'item': (item + 1) * 10,
                             'item_chn': str((item + 1) * 10),
                             'project_id': self.id,
                             'tax_id': [(6, 0, list_tax)],
                             'lot_section_id': lot.id,
                             })

    def add_coefficient_eloignement_not_lot(self):

        # if self.coef_eloigment > 0:
        amount_total = self.get_amount_untaxed_without_coef_eloigment()
        item = self.set_activity_sequence_order() + 1
        test_exist = False
        line_objet = False
        list_tax = []
        list_tax = self.taxes_ids.ids
        # coef eloignement
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                test_exist = True
                line_objet = line
                break
        if test_exist and round(self.coef_eloigment * amount_total / 100, 3) != 0:
            line_objet.write({'name': self.env.ref("btp.prod_c_e").name,
                              # +str(str(self.coef_eloigment)+"% de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                              'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                              'product_uom_qty': 1,
                              'product_uom': self.env.ref("uom.product_uom_unit").id,
                              'price_unit': round(self.coef_eloigment * amount_total / 100, 3),
                              'order_id': self.sale_id, 'item': 1,
                              'project_id': self.id,
                              'tax_id': [(6, 0, list_tax)]
                              })

        else:
            if round(self.coef_eloigment * amount_total / 100, 3) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': "COEFFICIENT D'ELOIGNEMENT", 'display_type': 'line_section', 'order_id': self.sale_id,
                     'item': item * 10, 'project_id': self.id})
                order_line = self.env['sale.order.line'].create(
                    {'name': self.env.ref("btp.prod_c_e").name,
                     # +str(str(self.coef_eloigment)+"% de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                     'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                     'product_uom_qty': 1,
                     'product_uom': self.env.ref("uom.product_uom_unit").id,
                     'price_unit': round(self.coef_eloigment * amount_total / 100, 3),
                     'price_total': round(self.coef_eloigment * amount_total / 100, 3),
                     'order_id': self.sale_id,
                     'item': 1,
                     'project_id': self.id,
                     'tax_id': [(6, 0, list_tax)]
                     })

        # if self.fee_supervisor_rate > 0:
        amount_total = self.get_amount_untaxed_without_coef_eloigment()
        item = self.set_activity_sequence_order() + 2
        test_exist = False
        line_objet = False
        list_tax = []
        list_tax = self.taxes_ids.ids
        # frais supervisio,
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id:
                test_exist = True
                line_objet = line
                break
        if test_exist and round(self.fee_supervisor_rate * amount_total / 100, 3) != 0:
            line_objet.write({'name': self.env.ref("btp.prod_f_supervisor").name + str(
                str(self.fee_supervisor_rate) + "% de ") + str(self.separateur_millier_with_vide(amount_total, ' ')),
                              'product_id': self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id,
                              'product_uom_qty': 1,
                              'product_uom': self.env.ref("uom.product_uom_unit").id,
                              'price_unit': round(self.fee_supervisor_rate * amount_total / 100, 3),
                              'order_id': self.sale_id, 'item': 1,
                              'project_id': self.id,
                              'tax_id': [(6, 0, list_tax)]
                              })

        else:
            if round(self.fee_supervisor_rate * amount_total / 100, 3) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': "FRAIS SUPERVISION", 'display_type': 'line_section', 'order_id': self.sale_id,
                     'item': item * 10, 'project_id': self.id})

                order_line = self.env['sale.order.line'].create({'name': self.env.ref("btp.prod_f_supervisor").name + str(
                    str(self.fee_supervisor_rate) + "% de ") + str(self.separateur_millier_with_vide(amount_total, ' ')),
                                                                 'product_id': self.get_product_product(
                                                                     self.env.ref("btp.prod_f_supervisor").id).id,
                                                                 'product_uom_qty': 1,
                                                                 'product_uom': self.env.ref("uom.product_uom_unit").id,
                                                                 'price_unit': round(
                                                                     self.fee_supervisor_rate * amount_total / 100, 3),
                                                                 'price_total': round(
                                                                     self.fee_supervisor_rate * amount_total / 100, 3),
                                                                 'order_id': self.sale_id, 'item': 1,
                                                                 'project_id': self.id,
                                                                 'tax_id': [(6, 0, list_tax)]
                                                                 })

    def add_coefficient_eloignement(self):
        self.add_coefficient_eloignement_not_lot()

    def generate_sale_order_project(self):
        self.set_activity_sequence_order()
        if not self.sale_id:
            sale = self.env['sale.order'].create({'date_order': self.date_open,
                                                  'validity_date': self.date_validity_sale,
                                                  'state': 'draft',
                                                  'partner_id': self.partner_id.id,
                                                  'project_id': self.id,
                                                  'validity_date': self.date_validity_sale,
                                                  'payment_term_id': self.payment_term_id.id,
                                                  # 'budget_id':self.budget_id.id,
                                                  'analytic_account_id': self.analytic_account_id.id,
                                                  'pricelist_id': 1})
            self.sale_id = sale.id
            sale.write({'note': self.env.user.company_id.default_note_saleorder})
            task_activities = self.env['project.activity'].search(
                [('project_id', '=', self.id), ('parent_id', '=', False)], order="item asc")
            for activity in task_activities:
                # Creation section avec la tâche activité
                sale_order_line = self.env['sale.order.line'].create({'name': activity.complete_name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id, 'item': activity.item,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})
                task_childs = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="item asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []

                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            if not task_child.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + +str(
                                        task_child.name))

                            product = self.env['product.product'].create({'name': task_child.name,
                                                                          'type': 'service',
                                                                          'uom_id': task_child.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                          })
                            task_child.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                           'uom_po_id': task_child.btp_task_id.uom_id.id, })


                    list_tax = self.taxes_ids.ids

                    # if task_child.quantity == 0:
                    #     raise UserError(
                    #         _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task_child.quantity,
                                                       'product_uom': task_child.uom_id.id,
                                                       'price_unit': round(
                                                           task_child.sale_amount / task_child.quantity),
                                                       'order_id': sale.id,
                                                       'item': task_child.item,
                                                       'project_id': self.id,
                                                       'task_id': task_child.id,
                                                       'tax_id': [(6, 0, list_tax)]
                                                       })]
                                })

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)],
                order="item asc")
            if len(task_single) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': 'AUTRES', 'display_type': 'line_section', 'order_id': sale.id,
                     'item': self.set_activity_sequence_order() * 10, 'project_id': self.id, 'activity_id': False})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        if not task.btp_task_id:
                            raise ValidationError(
                                "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                    task.name))

                        product = self.env['product.product'].create({'name': task.name,
                                                                      'type': 'service',
                                                                      'uom_id': task.btp_task_id.uom_id.id,
                                                                      'uom_po_id': task.btp_task_id.uom_id.id,
                                                                      })
                        task.btp_task_id.write({'product_id': product.id})
                        product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                       'uom_po_id': task.btp_task_id.uom_id.id, })


                list_tax = self.taxes_ids.ids

                # if task.quantity == 0:
                #     raise UserError(
                #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                sale.write({'order_line': [(0, 0, {'name': task.name,
                                                   'product_id': product.id,
                                                   'product_uom_qty': task.quantity,
                                                   'product_uom': task.uom_id.id,
                                                   'price_unit': round(task.sale_amount / task.quantity),
                                                   'order_id': sale.id, 'item': task.item,
                                                   'project_id': self.id, 'task_id': task.id,
                                                   'tax_id': [(6, 0, list_tax)]
                                                   })]})

            self.write({'sale_id': sale.id})
            self.appeloffre_id.write({'sale_id': sale.id})
            self.write({'sale_id': sale.id,
                        'cmd_number': sale.name,
                        'date_cmd': sale.date_order})
            sale.generate_qr_code()
            self.update_activity_lot_section_sale()
        else:
            sale = self.env['sale.order'].browse(self.sale_id)
            sale.write({'note': self.env.user.company_id.default_note_saleorder})
            if sale.state in ['draft']:  # devis deja creé
                test_in = False
                line_id = False
                task_activities = self.env['project.activity'].search([('project_id', '=', self.id)],
                                                                      order="sequence asc")
                for activity in task_activities:
                    for line in sale.order_line:
                        if activity.complete_name.upper() == line.name:  # Test si activité deja existante
                            test_in = True
                            line_id = line.id
                    if test_in == False:
                        order_line = self.env['sale.order.line'].create(
                            {'name': activity.complete_name.upper(), 'display_type': 'line_section',
                             'order_id': sale.id, 'item': activity.item, 'project_id': self.id,
                             'activity_id': activity.id})
                    else:
                        order_line = self.env['sale.order.line'].browse(line_id)
                        order_line.write({'name': activity.complete_name.upper(), 'display_type': 'line_section',
                                          'order_id': sale.id, 'item': activity.item,
                                          'project_id': self.id})

                    task_childs = self.env['project.task'].search(
                        [('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="item asc")
                    test_in = False
                    for task_child in task_childs:
                        product = False
                        list_tax = []
                        if task_child.product_id:
                            product = task_child.product_id
                        else:
                            if task_child.btp_task_id and task_child.btp_task_id.product_id:
                                product = task_child.btp_task_id.product_id
                            else:
                                if not task_child.btp_task_id:
                                    raise ValidationError(
                                        "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                            task_child.name))

                                product = self.env['product.product'].create({'name': task_child.name,
                                                                              'type': 'service',
                                                                              'uom_id': task_child.btp_task_id.uom_id.id,
                                                                              'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                              })
                                task_child.btp_task_id.write({'product_id': product.id})
                                product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                               'uom_po_id': task_child.btp_task_id.uom_id.id, })
                                # raise ValidationError(
                                #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                        for line in sale.order_line:
                            if product.id == line.product_id.id:  # test ligne article deja existante
                                test_in = True
                                line_id = line.id
                        if test_in:
                            # list_tax.append(1)  # =  product.taxes_id.ids
                            # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                            list_tax = self.taxes_ids.ids
                            order_line = self.env['sale.order.line'].browse(line_id)

                            # if task_child.quantity == 0:
                            #     raise UserError(_(
                            #         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            order_line.write({'name': task_child.name,
                                              'product_id': product.id,
                                              'product_uom_qty': task_child.quantity,
                                              'product_uom': task_child.uom_id.id,
                                              # 'product_uom': self.env.ref("uom.product_uom_unit").id,
                                              'price_unit': round(task_child.sale_amount / task_child.quantity),
                                              'order_id': sale.id, 'item': task_child.item,
                                              'project_id': self.id, 'task_id': task_child.id,
                                              'tax_id': [(6, 0, list_tax)]
                                              })
                        else:
                            # if task_child.quantity == 0:
                            #     raise UserError(_(
                            #         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                               'product_id': product.id,
                                                               'product_uom_qty': task_child.quantity,
                                                               'product_uom': task_child.uom_id.id,
                                                               # 'product_uom': self.env.ref(
                                                               #     "uom.product_uom_unit").id,
                                                               'price_unit': round(
                                                                   task_child.sale_amount / task_child.quantity),
                                                               'order_id': sale.id,
                                                               'item': task_child.item,
                                                               'project_id': self.id, 'task_id': task_child.id,
                                                               'tax_id': [(6, 0, list_tax)]
                                                               })]})

                        test_in = False

                # Cas des tâches sous aucune activité
                task_single = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)],
                    order="item asc")
                test_in = False
                line_id = False
                for task in task_single:
                    product = False
                    list_tax = []
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id and task.btp_task_id.product_id:
                            product = task.btp_task_id.product_id
                        else:
                            if not task.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task.name))

                            product = self.env['product.product'].create({'name': task.name,
                                                                          'type': 'service',
                                                                          'uom_id': task.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task.btp_task_id.uom_id.id,
                                                                          })
                            task.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                           'uom_po_id': task.btp_task_id.uom_id.id, })
                            # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                    for line in sale.order_line:
                        if product.id == line.product_id.id:  # test ligne article deja existante
                            test_in = True
                            line_id = line.id
                    if test_in:
                        # list_tax.append(1)  # =  product.taxes_id.ids
                        # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                        list_tax = self.taxes_ids.ids
                        order_line = self.env['sale.order.line'].browse(line_id)
                        # if task.quantity == 0:
                        #     raise UserError(
                        #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        order_line.write({'name': task.name,
                                          'product_id': product.id,
                                          'product_uom_qty': task.quantity,
                                          'product_uom': task.uom_id.id,
                                          'price_unit': round(task.sale_amount / task.quantity),
                                          'order_id': sale.id,
                                          'item': task.item,
                                          'project_id': self.id,
                                          'task_id': task.id,
                                          'tax_id': [(6, 0, list_tax)]
                                          })
                    else:
                        # if task.quantity == 0:
                        #     raise UserError(
                        #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        sale.write({'order_line': [(0, 0, {'name': task.name,
                                                           'product_id': product.id,
                                                           'product_uom_qty': task.quantity,
                                                           'product_uom': task.uom_id.id,
                                                           'price_unit': round(task.sale_amount / task.quantity),
                                                           'order_id': sale.id, 'item': task.item,
                                                           'project_id': self.id, 'task_id': task.id,
                                                           'tax_id': [(6, 0, list_tax)]
                                                           })]})

                    test_in = False
                sale.generate_qr_code()
        self.add_coefficient_eloignement()
        self.update_activity_lot_section_sale()


        return {}

    def generate_sale_order_project2(self):
        self.set_activity_sequence_order()
        list_activity_child = self.get_activity_fille()
        if not self.sale_id:  # and len(self.sale_id) == 0:
            # Creation du devis dans le cas non deja existant
            sale = self.env['sale.order'].create({'date_order': self.date_open,
                                                  'validity_date': self.date_validity_sale,
                                                  'state': 'draft',
                                                  'partner_id': self.partner_id.id,
                                                  'project_id': self.id,
                                                  'validity_date': self.date_validity_sale,
                                                  'payment_term_id': self.payment_term_id.id,
                                                  # 'budget_id':self.budget_id.id,
                                                  'analytic_account_id': self.analytic_account_id.id,
                                                  'pricelist_id': 1})
            self.sale_id = sale.id
            sale.write({'note': self.env.user.company_id.default_note_saleorder})
            task_activities = self.env['project.activity'].search(
                [('project_id', '=', self.id), ('id', 'in', list_activity_child)], order="sequence asc")
            for activity in task_activities:
                # if activity.parent_id:
                #     if activity.parent_id.parent_id:
                #         #Activité nivo 1
                #         sale_order_line = self.env['sale.order.line'].create({'name': activity.parent_id.parent_id.complete_name.upper(),
                #                                                           'display_type': 'line_section',
                #                                                           'order_id': sale.id, 'item': activity.parent_id.parent_id.item_chn,
                #                                                           'project_id': self.id,
                #                                                           'activity_id': activity.parent_id.parent_id.id})
                #     #Activité nivo 2
                #     sale_order_line = self.env['sale.order.line'].create({'name': activity.parent_id.complete_name.upper(),
                #                                                           'display_type': 'line_section',
                #                                                           'order_id': sale.id, 'item': activity.parent_id.item_chn,
                #                                                           'project_id': self.id,
                #                                                           'activity_id': activity.parent_id.id})
                # Creation section avec la tâche activité
                sale_order_line = self.env['sale.order.line'].create({'name': activity.name,  # complete_name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id,
                                                                      'item': activity.item,
                                                                      'item_chn': activity.item_chn,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})

                task_childs = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="item asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            if not task_child.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task_child.name))

                            product = self.env['product.product'].create({'name': task_child.name,
                                                                          'type': 'service',
                                                                          'uom_id': task_child.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                          })
                            task_child.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                           'uom_po_id': task_child.btp_task_id.uom_id.id, })
                            # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche "+str(task_child.name))
                    # list_tax.append(1)  # =  product.taxes_id.ids
                    # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                    list_tax = self.taxes_ids.ids
                    # _logger.info("......tax....."+str(list_tax))
                    # if task_child.quantity == 0:
                    #     raise UserError(
                    #         _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task_child.quantity,
                                                       'product_uom': task_child.uom_id.id,
                                                       'price_unit': round(
                                                           task_child.sale_amount / task_child.quantity),
                                                       'order_id': sale.id,
                                                       'item': task_child.item,
                                                       'item_chn': task_child.item_chn,
                                                       'project_id': self.id,
                                                       'task_id': task_child.id,
                                                       'tax_id': [(6, 0, list_tax)]
                                                       })]
                                })

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)],
                order="item asc")
            if len(task_single) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': 'AUTRES', 'display_type': 'line_section', 'order_id': sale.id,
                     'item': self.set_activity_sequence_order() * 10, 'project_id': self.id, 'activity_id': False})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        if not task.btp_task_id:
                            raise ValidationError(
                                "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                    task.name))

                        product = self.env['product.product'].create({'name': task.name,
                                                                      'type': 'service',
                                                                      'uom_id': task.btp_task_id.uom_id.id,
                                                                      'uom_po_id': task.btp_task_id.uom_id.id,
                                                                      })
                        task.btp_task_id.write({'product_id': product.id})
                        product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                       'uom_po_id': task.btp_task_id.uom_id.id, })
                        # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                # list_tax.append(1)  # =  product.taxes_id.ids
                # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                list_tax = self.taxes_ids.ids
                # if task.quantity == 0:
                #     raise UserError(
                #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                sale.write({'order_line': [(0, 0, {'name': task.name,
                                                   'product_id': product.id,
                                                   'product_uom_qty': task.quantity,
                                                   'product_uom': task.uom_id.id,
                                                   'price_unit': round(task.sale_amount / task.quantity),
                                                   'order_id': sale.id,
                                                   'item': task.item,
                                                   'item_chn': task.item_chn,
                                                   'project_id': self.id, 'task_id': task.id,
                                                   'tax_id': [(6, 0, list_tax)]
                                                   })]})

            self.write({'sale_id': sale.id})
            self.appeloffre_id.write({'sale_order_id': sale.id})
            self.write({'sale_id': sale.id,
                        'cmd_number': sale.name,
                        'date_cmd': sale.date_order})
            sale.generate_qr_code()
            # self.update_activity_lot_section_sale()
            self.set_lot_section_sale_order_line(sale.id)
        else:
            sale = self.env['sale.order'].browse(self.sale_id)
            sale.write({'note': self.env.user.company_id.default_note_saleorder})
            if sale.state in ['draft']:  # devis deja creé

                test_in = False
                line_id = False
                task_activities = self.env['project.activity'].search([('project_id', '=', self.id)],
                                                                      order="sequence asc")
                for activity in task_activities:
                    for line in sale.order_line:
                        if activity.complete_name.upper() == line.name:  # Test si activité deja existante
                            test_in = True
                            line_id = line.id
                    if test_in == False:
                        order_line = self.env['sale.order.line'].create(
                            {'name': activity.complete_name.upper(), 'display_type': 'line_section',
                             'order_id': self.sale_id, 'item': activity.item, 'project_id': self.id,
                             'activity_id': activity.id})
                    else:
                        order_line = self.env['sale.order.line'].browse(line_id)
                        order_line.write({'name': activity.complete_name.upper(), 'display_type': 'line_section',
                                          'order_id': self.sale_id, 'item': activity.item,
                                          'project_id': self.id})

                    task_childs = self.env['project.task'].search(
                        [('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="item asc")
                    test_in = False
                    for task_child in task_childs:
                        product = False
                        list_tax = []
                        if task_child.product_id:
                            product = task_child.product_id
                        else:
                            if task_child.btp_task_id and task_child.btp_task_id.product_id:
                                product = task_child.btp_task_id.product_id
                            else:
                                if not task_child.btp_task_id:
                                    raise ValidationError(
                                        "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                            task_child.name))

                                product = self.env['product.product'].create({'name': task_child.name,
                                                                              'type': 'service',
                                                                              'uom_id': task_child.btp_task_id.uom_id.id,
                                                                              'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                              })
                                task_child.btp_task_id.write({'product_id': product.id})
                                product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                               'uom_po_id': task_child.btp_task_id.uom_id.id, })
                                # raise ValidationError(
                                #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                        for line in sale.order_line:
                            if product.id == line.product_id.id:  # test ligne article deja existante
                                test_in = True
                                line_id = line.id
                        if test_in:
                            # list_tax.append(1)  # =  product.taxes_id.ids
                            # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                            list_tax = self.taxes_ids.ids
                            order_line = self.env['sale.order.line'].browse(line_id)

                            # if task_child.quantity == 0:
                            #     raise UserError(_(
                            #         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            order_line.write({'name': task_child.name,
                                              'product_id': product.id,
                                              'product_uom_qty': task_child.quantity,
                                              'product_uom': task_child.uom_id.id,
                                              # 'product_uom': self.env.ref("uom.product_uom_unit").id,
                                              'price_unit': round(task_child.sale_amount / task_child.quantity),
                                              'order_id': self.sale_id,
                                              'item': task_child.item,
                                              'item_chn': task_child.item_chn,
                                              'project_id': self.id, 'task_id': task_child.id,
                                              'tax_id': [(6, 0, list_tax)]
                                              })
                        else:
                            # if task_child.quantity == 0:
                            #     raise UserError(_(
                            #         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                               'product_id': product.id,
                                                               'product_uom_qty': task_child.quantity,
                                                               'product_uom': task_child.uom_id.id,
                                                               # 'product_uom': self.env.ref(
                                                               #     "uom.product_uom_unit").id,
                                                               'price_unit': round(
                                                                   task_child.sale_amount / task_child.quantity),
                                                               'order_id': self.sale_id,
                                                               'item': task_child.item,
                                                               'item_chn': task_child.item_chn,
                                                               'project_id': self.id, 'task_id': task_child.id,
                                                               'tax_id': [(6, 0, list_tax)]
                                                               })]})

                        test_in = False

                # Cas des tâches sous aucune activité
                task_single = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)],
                    order="item asc")
                test_in = False
                line_id = False
                for task in task_single:
                    product = False
                    list_tax = []
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id and task.btp_task_id.product_id:
                            product = task.btp_task_id.product_id
                        else:
                            if not task.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task.name))

                            product = self.env['product.product'].create({'name': task.name,
                                                                          'type': 'service',
                                                                          'uom_id': task.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task.btp_task_id.uom_id.id,
                                                                          })
                            task.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                           'uom_po_id': task.btp_task_id.uom_id.id, })
                            # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                    for line in sale.order_line:
                        if product.id == line.product_id.id:  # test ligne article deja existante
                            test_in = True
                            line_id = line.id
                    if test_in:
                        list_tax = self.taxes_ids.ids
                        order_line = self.env['sale.order.line'].browse(line_id)
                        # if task.quantity == 0:
                        #     raise UserError(
                        #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        order_line.write({'name': task.name,
                                          'product_id': product.id,
                                          'product_uom_qty': task.quantity,
                                          'product_uom': task.uom_id.id,
                                          'price_unit': round(task.sale_amount / task.quantity),
                                          'order_id': self.sale_id,
                                          'item': task.item,
                                          'item_chn': task.item_chn,
                                          'project_id': self.id,
                                          'task_id': task.id,
                                          'tax_id': [(6, 0, list_tax)]
                                          })
                    else:
                        # if task.quantity == 0:
                        #     raise UserError(
                        #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        sale.write({'order_line': [(0, 0, {'name': task.name,
                                                           'product_id': product.id,
                                                           'product_uom_qty': task.quantity,
                                                           'product_uom': task.uom_id.id,
                                                           'price_unit': round(task.sale_amount / task.quantity),
                                                           'order_id': sale.id,
                                                           'item': task.item,
                                                           'item_chn': task.item_chn,
                                                           'project_id': self.id, 'task_id': task.id,
                                                           'tax_id': [(6, 0, list_tax)]
                                                           })]})

                    test_in = False
                sale.generate_qr_code()
                # self.update_activity_lot_section_sale()
                self.set_lot_section_sale_order_line(sale.id)
        self.add_coefficient_eloignement()

        return {}

    def generate_sale_order_avenant_project(self):
        self.set_activity_sequence_order()
        if len(self.sale_order_ids) == 1:
            sale = self.env['sale.order'].create({'date_order': self.date_open,
                                                  'validity_date': self.date_validity_sale,
                                                  'state': 'draft',
                                                  'partner_id': self.partner_id.id,
                                                  'project_id': self.id,
                                                  'is_avenant': True,
                                                  'validity_date': self.date_validity_sale,
                                                  'payment_term_id': self.payment_term_id.id,
                                                  # 'budget_id':self.budget_id.id,
                                                  'analytic_account_id': self.analytic_account_id.id,
                                                  'pricelist_id': 1})
            sale.write({'note': self.env.user.company_id.default_note_saleorder})
            task_activities = self.env['project.activity'].search(
                [('project_id', '=', self.id), ('parent_id', '=', False)], order="item asc")
            for activity in task_activities:
                sale_order_line = self.env['sale.order.line'].create({'name': activity.complete_name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id, 'item': activity.item,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})

                task_childs = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('task_avenant', '=', True), ('activity_id', '=', activity.id)],
                    order="item asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            if not task_child.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task_child.name))

                            product = self.env['product.product'].create({'name': task_child.name,
                                                                          'type': 'service',
                                                                          'uom_id': task_child.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                          })
                            task_child.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                           'uom_po_id': task_child.btp_task_id.uom_id.id, })
                            # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche "+str(task_child.name))
                    # list_tax.append(1)  # =  product.taxes_id.ids
                    # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                    list_tax = self.taxes_ids.ids

                    # if task_child.quantity == 0:
                    #     raise UserError(
                    #         _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task_child.quantity,
                                                       'product_uom': task_child.uom_id.id,
                                                       'price_unit': round(
                                                           task_child.sale_amount / task_child.quantity),
                                                       'order_id': sale.id,
                                                       'item': task_child.item,
                                                       'project_id': self.id,
                                                       'task_id': task_child.id,
                                                       'tax_id': [(6, 0, list_tax)]
                                                       })]
                                })

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('task_avenant', '=', True), ('activity_id', '=', False),
                 ('subtask_count', '=', 0)], order="item asc")
            if len(task_single) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': 'AUTRES', 'display_type': 'line_section', 'order_id': sale.id,
                     'item': self.set_activity_sequence_order() * 10, 'project_id': self.id, 'activity_id': False})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        if not task.btp_task_id:
                            raise ValidationError(
                                "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                    task.name))

                        product = self.env['product.product'].create({'name': task.name,
                                                                      'type': 'service',
                                                                      'uom_id': task.btp_task_id.uom_id.id,
                                                                      'uom_po_id': task.btp_task_id.uom_id.id,
                                                                      })
                        task.btp_task_id.write({'product_id': product.id})
                        product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                       'uom_po_id': task.btp_task_id.uom_id.id, })
                        # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                list_tax = self.taxes_ids.ids
                # if task.quantity == 0:
                #     raise UserError(
                #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                sale.write({'order_line': [(0, 0, {'name': task.name,
                                                   'product_id': product.id,
                                                   'product_uom_qty': task.quantity,
                                                   'product_uom': task.uom_id.id,
                                                   'price_unit': round(task.sale_amount / task.quantity),
                                                   'order_id': sale.id, 'item': task.item,
                                                   'project_id': self.id, 'task_id': task.id,
                                                   'tax_id': [(6, 0, list_tax)]
                                                   })]})

            sale.generate_qr_code()
            self.set_lot_section_sale_order_line(sale.id)
        # else:
        #     sale = None
        #     sales = self.env['sale.order'].search([('state', 'in', ['draft']), ('is_avenant', '=', True)])
        #     for s in sales:
        #         sale = s
        #         break  # devis deja creé
        #
        #     sale = self.env['sale.order'].browse(self.sale_id)
        #     test_in = False
        #     line_id = False
        #     task_activities = self.env['project.activity'].search([('project_id', '=', self.id)], order="sequence asc")
        #     for activity in task_activities:
        #         for line in self.sale_id.order_line:
        #             if activity.complete_name.upper() == line.name:  # Test si activité deja existante
        #                 test_in = True
        #                 line_id = line.id
        #         if test_in == False:
        #             order_line = self.env['sale.order.line'].create(
        #                 {'name': activity.complete_name.upper(), 'display_type': 'line_section',
        #                  'order_id': self.sale_id, 'item': activity.item, 'project_id': self.id,
        #                  'activity_id': activity.id})
        #         else:
        #             order_line = self.env['sale.order.line'].browse(line_id)
        #             order_line.write({'name': activity.complete_name.upper(), 'display_type': 'line_section',
        #                               'order_id': self.sale_id, 'item': activity.item, 'project_id': self.id})
        #
        #         task_childs = self.env['project.task'].search(
        #             [('project_id', '=', self.id), ('task_avenant', '=', True), ('activity_id', '=', activity.id)],
        #             order="item asc")
        #         test_in = False
        #         for task_child in task_childs:
        #             product = False
        #             list_tax = []
        #             if task_child.product_id:
        #                 product = task_child.product_id
        #             else:
        #                 if task_child.btp_task_id and task_child.btp_task_id.product_id:
        #                     product = task_child.btp_task_id.product_id
        #                 else:
        #                     if not task_child.btp_task_id:
        #                         raise ValidationError(
        #                             "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
        #                                 task_child.name))
        #
        #                     product = self.env['product.product'].create({'name': task_child.name,
        #                                                                   'type': 'service',
        #                                                                   'uom_id': task_child.btp_task_id.uom_id.id,
        #                                                                   'uom_po_id': task_child.btp_task_id.uom_id.id,
        #                                                                   })
        #                     task_child.btp_task_id.write({'product_id': product.id})
        #                     product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
        #                                                    'uom_po_id': task_child.btp_task_id.uom_id.id, })
        #                     # raise ValidationError(
        #                     #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
        #             for line in self.sale_id.order_line:
        #                 if product.id == line.product_id.id:  # test ligne article deja existante
        #                     test_in = True
        #                     line_id = line.id
        #             if test_in:
        #                 # list_tax.append(1)  # =  product.taxes_id.ids
        #                 # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
        #                 list_tax = self.taxes_ids.ids
        #                 order_line = self.env['sale.order.line'].browse(line_id)
        #
        #                 if task_child.quantity == 0:
        #                     raise UserError(_(
        #                         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))
        #
        #                 order_line.write({'name': task_child.name,
        #                                   'product_id': product.id,
        #                                   'product_uom_qty': task_child.quantity,
        #                                   'product_uom': task_child.uom_id.id,
        #                                   # 'product_uom': self.env.ref("uom.product_uom_unit").id,
        #                                   'price_unit': round(task_child.sale_amount / task_child.quantity),
        #                                   'order_id': self.sale_id, 'item': task_child.item,
        #                                   'project_id': self.id, 'task_id': task_child.id,
        #                                   'tax_id': [(6, 0, list_tax)]
        #                                   })
        #             else:
        #                 if task_child.quantity == 0:
        #                     raise UserError(_(
        #                         "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))
        #
        #                 sale.write({'order_line': [(0, 0, {'name': task_child.name,
        #                                                    'product_id': product.id,
        #                                                    'product_uom_qty': task_child.quantity,
        #                                                    'product_uom': task_child.uom_id.id,
        #                                                    # 'product_uom': self.env.ref(
        #                                                    #     "uom.product_uom_unit").id,
        #                                                    'price_unit': round(
        #                                                        task_child.sale_amount / task_child.quantity),
        #                                                    'order_id': self.sale_id, 'item': task_child.item,
        #                                                    'project_id': self.id, 'task_id': task_child.id,
        #                                                    'tax_id': [(6, 0, list_tax)]
        #                                                    })]})
        #
        #             test_in = False
        #
        #         # Cas des tâches sous aucune activité
        #         task_single = self.env['project.task'].search(
        #             [('project_id', '=', self.id), ('task_avenant', '=', True), ('activity_id', '=', False),
        #              ('subtask_count', '=', 0)], order="item asc")
        #         test_in = False
        #         line_id = False
        #         for task in task_single:
        #             product = False
        #             list_tax = []
        #             if task.product_id:
        #                 product = task.product_id
        #             else:
        #                 if task.btp_task_id and task.btp_task_id.product_id:
        #                     product = task.btp_task_id.product_id
        #                 else:
        #                     if not task.btp_task_id:
        #                         raise ValidationError(
        #                             "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
        #                                 task.name))
        #
        #                     product = self.env['product.product'].create({'name': task.name,
        #                                                                   'type': 'service',
        #                                                                   'uom_id': task.btp_task_id.uom_id.id,
        #                                                                   'uom_po_id': task.btp_task_id.uom_id.id,
        #                                                                   })
        #                     task.btp_task_id.write({'product_id': product.id})
        #                     product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
        #                                                    'uom_po_id': task.btp_task_id.uom_id.id, })
        #                     # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
        #             for line in self.sale_id.order_line:
        #                 if product.id == line.product_id.id:  # test ligne article deja existante
        #                     test_in = True
        #                     line_id = line.id
        #             if test_in:
        #                 # list_tax.append(1)  # =  product.taxes_id.ids
        #                 # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
        #                 list_tax = self.taxes_ids.ids
        #                 order_line = self.env['sale.order.line'].browse(line_id)
        #                 if task.quantity == 0:
        #                     raise UserError(
        #                         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))
        #
        #                 order_line.write({'name': task.name,
        #                                   'product_id': product.id,
        #                                   'product_uom_qty': task.quantity,
        #                                   'product_uom': task.uom_id.id,
        #                                   'price_unit': round(task.sale_amount / task.quantity),
        #                                   'order_id': self.sale_id, 'item': task.item,
        #                                   'project_id': self.id, 'task_id': task.id,
        #                                   'tax_id': [(6, 0, list_tax)]
        #                                   })
        #             else:
        #                 if task.quantity == 0:
        #                     raise UserError(
        #                         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))
        #
        #                 sale.write({'order_line': [(0, 0, {'name': task.name,
        #                                                    'product_id': product.id,
        #                                                    'product_uom_qty': task.quantity,
        #                                                    'product_uom': task.uom_id.id,
        #                                                    'price_unit': round(task.sale_amount / task.quantity),
        #                                                    'order_id': sale.id, 'item': task.item,
        #                                                    'project_id': self.id, 'task_id': task.id,
        #                                                    'tax_id': [(6, 0, list_tax)]
        #                                                    })]})
        #
        #             test_in = False
            sale.generate_qr_code()
            # self.update_activity_lot_section_sale()
        self.set_lot_section_sale_order_line(sale.id)


        return {}

    def init_sale_order_project(self, sale_order=False):

        for act in self.activities_ids:
            act.set_lot_section()
        lots=self.env['btp.project.lot.section'].search([('project_id','=',self.id)])
        for lt in lots:
            lt.update_loading_activity()

        if sale_order:
            sale_order.current_lot_section_to_print_id = False
            self.sale_id = sale_order.id
            sale_order.write({'validity_date': self.date_validity_sale})

        if len(self.get_lot_section_project()) != 0:
            self.init_sale_order_project_by_lot(sale_order)
        else:
            self.init_sale_order_project_not_lot(sale_order)
        _logger.info("Fin initialisation devis.......................XXXXXXXXXXXXXXXXX.")

    def init_sale_order_project_not_lot(self, sale_order=False):
        self.set_activity_sequence_order()
        if sale_order:  # self.sale_id and self.sale_id.state in ['draft']:
            sale = sale_order  # self.env['sale.order'].browse(self.sale_id)
            self.write({'sale_id': sale_order.id,
                        'cmd_number': sale_order.name,
                        'date_cmd': sale_order.date_order})

            if sale.state in ['sale']:
                raise ValidationError("Désolé, vous ne pouvez pas modifier un devis déjà confirmé !")

            for line in sale.order_line:
                sale.write({'order_line': [(3, line.id)]})

            task_activities = self.env['project.activity'].search(
                [('project_id', '=', self.id), ('task_count', '!=', 0)],
                order="sequence asc")  # ('parent_id', '=', False)  ('child_count', '=', 0),
            for activity in task_activities:
                sale_order_line = self.env['sale.order.line'].create({'name': activity.name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id,
                                                                      'item': activity.item,
                                                                      'item_chn': activity.item_chn,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})
                task_childs = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="item asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            if not task_child.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task_child.name))

                            product = self.env['product.product'].create({'name': task_child.name,
                                                                          'type': 'service',
                                                                          'uom_id': task_child.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                          })
                            task_child.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                           'uom_po_id': task_child.btp_task_id.uom_id.id, })
                            # raise ValidationError(
                            #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                    # list_tax.append(1)  # =  product.taxes_id.ids
                    # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                    list_tax = self.taxes_ids.ids

                    # if task_child.quantity == 0:
                    #     raise UserError(
                    #         _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task_child.quantity,
                                                       'product_uom': product.uom_id.id,# task_child.uom_id.id,
                                                       'price_unit': task_child.sale_amount_unit,
                                                       'order_id': sale.id,
                                                       'item': task_child.item,
                                                       'item_chn': task_child.item_chn,
                                                       'project_id': self.id,
                                                       'task_id': task_child.id,
                                                       'tax_id': [(6, 0, list_tax)]
                                                       })]})

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)],
                order="item asc")
            if len(task_single) != 0:
                sale.write({'order_line': [(0, 0,
                                            {'name': 'AUTRES',
                                             'display_type': 'line_section',
                                             'order_id': sale.id,
                                             'item': self.set_activity_sequence_order() * 10,
                                             'item_chn': '99999',
                                             'sequence': '99999',
                                             'project_id': self.id,
                                             'activity_id': False})]})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        if not task.btp_task_id:
                            raise ValidationError(
                                "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                    task.name))

                        product = self.env['product.product'].create({'name': task.name,
                                                                      'type': 'service',
                                                                      'uom_id': task.btp_task_id.uom_id.id,
                                                                      'uom_po_id': task.btp_task_id.uom_id.id,
                                                                      })
                        task.btp_task_id.write({'product_id': product.id})
                        product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                       'uom_po_id': task.btp_task_id.uom_id.id, })
                        # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                # list_tax.append(1)  # =  product.taxes_id.ids
                # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                list_tax = self.taxes_ids.ids
                # if task.quantity == 0:
                #     raise ValidationError(_("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))
                sale.write({'order_line': [(0, 0, {'name': task.name,
                                                   'product_id': product.id,
                                                   'product_uom_qty': task.quantity,
                                                   'product_uom': product.uom_id.id, #task.uom_id.id,
                                                   'price_unit': task.sale_amount_unit,
                                                   'order_id': sale.id,
                                                   'item': task.item,
                                                   'item_chn': task.item_chn,
                                                   'project_id': self.id, 'task_id': task.id,
                                                   'tax_id': [(6, 0, list_tax)]
                                                   })]})
            sale.generate_qr_code()
            self.update_activity_lot_section_sale()
            self.set_lot_section_sale_order_line(sale.id)
            self.add_coefficient_eloignement()
        else:
            _logger.info(u"Le devis concerné " + sale_order.name + " est déjà validé, impossible de modifier!")
        return {}

    def init_sale_order_project_by_lot(self, sale_order=False):
        self.set_activity_sequence_order()
        if sale_order:  # self.sale_id and self.sale_id.state in ['draft']:
            sale = sale_order  # self.env['sale.order'].browse(self.sale_id)

            self.write({'sale_id': sale_order.id,
                        'cmd_number': sale_order.name,
                        'date_cmd': sale_order.date_order})

            if sale.state in ['sale']:
                raise ValidationError("Désolé, vous ne pouvez pas modifier un devis déjà confirmé !")

            for line in sale.order_line:
                sale.write({'order_line': [(3, line.id)]})

            for lot in self.lot_ids:
                task_activities = self.env['project.activity'].search(
                    [('lot_id', '=', lot.id), ('project_id', '=', self.id),
                     ('task_count', '!=', 0)], order="sequence asc")  # ('parent_id', '=', False)  ('child_count', '=', 0),

                _logger.info("lot....task_activities...lot..."+str(task_activities))
                for activity in task_activities:
                    sale_order_line = self.env['sale.order.line'].create({'name': activity.name.upper(),
                                                                          'display_type': 'line_section',
                                                                          'order_id': sale.id,
                                                                          'item': activity.item,
                                                                          'item_chn': activity.item_chn,
                                                                          'project_id': self.id,
                                                                          'lot_section_id': lot.id,
                                                                          'activity_id': activity.id})
                    task_childs = self.env['project.task'].search(
                        [('project_id', '=', self.id),
                         ('activity_id', '=', activity.id),
                         ('lot_id', '=', lot.id)], order="item asc")
                    for task_child in task_childs:
                        product = False
                        list_tax = []
                        if task_child.product_id:
                            product = task_child.product_id
                        else:
                            if task_child.btp_task_id and task_child.btp_task_id.product_id:
                                product = task_child.btp_task_id.product_id
                            else:
                                if not task_child.btp_task_id:
                                    raise ValidationError(
                                        "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                            task_child.name))

                                product = self.env['product.product'].create({'name': task_child.name,
                                                                              'type': 'service',
                                                                              'uom_id': task_child.btp_task_id.uom_id.id,
                                                                              'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                              })
                                task_child.btp_task_id.write({'product_id': product.id})
                                product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                               'uom_po_id': task_child.btp_task_id.uom_id.id, })
                                # raise ValidationError(
                                #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                        # list_tax.append(1)  # =  product.taxes_id.ids
                        # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                        list_tax = self.taxes_ids.ids

                        # if task_child.quantity == 0:
                        #     raise UserError(
                        #         _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                        sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                           'product_id': product.id,
                                                           'product_uom_qty': task_child.quantity,
                                                           'product_uom': product.uom_id.id, #task_child.uom_id.id,
                                                           'price_unit': task_child.sale_amount_unit,
                                                           'order_id': sale.id,
                                                           'item': task_child.item,
                                                           'item_chn': task_child.item_chn,
                                                           'project_id': self.id,
                                                           'task_id': task_child.id,
                                                           'tax_id': [(6, 0, list_tax)],
                                                           'lot_section_id': lot.id,
                                                           })]})

                # Cas des tâches sous aucune activité
                task_single = self.env['project.task'].search(
                    [('project_id', '=', self.id),
                     ('activity_id', '=', False),
                     ('lot_id', '=', lot.id)],
                    order="item asc")
                _logger.info("lot....task_single...lot..." + str(task_single))
                if len(task_single) != 0:
                    sale.write({'order_line': [(0, 0,
                                                {'name': 'AUTRES',
                                                 'display_type': 'line_section',
                                                 'order_id': sale.id,
                                                 'item': self.set_activity_sequence_order() * 10,
                                                 'item_chn': '99999',
                                                 'project_id': self.id,
                                                 'lot_section_id': lot.id,
                                                 'activity_id': False})]})
                for task in task_single:
                    product = False
                    list_tax = []
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id and task.btp_task_id.product_id:
                            product = task.btp_task_id.product_id
                        else:
                            if not task.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task.name))

                            product = self.env['product.product'].create({'name': task.name,
                                                                          'type': 'service',
                                                                          'uom_id': task.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task.btp_task_id.uom_id.id,
                                                                          })
                            task.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                           'uom_po_id': task.btp_task_id.uom_id.id, })
                            # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                    # list_tax.append(1)  # =  product.taxes_id.ids
                    # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                    list_tax = self.taxes_ids.ids
                    # if task.quantity == 0:
                    #     raise ValidationError(
                    #         _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))
                    sale.write({'order_line': [(0, 0, {'name': task.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task.quantity,
                                                       'product_uom': product.uom_id.id,# "task.uom_id.id,
                                                       'price_unit': task.sale_amount_unit,
                                                       'order_id': sale.id,
                                                       'item': task.item,
                                                       'item_chn': task.item_chn,
                                                       'project_id': self.id,
                                                       'task_id': task.id,
                                                       'tax_id': [(6, 0, list_tax)],
                                                       'lot_section_id': lot.id,
                                                       })]})
                sale.generate_qr_code()
                self.update_activity_lot_section_sale()
                self.add_coefficient_eloignement_by_lot(lot.id)
        else:
            _logger.info(u"Le devis concerné " + sale_order.name + " est déjà validé, impossible de modifier!")

        return {}

    def init_sale_order_avenant_project(self, sale_order=False):
        self.set_activity_sequence_order()
        if sale_order:  # len(self.sale_ids) >= 1:
            sale = sale_order
            if sale.state in ['sale']:
                raise ValidationError("Désolé, vous ne pouvez pas modifier un devis déjà confirmé !")

            for line in sale.order_line:
                sale.write({'order_line': [(3, line.id)]})
            task_activities = self.env['project.activity'].search([('project_id', '=', self.id),
                                                                   ('child_count', '=', 0)],
                                                                  order="sequence asc")  # ('parent_id', '=', False)
            for activity in task_activities:
                sale_order_line = self.env['sale.order.line'].create({'name': activity.name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id,
                                                                      'item': activity.item,
                                                                      'item_chn': activity.item_chn,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})

                task_childs = self.env['project.task'].search(
                    [('project_id', '=', self.id), ('task_avenant', '=', True), ('activity_id', '=', activity.id)],
                    order="sequence asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            if not task_child.btp_task_id:
                                raise ValidationError(
                                    "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                        task_child.name))

                            product = self.env['product.product'].create({'name': task_child.name,
                                                                          'type': 'service',
                                                                          'uom_id': task_child.btp_task_id.uom_id.id,
                                                                          'uom_po_id': task_child.btp_task_id.uom_id.id,
                                                                          })
                            task_child.btp_task_id.write({'product_id': product.id})
                            product.product_tmpl_id.write({'uom_id': task_child.btp_task_id.uom_id.id,
                                                           'uom_po_id': task_child.btp_task_id.uom_id.id, })
                            # raise ValidationError(
                            #     "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                    # list_tax.append(1)  # =  product.taxes_id.ids
                    # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                    list_tax = self.taxes_ids.ids

                    # if task_child.quantity == 0:
                        # raise UserError(
                        #     _("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line': [(0, 0, {'name': task_child.name,
                                                       'product_id': product.id,
                                                       'product_uom_qty': task_child.quantity,
                                                       'product_uom': task_child.uom_id.id,
                                                       'price_unit': task_child.sale_amount_unit,
                                                       'order_id': sale.id,
                                                       'item': task_child.item,
                                                       'item_chn': task_child.item_chn,
                                                       'project_id': self.id,
                                                       'task_id': task_child.id,
                                                       'tax_id': [(6, 0, list_tax)]
                                                       })]})

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('task_avenant', '=', True),
                 ('activity_id', '=', False),
                 ('subtask_count', '=', 0)], order="sequence asc")
            if len(task_single) != 0:
                sale.write({'order_line': [(0, 0,
                                            {'name': 'AUTRES',
                                             'display_type': 'line_section',
                                             'order_id': sale.id,
                                             'item': self.set_activity_sequence_order() * 10,
                                             'item_chn': "99999",
                                             'project_id': self.id,
                                             'activity_id': False})]})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        if not task.btp_task_id:
                            raise ValidationError(
                                "Veuillez créer un lien entre la tâche du projet et une tâche de base dans la banque de tâche " + str(
                                    task.name))

                        product = self.env['product.product'].create({'name': task.name,
                                                                      'type': 'service',
                                                                      'uom_id': task.btp_task_id.uom_id.id,
                                                                      'uom_po_id': task.btp_task_id.uom_id.id,
                                                                      })
                        task.btp_task_id.write({'product_id': product.id})
                        product.product_tmpl_id.write({'uom_id': task.btp_task_id.uom_id.id,
                                                       'uom_po_id': task.btp_task_id.uom_id.id, })
                        # raise ValidationError("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                # list_tax.append(1)  # =  product.taxes_id.ids
                # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                list_tax = self.taxes_ids.ids
                # if task.quantity == 0:
                #     raise UserError(_("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))
                sale.write({'order_line': [(0, 0, {'name': task.name,
                                                   'product_id': product.id,
                                                   'product_uom_qty': task.quantity,
                                                   'product_uom': task.uom_id.id,
                                                   'price_unit': task.sale_amount_unit,
                                                   'order_id': sale.id,
                                                   'item': task.item,
                                                   'item_chn': task.item_chn,
                                                   'project_id': self.id, 'task_id': task.id,
                                                   'tax_id': [(6, 0, list_tax)]
                                                   })]})
            sale.generate_qr_code()
            self.set_lot_section_sale_order_line(sale.id)
            self.add_coefficient_eloignement()
        else:
            _logger.info(u"Le devis concerné " + sale_order.name + " est déjà validé, impossible de modifier!")
        return {}

    def print_sale_order_project(self):
        # self.generate_sale_order_project()
        sale = self.env['sale.order'].browse(self.sale_id)
        self.generate_qr_code()
        sale.signature_auto = self.signature_auto
        sale.paraphe_auto = self.paraphe_auto
        sale.current_lot_section_to_print_id = False

        if len(self.get_lot_section_project()) != 0:
            return self.env.ref('btp.btp_sale_report5').report_action(sale.id)
        return self.env.ref('btp.btp_sale_report3').report_action(sale.id)

    def generate_decompte_rate(self, sale):
        self.generate_sub_invoice(object="project", liste_activity=[], rate=100, sale=sale)

    def add_coefficient_eloignement_decompte(self, invoice, rate):
        sale = self.env['sale.order'].browse(self.sale_id)
        for line in sale.order_line:
            if line.name == "COEFFICIENT D'ELOIGNEMENT":
                invoice_line = self.env['account.move.line'].create({'name': "COEFFICIENT D'ELOIGNEMENT",
                                                                     'display_type': 'line_section',
                                                                     'move_id': invoice.id,
                                                                     'sale_line_id': line.id,
                                                                     'item': line.item,
                                                                     })
            if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                invoice_line = self.env['account.move.line'].create({'product_id': line.product_id.id,
                                                                     'name': line.name,
                                                                     'quantity': line.product_uom_qty,
                                                                     'product_uom_id': line.product_uom.id,
                                                                     'rate': rate,
                                                                     'price_unit': rate * line.price_unit / 100,
                                                                     'discount': line.discount,
                                                                     'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                     'move_id': invoice.id,
                                                                     'sale_line_id': line.id,
                                                                     'invoice_line_tax_ids': [
                                                                         (6, 0, line.tax_id.ids)],
                                                                     'item': line.item,
                                                                     })

    def update_coefficient_eloignement_decompte(self, invoice, rate):
        for line in invoice.invoice_line_ids:
            if line.name == "COEFFICIENT D'ELOIGNEMENT":
                invoice_line = line
                invoice_line.write({'name': "COEFFICIENT D'ELOIGNEMENT",
                                    'display_type': 'line_section',
                                    'move_id': invoice.id,
                                    'item': line.item,
                                    })
            if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                invoice_line = line
                invoice_line.write({'product_id': line.sale_line_id.product_id.id,
                                    'name': line.sale_line_id.name,
                                    'quantity': line.sale_line_id.product_uom_qty,
                                    'rate': rate,
                                    'price_unit': rate * line.sale_line_id.price_unit / 100,
                                    'discount': line.sale_line_id.discount,
                                    'account_id': line.sale_line_id.product_id.categ_id.property_account_income_categ_id.id,
                                    'invoice_line_tax_ids': [
                                        (6, 0, line.sale_line_id.tax_id.ids)],
                                    'item': line.sale_line_id.item,
                                    })

    def generate_sub_invoice(self, object="", liste_activity=[], rate="", sale=False):
        if object == "project":
            if not self.sale_id:
                raise ValidationError("Attention, vous devriez générer un devis avant !!!")
            sale = self.env['sale.order'].browse(self.sale_id)
            if len(self.account_invoice_id) == 0:
                journal_domain = [
                    ('type', '=', 'sale'),
                ]
                default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
                invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                           'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                           'invoice_date_due': sale.validity_date,
                                                           'move_type': 'out_invoice',
                                                           'currency_id': sale.currency_id.id,
                                                           'invoice_origin': sale.name,
                                                           'project_id': self.id,
                                                           'invoice_payment_term_id': sale.payment_term_id.id,
                                                           'journal_id': default_journal_id.id,
                                                           'company_id': sale.company_id.id,
                                                           })
                self.account_invoice_id = invoice.id
                for line in sale.order_line:
                    if line.display_type != 'line_section':
                        invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                    'name': line.name,
                                                                    'quantity': line.product_uom_qty,
                                                                    'product_uom_id': line.product_uom.id,
                                                                    'rate': rate,
                                                                    'price_unit': rate * line.price_unit / 100,
                                                                    'discount': line.discount,
                                                                    'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.id,
                                                                    'tax_ids': [(6, 0, line.tax_id.ids)],
                                                                    'item': line.item,
                                                                    })]})
                    else:
                        invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                    'display_type': 'line_section',
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.id,
                                                                    'item': line.item,
                                                                    }
                                                             )]})
                invoice._recompute_tax_lines()
                invoice.write({'rate_decompte_advance': rate})
            else:
                # Facture deja creer non encore payé
                if self.account_invoice_id.state in ['draft', 'open']:
                    invoice = self.env['account.move'].browse(self.account_invoice_id.id)
                    for line in sale.order_line:
                        for line_invoice in invoice.invoice_line_ids:
                            if line.id == line_invoice.sale_line_id.id:
                                if line.display_type != 'line_section':
                                    line_invoice.write({'product_id': line.product_id.id,
                                                        'name': line.name,
                                                        'quantity': line.product_uom_qty,
                                                        'product_uom_id': line.product_uom.id,
                                                        'rate': rate,
                                                        'price_unit': rate * line.price_unit / 100,
                                                        'discount': line.discount,
                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'tax_ids': [(6, 0, line.tax_id.ids)],
                                                        'item': line.item,
                                                        })

                                else:
                                    line_invoice.write({'name': line.name,
                                                        'display_type': 'line_section',
                                                        'move_id': invoice.id,
                                                        'sale_line_id': line.id,
                                                        'item': line.item,
                                                        })
                    invoice._recompute_tax_lines()
                    invoice.write({'rate_decompte_advance': rate})
                    self.update_coefficient_eloignement_decompte(invoice, rate)
                # _logger.info("Facture globale généré avec succès !")
            for task in self.task_ids:
                task.write({'rate_decompte_advance': rate})
                # task.write({'rate_decompte_advance': task.rate_decompte_advance + rate})
        if object == "activity":

            if not self.sale_id:
                raise ValidationError("Attention, vous devriez générer un devis avant !!!")
            sale = self.env['sale.order'].browse(self.sale_id)
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                       'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                       'invoice_date_due': sale.validity_date,
                                                       'currency_id': sale.currency_id.id,
                                                       'invoice_origin': sale.name,
                                                       'move_type': 'out_invoice',
                                                       'project_id': self.id,
                                                       'invoice_payment_term_id': sale.payment_term_id.id,
                                                       'journal_id': default_journal_id.id,
                                                       'company_id': sale.company_id.id,
                                                       })
            # self.account_invoice_id = invoice.id
            task_activity = False
            for activity in liste_activity:
                task_activity = activity
                for line in sale.order_line:
                    if line.name == activity.complete_name.upper():
                        invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                    'display_type': 'line_section',
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.id,
                                                                    'item': line.item,
                                                                    })]})
                        break
                task_childs = self.env['project.task'].search(
                    [('activity_id', '=', activity.id)])  # Taches filles de l'activité
                for task in task_childs:
                    product = False
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id:
                            product = task.btp_task_id.product_id
                    for line in sale.order_line:
                        if product.id == line.product_id.id:
                            if line.display_type != 'line_section':
                                invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                            'name': line.name,
                                                                            'quantity': line.product_uom_qty,
                                                                            'product_uom_id': line.product_uom.id,
                                                                            'rate': rate,
                                                                            'price_unit': rate * line.price_unit / 100,
                                                                            'discount': line.discount,
                                                                            'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                            'move_id': invoice.id,
                                                                            'tax_ids': [(6, 0, line.tax_id.ids)],
                                                                            'sale_line_id': line.id,
                                                                            'item': line.item,
                                                                            })]})
                                # _logger.info("Name..."+str(line.name)+"..Qty.."+str(line.product_uom_qty)+"...rate.."+str(rate)+"...PU.."+str(round(rate * line.price_unit/100, 0)))

                activity.account_invoice_id = invoice.id
            invoice.write({'activity_decompte_id': task_activity.id,
                           'decompte_number': task_activity.get_decompte_invoice_number()})
            invoice._recompute_tax_lines()
            invoice.write({'rate_decompte_advance': rate})
            # self.add_coefficient_eloignement_decompte(invoice, rate)
            # _logger.info(u"Décompte des activités généré avec succès !!")

        return {}

    def get_subtotal_sale_order(self, name, sale):
        cpt = 0
        total = 0
        for line in sale.order_line:
            if line.display_type == "line_section" and line.name == name:
                cpt = 1

            if cpt == 1 and line.display_type != "line_section":
                total += line.price_unit * line.product_uom_qty

            if line.display_type == "line_section" and line.name != name and cpt == 1:
                cpt = 2

            if cpt == 2:
                return total

    # Permet de creer le premier avancement de demarrage
    def action_create_decompte_advance(self):
        sale = self.env['sale.order'].search([('project_id', '=', self.id), ('is_avenant', '=', False)])
        if sale:
            # self.sale_order_id.create_product_product_line_section()
            decompte_adv = self.env['decompte.advance.invoice'].create(
                {'name': self.env['ir.sequence'].next_by_code('btp.decompte.advance.number'),
                 'project_id': self.id,
                 'sale_order_id': sale.id,
                 'decompte_id': False,
                 'date': date.today(),
                 })
            total = 0
            cpt = 1
            for line in sale.order_line:
                total += line.price_unit * line.product_uom_qty
                if line.display_type == "line_section":
                    line_advance = self.env['decompte.advance.invoice.line'].create(
                        {'product_id': self.get_product_product(self.env.ref("btp.prod_decompte_line_section").id).id,
                         'rate': 0,
                         'name': line.name,
                         'amount_total': self.get_subtotal_sale_order(line.name, sale),
                         'amount_to_paid': 0,
                         'item': cpt,
                         'decompte_advance_id': decompte_adv.id,
                         })
                    cpt = cpt + 1
            # def btp_invoice_action(self):

            action_vals = {
                'name': _('Decompte advance paiement'),
                'domain': [('id', 'in', decompte_adv.ids)],
                'res_model': 'decompte.advance.invoice',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(decompte_adv) == 1:
                action_vals.update({'res_id': decompte_adv[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        else:
            raise UserError(_("Devis non existant !!"))

    def action_get_decompte_view(self):
        decompte_action = self.env.ref('btp.decompte_invoice_action')
        action = decompte_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def action_get_decompte_advance_view(self):
        decompte_action = self.env.ref('btp.decompte_advance_action')
        action = decompte_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def action_get_hack_paiement_list_view(self):
        hack_action = self.env.ref('myrapayroll.hr_hack_payment_list_action')
        action = hack_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def generate_decompte_qty(self, sale):
        self.generate_decompte_invoice(object="project", liste_activity=[], rate=100, sale=sale)

    def generate_decompte_invoice(self, object="", liste_activity=[], rate="", sale=False):
        decompte = None
        if object == "project":
            decomptes = self.env['decompte.invoice'].search([('project_id', '=', self.id), ('state', 'in', ['draft'])])
            if not self.sale_id:
                raise ValidationError("Attention, vous devriez générer un devis avant !!!")
            sale = self.env['sale.order'].browse(self.sale_id)
            if len(decomptes) == 0:
                journal_domain = [
                    ('type', '=', 'sale'),
                ]
                default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
                decompte = self.env['decompte.invoice'].create({'partner_id': sale.partner_id.id,
                                                                'date_decompte': sale.date_order.strftime('%Y-%m-%d'),
                                                                'currency_id': sale.currency_id.id,
                                                                'origin': sale.name,
                                                                'sale_order_id': sale.id,
                                                                'project_id': self.id,
                                                                'is_avenant': sale.is_avenant,
                                                                'avenant_number': sale.avenant_number,
                                                                'journal_id': default_journal_id.id,
                                                                'company_id': sale.company_id.id,
                                                                'account_id': sale.partner_invoice_id.property_account_receivable_id.id})
                for line in sale.order_line:
                    if line.display_type != 'line_section':
                        invoice_line = self.env['decompte.invoice.line'].create({'product_id': line.product_id.id,
                                                                                 'name': line.name,
                                                                                 'quantity': line.product_uom_qty,
                                                                                 'uom_id': line.product_uom.id,
                                                                                 'price_unit': line.price_unit,
                                                                                 'discount': line.discount,
                                                                                 'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                 'decompte_id': decompte.id,
                                                                                 'sale_line_id': line.id,
                                                                                 'project_id': self.id,
                                                                                 'task_id': line.task_id.id,
                                                                                 'item': line.item,
                                                                                 })  # 'decompte_invoice_line_tax_ids': [(6,0,line.tax_id.ids)],
                        invoice_line.compute_qty_advance()
                    else:
                        invoice_line = self.env['decompte.invoice.line'].create({'name': line.name,
                                                                                 'display_type': 'line_section',
                                                                                 'decompte_id': decompte.id,
                                                                                 'sale_line_id': line.id,
                                                                                 'item': line.item,
                                                                                 'project_id': self.id,
                                                                                 'activity_id': (
                                                                                             line.activity_id.id or False),
                                                                                 })
                        # _logger.info("TTTTTTTTTTTT..."+str(line.name))
                decompte._compute_amount()

        if object == "activity":

            if not self.sale_id:
                raise ValidationError("Attention, vous devriez générer un devis avant !!!")
            sale = self.env['sale.order'].browse(self.sale_id)
            journal_domain = [
                ('type', '=', 'sale'),
            ]
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
            decompte = self.env['decompte.invoice'].create({'partner_id': sale.partner_id.id,
                                                            'date_invoice': sale.date_order.strftime('%Y-%m-%d'),
                                                            'date_due': sale.validity_date,
                                                            'type': 'out_invoice',
                                                            'currency_id': sale.currency_id.id,
                                                            'origin': sale.name,
                                                            'sale_order_id': sale.id,
                                                            'project_id': self.id,
                                                            'journal_id':default_journal_id.id,
                                                            'company_id': sale.company_id.id,
                                                            'account_id': sale.partner_invoice_id.property_account_receivable_id.id})
            task_activity = False
            for activity in liste_activity:
                task_activity = activity
                for line in sale.order_line:
                    if line.name == activity.name.upper():
                        invoice_line = self.env['decompte.invoice.line'].create({'name': line.name,
                                                                                 'display_type': 'line_section',
                                                                                 'decompte_id': decompte.id,
                                                                                 'sale_line_id': line.id,
                                                                                 'item': line.item,
                                                                                 'activity_id': (
                                                                                             line.activity_id.id or False),
                                                                                 })
                        break
                task_childs = self.env['project.task'].search(
                    [('activity_id', '=', activity.id)])  # Taches filles de l'activité
                for task in task_childs:
                    product = False
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id:
                            product = task.btp_task_id.product_id
                    for line in sale.order_line:
                        if product.id == line.product_id.id:
                            if line.display_type != 'line_section':
                                invoice_line = self.env['decompte.invoice.line'].create(
                                    {'product_id': line.product_id.id,
                                     'name': line.name,
                                     'quantity': line.product_uom_qty,
                                     'uom_id': line.product_uom.id,
                                     'price_unit': line.price_unit,
                                     'discount': line.discount,
                                     'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                     'decompte_id': decompte.id,
                                     'sale_line_id': line.id,
                                     'project_id': self.id,
                                     'task_id': line.task_id.id,
                                     'item': line.item,
                                     })  # 'decompte_invoice_line_tax_ids': [(6,0,line.tax_id.ids)],

                # activity.account_invoice_id = invoice.id
            decompte._compute_amount()
            # _logger.info("Décompte des activités généré avec succès !")

        action_vals = {
            'name': _('Décompte'),
            'domain': [('project_id', '=', self.id)],
            'res_model': 'decompte.invoice',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if decompte and len(decompte) == 1:  # ('id', 'in', decompte.ids),
            action_vals.update({'res_id': decompte.id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals
        # return self.action_get_decompte_view()

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        if len(chn) >= 2:
            chn = chn[0].upper() + chn[1:len(chn)]
        return chn

    # Convertir un entier en chaine
    def intToString(self, nb):
        return integerToWord.printer(int(abs(nb)))

    def print_soumission_dao(self):
        for rec in self:
            if rec.sale_id and rec.appeloffre_id and rec.appeloffre_id.config_dao_id:
                return self.env.ref('btp.btp_soumission_dao').report_action(self.id)
            else:
                if not rec.sale_id:
                    raise ValidationError(_("Veuillez générer un devis pour votre projet"))
                if not rec.appeloffre_id:
                    raise ValidationError(_("Désolé, Votre projet n'est pas issue d'un processus d'appel d'offre "))
                if not rec.appeloffre_id.config_dao_id:
                    raise ValidationError(
                        _("Désolé, Le DAO de ce projet n'a aucune configuration, veuillez definir une configuration pour votre DAO "))

    def action_get_detail_price_view(self):
        detail_price_action = self.env.ref('btp.project_price_detail_action')
        action = detail_price_action.read()[0]
        action['context'] = {'default_project_id': self.ids[0]}
        action['domain'] = str([('project_id', 'in', self.ids)])
        return action

    lot_section_number = fields.Integer(string=_("Nb lot/section"), compute="_compute_lot_section_number")

    @api.depends("lot_ids")
    def _compute_lot_section_number(self):
        for rec in self:
            lot_ids = self.env['btp.project.lot.section'].search([('project_id', '=', rec.id)])
            rec.lot_section_number = len(lot_ids)

    def get_lot_section_project(self):
        list = []
        lot_ids = self.env['btp.project.lot.section'].search([('project_id', '=', self.id)], order="sequence asc")
        for lt in lot_ids:
            if len(lt.activities_ids) != 0:
                list.append(lt)
        return list

    def set_lot_section_sale_order_line(self, id_sale):
        # self.update_activity_lot_section_sale()
        for rec in self:
            sale = self.env['sale.order'].browse(id_sale)
            lot_ids = self.env['btp.project.lot.section'].search([('project_id', '=', rec.id)], order="sequence asc")
            for lt in lot_ids:
                lt.write({'sale_order_id': sale.id})
                for line in sale.order_line:
                    if line.activity_id and line.activity_id.id in lt.activities_ids.ids:
                        line.write({'lot_section_id': lt.id})
                    if line.task_id and line.task_id.activity_id and line.task_id.activity_id.id in lt.activities_ids.ids:
                        line.write({'lot_section_id': lt.id})

    def update_activity_lot_section_sale(self):
        lot_ids = self.env['btp.project.lot.section'].search([('project_id', '=', self.id)], order="sequence asc")
        activities = self.env['project.activity'].search([('project_id', '=', self.id)])
        for lt in lot_ids:
            lt.write({'activities_ids': [(5, 0)]})
            for act in activities:
                act._compute_task_count()
                if act.task_count != 0 and act.lot_id.id == lt.id:
                    lt.write({'activities_ids': [(4, act.id)]})

    def action_btp_project_lot_section_view(self):
        lot_section_action = self.env.ref('btp.btp_project_lot_section_action')
        action = lot_section_action.read()[0]
        action['context'] = {'default_project_id': self.ids[0]}
        action['domain'] = str([('project_id', 'in', self.ids)])
        return action

    def btp_alert_control_action(self):
        alert_action = self.env.ref('btp.project_control_alert_action')
        action = alert_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def get_tasks_unique_for_sdpu(self):
        list_of_task_base = []
        list_of_task_unique = []
        list_of_task = []

        activitys = self.env['project.activity'].search([('project_id', '=', self.id)], order="sequence asc")
        for act in activitys:
            task_ids = self.env['project.task'].search([('activity_id', '=', act.id), ('project_id', '=', self.id)],
                                                       order="item asc")
            for tsk in task_ids:
                if tsk.btp_task_id.id not in list_of_task_base:
                    list_of_task_unique.append(tsk.id)
                    list_of_task_base.append(tsk.btp_task_id.id)
                    list_of_task.append(tsk)
        return list_of_task

    file_name = fields.Binary('Télécharger Fichier ', readonly=True)
    summary_data = fields.Char('Name', size=256)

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
        return a

    def export_sale_order_data_to_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(uuid.uuid4()) + u"csv" + str(self.env.user.id)
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None
        sale = self.env['sale.order'].browse(self.sale_id)
        file_name = "_cotation_" + sale.name + "_" + self.btp_site_construction_number + "_" + ".csv"
        full_doc = open(full_doc_path, "w", encoding="utf8")

        # add titre
        file_line = (
                u'id;ref/Item;description;qty;unite;PV.Unit;Rem(%);Sous Total Total' + "\n"
        )
        full_doc.write(file_line)
        for line in sale.order_line:
            if line.display_type == "line_section" and len(line.activity_id) != 0:
                count_section_line = line.item
                count_single_line = count_section_line + 1
                file_line = (
                str(self.set_ch_fr_eng(line.item or "")) + ";" +
                str(self.set_ch_fr_eng(line.name or "")) + ";" +
                ";"+
                ";"+
                ";"+
                ";"+
                ";"+
                ";"+ "\n"
                )
                full_doc.write(file_line)
            else:
                if line.product_id.id not in [line.get_id_frais_supervisor_product(),
                                              line.get_id_coef_eloignement_product()]:
                    file_line = (
                            str(self.set_ch_fr_eng(line.id or "")) + ";" +
                            str(self.set_ch_fr_eng(line.item_chn or "")) + ";" +
                            str(self.set_ch_fr_eng(line.name or "")) + ";" +
                            str(self.set_ch_fr_eng(line.name or "")) + ";" +
                            str(self.set_ch_fr_eng(line.product_uom_qty or "")).replace('.', ',') + ";" +
                            str(self.set_ch_fr_eng(line.product_id.uom_id.name or "")) + ";" +
                            str(self.set_ch_fr_eng(line.price_unit or "")).replace('.', ',') + ";" +
                            str(self.set_ch_fr_eng(line.discount or "")).replace('.', ',') + ";" +
                            str(self.set_ch_fr_eng(line.price_subtotal or "")).replace('.', ',') + ";" +"\n"

                    )
                    full_doc.write(file_line)
        #total
        file_line = (
                str(self.set_ch_fr_eng("TOTAL HORS TAXES" or "")) + ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(self.set_ch_fr_eng(self.get_amount_untaxed_without_coef_eloigment() or "")).replace('.', ',') + ";" +"\n"
        )
        full_doc.write(file_line)
        file_line = (
                str(self.set_ch_fr_eng("TOTAL HORS TAXES AVEC COEF ELOIG ET FRAIS SUPV" or "")) + ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(self.set_ch_fr_eng(sale.amount_untaxed or "")).replace('.', ',') + ";" + "\n"
        )
        full_doc.write(file_line)
        if sale.amount_untaxed != 0:
            file_line = (
                    str(self.set_ch_fr_eng("TVA 18%" or "")) + ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    str(self.set_ch_fr_eng(round(sale.amount_untaxed * 18 / 100) or "")).replace('.', ',') + ";" + "\n"
            )
            full_doc.write(file_line)
            file_line = (
                    str(self.set_ch_fr_eng("CSS 1%" or "")) + ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    ";" +
                    str(self.set_ch_fr_eng(round(sale.amount_untaxed * 1 / 100) or "")).replace('.', ',') + ";" + "\n"
            )
            full_doc.write(file_line)
        file_line = (
                str(self.set_ch_fr_eng("TOTAL TTC" or "")) + ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                ";" +
                str(self.set_ch_fr_eng(round(sale.amount_total) or "")).replace('.', ',') + ";" + "\n"
        )
        full_doc.write(file_line)
        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name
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
            'name': 'mouvement_produit',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def export_sale_order_data_to_excel(self):
        if not self.sale_id:
            raise ValidationError("Attention, vous devriez générer un devis pour ce projet avant")
        sale = self.env['sale.order'].browse(self.sale_id)
        file_name = "_cotation_" + sale.name + "_" + self.name + "_" + ".xlsx"
        output = io.BytesIO()

        ir_attachment_model = self.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # worksheet = workbook.add_sheet('DATA LIGNE COTATION ' + self.name or "", cell_overwrite_ok=True)
        worksheet = workbook.add_worksheet('DATA LIGNE COTATION ' + self.name or "")

        # style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        style_text_wrap_font_bold_black_color = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color.set_text_wrap()


        # entete deocmpte
        worksheet.write_string(1, 0, "PROJET", style_text_wrap_font_bold_black_color)  # ligne 1
        worksheet.write_string(1, 1, self.name, style_text_wrap_font_bold_black_color)

        worksheet.write_string(2, 0, "OBJET", style_text_wrap_font_bold_black_color)  # ligne 2
        worksheet.write_string(2, 1, self.object, style_text_wrap_font_bold_black_color)

        worksheet.write_string(3, 0, "COMMANDE N°", style_text_wrap_font_bold_black_color)  # ligne 3
        worksheet.write_string(3, 1, sale.name, style_text_wrap_font_bold_black_color)

        worksheet.write_string(4, 0, "CLIENT", style_text_wrap_font_bold_black_color)  # ligne 4
        worksheet.write_string(4, 1, self.partner_id.name, style_text_wrap_font_bold_black_color)

        # Add Titre
        tilte = ['id', 'ref/Item', 'description', 'qty', 'unite', 'PV.Unit', 'Rem(%)', 'Sous Total Total', ]
        col_width = 128 * 30
        col = 0

        for tl in tilte:
            worksheet.write(6, col, tl, style_text_wrap_font_bold_black_color)
            col += 1

        # Format Date
        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})
        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})
        # style3.num_format_str = '0.00'

        # Add Data body content
        row = 7
        count_section_line = 0
        count_single_line = 0
        # merge_format = workbook.add_format({
        #     'bold': 1,
        #     'border': 1,
        #     'align': 'center',
        #     'valign': 'vcenter',
        #     'fg_color': 'yellow'})

        for line in sale.order_line:
            if line.display_type == "line_section" and len(line.activity_id) != 0:
                count_section_line = line.item
                count_single_line = count_section_line + 1
                worksheet.write(row, 0, line.item or "", style_text_wrap_font_bold_black_color)
                deb = "B"+str(row)
                end = "H"+str(row)
                worksheet.merge_range(deb+":"+end,  line.name or "", style_text_wrap_font_bold_black_color)
                row = row + 1
            else:
                if line.product_id.id not in [line.get_id_frais_supervisor_product(),
                                              line.get_id_coef_eloignement_product()]:
                    worksheet.write(row, 0, str(line.id) or "")
                    worksheet.write(row, 1, str(line.item_chn), style1)
                    worksheet.write(row, 2, line.name or "")
                    worksheet.write(row, 3, str('{0:,.2f}'.format(line.product_uom_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 4, line.product_id.uom_id.name or "")
                    worksheet.write(row, 5, line.price_unit, style2)
                    worksheet.write(row, 6, str(round(line.discount, 2)).replace('.', ',') or "", style3)
                    worksheet.write(row, 7, line.price_subtotal, style2)
                    row = row + 1
                    count_single_line += 1
        row += 1
        worksheet.write(row, 0, "TOTAL HORS TAXES", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 7, self.get_amount_untaxed_without_coef_eloigment(), style2)

        for line in sale.order_line:
            if line.display_type == 'line_section' and len(line.task_id) == 0 and len(line.activity_id) == 0:
                row += 1
                worksheet.write(row, 0, line.item, style_text_wrap_font_bold_black_color)  # ligne 5
                deb = "B" + str(row)
                end = "H" + str(row)
                worksheet.merge_range(deb+":"+end, line.name or "", style_text_wrap_font_bold_black_color)

            if not line.display_type and line.get_id_coef_eloignement_product() == line.product_id.id:
                row += 1
                worksheet.write(row, 0, line.product_id.name, style_text_wrap_font_bold_black_color)  # ligne 5
                worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
                worksheet.write(row, 3, str(self.coef_eloigment).replace('.', ',') or "" + "%", style3)
                worksheet.write(row, 7, line.price_subtotal, style2)

            if not line.display_type and line.get_id_frais_supervisor_product() == line.product_id.id:
                row += 1
                worksheet.write(row, 0, line.product_id.name, style_text_wrap_font_bold_black_color)  # ligne 5
                worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
                worksheet.write(row, 3, str(self.fee_supervisor_rate).replace('.', ',') or "" + "%", style3)
                worksheet.write(row, 7, line.price_subtotal, style2)

        row += 1
        worksheet.write(row, 0, "TOTAL HORS TAXES AVEC COEF ELOIG ET FRAIS SUPV",
                        style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 7, sale.amount_untaxed, style2)

        if sale.amount_untaxed != 0:

            row += 1
            worksheet.write(row, 0, "TVA 18% ", style_text_wrap_font_bold_black_color)  # ligne 5
            worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color)
            worksheet.write(row, 7, round(sale.amount_untaxed * 18 / 100), style2)

            row += 1
            worksheet.write(row, 0, "CSS 1% ", style_text_wrap_font_bold_black_color)  # ligne 5
            worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color)
            worksheet.write(row, 7, round(sale.amount_untaxed * 1 / 100), style2)


        row += 1
        worksheet.write(row, 0, "Total TTC", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 7, sale.amount_total, style2)

        workbook.close()

        # output.close()
        _logger.info("output..............."+str(output))
        with open(output, "rb") as file:
            file_base64 = base64.b64encode(file.read())
        self.summary_data = file_name
        self.write({'file_name': file_base64, })

        # fp = BytesIO()
        # workbook.save(fp)
        # self.write({'file_name': base64.encodestring(fp.getvalue()), 'summary_data': file_name})
        return {}

    def get_data_sous_detail_prix(self, task_id):
        list_all = []
        list_task = []
        bloc_human = []
        bloc_mat = []
        bloc_mat_four = []
        bloc_mat_mat = []
        bloc_mat_other = []

        bloc_financial = []
        bloc_charge_com = []
        ligne_bloc_human = []
        ligne_bloc_mat = []
        ligne_bloc_mat_mat = []
        ligne_bloc_mat_four = []
        ligne_bloc_mat_other = []
        ligne_bloc_financial = []
        ligne_bloc_charge_com = []
        total_bloc_human = 0
        total_bloc_mat = 0
        total_bloc_mat_four = 0
        total_bloc_mat_mat = 0
        total_bloc_mat_other = 0
        total_bloc_finan = 0
        total_bloc_charge_com = 0
        # for actvity in self.activities_ids:

        tasks = self.env['project.task'].browse(task_id)
        for task in tasks:
            for res in task.btp_resource_ids:
                if res.resource_type in ['user']:
                    ligne_bloc_human.append({'ressource': res.resource_id.name,
                                             'quantity': res.quantity,
                                             'quantity_unit': res.quantity_unit,
                                             'task_unit_time': res.task_unit_time,
                                             'coefficient': res.coefficient,
                                             'resource_time_prev': res.resource_time_prev,
                                             'uom': res.uom_id.name,

                                             'price_unit_prev': self.separateur_millier_with_vide(res.price_unit_prev,
                                                                                                  ' '),
                                             'total_resource_time_prev': res.total_resource_time_prev,
                                             'total_amount_prev': self.separateur_millier_with_vide(
                                                 res.total_amount_prev, ' ')
                                             })
                    total_bloc_human += res.total_amount_prev

                if res.resource_type in ['material']:
                    resource_time_prev = ""
                    if res.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fo').id]:
                        resource_time_prev = res.resource_time_prev

                    if res.uom_id.id in [35,36]:
                        resource_time_prev = res.resource_time_prev
                    # Fourniture
                    if res.resource_id.category_id.id in [self.env.ref('btp.btp_resource_cat_fo').id]:
                        ligne_bloc_mat_four.append({'ressource': res.resource_id.name,
                                                    'quantity': res.quantity,
                                                    'quantity_unit': res.quantity_unit,
                                                    'task_unit_time': res.task_unit_time,
                                                    'coefficient': '',
                                                    'resource_time_prev': resource_time_prev,
                                                    'uom': res.uom_id.name,
                                                    'price_unit_prev': self.separateur_millier_with_vide(
                                                        res.price_unit_prev, ' '),
                                                    'total_resource_time_prev': res.total_resource_time_prev,
                                                    'total_amount_prev': self.separateur_millier_with_vide(
                                                        res.total_amount_prev, ' ')
                                                    })
                        total_bloc_mat_four += res.total_amount_prev

                    # Materiel
                    if res.resource_id.category_id.id in [12]:  # id=12, materiel chez M Feo a remplacer
                        ligne_bloc_mat_mat.append({'ressource': res.resource_id.name,
                                                   'quantity': res.quantity,
                                                   'quantity_unit': res.quantity_unit,
                                                   'task_unit_time': res.task_unit_time,
                                                   'coefficient': '',
                                                   'resource_time_prev': resource_time_prev,
                                                   'uom': res.uom_id.name,
                                                   'price_unit_prev': self.separateur_millier_with_vide(
                                                       res.price_unit_prev, ' '),
                                                   'total_resource_time_prev': res.total_resource_time_prev,
                                                   'total_amount_prev': self.separateur_millier_with_vide(
                                                       res.total_amount_prev, ' ')
                                                   })
                        total_bloc_mat_mat += res.total_amount_prev

                    # Autres Materiel
                    if res.resource_id.category_id.id not in [12, self.env.ref(
                            'btp.btp_resource_cat_fo').id]:  # id=12, materiel chez M Feo a remplacer
                        ligne_bloc_mat_other.append({'ressource': res.resource_id.name,
                                                     'quantity': res.quantity,
                                                     'quantity_unit': res.quantity_unit,
                                                     'task_unit_time': res.task_unit_time,
                                                     'coefficient': '',
                                                     'resource_time_prev': resource_time_prev,
                                                     'uom': res.uom_id.name,
                                                     'price_unit_prev': self.separateur_millier_with_vide(
                                                         res.price_unit_prev, ' '),
                                                     'total_resource_time_prev': res.total_resource_time_prev,
                                                     'total_amount_prev': self.separateur_millier_with_vide(
                                                         res.total_amount_prev, ' ')
                                                     })
                        total_bloc_mat_other += res.total_amount_prev

                if res.resource_type in ['financial']:
                    if res.resource_id.id not in [self.env.ref('btp.resource_ctf_project').id,
                                                  self.env.ref('btp.resource_ctf_activite').id,
                                                  self.env.ref('btp.resource_ctf_supervisor').id]:
                        ligne_bloc_financial.append({'ressource': res.resource_id.name,
                                                     'quantity': res.quantity,
                                                     'quantity_unit': res.quantity_unit,
                                                     'task_unit_time': '',
                                                     'coefficient': '',
                                                     'resource_time_prev': '',
                                                     'uom': '',
                                                     'price_unit_prev': self.separateur_millier_with_vide(
                                                         res.price_unit_prev, ' '),
                                                     'total_resource_time_prev': '',
                                                     'total_amount_prev': self.separateur_millier_with_vide(
                                                         res.total_amount_prev, ' ')
                                                     })
                        total_bloc_finan += res.total_amount_prev
                    else:
                        if res.resource_id.id in [self.env.ref('btp.resource_ctf_project').id,
                                                  self.env.ref('btp.resource_ctf_activite').id,
                                                  self.env.ref('btp.resource_ctf_supervisor').id]:
                            ligne_bloc_charge_com.append({'ressource': res.resource_id.name,
                                                          'quantity': res.quantity,
                                                          'task_unit_time': '',
                                                          'coefficient': '',
                                                          'resource_time_prev': '',
                                                          'uom': '',
                                                          'price_unit_prev': self.separateur_millier_with_vide(
                                                              res.price_unit_prev, ' '),
                                                          'total_resource_time_prev': '',
                                                          'total_amount_prev': self.separateur_millier_with_vide(
                                                              res.total_amount_prev, ' ')
                                                          })
                            total_bloc_charge_com += res.total_amount_prev

            bloc_human.append({'ligne': ligne_bloc_human, 'total': total_bloc_human})
            bloc_financial.append({'ligne': ligne_bloc_financial, 'total': total_bloc_finan})
            bloc_mat_four.append({'ligne': ligne_bloc_mat_four, 'total': total_bloc_mat_four})
            bloc_mat_mat.append({'ligne': ligne_bloc_mat_mat, 'total': total_bloc_mat_mat})
            bloc_mat_other.append({'ligne': ligne_bloc_mat_other, 'total': total_bloc_mat_other})
            bloc_charge_com.append({'ligne': ligne_bloc_charge_com, 'total': total_bloc_charge_com})
            coef = 1
            if self.coef_margin != 0:
                coef = self.coef_margin
            list_task.append({'name': task.name.upper(),
                              'bloc_human': bloc_human,
                              'bloc_mat_four': bloc_mat_four,
                              'bloc_mat_mat': bloc_mat_mat,
                              'bloc_mat_other': bloc_mat_other,
                              'bloc_financial': bloc_financial,
                              'bloc_charge_com': bloc_charge_com,
                              'sale_amount': task.sale_amount,
                              'sale_amount_unit': task.sale_amount_unit,
                              'quantity': task.quantity,
                              'uom': task.uom_id.name,
                              'item_chn': task.item_chn,
                              'description': task.description,
                              'provisional_total_amount': task.provisional_total_amount,
                              'provisional_total_amount_unit': task.provisional_total_amount_unit,
                              'debourser_sec_total': task.provisional_total_amount,
                              'debourser_sec': task.sale_amount_unit / coef,
                              'coef_margin': task.project_id.coef_margin})
            bloc_charge_com = []
            bloc_mat_four = []
            bloc_mat_mat = []
            bloc_mat_other = []
            bloc_financial = []
            bloc_human = []
            ligne_bloc_charge_com = []
            ligne_bloc_mat = []
            ligne_bloc_financial = []
            ligne_bloc_human = []

            total_bloc_charge_com = 0
            total_bloc_human = 0
            total_bloc_finan = 0
            total_bloc_mat = 0

        list_all.append({'task': list_task})
        return list_task

    def print_sous_detail_prix(self):
        self.generate_qr_code()
        return self.env.ref('btp.project_sous_prix_detail').report_action(self.id)

    def print_project_bordereau_prix_unitaire(self):
        self.generate_qr_code()
        return self.env.ref('btp.project_bordereau_prix_unitaire').report_action(self.id)

    def get_list_task_project(self, id_task):
        list_all = []
        list_task = []
        bloc_task = []
        bloc_human = []
        bloc_mat = []
        bloc_financial = []
        bloc_charge_com = []
        ligne_bloc = []
        ligne_bloc_human = []
        ligne_bloc_mat = []
        ligne_bloc_financial = []
        ligne_bloc_charge_com = []
        total_bloc = 0
        total_bloc_human = 0
        total_bloc_mat = 0
        total_bloc_finan = 0
        total_bloc_charge_com = 0
        # for actvity in self.activities_ids:
        tasks = self.env['project.task'].browse(id_task)
        for task in tasks:
            for res in task.btp_resource_ids:
                resource_time_prev = ""
                if res.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fo').id]:
                    resource_time_prev = round(res.resource_time_prev, 3)
                ligne_bloc.append({'ressource': res.resource_id.name,
                                   'quantity': round(res.quantity, 3),
                                   'task_unit_time': round(res.task_unit_time, 3),
                                   'coefficient': res.coefficient,
                                   'resource_time_prev': resource_time_prev,
                                   'uom': res.uom_id.name,
                                   'price_unit_prev': self.separateur_millier_with_vide(res.price_unit_prev, ' '),
                                   'total_resource_time_prev': res.total_resource_time_prev,
                                   'total_amount_prev': self.separateur_millier_with_vide(res.total_amount_prev, ' ')
                                   })
                total_bloc += res.total_amount_prev

            bloc_task.append({'ligne': ligne_bloc, 'total': total_bloc_human})

            list_task.append({'name': task.name.upper(),
                              'bloc_task': bloc_task,
                              'task': task,
                              'sale_amount': task.sale_amount,
                              'quantity': task.quantity,
                              'provisional_total_amount': task.provisional_total_amount,
                              'coef_margin': task.project_id.coef_margin})
            ligne_bloc = []
            bloc_task = []

        return list_task

    def get_task(self):
        list_task = []
        for tsk in self.task_ids:
            if len(tsk.btp_task_id.execution_methode_ids.ids) != 0:
                list_task.append(tsk)
        return list_task

    def get_list_methodologie_project(self, id_task):
        list_all = []
        list_task = []
        bloc_task = []
        bloc_human = []
        bloc_mat = []
        bloc_financial = []
        bloc_charge_com = []
        ligne_bloc = []
        ligne_bloc_human = []
        ligne_bloc_mat = []
        ligne_bloc_financial = []
        ligne_bloc_charge_com = []
        total_bloc = 0
        total_bloc_human = 0
        total_bloc_mat = 0
        total_bloc_finan = 0
        total_bloc_charge_com = 0
        # for actvity in self.activities_ids:
        tasks = self.env['project.task'].browse(id_task)
        for task in tasks:
            if task.btp_task_id:

                for method in task.btp_task_id.execution_methode_ids:
                    ligne_bloc.append({'name': method.name,
                                       'methodologie': method.methodologie,
                                       'outillage': method.outillage,
                                       'personnel_control': method.personnel_control,
                                       'meteriaux_use': method.meteriaux_use,
                                       'btp_task_id': method.btp_task_id.name,
                                       'task_id': method.task_id.name,
                                       })

            bloc_task.append({'ligne': ligne_bloc, 'total': total_bloc_human})

            list_task.append({'name': task.name.upper(),
                              'bloc_task': bloc_task,
                              'task': task,
                              'sale_amount': task.sale_amount,
                              'quantity': task.quantity,
                              'provisional_total_amount': task.provisional_total_amount,
                              'coef_margin': task.project_id.coef_margin,
                              'btp_task_id': task.btp_task_id.name,
                              })
            ligne_bloc = []
            bloc_task = []

        return list_task

    def print_list_methodologie_project(self):
        return self.env.ref('btp.project_list_methodology_report').report_action(self.id)

    def print_list_task_detail_prix(self):
        return self.env.ref('btp.project_list_task_detail_report').report_action(self.id)

    def print_budget_editor(self):
        return self.env.ref('btp.project_budget_report').report_action(self.id)

    def generate_dao_market(self):
        market = self.env['dao.market'].search([('project_id', '=', self.id)], limit=1)
        sale = self.get_sale()
        if sale:
            amount_untaxed = sale.amount_untaxed
            amount_ttc = sale.amount_total
        if not market:

            emp = False
            emp_search = self.env['hr.employee'].search([('user_id','=',self.user_id.id)])
            if emp_search:
                emp = emp_search.id

            market = self.env['dao.market'].create({'name': self.appeloffre_id.name or self.name,
                                                    'appeloffre_id': self.appeloffre_id.id,
                                                    'project_id': self.id,
                                                    'responsible_id': emp,
                                                    'description': self.object,
                                                    'open_date': self.date_open,
                                                    'close_date': self.date_open+timedelta(days=120),
                                                    'service_order_market_number': self.service_order_market_number,
                                                    'budget_line_market_number': self.budget_line_market_number,
                                                    'amount_untaxed': amount_untaxed,
                                                    'amount_ttc': amount_ttc,
                                                    })
            self.write({'is_dao_market_generate': True})
            if self.appeloffre_id:
                self.appeloffre_id.write({'is_dao_market_generate': True})
            market.onchange_appeloffre_id()
            market.onchange_open_date()
            market._compute_value()
            market._compute_field()

        else:
            self.write({'is_dao_market_generate': True})

            market.write({'amount_untaxed': amount_untaxed,
                        'amount_ttc': amount_ttc,})
            if self.appeloffre_id:
                self.appeloffre_id.write({'is_dao_market_generate': True})

        action_vals = {
            'name': _('Marché'),
            'domain': [('appeloffre_id', '=', self.appeloffre_id.id)],
            'res_model': 'dao.market',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if market and len(market) == 1:
            action_vals.update({'res_id': market.id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    def generate_dao_market_avenant(self):
        market = self.env['dao.market'].create({'name': self.appeloffre_id.name or self.name,
                                                'appeloffre_id': self.appeloffre_id.id,
                                                'project_id': self.id,
                                                'description': self.object,
                                                'is_avenant': True,
                                                'open_date': self.date_open,
                                                'close_date': self.date_open + timedelta(days=120),
                                                'service_order_market_number': self.service_order_market_number,
                                                'budget_line_market_number': self.budget_line_market_number

                                                })
        self.write({'is_dao_market_generate': True})
        if self.appeloffre_id:
            self.appeloffre_id.write({'is_dao_market_generate': True})
        market.onchange_appeloffre_id()
        market.onchange_open_date()
        market._compute_value()
        market._compute_field()

        action_vals = {
            'name': _('Marché'),
            'domain': [('appeloffre_id', '=', self.appeloffre_id.id)],
            'res_model': 'dao.market',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if market and len(market) == 1:
            action_vals.update({'res_id': market.id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


    def get_stock_projet(self):
        ligne_data = []
        total_deliver = 0
        total_consumed = 0
        for rec in self:
            stock_cons = self.env['project.resource.stock.consumed'].search([('project_id','=',rec.id),('state','in',['run', 'done'])])
            for st in stock_cons:
                test_exist = False
                st.update_quantity_rest()

                for line in ligne_data:
                    if st.product_id.id == line.get('product_id'):
                        test_exist = True
                        line.update({'total_consumed': line.get('total_consumed') +  st.quantity_consumed })
                        line.update({'total_deliver': line.get('total_deliver') +  st.quantity_deliver })
                if not test_exist:
                    ligne_data.append({'product': st.product_id.name,
                                       'product_id': st.product_id.id,
                                       'quantity_rest':st.quantity_rest,
                                       'quantity_init':st.quantity_init,
                                       'quantity_deliver':st.quantity_deliver,
                                       'quantity_consumed':st.quantity_consumed,
                                       'quantity_transferer':st.quantity_transferer,
                                       'quantity_lost':st.quantity_lost,
                                       'date_last_move':st.date.strftime('%d-%m-%Y'),
                                       'total_consumed': st.quantity_consumed,
                                       'total_deliver': st.quantity_deliver,
                                       })
        return ligne_data

    def print_get_stock_projet(self):
        return self.env.ref('btp.stock_project_report').report_action(self.id)

class BTPProjectNature(models.Model):
    """

    """
    _name = "btp.project.nature"
    _description = "Btp Nature"

    name = fields.Char(string=_("Nom"), required=True, index=True, help="")
    code = fields.Char(string=_("Code"), compute="_compute_code", store=True, help="")

    @api.depends("name")
    def _compute_code(self):
        for rec in self:
            rec.code = uuid.uuid4().hex[:6].upper()


class BTPProjectProgramme(models.Model):
    """
    """
    _name = "btp.project.programme"

    name = fields.Char(string=_("Nom"), required=True, index=True, help="")
    code = fields.Char(string=_("Code"), compute="_compute_code", store=True, help="")

    @api.depends("name")
    def _compute_code(self):
        for rec in self:
            rec.code = uuid.uuid4().hex[:6].upper()


class BTPProjectLotSection(models.Model):
    """  """
    _name = "btp.project.lot.section"
    _description = "BTP Project Sale Section"
    _order = "sequence asc"

    name = fields.Char(string=_("Nom Section/Lot"), help="")
    sequence = fields.Integer(string=_("Sequence"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    activities_ids = fields.Many2many("project.activity", string=_("Activités"), help="")
    company_id = fields.Many2one("res.company", string=_("Pays"),
                                 default=lambda self: self.env.user.company_id)
    alert_control_ids = fields.One2many("project.control.alert", "lot_id", string=_("Liste Alerte du Contrôle"))

    coef_eloigment = fields.Float(string=_("Coefficient d'éloignement"), digits='btp_coef', default=0,
                                  help="")
    fee_supervisor_rate = fields.Float(string=_("Taux Frais Supervision"), digits='btp_coef',
                                       default=0, help="")
    sale_order_id = fields.Many2one("sale.order", string=_("Offre Commerciale"),
                                    help="Indique le devis généré du projet")

    def update_loading_activity(self):
        for rec in self:
            for act in rec.project_id.activities_ids:
                if act.lot_id.id == rec.id:
                    rec.write({'activities_ids': [(4, act.id)]})

    def btp_alert_control_action(self):
        alert_action = self.env.ref('btp.project_control_alert_action')
        action = alert_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id, 'default_lot_id': self.id}
        action['domain'] = str([('lot_id', '=', self.id)])
        return action

    def print_sale_order_project(self):
        if not self.sale_order_id:
            raise ValidationError("Renseigner un devis !!!")
        self.project_id.generate_qr_code()
        self.sale_order_id.signature_auto = self.project_id.signature_auto
        self.sale_order_id.paraphe_auto = self.project_id.paraphe_auto
        self.sale_order_id.current_lot_section_to_print_id = False
        # return self.env.ref('btp.btp_sale_report2').report_action(self.sale_order_id)
        self.sale_order_id.set_current_lot_section(self.id)
        return self.env.ref('btp.btp_sale_report_by_lot').report_action(self.sale_order_id)






