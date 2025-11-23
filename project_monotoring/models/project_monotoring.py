# -*- coding: utf-8 -*-

'''
Created on 20 Nov. 2019

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import uuid
import json
import logging
_logger = logging.getLogger(__name__)

class MonotoringProject(models.Model):
    """

    """
    # _inherit = "project.project"
    _name = "project.project.monotoring"
    _description = "Project Monotoring"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspended', "Suspendu"),
        ('blocked', "Bloqué"),
        ('stop', "Arreté"),
        ('close', "Fermé"),
        ('finished', "Terminé"),
    ]


    name = fields.Char(string=_("Nom"), index=True, required=True, track_visibility='onchange')
    partner_id = fields.Many2one('res.partner', string=_('Maitre d’ouvrage (MOA)'), auto_join=True, track_visibility='onchange')
    responsible_id = fields.Many2one("res.users", string=_("Responsable"), help="")

    #Project Attribut / Project token synchronize
    id_project = fields.Char(string=_("Id Projet"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_code = fields.Char(string=_("Code Project"), help="")
    project_token_identify = fields.Char(string=_("token identify project"), help="Indique l'identification unique du projet coté MOA monotoring")
    date_synchronization = fields.Date(string=_("Date synchronisation"), track_visibility='onchange', help="")
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), track_visibility='onchange', help="")
    color = fields.Integer(string=_("Code Couleur"), default=3)
    active = fields.Boolean(string=_("Active"), default=True, help="")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_open_chn = fields.Char(string=_("Date Ouverture"), compute="_compute_amount_chn", store=True,help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")
    date_previsional_close_chn = fields.Char(string=_("Date Fin Provisoire"), compute="_compute_amount_chn", store=True, help="")
    date_close = fields.Date(string=_("Date Fin réelle"), help="")
    previsional_duration = fields.Float(string=_("Durée prévue"))
    previsional_duration_chn = fields.Char(string=_("Durée prévue"), compute="_compute_amount_chn", store=True,default=0)

    real_duration = fields.Float(string=_("Durée réelle"))
    description = fields.Text(string=_("Description"), translate=True)
    state = fields.Selection(STATES, string=_("Etat"), default="draft", readonly=True, copy=False,
                             track_visibility="onchange", help="")
    reason_blocking = fields.Text(string=_("Raison blocage"), help="")
    date_blocking = fields.Date(string=_("Date Blockage"), help="Indique la date de blockage")
    project_nature_id = fields.Many2one("project.nature", string=_("Nature Projet"), help="")
    project_programme_id = fields.Many2one("project.programme", string=_("Programme Projet"), help="")
    amount_decompte_total = fields.Float(string=_("Montant Décompte total "),  default=0, help="")
    amount_decompte_total_chn = fields.Char(string=_("Montant Décompte total "),  compute="_compute_amount_chn", store=True,  default=0, help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"),
                                           store=True, track_visibility="onchange", help="")
    effective_hours_percent_chn = fields.Char(string=_("Avancement travaux"), compute="_compute_amount_chn",
                                               store=True, track_visibility="onchange", help="")

    effective_hours = fields.Float(string=_("Durée réalisée"), help="")
    cumult_time_project = fields.Float(string=_("Durée prévu (heure)"), help="")

    is_favorite = fields.Boolean(string='Show Project on dashboard',
                                 help="Whether this project should be displayed on the dashboard or not")
    project_token_identifiy = fields.Char(string=_("token identify project"),
                                          help="Indique l'identification unique du projet coté MOA monotoring")
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")

    btp_site_construction_number = fields.Char(string=_("Numéro Chantier"), help="Indique le numéro de chantier")
    project_type = fields.Selection([('particular', 'Particulier'),
                                     ('administration', 'Administration')], string=_("Type projet"), help="")
    financial_type = fields.Selection([('particular', 'Particulier'),
                                       ('country_budget', "Budget de l'Etat"),
                                       ('funder', "Bailleur de fonds")], string=_("Type de Financement"), help="")
    funder_partner_id = fields.Many2one("res.partner", string=_("Bailleur de fonds"), help="")
    ministry_tutel_id = fields.Many2one("res.partner", string=_("Ministère de tutel"), help="")
    object = fields.Text(string=_("Objet"), help="")
    cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente "), default=0, track_visibility='onchange', help="Coût vente projet sans la marge")
    cumul_res_sale_amount_chn = fields.Char(string=_("Total Prix de vente "), compute="_compute_amount_chn", store=True, track_visibility='onchange', help="Coût vente projet sans la marge")

    #DAO
    date_cmd = fields.Date(string=_("Date Commande"), help="Indique la date de commande ou du DAO")
    market_number = fields.Char(string=_("N° Marché"), help="")
    sale_order_number = fields.Char(string=_("N° Devis"), help="")
    dao_number = fields.Char(string=_("N° Appel d'offre"), help="")

    initial_amount_market = fields.Float(string=_("Montant  Marché intial"), default=0)
    initial_amount_market_chn = fields.Char(string=_("Montant  Marché intial"),compute="_compute_amount_chn", store=True, help="")
    avenant_amount_market = fields.Float(string=_("Montant  des avenants"))

    #Decompte
    amount_decompte_advance = fields.Float(string=_("Cumul  Avancement décompte"))
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Cumul  décompte payé"))
    date_last_payment_decompte = fields.Date(string=_("Date dernier règlement décompte"))
    date_last_payment_decompte_chn = fields.Char(string=_("Date dernier règlement décompte"), compute="_compute_amount_chn", store=True, help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, track_visibility="onchange",
                                         help="")
    rate_decompte_advance_chn = fields.Char(string=_("Taux decompte avancé "), compute="_compute_amount_chn", store=True, default=0, track_visibility="onchange",
                                         help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100,
                                      help="")  # compute="_compute_rate_decompte_rest", store=True,

    # Partner project
    architect_id = fields.Many2one("res.partner", string=_("Architecte"),help="Indique le partenaire architecte du projet")
    office_studies_id = fields.Many2one("res.partner", string=_("Bureau Etude "), help="Indique le partenaire bureau d'étude du projet")
    office_control_id = fields.Many2one("res.partner", string=_("Bureau de contrôle "),help="Indique le partenaire bureau de contrôle du projet")
    master_of_work_id = fields.Many2one("res.partner", string=_("Maitre d’ouvrage (MOA) "),   help="Indique le partenaire Maitre d’ouvrage  du projet")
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
    advance_deposit_rate = fields.Float(string=_("Taux Avance Caution démarrage"), compute="_compute_caution_rate",
                                        store=True, help="")
    advance_deposit_start_date = fields.Date(string=_("Date début avance caution"))
    advance_deposit_end_date = fields.Date(string=_("Date fin avance caution"))
    advance_deposit_duration = fields.Date(string=_("Durée avance caution"))

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"), compute="_compute_caution_rate",
                                          store=True, help="Represente 5 à 10% du montant de marché")
    guarantee_deposit_start_date = fields.Date(string=_("Date début caution garantie"), help="")
    guarantee_deposit_end_date = fields.Date(string=_("Date fin caution garantie"), help="")
    guarantee_deposit_duration = fields.Date(string=_("Durée caution garantie"), help="")
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)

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
    # place_of_site = fields.Char(string=_("Lieu dit "), help="le lieu du quartier se situe le chantier")
    latitude = fields.Float(string=_("Latitude"), digits=(16, 5), help="Indique la latitude du lieu")
    longitude = fields.Float(string=_("Longitude"), digits=(16, 5), help="Indique la longitude du lieu")
    date_localization = fields.Date(string='Geolocation Date')


    # group de visibilité
    project_monot_group_id = fields.Many2one("group.category.visibly", copy=True,  string=_("Groupe d'accès"))  # default=_default_project_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True, default=lambda self: self.env.user.company_id)
    sequence = fields.Char(string=_("Séquence"), default=10, help="")


    activities_ids = fields.One2many('project.activity.monotoring', inverse_name="project_monotoring_id",
                                   string=_("Activités"), help="")
    activity_number = fields.Integer(string=_("Nb Activité"), compute="_compute_activity_count", store=True)
    project_monotoring_historized_ids = fields.Many2one("project.monotoring.historised", inverse_name="project_monotoring_id", string=_("Historique") )
    chn_separator = fields.Char(string=_("---------------------------"), default="-----")

    consommed_duration_chn = fields.Char(string=_("Durée consommé"), compute="_compute_consommed_duration", store=True, help="")
    responsible_phone_chn = fields.Char(string=_("Téléphone Responsable"), compute="_compute_amount_chn", store=True, help="")
    rate_amount_decompte_total_chn = fields.Char(string=_("déja payé"), compute="_compute_amount_chn", store=True, help="")
    state_chn = fields.Char(string=_("déja payé"), compute="_compute_amount_chn", store=True, help="")
    write_date_chn = fields.Char(string=_("Mise à jour"), compute="_compute_amount_chn", store=True,help="")

    _sql_constraints = [
        ('var_project_monot_token_uniq',
         'UNIQUE (project_token_identify)',
         "Synchronisation projet déjà existante ! ")]


    @api.depends("activities_ids")
    def _compute_activity_count(self):
        for rec in self:
            rec.activity_number = len(rec.activities_ids)

    def geo_localize(self):
        # We need country names in English below
        apikey = self.env['ir.config_parameter'].sudo().get_param('google.api_key_geocode')
        self.with_context(lang='en_US') #apikey,
        result = self.project_manager_id._geo_localize(
                                           self.place_of_execution,
                                           "",
                                           self.city,
                                           self.country_id.name,
                                           self.country_id.name)
        if result:
            self.write({
                'latitude': result[0],
                'longitude': result[1],
                'date_localization': date.today()
            })

            if self.partner_locator_id:
                self.partner_locator_id.write({'partner_latitude':result[0],
                                               'partner_longitude':result[1]})
            else:
                partner = self.env['res.partner'].create({'name':self.name,
                                                          'city':self.city,
                                                          'street': self.place_of_execution,
                                                          'country_id':self.country_id.id,
                                                          'parent_id':self.partner_id.id,
                                                          'type':'other',
                                                          })
                self.write({'partner_locator_id':partner.id})
        return True

    @api.depends("project_monot_group_id")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.project_monot_group_id.group_doc_ids.ids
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


    @api.depends("name")
    def _compute_master_of_work_id(self):
        for rec in self:
            rec.master_of_work_id = self.env.user.company_id.partner_id.id


    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)


    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name, 'default_document_nature': self.project_group_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action


    def action_get_activity_tree_view(self):
        btp_activity_action = self.env.ref('project_monotoring.project_activity_monotoring_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.id, 'search_default_state': 1,
                             'date_open': self.date_open, 'date_close': self.date_previsional_close}
        action['domain'] = str([('project_monotoring_id', '=', self.id)])
        return action


    def action_get_project_historique_tree_view(self):
        historik_action = self.env.ref('project_monotoring.project_monotoring_historised_action')
        action = historik_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.id}
        action['domain'] = str([('project_monotoring_id', '=', self.id)])
        return action


    def action_project_periodic_historique_tree_view(self):
        historik_action = self.env.ref('project_monotoring.monotoring_periodic_historised_action')
        action = historik_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.id}
        action['domain'] = str([('project_monotoring_id', '=', self.id)])
        return action


    def action_activity_periodic_historique_tree_view(self):
        historik_action = self.env.ref('project_monotoring.activity_monotoring_periodic_historised_action')
        action = historik_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.id}
        action['domain'] = str([('project_monotoring_id', '=', self.id)])
        return action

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

    @api.depends('previsional_duration','state','color' ,'initial_amount_market','cumul_res_sale_amount','amount_decompte_total','rate_decompte_advance','effective_hours_percent','date_last_payment_decompte')
    def _compute_amount_chn(self):
        for rec in self:
            rec.previsional_duration_chn = str((int(rec.previsional_duration / 30) or "0")) + str(" mois")
            rec.initial_amount_market_chn = self.separateur_millier_with_vide(rec.initial_amount_market, " ") + str((rec.currency_id.symbol or "FCFA"))
            rec.cumul_res_sale_amount_chn = self.separateur_millier_with_vide(rec.cumul_res_sale_amount, " ") + str((rec.currency_id.symbol or "FCFA"))
            rec.amount_decompte_total_chn = self.separateur_millier_with_vide(rec.amount_decompte_total, " ") + str((rec.currency_id.symbol or "FCFA"))
            rec.rate_decompte_advance_chn = str((round(rec.rate_decompte_advance, 1)) or "0") + str(" %")
            rec.effective_hours_percent_chn = str((round(rec.effective_hours_percent, 1)) or "0") + str(" %")
            if rec.initial_amount_market != 0:
                rec.rate_amount_decompte_total_chn = str(round(rec.amount_decompte_total/rec.initial_amount_market*100,1)) + str(" %")
            else:
                rec.rate_amount_decompte_total_chn = str("0") + str(" %")
            if rec.date_last_payment_decompte:
                rec.date_last_payment_decompte_chn = rec.date_last_payment_decompte.strftime('%d/%m/%Y')
            else:
                rec.date_last_payment_decompte_chn = "XXXXXXXX"
            rec.write_date_chn = rec.write_date.strftime('%d/%m/%Y')
            rec.responsible_phone_chn = (rec.responsible_id.partner_id.phone or "XXXXXXXXXX")
            if rec.date_open:
                rec.date_open_chn = rec.date_open.strftime('%d/%m/%Y')
            if rec.date_previsional_close:
                rec.date_previsional_close_chn = rec.date_previsional_close.strftime('%d/%m/%Y')
            if rec.state == "draft":
                rec.state_chn = "Démarrage"
            if rec.state == "open":
                rec.state_chn = "Encours"
            if rec.state == "suspended":
                rec.state_chn = "Suspendu"
            if rec.state == "blocked":
                rec.state_chn = "Bloqué"
            if rec.state == "close":
                rec.state_chn = "Fermé"
            if rec.state == "stop":
                rec.state_chn = "Arreté"
            if rec.state == "finished":
                rec.state_chn = "Terminé"


    @api.depends("previsional_duration","write_date","date_open","state","color")
    def _compute_consommed_duration(self):
        for rec in self:
            if rec.date_open:
                if rec.previsional_duration !=0:
                    rec.consommed_duration_chn = str(  round( ( ((date.today() - rec.date_open).days/30) / (rec.previsional_duration/30) ) *100,1) or "0")+" %"

    def write(self, vals):
        if 'color' in vals:
            if vals.get('color') == 3:  # jaune
                vals.update({'state': "draft"})
            if vals.get('color') == 10:  # vert
                vals.update({'state': "open"})
            if vals.get('color') == 4:
                vals.update({'state': "suspended"})  # bleu

            if vals.get('color') == 1:  # rouge
                vals.update({'state': "blocked"})
            if vals.get('color') == 0:  # blanc
                vals.update({'state': "close"})
            if vals.get('color') == 11:  # violet
                vals.update({'state': "finished"})

        res = super(MonotoringProject, self).write(vals)
        return res

class ProjectActivityMonotoring(models.Model):
    """

    """

    _name = "project.activity.monotoring"
    _description = "Activity Monotoring"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspend', "Suspendu"),
        ('close', "Terminé"),
    ]

    name = fields.Char(string=_("Activité"), required=True, help="")
    partner_id = fields.Many2one('res.partner', string=_('Maitre d’ouvre (MOE)'), track_visibility='onchange')
    parent_id = fields.Many2one("project.activity.monotoring", string=_("Parent"), help="")
    project_monotoring_id = fields.Many2one("project.project.monotoring", ondelete='cascade', string=_("Projet"), help="")
    id_project = fields.Char(string=_("Id Projet"), help="")
    project_number = fields.Char(string=_("Numéro Project"), help="")
    project_code = fields.Char(string=_("Code Project"), help="")
    project_manager_id = fields.Many2one("res.partner", string=_("Maitre d'oeuvre"), help="")
    date_synchronization = fields.Date(string=_("Date"))
    date_last_update = fields.Datetime(string=_("Date dernier MAJ"), help="")
    activity_token_identify = fields.Char(string=_("token identify activity"),
                                         help="Indique l'identification unique du projet coté MOA monotoring")
    state = fields.Selection(STATES, string=_("Etat"), default="draft", copy=False,track_visibility="onchange", help="")
    description = fields.Html(string=_("Description"), help="")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_close = fields.Date(string=_("Date Fin"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")

    previsional_duration = fields.Float(string=_("Durée prévue"), default=0 )

    amount_decompte_advance = fields.Float(string=_("Cumul  Avancement décompte"))
    amount_decompte_advance_submit = fields.Float(string=_("Cumul  décompte soumis"))
    amount_decompte_advance_payed = fields.Float(string=_("Cumul  décompte payé"))
    date_last_payment_decompte = fields.Date(string=_("Date dernier règlement décompte"))

    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), default=0, help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, track_visibility="onchange", help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100, help="") # compute="_compute_rate_decompte_rest", store=True,
    task_planned_hours = fields.Float(string=_("Heures planifiées"), help="Indique le cumul de temps des tâches")
    task_planned_days = fields.Float(string=_("Jours planifiés"), help="Indique le cumul de temps des tâches")
    effective_hours = fields.Float(string=_("Durée réalisée (jrs)"), help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"), track_visibility="onchange", help="")

    duration = fields.Float(string=_("Durée prévu "), help="Indique la durée de l'activité en terme de jour normal")

    provisional_total_amount = fields.Float(string=_("Coût Prévisionnel") )
    is_control_validated = fields.Boolean(string=_("Validation Bureau contrôle"), track_visibility="onchange",
                                          default=False, help="")
    currency_id = fields.Many2one('res.currency', string=_("Currency"), readonly=True,
                                  default=lambda self: self.env.user.company_id.currency_id)
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    sequence = fields.Char(string=_("Séquence"), default=10, help="")

    _sql_constraints = [
        ('var_activity_monot_token_uniq',
         'UNIQUE (activity_token_identify)',
         "Synchronisation activité déjà existante ! ")]


    def action_get_activity_historique_tree_view(self):
        historik_action = self.env.ref('project_monotoring.project_activity_historised_action')
        action = historik_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.project_monotoring_id.id,'default_activity_monotoring_id':self.id}
        action['domain'] = str([('activity_monotoring_id', '=', self.id)])
        return action


    def action_activity_periodic_historique_tree_view(self):
        historik_action = self.env.ref('project_monotoring.activity_monotoring_periodic_historised_action')
        action = historik_action.read()[0]
        action['context'] = {'default_project_monotoring_id': self.project_monotoring_id.id,'default_activity_monotoring_id':self.id}
        action['domain'] = str([('project_monotoring_id', '=', self.project_monotoring_id.id), ('activity_monotoring_id','=',self.id)])
        return action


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



class ProjectNature(models.Model):
    """

    """
    _name = "project.nature"
    _description = "Project Nature"

    name = fields.Char(string=_("Nom"), index=True, required=True, help="")
    code = fields.Char(string=_("Code"), help="") #compute="_compute_code", store=True,



    @api.depends("name")
    def _compute_code(self):
        for rec in self:
            rec.code = uuid.uuid4().hex[:6].upper()


class ProjectProgramme(models.Model):
    """

    """
    _name = "project.programme"
    _description = "Project Programme"

    name = fields.Char(string=_("Nom"), index=True, required=True, help="")
    code = fields.Char(string=_("Code"), help="") #compute="_compute_code", store=True,



    @api.depends("name")
    def _compute_code(self):
        for rec in self:
            rec.code = uuid.uuid4().hex[:6].upper()
