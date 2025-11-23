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
import uuid
import logging
from . import integerToWord
_logger = logging.getLogger(__name__)

class BTPSiteConstruction(models.Model):
    """
    Class BTP Site Construction
    """

    _inherit = "project.project"
    _description = "BTP Site Construction"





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
        sequence_btp_number = self.env['ir.sequence'].next_by_code('btp.site.construction.number')
        if res.budget_id.state in ['draft','check']:
            self.env.user.notify_warning(message=_(u"Le Budget attaché à ce projet n'est pas encore validé !"),title="INFOS", sticky="red")
        res.write({'color': 3,'btp_site_construction_number': sequence_btp_number})
        self.env.ref("btp.project_stage_data_draft").write({'project_ids':[(4, res.id)]})
        self.env.ref("btp.project_stage_data_run").write({'project_ids':[(4, res.id)]})
        self.env.ref("btp.project_stage_data_suspend").write({'project_ids':[(4, res.id)]})
        self.env.ref("btp.project_stage_data_terminated").write({'project_ids':[(4, res.id)]})
        self.env.ref("btp.project_stage_data_closed").write({'project_ids':[(4, res.id)]})
        if res.is_btp:
            res.create_emplacement_stock_projet()
            res.create_type_operation_recep_project()
            res.project_token_identify = uuid.uuid4().hex
        return res

    @api.model
    def _default_project_group_id(self):
        return self.env.ref('btp.group_visibly_single').id

    #Zone chantier
    activity_ids = fields.One2many("project.activity", "project_id", string=_("Activité"), help="")
    task_ids = fields.One2many('project.task', 'project_id', copy=True, string='Tâches', ondelete='cascade',
                               domain=['|', ('stage_id.fold', '=', False), ('stage_id', '=', False)])
    user_id = fields.Many2one('res.users', string=_('Responsable Projet'), default=lambda self: self.env.user,
                              track_visibility="onchange")
    parent_id = fields.Many2one('project.task', string=_('TAche Parent'), index=True)
    partner_id = fields.Many2one('res.partner', string=_("Maitre d'ouvrage"), auto_join=True, track_visibility='onchange')
    name = fields.Char(string=_("Nom"),  index=True, required=True, track_visibility='onchange')
    btp_site_construction_number = fields.Char(string=_("Numéro Chantier"), help="Indique le numéro de chantier")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")
    date_close = fields.Date(string=_("Date Fin réelle"), help="")
    date_start_execution = fields.Date(string=_("Date Début exécution"), help="")
    delay_execution = fields.Char(string=_("Délais exécution "), help="")
    previsional_duration = fields.Float(string=_("Durée prévue"), compute="_compute_previsional_duration", store=True)
    real_duration = fields.Float(string=_("Durée réelle"), compute="_compute_real_duration", store=True)
    description = fields.Text(string=_("Description"), translate=True)
    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"), help="Indique le budget lié au projet")
    budget_line_ids = fields.One2many("crossovered.budget.lines", related="budget_id.crossovered_budget_line", string=_("Ligne Budgetaire"), copy=True, help="Indique les differentes lignes budgetaires")
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True, help="")
    state = fields.Selection(STATES, string=_("Etat"), default="draft", readonly=True, copy=False, track_visibility="onchange", help="")
    reason_blocking = fields.Text(string=_("Raison blocage"), help="")
    date_blocking = fields.Date(string=_("Date Blockage"), help="Indique la date de blockage")
    is_btp = fields.Boolean(string=_("Est un projet btp"), index=True, help=u"")
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    project_type = fields.Selection([('particular','Particulier'),
                                     ('administration','Administration')], string=_("Type projet"), help="")
    financial_type = fields.Selection([('particular','Particulier'),
                                       ('country_budget',"Budget de l'Etat"),
                                       ('funder',"Bailleur de fonds")], string=_("Type de Financement"), help="")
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
    invoice_number_supplier = fields.Integer(string=_("Nb Facture Four"), compute="_compute_invoice_number_supplier", help="")
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")
    decompte_count = fields.Integer(string=_("Decompte"), compute="_compute_invoice_number", help="")
    decompte_ids = fields.One2many("decompte.invoice", "project_id", string=_("Décomptes"), help="Indique la liste des décompte projet")

    #Partner project
    architect_id = fields.Many2one("res.partner", string=_("Architecte"), help="Indique le partenaire architecte du projet")
    office_studies_id = fields.Many2one("res.partner", string=_("Bureau Etude "), help="Indique le partenaire bureau d'étude du projet")
    office_control_id = fields.Many2one("res.partner", string=_("Bureau de contrôle "), help="Indique le partenaire bureau de contrôle du projet")
    master_of_work_id = fields.Many2one("res.partner", string=_("Maitre d’ouvrage (MOA) "), help="Indique le partenaire Maitre d’ouvrage  du projet")
    project_manager_id = fields.Many2one("res.partner", string=_("Maitre d'oeuvre"), compute="_compute_project_manager_id", store=True,  help="")

    #Zone DAO aboutissant au chantier
    sale_order_id = fields.Many2one("sale.order", string=_("Cotation"), help="Indique le devis généré du projet")
    date_cmd = fields.Date(string=_("Date Commande"), help="Indique la date de commande ou du DAO")
    amount_ht_cmd = fields.Float(string=_("Montant HT"))
    coef_eloigment = fields.Float(string=_("Coefficient d'éloignement"), default=0, help="")
    dao_market_ids = fields.One2many("dao.market", "project_id", string=_("Marché(s)"), help="")

    #Invoices sale order
    account_invoice_ids = fields.One2many("account.move", "project_id", string=_("Factures"), help="")
    account_invoice_id = fields.Many2one("account.move", string=_("Decompte"), copy=False, help="")

    # Caution soumission

    caution_ids = fields.One2many("btp.caution", "project_id", string=_("Caution"), help="")

    soumission_deposit = fields.Float(string=_("Caution de soumission"), help="")
    soumission_deposit_rate = fields.Float(string=_("Taux Caution de soumission"), compute="_compute_caution_rate", store=True, help="")
    soumission_deposit_start_date = fields.Date(string=_("Date début caution soumission"))
    soumission_deposit_end_date = fields.Date(string=_("Date fin caution soumission"))
    soumission_deposit_duration = fields.Date(string=_("Durée caution soumission"))

    #Caution avance demarrage
    advance_deposit = fields.Float(string=_("Avance Caution démarrage"), help="")
    advance_deposit_rate = fields.Float(string=_("Taux Avance Caution démarrage"), compute="_compute_caution_rate", store=True, help="")
    advance_deposit_start_date = fields.Date(string=_("Date début avance caution"))
    advance_deposit_end_date = fields.Date(string=_("Date fin avance caution"))
    advance_deposit_duration = fields.Date(string=_("Durée avance caution"))

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"), compute="_compute_caution_rate", store=True, help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_start_date = fields.Date(string=_("Date début caution garantie"), help="")
    guarantee_deposit_end_date = fields.Date(string=_("Date fin caution garantie"), help="")
    guarantee_deposit_duration = fields.Date(string=_("Durée caution garantie"), help="")

    #Sale Sheet
    btp_sale_sheet_ids = fields.One2many("btp.sale.sheet.margin", "project_id", string=_("Frais Généraux/Marge"), help="")
    margin_rate = fields.Float(string=_("Taux de Marge prévu"), compute="_compute_margin_rate", store=True) # compute="_compute_margin_rate",
    margin_rate_reel = fields.Float(string=_("Taux de Marge réel")) # compute="_compute_margin_rate",
    coef_margin = fields.Float(string=_("Coef de marge(K)"), compute="_compute_coef_margin", store=True, help="")
    fix_cost = fields.Float(string=_("Charge Commune projet"), compute="_compute_fix_cost", store=True, help="")

    prh = fields.Float(string=_("PRH"), compute="_compute_prh", store=True, help="")
    cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente HT"), compute="_compute_cumul_res_sale_amount",  store=True, help="Coût vente projet sans la marge")
    cumul_res_prev_amount = fields.Float(string=_("Total Prix prévu "), compute="_compute_cumul_res_prev_amount",  store=True, help="Coût vente projet sans la marge")
    gross_margin = fields.Float(string=_("Marge Brute"),  help="") #compute="_compute_gross_margin",
    cumult_time_project = fields.Float(string=_("Durée prévu (heure)"), compute="get_cumul_time_project", store=True, help="")

    #Ressource
    btp_resource_ids = fields.One2many("btp.task.resource", "project_id", string=_("Resources globales"), copy=True, domain=[('is_global_resource_project','=',True)],  help="")
    #Decompte

    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), compute="compute_amount_decompte_total", store=True,  default=0, help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "),  default=0, help="") #compute="compute_rate_decompte_advance",
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100, compute="_compute_rate_decompte_rest", store=True, help="")
    effective_hours = fields.Float(string=_("Durée réalisée"), compute="_compute_effective_hours_percent", store=True, help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"), compute="_compute_effective_hours_percent",
                                           store=True, track_visibility="onchange", help="")

    #Geolocalisation
    partner_locator_id = fields.Many2one("res.partner", string=_("partenaire localisation"))
    country_id = fields.Many2one("res.country", string=_("Pays"), default=lambda self: self.env.user.company_id.country_id)
    city = fields.Char(string=_("Ville"), default=lambda self: self.env.user.company_id.city,  help="Indique la ville ou se situe le chantier")
    region = fields.Char(string=_("Province/Région"), default=lambda self: self.env.user.company_id.x_region, help="Indique la région ou se situe le chantier")
    departement = fields.Char(string=_("Département"), default=lambda self: self.env.user.company_id.x_departement,  help="Indique le departement ou se situe le chantier")
    place_of_execution = fields.Char(string=_("Lieu dit "), help="le lieu du quartier se situe le chantier")
    latitude = fields.Float(string=_("Latitude"), digits=(16, 5),  help="Indique la latitude du lieu")
    longitude = fields.Float(string=_("Longitude"), digits=(16, 5),  help="Indique la longitude du lieu")
    date_localization = fields.Date(string='Geolocation Date')

    #Project synchronize
    project_token_identify = fields.Char(string=_("token identify project"),
                                          help="Indique l'identification unique du projet coté MOA monotoring")

    # group de visibilité
    project_group_id = fields.Many2one("group.category.visibly",  copy=True,  string=_("Groupe d'accès")) # default=_default_project_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    stock_location_id = fields.Many2one("stock.location", string=_("Magasin Projet"), help="")
    stock_picking_type_receip_id = fields.Many2one("stock.picking.type", string=_("Type Opération Reception"), help="")
    stock_picking_type_deliver_id = fields.Many2one("stock.picking.type", string=_("Type Opération Livraison"), help="")
    is_synchronized = fields.Boolean(string=_("Peut être envoyé sur un smartphone"), default=True,
                                     help="Indique si le produit peut être synchroniser sur un téléphone/Tablette pour travail à distance")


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


    def set_end_planning_project(self):
        for rec in self:
            rec.write({'state': 'open'})
            for activity in rec.activity_ids:
                activity.set_end_planning_project()
            for task in rec.task_ids:
                task.set_open()


    def set_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})
            for activity in rec.activity_ids:
                activity.set_draft()

    def set_suspend(self):
        for rec in self:
            rec.write({'state': 'suspended'})
            for activity in rec.activity_ids:
                activity.set_suspend()

    def set_blocked(self):
        for rec in self:
            rec.write({'state': 'blocked'})


    def set_close(self):
        for rec in self:
            rec.write({'state': 'close'})
            for activity in rec.activity_ids:
                activity.set_close()

    def set_finished(self):
        for rec in self:
            rec.write({'state':'finished'})


    def get_open_date_market(self):
        market = self.env['dao.market'].search([('project_id','=',self.id)], order="open_date desc", limit=1)
        for rec in market:
            if rec.open_date:
                return rec.open_date.strftime('%d-%m-%Y')
        return False


    @api.depends("cumult_time_project","cumul_res_prev_amount")
    def _compute_prh(self):
        for rec in self:
            if rec.cumult_time_project != 0:
                rec.prh = round( rec.cumul_res_prev_amount / rec.cumult_time_project , 2 )



    def update_uuid_code(self):
        if not self.project_token_identify:
            self.project_token_identify = uuid.uuid4().hex
        self.set_partner_locator_id()
        self.compute_project_effective_hours()
        self.compute_rate_decompte_advance()
        for act in self.activity_ids:
            act.compute_activity_effective_hours()
            act.compute_rate_decompte_advance()


    def create_emplacement_stock_projet(self):
        stock_loc = self.env['stock.location'].create({'name':self.name,
                                                       'location_id':self.env.ref('stock.stock_location_stock').id,
                                                       'usage':'internal',
                                                       })#'partner_id':self.env.user.company_id.partner_id.id
        self.write({'stock_location_id':stock_loc.id})

    def create_type_operation_recep_project(self):
        type_op_deliver = self.env['stock.picking.type'].create({'name': 'Livraison-' + (self.name or ""),
                                                         'sequence_id': self.env.ref(
                                                             'btp.seq_project_wh_out').id,
                                                         'barcode': 'WH-DELIVERY',
                                                         'default_location_dest_id': self.env.ref('stock.stock_location_stock').id,
                                                          'default_location_src_id': self.stock_location_id.id,
                                                         'code': 'outgoing',
                                                         'sequence_code':'OUT',
                                                         'return_picking_type_id': False})

        type_op_receipt = self.env['stock.picking.type'].create({'name':'Reception-'+(self.name or ""),
                                                         'sequence_id':self.env.ref('btp.seq_project_wh_in').id,
                                                         'barcode':'WH-RECEIPTS',
                                                         'default_location_dest_id':self.stock_location_id.id,
                                                         'code':'incoming',
                                                         'sequence_code': 'IN',
                                                         'return_picking_type_id':type_op_deliver.id})
        type_op_deliver.write({'return_picking_type_id':type_op_receipt.id})

        self.write({'stock_picking_type_receip_id':type_op_receipt.id,'stock_picking_type_deliver_id':type_op_deliver.id})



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

    
    @api.depends("task_ids.account_invoice_id","account_invoice_id.state","activity_ids.account_invoice_id")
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
        self.write({'effective_hours':total_effective})
        # self.effective_hours = total_effective
        return total_effective

    
    @api.depends("activity_ids.effective_hours", "activity_ids.task_planned_hours","task_ids.effective_hours")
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

    
    @api.depends("date_open", "date_close","date_previsional_close")
    def _compute_previsional_duration(self):
        for rec in self:
            if rec.id and rec.date_open and rec.date_previsional_close and rec.date_previsional_close >= rec.date_open:
                rec.previsional_duration = (rec.date_previsional_close - rec.date_open).days  # * rec.env.ref("uom.product_uom_hour").factor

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
        _logger.info("RESULT................." + str(result))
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
        # for rec in self:
        #     nb = 0
        #     total = 0
        #     tasks = self.env['project.task'].search([('project_id', '=', rec.id)])
        #     for t in tasks:
        #         total += t.rate_decompte_advance
        #         nb += 1
        #     if nb != 0:
        #         rec.write({'rate_decompte_advance':total / nb})
        #     else:
        #         rec.write({'rate_decompte_advance':0})
        total_decompte = 0
        decomptes = self.env['decompte.invoice'].search([('project_id', '=', self.id), ('state', '=', 'close')])
        for dec in decomptes:
            total_decompte = total_decompte + dec.amount_advance_actual
        if self.sale_order_id and self.sale_order_id.amount_untaxed != 0:
            self.rate_decompte_advance = total_decompte / self.sale_order_id.amount_untaxed * 100



    # @api.onchange("sale_order_id")
    # def onchange_dao_id(self):
    #     self.dao_cmd_number = self.sale_order_id.name

    # @api.onchange("net_margin")
    # def onchange_net_margin(self):
    #     if self.cumul_res_prev_amount != 0:
    #         self.net_margin_rate = (self.net_margin / self.cumul_res_prev_amount)*100


    # 
    # @api.depends("net_margin_rate","btp_resource_ids.rate")
    # def _compute_net_margin(self):
    #     som = 0
    #     for task in self.task_ids:
    #         for res in task.btp_resource_ids:
    #             if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id:
    #                 som += res.total_amount_prev
    #     self.net_margin = (self.net_margin_rate * som) / 100



    
    @api.depends("appeloffre_id.config_dao_id.soumission_deposit_rate","appeloffre_id.config_dao_id.advance_deposit_rate","appeloffre_id.config_dao_id.guarantee_deposit_rate")
    def _compute_caution_rate(self):
        for rec in self:
            rec.soumission_deposit_rate = rec.appeloffre_id.config_dao_id.soumission_deposit_rate
            rec.advance_deposit_rate = rec.appeloffre_id.config_dao_id.advance_deposit_rate
            rec.guarantee_deposit_rate = rec.appeloffre_id.config_dao_id.guarantee_deposit_rate

    
    @api.depends("btp_sale_sheet_ids.rate","btp_sale_sheet_ids.amount")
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
                             'default_name': self.name,'default_document_nature':self.project_group_id.id}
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
        action['context'] = {'default_project_id': self.id, 'search_default_project':1,'search_default_category':1,'search_default_resource':1,'search_default_type':1}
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
        action['context'] = {'default_project_id': self.id,'default_partner_id':self.partner_id.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_type': 'out_invoice',
                             'default_invoice_origin': self.sale_order_id.name}
        action['domain'] = str([('project_id', '=', self.id), ('type', 'in', ['out_invoice', 'out_refund'])])
        return action

    def btp_invoice_supplier_action(self):
        invoice_action = self.env.ref('account.action_move_in_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_type': 'in_invoice'}
        action['domain'] = str([('project_id', '=', self.id), ('type', 'in', ['in_invoice', 'in_refund'])])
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
        action['context'] = {'default_project_id': self.id,'default_name':"Synchronisation serveur projet "+self.btp_site_construction_number}
        action['domain'] = str([('project_id', '=', self.id)])
        return action

    
    @api.depends("task_ids") #('parent_id', '=', False)
    def _compute_task_number(self):
        task_data = self.env['project.task'].read_group(
            [('project_id', 'in', self.ids), '|', ('stage_id.fold', '=', False), ('stage_id', '=', False),],
            ['project_id'], ['project_id'])
        result = dict((data['project_id'][0], data['project_id_count']) for data in task_data)
        for project in self:
            project.task_number = result.get(project.id, 0)

    
    @api.depends("task_ids","activity_ids")
    def _compute_activity_number(self):
        for rec in self:
            activities = self.env['project.activity'].search([('project_id','=',rec.id)])
            rec.activity_number = len(activities)

    
    def _compute_purchase_number(self):
        for rec in self:
            purchases = self.env['purchase.order'].search([('project_id','=',rec.id)])
            rec.purchase_number = len(purchases)

    
    def _compute_sale_number(self):
        for rec in self:
            sales = self.env['sale.order'].search([('project_id', '=', rec.id)])
            rec.sale_number = len(sales)

    
    def _compute_invoice_number(self):
        for rec in self:
            decomptes = self.env['decompte.invoice'].search([('project_id', '=', rec.id)])
            rec.decompte_count = len(decomptes)
            invoices = self.env['account.move'].search([('project_id', '=', rec.id),('type','in',['out_invoice','out_refund'])])
            rec.invoice_number = len(invoices)


    def _compute_invoice_number_supplier(self):
        for rec in self:
            invoices = self.env['account.move'].search([('project_id', '=', rec.id),('type','in',['in_invoice'])])
            rec.invoice_number_supplier = len(invoices)

    
    def action_get_activity_tree_view(self):
        btp_activity_action = self.env.ref('btp.btp_project_activity_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_id': self.id,'default_activity_group_id':self.project_group_id.id,
                             'default_responsible_id': self.user_id.id,'search_default_state':1,
                             'default_date_open':self.date_open,'default_date_close':self.date_previsional_close}
        action['domain'] = str([('project_id', '=', self.id)])
        return action


    
    def action_get_task_child_tree_view(self):
        btp_action = self.env.ref('btp.btp_tasks_action')
        action = btp_action.read()[0]
        action['context'] = {'default_project_id': self.id, 'default_user_id': self.user_id.id}
        list_task_child = []
        tasks = self.env['project.task'].search([('project_id','=',self.id)])
        for t in tasks:
            tasks_2 = self.env['project.task'].search([('project_id','=',self.id),('parent_id', '=', t.id)])
            if len(tasks_2) == 0:
                list_task_child.append(t.id)
        action['domain'] = str([('id', 'in', list_task_child), ('project_id', '=', self.id)])
        return action


    
    @api.depends("task_ids")  # ('parent_id', '=', False)
    def _compute_task_child_count(self):
        for rec in self:
            tasks = self.env['project.task'].search([('project_id','=',rec.id)])
            list_task_child = []
            for t in tasks:
                tasks_2 = self.env['project.task'].search([('project_id','=',rec.id),('parent_id', '=', t.id)])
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
            rec.coef_margin = (100 / (100 - rec.margin_rate))



    
    @api.depends("btp_resource_ids.total_amount_prev")
    def _compute_fix_cost(self):
        for rec in self:
            som = 0
            for fix_c in rec.btp_resource_ids:
                som += fix_c.total_amount_prev
            rec.fix_cost = som

    # 
    # @api.depends("btp_resource_ids.total_amount_prev")
    # def _compute_fix_cost_not_disburse(self):
    #     som = 0
    #     for fix_c in self.btp_resource_ids:
    #         if not fix_c.resource_id.is_dry_disburse:
    #             som += fix_c.total_amount_prev
    #     self.fix_cost_not_disburse = som
    #     # return som


    
    @api.depends("coef_margin")
    def _compute_cumul_res_sale_amount(self):
        for rec in self:
            som = 0
            for task in rec.task_ids:
                for res in task.btp_resource_ids:
                    if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id:
                        som += res.total_amount_prev
            rec.cumul_res_sale_amount = int(som * rec.coef_margin)

    
    @api.depends("task_ids.provisional_total_amount","btp_sale_sheet_ids.rate")
    def _compute_cumul_res_prev_amount(self):
        for rec in self:
            som = 0
            for res in rec.btp_resource_ids:
                som += res.total_amount_prev
            for task in rec.task_ids:
                for res in task.btp_resource_ids:
                    if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id and res.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id]:
                        som += res.total_amount_prev
            rec.cumul_res_prev_amount = som



    def get_cumul_res_sale_amount(self):
        return self.get_cumul_res_prev_amount() * self.coef_margin


    def get_cumul_res_prev_amount(self):
        som = 0
        for res in self.btp_resource_ids:
            som += res.total_amount_prev
        for task in self.task_ids:
            for res in task.btp_resource_ids:
                if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id and res.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id]:
                    som += res.total_amount_prev
        return som

    #retourne le total des heure hors mis les heure des chauffeurs

    
    @api.depends("task_ids.resource_planned_hours","task_ids.name")
    def get_cumul_time_project(self):
        for rec in self:
            total = 0
            for task in rec.task_ids:
                for res in task.btp_resource_ids:
                    if res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id and res.resource_id.id not in [self.env.ref("btp.resource_chauffeur").id]:
                        total += res.get_time_uom_hours(res.uom_id.id, res.total_resource_time_prev)
            rec.cumult_time_project = total
            if total == 0:
                return 1
            return total


    def compute_sale_amount(self):
        if self.state in ['draft']:
            for task in self.task_ids:
                task.compute_sale_amount()
            self.write({'soumission_deposit':self.soumission_deposit_rate * self.cumul_res_sale_amount/100})
            self.write({'advance_deposit':self.advance_deposit_rate * self.cumul_res_sale_amount/100})
            self.write({'guarantee_deposit':self.guarantee_deposit_rate * self.cumul_res_sale_amount/100})
            for ms in self.btp_sale_sheet_ids:
                ms.write({'amount':ms.rate * self.get_cumul_res_sale_amount()/100})
            self.env["project.activity"].compute_activity_effective_hours()
        else:
            raise Warning(_("Attention, Projet déjà encours, modification de prix impossible, veuillez changer le status du projet pour continuer"))
        self.generate_sale_order_project()


    def update_amount_previsionnal_budget(self):
        somme = 0
        qte = 0
        self = self.with_context(budget_edition=True)
        for budget_line in self.budget_id.crossovered_budget_line:
            for task in self.task_ids:
                for res in task.btp_resource_ids:
                    if res.resource_id.account_budget_post_id.id == budget_line.general_budget_id.id:
                        somme += res.total_amount_prev
                        if res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id:
                            qte += res.total_resource_time_prev
                        else:
                            qte += res.quantity
            if qte != 0 and somme > 0:
                budget_line.write({'unit_price': round(somme/qte,2),'planned_qty':qte}) #'planned_qty':qte
            somme = 0
            qte = 0
        self.env["project.activity"].compute_activity_effective_hours()
        self.compute_project_effective_hours()
        return {}


    def update_amount_reel_budget(self):
        for rec in self:
            self.update_amount_previsionnal_budget()
            somme = 0
            for budget_line in rec.budget_id.crossovered_budget_line: # Pour ligne budget du projet
                budget_line.write({'practical_amount':0})
                # _logger.info("LINE....NAME....."+str(budget_line.general_budget_id.name))

                # purchases = self.env['purchase.order'].search([('project_id', '=', self.id), ('state', 'in', ['purchase', 'deliver', 'deliver_not_paid'])])
                # for pur in purchases:
                #     invoices = self.env['account.move'].search([('invoice_origin', '=', pur.name), ('state', 'in', ['posted'])])
                #     for inv in invoices:
                #         for inv_line in inv.invoice_line_ids:
                #             if budget_line.general_budget_id.id == inv_line.budget_post_id.id:
                #                 somme += inv_line.price_subtotal


                purchases = self.env['purchase.order'].search([('project_id','=',rec.id),('state','in',['purchase','deliver','deliver_not_paid'])])
                for pur in purchases:
                    for pur_line in pur.order_line:
                        if budget_line.general_budget_id.id == pur_line.budget_post_id.id:
                            somme += pur_line.price_subtotal

                expenses = self.env['hr.expense'].search([('project_id','=',rec.id)])
                for exp in expenses:
                    if budget_line.general_budget_id.id == exp.budget_post_id.id:
                        expenses_sheet = self.env['hr.expense.sheet'].search([('sheet_id', '=', exp.id),('state','in',['post','done'])])
                        for sheet in expenses_sheet:
                            somme += sheet.total_amount


                payslips = self.env['hr.payslip'].search([('project_id','=',rec.id),('state','in',['done']),('budget_post_id','=',budget_line.general_budget_id.id)])
                for pay in payslips:
                    somme += pay.get_net_a_payer()

                # _logger.info("BUDGET......LINE.........."+str(somme))
                budget_line.write({'m_prac_amount':somme}) #all_pratical_amount - somme
                # _logger.info("BUDGET......LINE.........." + str(budget_line.practical_amount))
                somme = 0


        self.env["project.activity"].compute_activity_effective_hours()
        self.compute_project_effective_hours()
        return {}

    def get_budget_reel_account_move_line(self, resource_object):
        budget = 0
        account_move_lines = self.env["account.move.line"].search(
            [('analytic_account_id', '=', self.analytic_account_id.id), ('account_id', '=like', '6%')])
        for move_line in account_move_lines:  # Pour chaque ligne d'écriture comptable
            for analytic_tag in resource_object.analytic_tag_ids:  # Pour chaque ligne étiquette dans le budget
                if analytic_tag in move_line.analytic_tag_ids:  # Si l'etiquette analytic de la ligne existe dans les etiquettes dans la ligne comptable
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

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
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

        cat_ressources = self.env['resource.category'].search([('id','=',self.env.ref("btp.btp_resource_cat_fg").id)])
        for c_cat in cat_ressources:
            ressources = self.env['resource.resource'].search([('category_id', '=', c_cat.id)])
            for res in ressources:
                pu_prev = 0
                budget_prev = 0
                taux_frais = 0
                type_ligne = ""
                task_ressources = self.env['btp.sale.sheet.margin'].search(
                    [('project_id', '=', self.id), ('resource_id', '=', res.id), ('resource_id','not in',[self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id]  ),
                     ('company_id', '=', self.company_id.id)])
                for t_res in task_ressources:
                    budget_prev = round(t_res.rate * self.get_cumul_res_sale_amount()/100,0 ) # t_res.total_amount_prev
                    pu_prev = t_res.amount
                    taux_frais = round(t_res.rate, 2)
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

        cat_ressources = self.env['resource.category'].search([('id','not in',[self.env.ref("btp.btp_resource_cat_fg").id])])
        for c_cat in cat_ressources:
            ressources = self.env['resource.resource'].search([('category_id', '=', c_cat.id), ('id','not in',[self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id]) ])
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
                    if t_res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id:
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
                    if t_res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id and self.env.ref("uom.product_uom_hour").factor != 0:
                        nb_days = som_qte / self.env.ref("uom.product_uom_hour").factor

                ecart = budget_prev - budget_reel
                taux_reel = 0
                if budget_prev != 0:
                    taux_reel = ((ecart) / budget_prev) * 100

                #Test displayline
                if c_cat.id == self.env.ref("btp.btp_resource_cat_fo").id:
                    line_display = 'off'

                #Calcul prix unitaire de vente par moyen des prix
                if som_qte !=0:
                    amount_pu = amount_sale_total/som_qte
                else:
                    amount_pu = 0
                if som_qte != 0:
                    ligne.append({'id': c_cat.id, 'categorie': c_cat.name, 'ressource': res.name,
                                  'qty_prev': round(som_qte,2),
                                  'pu_prev': pu_prev,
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
                                  'line_display':line_display,
                                  })

                total_som_qte += som_qte
                total_budget_prev += budget_prev
                total_budget_reel += budget_reel
                total_ecart += ecart
                total_taux_frais += taux_frais
                total_amount_sale += amount_sale_total

            ligne_total_res.append({'name': 'Total ' + c_cat.name,
                                    'total_som_qte': round(total_som_qte,2),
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
            total_amount_sale = 0
            line_display = "on"

        global_total_debourser = global_total_budget_prev
        global_total_vente_ht = global_total_budget_prev * self.coef_margin

        ligne_total_global.append({'name': 'Total Général',
                                   'global_total_som_qte': round(global_total_som_qte,2),
                                   'global_total_budget_prev': global_total_budget_prev,
                                   'global_total_budget_reel': global_total_budget_reel,
                                   'global_total_ecart': global_total_ecart,
                                   'global_total_amount_sale': global_total_amount_sale,
                                   'global_total_debourser': global_total_debourser,
                                   'global_total_vente_ht': global_total_vente_ht
                                   })
        data.append({'bloc_cat_ressource': bloc_cat_ressource, 'ligne_total_global': ligne_total_global})

        #Update pourcentage des totaux
        for block in data:
            for dd in block['bloc_cat_ressource']:
                for value in dd['ligne_total_res']:
                    pourcent_pr = round((float(value.get('total_amount_sale'))/global_total_debourser)*100, 2)
                    value.update({'pourcent_pr':pourcent_pr})


        self.btp_report_data = self.list_to_data_json(data)

        return data


    #Retourne le suivi budgetaire  d'un projet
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
            ressources = self.env['resource.resource'].search([('category_id','=',c_cat.id), ('id','not in',[self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id])  ])
            for res in ressources:
                task_ressources = self.env['btp.task.resource'].search(
                    [('project_id', '=', self.id),('resource_id','=',res.id), ('company_id', '=', self.company_id.id)])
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
                #Cumul des element d'une ressource
                for t_res in task_ressources:
                    if t_res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id:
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



                #Conversion temps heure en jours
                if self.env.ref("uom.product_uom_hour").factor != 0:
                    nb_days = som_qte / self.env.ref("uom.product_uom_hour").factor

                ecart = budget_prev - budget_reel
                taux_reel = 0
                if budget_prev != 0:
                    taux_reel = ((ecart)/budget_prev)*100

                #Calcul prix unitaire par moyen des prix
                if som_qte != 0:
                    amount_pu_prev = budget_prev/som_qte
                else:
                    amount_pu_prev = 0
                if som_qte != 0:
                    ligne.append({'id':c_cat.id, 'categorie':c_cat.name,'ressource':res.name,
                              'qty_prev': round(som_qte,2),
                              'pu_prev':pu_prev,
                              'budget_prev':budget_prev,
                              'budget_reel':budget_reel,
                              'amount_sale':pu_amount_sale,
                              'amount_sale_total':amount_sale_total,
                              'nb_res':nb_res,
                              'nb_jours':nb_days,
                              'ecart':ecart,
                              'taux_reel':taux_reel,
                              'pourcent_pr':pourcent_pr,
                              'type_ligne':type_ligne,
                              'taux_frais':taux_frais})

                    total_som_qte += som_qte
                    total_budget_prev += budget_prev
                    total_budget_reel += budget_reel
                    total_ecart += ecart
                    total_taux_frais += taux_frais
                    total_amount_sale += amount_sale_total

            ligne_total_res.append({'name':'Total '+ c_cat.name,
                                'total_som_qte':round(total_som_qte,2),
                                'total_budget_prev':total_budget_prev,
                                'total_budget_reel':total_budget_reel,
                                'total_ecart':total_ecart,
                                'total_amount_sale':total_amount_sale,
                                'total_taux_frais':total_taux_frais,
                                'pourcent_pr':0,
                                })

            if total_som_qte != 0:
                bloc_cat_ressource.append({'name_cat':c_cat.name,'ligne':ligne,'ligne_total_res':ligne_total_res})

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

        ligne_total_global.append({'name':'Total Général',
                                   'global_total_som_qte':round(global_total_som_qte,2),
                                'global_total_budget_prev':global_total_budget_prev,
                                'global_total_budget_reel':global_total_budget_reel,
                                'global_total_ecart':global_total_ecart,
                                'global_total_amount_sale':global_total_amount_sale,
                                'global_total_debourser':global_total_debourser,
                                'global_total_vente_ht':global_total_vente_ht
                                })
        data.append({'bloc_cat_ressource':bloc_cat_ressource,'ligne_total_global':ligne_total_global})

        self.btp_report_data = self.list_to_data_json(data)
        return data

    def print_get_budget_monitoring_data(self):
       return self.env.ref('btp.btp_budget_monitoring_report').report_action(self.id)


    def print_sale_sheet(self):
       return self.env.ref('btp.btp_sale_sheet_report').report_action(self.id)



    
    def set_activity_sequence_order(self):
        self.env['project.activity'].update_child_count_all()
        task_activities = self.env['project.activity'].search([('project_id', '=', self.id)],
                                                          order="sequence asc")
        cpt = 1
        for activity in task_activities:
            activity.write({'item':cpt*10}) #'sequence': cpt*10
            cpt += 1
        return cpt

    def get_amount_untaxed_without_coef_eloigment(self):
        total = 0
        # return self.sale_order_id.amount_untaxed
        for line in self.sale_order_id.order_line:
            if line.product_id.id != self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                total += line.price_unit * line.product_uom_qty
        return total

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product

    def add_coefficient_eloignement(self):
        if self.coef_eloigment > 0:
            amount_total = self.get_amount_untaxed_without_coef_eloigment()
            item = self.set_activity_sequence_order() + 1
            test_exist = False
            line_objet = False
            list_tax = []
            list_tax = self.env.ref("btp.prod_c_e").taxes_id.ids
            list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
            for line in self.sale_order_id.order_line:
                if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
                    test_exist = True
                    line_objet = line
                    break
            if test_exist:
                line_objet.write({'name': self.env.ref("btp.prod_c_e").name+str(str(self.coef_eloigment)+"% de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                                                             'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                                                             'product_uom_qty': 1,
                                                             'product_uom': self.env.ref("uom.product_uom_unit").id,
                                                             'price_unit': round(self.coef_eloigment * amount_total / 100, 0),
                                                             'order_id': self.sale_order_id.id, 'item': 1,
                                                                'project_id': self.id,
                                                            'tax_id': [(6, 0, list_tax)]
                                                             })

            else:
                order_line = self.env['sale.order.line'].create(
                    {'name': "COEFFICIENT D'ELOIGNEMENT", 'display_type': 'line_section', 'order_id': self.sale_order_id.id, 'item': item*10,'project_id':self.id})
                order_line = self.env['sale.order.line'].create({'name': self.env.ref("btp.prod_c_e").name+str(str(self.coef_eloigment)+"% de ")+str(self.separateur_millier_with_vide(amount_total, ' ')),
                                                             'product_id': self.get_product_product(self.env.ref("btp.prod_c_e").id).id,
                                                             'product_uom_qty': 1,
                                                             'product_uom': self.env.ref("uom.product_uom_unit").id,
                                                             'price_unit': round(self.coef_eloigment * amount_total / 100, 0),
                                                             'price_total': round(self.coef_eloigment * amount_total / 100, 0),
                                                             'order_id': self.sale_order_id.id, 'item': 1,
                                                                 'project_id': self.id,
                                                                 'tax_id': [(6, 0, list_tax)]
                                                             })


    def generate_sale_order_project(self):
        self.set_activity_sequence_order()
        if not self.sale_order_id: # and len(self.sale_order_id) == 0:
            #Creation du devis dans le cas non deja existant
            sale = self.env['sale.order'].create({'date_order':date.today(),
                                                  'validity_date':self.date_open,
                                                  'state':'draft',
                                                  'partner_id':self.partner_id.id,
                                                  'project_id':self.id,
                                                  'payment_term_id': self.env.ref("btp.account_payment_term_60").id,
                                                  # 'budget_id':self.budget_id.id,
                                                  'analytic_account_id':self.analytic_account_id.id,
                                                  'pricelist_id':self.env.ref('product.list0').id })
            task_activities = self.env['project.activity'].search([('project_id','=',self.id),('parent_id','=',False)], order="item asc")
            for activity in task_activities:
                #Creation section avec la tâche activité
                sale_order_line = self.env['sale.order.line'].create({'name':activity.complete_name.upper(),
                                                 'display_type':'line_section',
                                                 'order_id':sale.id,'item':activity.item,
                                                 'project_id':self.id,'activity_id':activity.id})

                # sale.write({'order_line':[(0, 0,{'name':activity.complete_name.upper(),
                #                                  'display_type':'line_section',
                #                                  'order_id':sale.id,'item':activity.item,
                #                                  'project_id':self.id,'activity_id':activity.id})]})

                task_childs = self.env['project.task'].search([('project_id', '=', self.id), ('activity_id', '=', activity.id)])
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            raise Warning("Veuillez attacher un article a la tâche de base ou a la tâche "+str(task_child.name))
                    list_tax = product.taxes_id.ids
                    list_tax.append(self.env.ref("btp.tax_css_vente_1").id)

                    if task_child.quantity == 0:
                        raise UserError(_("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line':[(0, 0,{'name':task_child.name,
                                                      'product_id': product.id,
                                                      'product_uom_qty':task_child.quantity,
                                                      'product_uom':task_child.uom_id.id,
                                                      'price_unit':round(task_child.sale_amount/task_child.quantity,0),
                                                      'order_id':sale.id,
                                                     'item':task_child.item,
                                                     'project_id':self.id,
                                                     'task_id':task_child.id,
                                                      'tax_id': [(6, 0 ,list_tax)]
                                                      })]
                                })

            #Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search([('project_id', '=', self.id),('activity_id','=',False), ('subtask_count','=',0)])
            if len(task_single) != 0:
                order_line = self.env['sale.order.line'].create(
                    {'name': 'AUTRES', 'display_type': 'line_section', 'order_id': sale.id,
                     'item': self.set_activity_sequence_order()*10, 'project_id': self.id,'activity_id':False})
            for task in task_single:
                product = False
                list_tax = []
                if task.product_id:
                    product = task.product_id
                else:
                    if task.btp_task_id and task.btp_task_id.product_id:
                        product = task.btp_task_id.product_id
                    else:
                        raise Warning("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                list_tax = product.taxes_id.ids
                list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                if task.quantity == 0:
                    raise UserError(
                        _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                sale.write({'order_line':[(0, 0,{'name': task.name,
                                                                 'product_id': product.id,
                                                                 'product_uom_qty': task.quantity,
                                                                 'product_uom': task.uom_id.id,
                                                                 'price_unit': round(task.sale_amount/task.quantity,0),
                                                                 'order_id': sale.id,'item':task.item,
                                                                 'project_id': self.id, 'task_id': task.id,
                                                                 'tax_id': [(6, 0 , list_tax)]
                                                                 })]})


            self.write({'sale_order_id':sale.id})
            self.appeloffre_id.write({'sale_order_id':sale.id})
        else:
            if self.sale_order_id and self.sale_order_id.state in ['draft']: #devis deja creé
                sale = self.env['sale.order'].browse(self.sale_order_id.id)
                test_in = False
                line_id = False
                task_activities = self.env['project.activity'].search([('project_id', '=', self.id)], order="item asc" )
                for activity in task_activities:
                    for line in self.sale_order_id.order_line:
                        if activity.complete_name.upper() == line.name: #Test si activité deja existante
                            test_in = True
                            line_id = line.id
                    if test_in == False:
                        order_line = self.env['sale.order.line'].create({'name': activity.complete_name.upper(), 'display_type': 'line_section', 'order_id': self.sale_order_id.id,'item':activity.item, 'project_id':self.id,'activity_id':activity.id})
                    else:
                        order_line = self.env['sale.order.line'].browse(line_id)
                        order_line.write({'name': activity.complete_name.upper(), 'display_type': 'line_section', 'order_id': self.sale_order_id.id,'item':activity.item,'project_id':self.id})

                    task_childs = self.env['project.task'].search([('project_id', '=', self.id), ('activity_id', '=', activity.id)])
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
                                raise Warning(
                                    "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                        for line in self.sale_order_id.order_line:
                            if product.id == line.product_id.id: # test ligne article deja existante
                                test_in = True
                                line_id = line.id
                        if test_in:
                            list_tax = product.taxes_id.ids
                            list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                            order_line = self.env['sale.order.line'].browse(line_id)

                            if task_child.quantity == 0:
                                raise UserError(_(
                                    "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            order_line.write({'name':task_child.name,
                                              'product_id': product.id,
                                              'product_uom_qty':task_child.quantity,
                                              'product_uom': task_child.uom_id.id,
                                              # 'product_uom': self.env.ref("uom.product_uom_unit").id,
                                              'price_unit': round(task_child.sale_amount/task_child.quantity,0) ,
                                              'order_id':self.sale_order_id.id,'item':task_child.item,
                                                'project_id': self.id, 'task_id': task_child.id,
                                                'tax_id': [(6, 0 , list_tax)]
                                              })
                        else:
                            if task_child.quantity == 0:
                                raise UserError(_(
                                    "La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                            sale.write({'order_line':[(0, 0,{'name': task_child.name,
                                                                             'product_id': product.id,
                                                                             'product_uom_qty': task_child.quantity,
                                                                             'product_uom': task_child.uom_id.id,
                                                                             # 'product_uom': self.env.ref(
                                                                             #     "uom.product_uom_unit").id,
                                                                             'price_unit': round(task_child.sale_amount/task_child.quantity,0),
                                                                             'order_id': self.sale_order_id.id,'item':task_child.item,
                                                                             'project_id': self.id, 'task_id': task_child.id,
                                                                             'tax_id': [(6, 0 , list_tax)]
                                                                             })]})

                        test_in = False

                # Cas des tâches sous aucune activité
                task_single = self.env['project.task'].search([('project_id', '=', self.id), ('activity_id','=',False), ('subtask_count', '=', 0)])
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
                            raise Warning("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                    for line in self.sale_order_id.order_line:
                        if product.id == line.product_id.id:  # test ligne article deja existante
                            test_in = True
                            line_id = line.id
                    if test_in:
                        list_tax = product.taxes_id.ids
                        list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                        order_line = self.env['sale.order.line'].browse(line_id)
                        if task.quantity == 0:
                            raise UserError(
                                _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        order_line.write({'name': task.name,
                                          'product_id': product.id,
                                          'product_uom_qty': task.quantity,
                                          'product_uom': task.uom_id.id,
                                          'price_unit': round(task.sale_amount/task.quantity,0),
                                          'order_id': self.sale_order_id.id,'item':task.item,
                                          'project_id': self.id, 'task_id': task.id,
                                          'tax_id': [(6, 0 , list_tax)]
                                          })
                    else:
                        if task.quantity == 0:
                            raise UserError(
                                _("La Tache " + task.name + " a une quantité égale à zero, veuillez verifier !!"))

                        sale.write({'order_line':[(0, 0,{'name': task.name,
                                                                         'product_id': product.id,
                                                                         'product_uom_qty': task.quantity,
                                                                         'product_uom': task.uom_id.id,
                                                                         'price_unit': round(task.sale_amount/task.quantity,0),
                                                                         'order_id': sale.id,'item':task.item,
                                                                         'project_id': self.id, 'task_id': task.id,
                                                                         'tax_id': [(6, 0 , list_tax)]
                                                                         })]})

                    test_in = False
        self.add_coefficient_eloignement()
        self.sale_order_id.write({'note': self.env.user.company_id.default_note_saleorder})

        return {}

    def init_sale_order_project(self):
        self.set_activity_sequence_order()
        if self.sale_order_id and self.sale_order_id.state in ['draft']:
            sale = self.env['sale.order'].browse(self.sale_order_id.id)
            for line in sale.order_line:
                sale.write({'order_line': [(3,line.id)]})
            task_activities = self.env['project.activity'].search( [('project_id', '=', self.id),('child_count','=',0)], order="item asc") #('parent_id', '=', False)
            for activity in task_activities:
                sale_order_line = self.env['sale.order.line'].create({'name': activity.complete_name.upper(),
                                                                      'display_type': 'line_section',
                                                                      'order_id': sale.id, 'item': activity.item,
                                                                      'project_id': self.id,
                                                                      'activity_id': activity.id})
                # sale.write({'order_line':[(0, 0,
                #                                                 {'name': activity.complete_name.upper(),
                #                                                  'display_type': 'line_section',
                #                                                  'order_id': sale.id,
                #                                                  'item': activity.item,
                #                                                  'project_id': self.id,
                #                                                  'activity_id': activity.id})]})

                task_childs = self.env['project.task'].search([('project_id', '=', self.id), ('activity_id', '=', activity.id)], order="sequence asc")
                for task_child in task_childs:
                    product = False
                    list_tax = []
                    if task_child.product_id:
                        product = task_child.product_id
                    else:
                        if task_child.btp_task_id and task_child.btp_task_id.product_id:
                            product = task_child.btp_task_id.product_id
                        else:
                            raise Warning(
                                "Veuillez attacher un article a la tâche de base ou a la tâche " + str(task_child.name))
                    list_tax = product.taxes_id.ids
                    list_tax.append(self.env.ref("btp.tax_css_vente_1").id)

                    if task_child.quantity == 0:
                        raise UserError(_("La Tache " + task_child.name + " a une quantité égale à zero, veuillez verifier !!"))

                    sale.write({'order_line':[(0, 0,{'name': task_child.name,
                                                                     'product_id': product.id,
                                                                     'product_uom_qty': task_child.quantity,
                                                                     'product_uom': task_child.uom_id.id,
                                                                     'price_unit': round(task_child.sale_amount/task_child.quantity,0),
                                                                     'order_id': sale.id,
                                                                     'item': task_child.item,
                                                                     'project_id': self.id,
                                                                     'task_id': task_child.id,
                                                                     'tax_id': [(6, 0 ,list_tax)]
                                                                     })]})

            # Cas des tâches sous aucune activité
            task_single = self.env['project.task'].search(
                [('project_id', '=', self.id), ('activity_id', '=', False), ('subtask_count', '=', 0)], order="sequence asc")
            if len(task_single) != 0:
                sale.write({'order_line':[(0, 0,
                                                            {'name': 'AUTRES',
                                                             'display_type': 'line_section',
                                                             'order_id': sale.id,
                                                             'item': self.set_activity_sequence_order() * 10,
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
                        raise Warning("Veuillez attacher un article a la tâche de base ou a la tâche " + str(task.name))
                list_tax = product.taxes_id.ids
                list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
                if task.quantity == 0:
                    raise UserError(_("La Tache "+task.name+" a une quantité égale à zero, veuillez verifier !!"))
                sale.write({'order_line':[(0, 0,{'name': task.name,
                                                                 'product_id': product.id,
                                                                 'product_uom_qty': task.quantity,
                                                                 'product_uom': task.uom_id.id,
                                                                 'price_unit': round(task.sale_amount/task.quantity),
                                                                 'order_id': sale.id, 'item': task.item,
                                                                 'project_id': self.id, 'task_id': task.id,
                                                                 'tax_id': [(6, 0, list_tax)]
                                                                 })]})

        else:
            self.env.user.notify_warning(message=_(u"Le devis concerné "+self.sale_order_id.name+" est déjà validé, impossible de modifier!"),
                                         title="INFOS", sticky="red")

        return {}

    def print_sale_order_project(self):
        self.generate_sale_order_project()
        return self.env.ref('btp.btp_sale_report2').report_action(self.sale_order_id.id)

    def generate_decompte_rate(self):
        self.generate_sub_invoice(object="project",liste_activity = [], rate=100)

    def add_coefficient_eloignement_decompte(self,invoice, rate):
        for line in self.sale_order_id.order_line:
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
                                                                        'product_uom_id':line.product_uom.id,
                                                                        'rate': rate,
                                                                        'price_unit': round(
                                                                            rate * line.price_unit / 100),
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
                                    'price_unit': round(
                                        rate * line.sale_line_id.price_unit / 100),
                                    'discount': line.sale_line_id.discount,
                                    'account_id': line.sale_line_id.product_id.categ_id.property_account_income_categ_id.id,
                                    'invoice_line_tax_ids': [
                                        (6, 0, line.sale_line_id.tax_id.ids)],
                                    'item': line.sale_line_id.item,
                                    })

    def generate_sub_invoice(self, object="", liste_activity=[], rate=""):
        if object == "project" :
            if len(self.sale_order_id) == 0:
                self.generate_sale_order_project()
            sale = self.env['sale.order'].browse(self.sale_order_id.id)
            if len(self.account_invoice_id) == 0:
                invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                              'invoice_date':sale.date_order.strftime('%Y-%m-%d'),
                                                              'invoice_date_due':sale.validity_date,
                                                              'type':'out_invoice',
                                                              'currency_id':sale.currency_id.id,
                                                              'invoice_origin':sale.name,
                                                              'project_id': self.id,
                                                              'invoice_payment_term_id': sale.payment_term_id.id,
                                                              'journal_id': self.env['account.move']._get_default_journal().id,
                                                              'company_id': sale.company_id.id,
                                                              })
                self.account_invoice_id = invoice.id
                for line in sale.order_line:
                    if line.display_type != 'line_section':
                        invoice.write({'invoice_line_ids':[(0, 0, {'product_id': line.product_id.id,
                                                                                'name': line.name,
                                                                                'quantity': line.product_uom_qty,
                                                                                'product_uom_id':line.product_uom.id,
                                                                                'rate':rate,
                                                                                'price_unit': round(rate * line.price_unit/100, 0),
                                                                                'discount': line.discount,
                                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                'move_id': invoice.id,
                                                                                'sale_line_id':line.id,
                                                                                'tax_ids': [(6,0,line.tax_id.ids)],
                                                                                'item':line.item,
                                                                                })]})
                    else:
                        invoice.write({'invoice_line_ids':[(0, 0, {'name': line.name,
                                                                                'display_type': 'line_section',
                                                                                'move_id': invoice.id,
                                                                                'sale_line_id': line.id,
                                                                                'item': line.item,
                                                                                }
                                                            )]})
                invoice._recompute_tax_lines()
                invoice.write({'rate_decompte_advance': rate})
            else:
                #Facture deja creer non encore payé
                if self.account_invoice_id.state in ['draft','open']:
                    invoice = self.env['account.move'].browse(self.account_invoice_id.id)
                    for line in sale.order_line:
                        for line_invoice in invoice.invoice_line_ids:
                            if line.id == line_invoice.sale_line_id.id:
                                if line.display_type != 'line_section':
                                    line_invoice.write({'product_id': line.product_id.id,
                                                        'name': line.name,
                                                        'quantity': line.product_uom_qty,
                                                        'product_uom_id': line.product_uom.id,
                                                        'rate':rate,
                                                        'price_unit': round(rate * line.price_unit/100),
                                                        'discount': line.discount,
                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'tax_ids': [(6,0,line.tax_id.ids)],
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
                self.env.user.notify_info(message=_(u"Facture globale généré avec succès !"),
                                          title="INFOS", sticky="red")
            for task in self.task_ids:
                task.write({'rate_decompte_advance': rate})
                # task.write({'rate_decompte_advance': task.rate_decompte_advance + rate})
        if object == "activity":

            if len(self.sale_order_id) == 0:
                self.generate_sale_order_project() #generer devis si non générer
            sale = self.env['sale.order'].browse(self.sale_order_id.id)

            invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                          'invoice_date':sale.date_order.strftime('%Y-%m-%d'),
                                                          'invoice_date_due':sale.validity_date,
                                                          'currency_id':sale.currency_id.id,
                                                          'invoice_origin':sale.name,
                                                           'type':'out_invoice',
                                                          'project_id': self.id,
                                                          'invoice_payment_term_id': sale.payment_term_id.id,
                                                          'journal_id': self.env['account.move']._get_default_journal().id,
                                                           'company_id': sale.company_id.id,
                                                           })
            # self.account_invoice_id = invoice.id
            task_activity = False
            for activity in liste_activity:
                task_activity = activity
                for line in sale.order_line:
                    if line.name == activity.complete_name.upper():
                        invoice.write({'invoice_line_ids':[(0, 0, {'name': line.name,
                                                                                'display_type': 'line_section',
                                                                                'move_id': invoice.id,
                                                                                'sale_line_id': line.id,
                                                                                'item': line.item,
                                                                                })]})
                        break
                task_childs = self.env['project.task'].search([('activity_id','=',activity.id)])#Taches filles de l'activité
                for task in task_childs:
                    product = False
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id:
                            product = task.btp_task_id.product_id
                    for line in sale.order_line:
                        if product.id == line.product_id.id :
                            if line.display_type != 'line_section':
                                invoice.write({'invoice_line_ids':[(0, 0, {'product_id': line.product_id.id,
                                                                                        'name': line.name,
                                                                                        'quantity': line.product_uom_qty,
                                                                                        'product_uom_id': line.product_uom.id,
                                                                                        'rate':rate,
                                                                                        'price_unit': round(rate * line.price_unit/100, 0),
                                                                                        'discount': line.discount,
                                                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                        'move_id': invoice.id,
                                                                                        'tax_ids': [(6,0,line.tax_id.ids)],
                                                                                        'sale_line_id':line.id,
                                                                                        'item': line.item,
                                                                                        })]})
                                # _logger.info("Name..."+str(line.name)+"..Qty.."+str(line.product_uom_qty)+"...rate.."+str(rate)+"...PU.."+str(round(rate * line.price_unit/100, 0)))

                activity.account_invoice_id = invoice.id
            invoice.write({'activity_decompte_id':task_activity.id,'decompte_number': task_activity.get_decompte_invoice_number()})
            invoice._recompute_tax_lines()
            invoice.write({'rate_decompte_advance': rate})
            # self.add_coefficient_eloignement_decompte(invoice, rate)
            self.env.user.notify_info(message=_(u"Décompte des activités généré avec succès !"),
                                      title="INFOS", sticky="red")

        return {}


    def action_get_decompte_view(self):
        decompte_action = self.env.ref('btp.decompte_invoice_action')
        action = decompte_action.read()[0]
        action['context'] = {'default_project_id': self.id}
        action['domain'] = str([('project_id', '=', self.id)])
        return action


    def generate_decompte_qty(self):
        self.generate_decompte_invoice(object="project",liste_activity = [], rate=100)


    def generate_decompte_invoice(self, object="", liste_activity=[], rate=""):
        decompte = None
        if object == "project" :
            decomptes = self.env['decompte.invoice'].search([('project_id','=',self.id),('state','in',['draft'])])
            if len(self.sale_order_id) == 0:
                self.generate_sale_order_project()
            sale = self.env['sale.order'].browse(self.sale_order_id.id)
            if len(decomptes) == 0:
                decompte = self.env['decompte.invoice'].create({'partner_id': sale.partner_id.id,
                                                              'date_decompte':sale.date_order.strftime('%Y-%m-%d'),
                                                              'currency_id':sale.currency_id.id,
                                                              'origin':sale.name,
                                                               'sale_order_id': sale.id,
                                                              'project_id': self.id,
                                                               'journal_id': self.env['account.move']._get_default_journal().id,
                                                                'company_id': sale.company_id.id,
                                                              'account_id': sale.partner_invoice_id.property_account_receivable_id.id})
                for line in sale.order_line:
                    if line.display_type != 'line_section':
                        invoice_line = self.env['decompte.invoice.line'].create({'product_id': line.product_id.id,
                                                                                'name': line.name,
                                                                                'quantity': line.product_uom_qty,
                                                                                'uom_id':line.product_uom.id,
                                                                                'price_unit': line.price_unit,
                                                                                'discount': line.discount,
                                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                'decompte_id': decompte.id,
                                                                                'sale_line_id':line.id,
                                                                                 'project_id':self.id,
                                                                                 'task_id':line.task_id.id,
                                                                                'item':line.item,
                                                                                }) #'decompte_invoice_line_tax_ids': [(6,0,line.tax_id.ids)],
                        invoice_line.compute_qty_advance()
                    else:
                        invoice_line = self.env['decompte.invoice.line'].create({'name': line.name,
                                                                                'display_type': 'line_section',
                                                                                'decompte_id': decompte.id,
                                                                                'sale_line_id': line.id,
                                                                                'item': line.item,
                                                                                 'project_id': self.id,
                                                                                 'activity_id':(line.activity_id.id or False),
                                                                                })
                        # _logger.info("TTTTTTTTTTTT..."+str(line.name))
                decompte._compute_amount()

        if object == "activity":

            if len(self.sale_order_id) == 0:
                self.generate_sale_order_project() #generer devis si non générer
            sale = self.env['sale.order'].browse(self.sale_order_id.id)

            decompte = self.env['decompte.invoice'].create({'partner_id': sale.partner_id.id,
                                                          'date_invoice':sale.date_order.strftime('%Y-%m-%d'),
                                                          'date_due':sale.validity_date,
                                                          'type':'out_invoice',
                                                          'currency_id':sale.currency_id.id,
                                                          'origin':sale.name,
                                                            'sale_order_id':sale.id,
                                                          'project_id': self.id,
                                                               'journal_id': self.env['account.move']._get_default_journal().id,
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
                                                                                 'activity_id': (line.activity_id.id or False),
                                                                                })
                        break
                task_childs = self.env['project.task'].search([('activity_id','=',activity.id)])#Taches filles de l'activité
                for task in task_childs:
                    product = False
                    if task.product_id:
                        product = task.product_id
                    else:
                        if task.btp_task_id:
                            product = task.btp_task_id.product_id
                    for line in sale.order_line:
                        if product.id == line.product_id.id :
                            if line.display_type != 'line_section':
                                invoice_line = self.env['decompte.invoice.line'].create({'product_id': line.product_id.id,
                                                                                'name': line.name,
                                                                                'quantity': line.product_uom_qty,
                                                                                'uom_id':line.product_uom.id,
                                                                                'price_unit': line.price_unit,
                                                                                'discount': line.discount,
                                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                'decompte_id': decompte.id,
                                                                                'sale_line_id':line.id,
                                                                                 'project_id':self.id,
                                                                                 'task_id':line.task_id.id,
                                                                                'item':line.item,
                                                                                }) #'decompte_invoice_line_tax_ids': [(6,0,line.tax_id.ids)],



                # activity.account_invoice_id = invoice.id
            decompte._compute_amount()
            self.env.user.notify_info(message=_(u"Décompte des activités généré avec succès !"),
                                      title="INFOS", sticky="red")

        action_vals = {
            'name': _('Décompte'),
            'domain': [('project_id', '=', self.id)],
            'res_model': 'decompte.invoice',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if decompte and len(decompte) == 1: #('id', 'in', decompte.ids),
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
        return chn

    # Convertir un entier en chaine
    def intToString(self, nb):
        return integerToWord.printer(int(abs(nb)))


    def print_soumission_dao(self):
        for rec in self:
            if rec.sale_order_id and rec.appeloffre_id and rec.appeloffre_id.config_dao_id:
                return self.env.ref('btp.btp_soumission_dao').report_action(self.id)
            else:
                if not rec.sale_order_id:
                    raise Warning(_("Veuillez générer un devis pour votre projet"))
                if not rec.appeloffre_id:
                    raise Warning(_("Désolé, Votre projet n'est pas issue d'un processus d'appel d'offre "))
                if not rec.appeloffre_id.config_dao_id:
                    raise Warning(_("Désolé, Le DAO de ce projet n'a aucune configuration, veuillez definir une configuration pour votre DAO "))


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

