# -*- coding: utf-8 -*-

'''
Created on 20 Nov. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import uuid
import json
import logging
_logger = logging.getLogger(__name__)

class ProjectMonotoringHistorised(models.Model):
    """

    """

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspended', "Suspendu"),
        ('blocked', "Bloqué"),
        ('stop', "Arreté"),
        ('close', "Fermé"),
        ('finished', "Terminé"),
    ]

    _name = "project.monotoring.historised"
    _description = "Project Historique Monotoring"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']


    @api.model
    def create(self, vals_list):
        res = super(ProjectMonotoringHistorised, self).create(vals_list)
        res.project_monotoring_id.write(
            {'initial_amount_market':res.initial_amount_market,
             'color': res.color,
             'state': res.state,
             'cumul_res_sale_amount': res.cumul_res_sale_amount,
             'previsional_duration': res.previsional_duration,
             'real_duration': res.real_duration,
             'rate_decompte_advance': res.rate_decompte_advance,
             'amount_decompte_total': res.amount_decompte_total,
             'amount_decompte_advance': res.amount_decompte_advance,
             'amount_decompte_advance_submit': res.amount_decompte_advance_submit,
             'amount_decompte_advance_payed': res.amount_decompte_advance_payed,
             'date_last_payment_decompte': res.date_last_payment_decompte,
             'reason_blocking': res.reason_blocking,
             'cumul_res_sale_amount': res.cumul_res_sale_amount,
             'cumult_time_project': res.cumult_time_project,
             'effective_hours': res.effective_hours,
             'effective_hours_percent': res.effective_hours_percent,
             'rate_decompte_rest': res.rate_decompte_rest,
             }
        )
        if res.real_duration > res.previsional_duration:
            res.project_monotoring_id.write({'color':3})
        return res


    project_monotoring_id = fields.Many2one("project.project.monotoring", ondelete='cascade', string=_("Projet"), help="")
    name = fields.Char(string=_("Suivi Projet"), help="")
    partner_id = fields.Many2one('res.partner', string=_('Maitre d’ouvrage (MOA)'), auto_join=True,
                                 track_visibility='onchange')
    partner_locator_id = fields.Many2one("res.partner", string=_("partenaire localisation"))

    id_project = fields.Char(string=_("Id Projet"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_code = fields.Char(string=_("Code Project"), help="")
    project_token_identify = fields.Char(string=_("token identify project"),
                                         help="Indique l'identification unique du projet coté MOA monotoring")
    date_synchronization = fields.Date(string=_("Date synchronisation"), track_visibility='onchange',help="")
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    color = fields.Integer(string=_("Code Couleur"), default=3)
    active = fields.Boolean(string=_("Active"), default=True, help="")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")
    date_close = fields.Date(string=_("Date Fin réelle"), help="")
    previsional_duration = fields.Float(string=_("Durée prévue"))
    real_duration = fields.Float(string=_("Durée réelle"))
    description = fields.Text(string=_("Description"), translate=True)
    state = fields.Selection(STATES, string=_("Etat"), default="draft", readonly=True, copy=False,
                             track_visibility="onchange", help="")
    project_nature_id = fields.Many2one("project.nature", string=_("Nature Projet"), help="")
    project_programme_id = fields.Many2one("project.programme", string=_("Programme Projet"), help="")
    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), default=0, help="")
    effective_hours = fields.Float(string=_("Durée réalisé"), help="")
    cumult_time_project = fields.Float(string=_("Durée prévu (heure)"), help="")

    effective_hours_percent = fields.Float(string=_("Avancement travaux"),
                                           store=True, track_visibility="onchange", help="")
    is_favorite = fields.Boolean(string='Show Project on dashboard',
                                 help="Whether this project should be displayed on the dashboard or not")
    project_token_identifiy = fields.Char(string=_("token identify project"),
                                          help="Indique l'identification unique du projet coté MOA monotoring")
    btp_site_construction_number = fields.Char(string=_("Numéro Chantier"), help="Indique le numéro de chantier")
    project_type = fields.Selection([('particular', 'Particulier'),
                                     ('administration', 'Administration')], string=_("Type projet"), help="")
    financial_type = fields.Selection([('particular', 'Particulier'),
                                       ('country_budget', "Budget de l'Etat"),
                                       ('funder', "Bailleur de fonds")], string=_("Type de Financement"), help="")
    object = fields.Text(string=_("Objet"), help="")
    reason_blocking = fields.Text(string=_("Raison blocage"), help="")
    date_blocking = fields.Date(string=_("Date Blockage"), help="Indique la date de blockage")
    funder_partner_id = fields.Many2one("res.partner", string=_("Bailleur de fonds"), help="")
    ministry_tutel_id = fields.Many2one("res.partner", string=_("Ministère de tutel"), help="")
    cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente "),track_visibility='onchange', help="Coût vente projet sans la marge")

    # Partner project
    architect_id = fields.Many2one("res.partner", string=_("Architecte"),
                                   help="Indique le partenaire architecte du projet")
    office_studies_id = fields.Many2one("res.partner", string=_("Bureau Etude "),
                                        help="Indique le partenaire bureau d'étude du projet")
    office_control_id = fields.Many2one("res.partner", string=_("Bureau de contrôle "),
                                        help="Indique le partenaire bureau de contrôle du projet")
    master_of_work_id = fields.Many2one("res.partner", string=_("Maitre d’ouvrage (MOA) "),
                                        help="Indique le partenaire Maitre d’ouvrage  du projet")
    # compute="_compute_master_of_work_id", store=True,
    project_manager_id = fields.Many2one("res.partner", string=_("Maitre d'oeuvre"), help="")

    # Caution soumission
    soumission_deposit = fields.Float(string=_("Caution de soumission"), help="")
    soumission_deposit_rate = fields.Float(string=_("Taux Caution de soumission"), compute="_compute_caution_rate",
                                           store=True, help="")
    soumission_deposit_start_date = fields.Date(string=_("Date début caution soumission"))
    soumission_deposit_end_date = fields.Date(string=_("Date fin caution soumission"))
    soumission_deposit_duration = fields.Date(string=_("Durée caution soumission"))

    # Caution avance demarrage
    advance_deposit = fields.Float(string=_("Avance Caution démarrage"), help="")
    advance_deposit_rate = fields.Float(string=_("Taux Avance Caution démarrage"), compute="_compute_caution_rate",store=True, help="")
    advance_deposit_start_date = fields.Date(string=_("Date début avance caution"))
    advance_deposit_end_date = fields.Date(string=_("Date fin avance caution"))
    advance_deposit_duration = fields.Date(string=_("Durée avance caution"))

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"), compute="_compute_caution_rate", store=True, help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_start_date = fields.Date(string=_("Date début caution garantie"), help="")
    guarantee_deposit_end_date = fields.Date(string=_("Date fin caution garantie"), help="")
    guarantee_deposit_duration = fields.Date(string=_("Durée caution garantie"), help="")
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,default=lambda self: self.env.user.company_id.currency_id)

    # DAO
    date_cmd = fields.Date(string=_("Date Commande"), help="Indique la date de commande ou du DAO")
    market_number = fields.Char(string=_("N° Marché"), help="")
    sale_order_number = fields.Char(string=_("N° Devis"), help="")
    dao_number = fields.Char(string=_("N° Appel d'offre"), help="")

    initial_amount_market = fields.Float(string=_("Montant  Marché intial"))
    avenant_amount_market = fields.Float(string=_("Montant  des avenants"))

    # Decompte
    amount_decompte_advance = fields.Float(string=_("Cumul  Avancement décompte"))
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Cumul  décompte payé"))
    date_last_payment_decompte = fields.Date(string=_("Date dernier règlement décompte"))


    # Geolocalisation
    country_id = fields.Many2one("res.country", string=_("Pays"),default=lambda self: self.env.user.company_id.country_id)
    city = fields.Char(string=_("Ville"), default=lambda self: self.env.user.company_id.city, help="Indique la ville ou se situe le chantier")
    region = fields.Char(string=_("Province/Région"), default=lambda self: self.env.user.company_id.x_region, help="Indique la région ou se situe le chantier")
    departement = fields.Char(string=_("Département"), default=lambda self: self.env.user.company_id.x_departement,help="Indique le departement ou se situe le chantier")
    place_of_execution = fields.Char(string=_("Lieu dit "), help="le lieu du quartier se situe le chantier")
    latitude = fields.Float(string=_("Latitude"), digits=(16, 5), help="Indique la latitude du lieu")
    longitude = fields.Float(string=_("Longitude"), digits=(16, 5), help="Indique la longitude du lieu")
    date_localization = fields.Date(string='Geolocation Date')

    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, track_visibility="onchange",help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100, help="")  # compute="_compute_rate_decompte_rest", store=True,

    # group de visibilité
    project_monot_group_id = fields.Many2one("group.category.visibly", copy=True, string=_("Groupe d'accès"))  # default=_default_project_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True, default=lambda self: self.env.user.company_id)
    sequence = fields.Char(string=_("Séquence"), default=10, help="")

    # rating fields
    activities_ids = fields.One2many('project.activity.monotoring', inverse_name="project_monotoring_id",string=_("Activités"), help="")
    activity_number = fields.Integer(string=_("Nb Activité"), compute="_compute_activity_count", store=True)

    def compute_project_is_stop(self):
        totol_effective = 0
        test = 0
        test_in = False
        monot_historique = self.env['project.monotoring.periodic.historised'].search([('project_monotoring_id','=',self.project_monotoring_id.id)], order="id desc", limit=10)
        for m in monot_historique:
            test += m.effective_hours
            test_in = True
        if test == 0 and test_in:
            self.project_monotoring_id.write({'state': 'stop', 'color': 1})


class ActivityMonotoringHistorised(models.Model):
    """

    """
    _name = "project.activity.historised"
    _description = "Activity Historique Monotoring"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    STATES = [
            ('draft', "Brouillon"),
            ('open', "Encours"),
            ('suspend', "Suspendu"),
            ('close', "Terminé"),
        ]

    name = fields.Char(string=_("Activité"), required=True, help="")
    partner_id = fields.Many2one('res.partner', string=_('Maitre d’ouvre (MOE)'), track_visibility='onchange')
    project_monotoring_id = fields.Many2one("project.project.monotoring", ondelete='cascade', string=_("Projet"), help="")
    activity_monotoring_id = fields.Many2one("project.activity.monotoring", ondelete='cascade', string=_("Activité"), help="")
    id_project = fields.Char(string=_("Id Projet"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_code = fields.Char(string=_("Code Project"), help="")
    project_manager_id = fields.Many2one("res.partner", string=_("Maitre d'oeuvre"), help="")
    date_synchronization = fields.Date(string=_("Date"), track_visibility='onchange', help="")
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    activity_token_identify = fields.Char(string=_("token identify activity"), help="Indique l'identification unique du projet coté MOA monotoring")
    state = fields.Selection(STATES, string=_("Etat"), default="draft", copy=False, track_visibility="onchange", help="")
    description = fields.Html(string=_("Description"), help="")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_close = fields.Date(string=_("Date Fin"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")

    amount_decompte_advance = fields.Float(string=_("Cumul  Avancement décompte"))
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Cumul  décompte payé"))
    date_last_payment_decompte = fields.Date(string=_("Date dernier règlement décompte"))
    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), default=0, help="")

    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, track_visibility="onchange",help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100, help="")  # compute="_compute_rate_decompte_rest", store=True,
    task_planned_hours = fields.Float(string=_("Heures planifiées"), help="Indique le cumul de temps des tâches")
    task_planned_days = fields.Float(string=_("Jours planifiés"), help="Indique le cumul de temps des tâches")
    effective_hours = fields.Float(string=_("Temps effectif"), help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"), track_visibility="onchange", help="")
    duration = fields.Float(string=_("Durée "), help="Indique la durée de la tâche en terme de jour normal")

    provisional_total_amount = fields.Float(string=_("Coût Prévisionnel"))
    is_control_validated = fields.Boolean(string=_("Validation Bureau contrôle"), track_visibility="onchange", default=False, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True, default=lambda self: self.env.user.company_id)
    sequence = fields.Char(string=_("Séquence"), default=10, help="")
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)



class ProjectMonotoringPeriodiqueHistorised(models.Model):
    """

    """

    _name = "project.monotoring.periodic.historised"
    _description = "Hostorique Periodique Projet"



    project_monotoring_id = fields.Many2one("project.project.monotoring", ondelete='cascade', string=_("Projet"),help="")
    # activity_name = fields.Char(string=_("Activité"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_token_identify = fields.Char(string=_("token identify project"),help="Indique l'identification unique du projet coté MOA monotoring")
    planned_hours = fields.Float(string=_("Durée prévu"), help="")
    effective_hours = fields.Float(string=_("Durée réalisée"), help="")
    effective_hours_percent = fields.Float(string=_("Pourcentage durée"), help="")
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Décompte encaissé"))
    amount_decompte_advance_percent = fields.Float(string=_("Pourcentage Décompte encaissé"))

    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,default=lambda self: self.env.user.company_id.currency_id)


    def compute_project_is_stop(self):
        totol_effective = 0
        test = 0
        monot_historique = self.env['project.monotoring.periodic.historised'].search([('project_monotoring_id','=',self.project_monotoring_id.id)], order="id desc", limit=10)
        for m in monot_historique:
            test += m.effective_hours
        if test == 0:
            self.project_monotoring_id.write({'state': 'stop', 'color': 1})


class ActivityMonotoringPeriodiqueHistorised(models.Model):
    """

    """

    _name = "activity.monotoring.periodic.historised"
    _description = "Hostorique Periodique Activité"

    project_monotoring_id = fields.Many2one("project.project.monotoring", ondelete='cascade', string=_("Projet"), help="")
    activity_monotoring_id = fields.Many2one("project.activity.monotoring", ondelete='cascade', string=_("Activité"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_token_identify = fields.Char(string=_("token identify project"), help="Indique l'identification unique du projet coté MOA monotoring")
    planned_hours = fields.Float(string=_("Durée prévu"), help="")
    effective_hours = fields.Float(string=_("Durée réalisée"), help="")
    effective_hours_percent = fields.Float(string=_("Pourcentage durée"), help="")
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Décompte encaissé"))
    amount_decompte_advance_percent = fields.Float(string=_("Pourcentage Décompte encaissé"))

    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True, default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True, default=lambda self: self.env.user.company_id.currency_id)

    def compute_project_is_stop(self):
        totol_effective = 0
        test = 0
        monot_historique = self.env['activity.monotoring.periodic.historised'].search([('project_monotoring_id', '=', self.project_monotoring_id.id)], order="id desc", limit=10)
        for m in monot_historique:
            test += m.effective_hours
        if test == 0:
            self.project_monotoring_id.write({'state': 'stop', 'color': 1})
