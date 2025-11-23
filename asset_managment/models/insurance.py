# -*- coding: utf-8 -*-

'''
Created on 09 Octobre. 2022

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
from odoo.addons import decimal_precision as dp
import logging
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)


class AssetInsurance(models.Model):
    """

    """

    _name = "asset.insurance"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Assurance"


    name = fields.Char(string=_("Nom Assurance"),track_visibility="onchange", index=True)
    asset_ids = fields.Many2many("asset.managment", track_visibility="onchange", string=_("Liste Patrimoines"), index=True)
    asset_categ_ids = fields.Many2many("asset.managment.category", track_visibility="onchange", string=_("Famille Patrimoines"), index=True)
    employee_ids = fields.Many2many("hr.employee", string=_("Personnels"))
    date = fields.Date(string=_("Date "), default=date.today())
    date_start = fields.Date(string=_("Date Effet"), track_visibility="onchange",)
    date_end = fields.Date(string=_("Date Expiration"), track_visibility="onchange",)
    insurer_id = fields.Many2one("res.partner", string=_("Assureur"), track_visibility="onchange", help="")
    clause = fields.Text(string=_("Clause"))
    type_insurance = fields.Selection([('auto','AUTO'),
                                       ('rcce','RCCE'),
                                       ('mrb','MRB'),
                                       ('vol','VOL'),
                                       ('tri','TRI'),
                                       ('maladie','MALADIE'),
                                       ('mrh','MRH')],string=_("Type Assurance"))
    state = fields.Selection([('draft','Brouillon'),
                              ('open','Encours'),
                              ('suspend','Suspendu'),
                              ('finish','Terminé')], default="draft", string=_("Status"), track_visibility="onchange",)
    description = fields.Html(string=_("Description"))
    date_suspend = fields.Date(string=_("Date suspension"), track_visibility="onchange", help="")
    other_infos = fields.Text(string=_("Autres information"))
    motif_suspend = fields.Text(string=_("Motif suspension"))
    doc_number = fields.Integer(string=_("Nb Documents"), compute="_get_attachment_number")
    active = fields.Boolean(string=_("Actif"), default=True)
    insurance_amount = fields.Float(string=_("Montant Total"))
    tranche_ferme_amount = fields.Char(string=_("Tranche Ferme"))
    tranche_cond_amount = fields.Char(string=_("Tranche Conditionnel"))
    vh_immatriculation = fields.Char(string=_("Immatriculation"), help="")
    vh_chassis = fields.Char(string=_("N° Chassis"), help="")
    vh_new_value = fields.Float(string=_("Valeur Neuve"), help="")
    vh_venal_value = fields.Float(string=_("Valeur Venale"), help="")
    vh_attrib_id = fields.Many2one("asset.attribution", string=_("Affectation"), help="")
    contrat_number = fields.Char(string=_("N° Contrat"), help="")
    duration = fields.Char(string=_("Durée(année)"), help="")
    amount_prime = fields.Char(string=_("Montant Prime"), help="")
    date_paiement_prime = fields.Date(string=_("Date Paiement Prime"), help="")
    garantie = fields.Text(string=_("Garanties"))
    franchise = fields.Char(string=_("Garanties"))
    exclusion = fields.Text(string=_("Exclusion"), help="")
    delais_notification_sinistre = fields.Char(string=_("Delais Notification Sinistre"), help="")
    delais_notification_realisation = fields.Char(string=_("Delais Notification Realisation"), help="")
    frequence_maj = fields.Selection([('mensuel','Mensuel'),
                                      ('trimestre','Trimestre'),
                                      ('semestre','Semestre'),
                                      ('annuel','Annuel'),
                                      ], string=_("Frequence Mise à jour"), default="trimestre")
    consommation_rate = fields.Float(string=_("Taux Consommation"), compute="_compute_consommation_rate", store=True)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends("insurance_amount","amount_prime","write_date")
    def _compute_consommation_rate(self):
        for rec in self:
            followup = self.env['asset.insurance.followup'].search([('insurance_id','=',rec.id)])
            som = 0
            for fl in followup:
                som += fl.amount_ttc_recovered
            if rec.insurance_amount != 0:
                rec.consommation_rate = round(som / rec.insurance_amount,3) * 100
            else:
                rec.consommation_rate = 0.0

    def actual_rate_consommation(self):
        for rec in self:
            followup = self.env['asset.insurance.followup'].search([('insurance_id','=',rec.id)])
            som = 0
            for fl in followup:
                som += fl.amount_ttc_recovered
            if rec.insurance_amount != 0:
                rec.consommation_rate = round(som / rec.insurance_amount,3) * 100
            else:
                rec.consommation_rate = 0.0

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
                             'default_name': self.name, }
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def action_get_asset_insurance_followup(self):
        insurance_fol = self.env.ref('asset_managment.asset_insurance_followup_action')
        action = insurance_fol.read()[0]
        action['context'] = {'default_insurance_id': self.id,
                             'default_sinister_nature': "Sinistre Assurance "+ self.name,}
        action['domain'] = str([('insurance_id', '=', self.id)])
        return action


    @api.onchange("asset_categ_ids")
    def onchange_asset_categ_ids(self):
        asset_res_lines = None
        value = []

        asset_res_lines = self.env['asset.managment'].search([('category_id', 'in', self.asset_categ_ids.ids)])
        for ob in asset_res_lines:
            value.append(
                (4, ob.id)
            )
        self.write({'asset_ids': [(5, 0)]})
        # self.write({'asset_ids': value})
        return {'domain': {'asset_ids': [('id', 'in', asset_res_lines.ids)]}}

    @api.onchange("type_insurance","name")
    def onchange_type_insurance(self):
        dd_res_lines =  dd_res_lines = self.env['hr.employee'].search([('id', '=', 0)])
        value = []
        if self.type_insurance == "maladie":
            dd_res_lines = self.env['hr.employee'].search([('active', '=', True)])
            for ob in dd_res_lines:
                value.append(
                    (4, ob.id)
                )
            self.write({'employee_ids': [(5, 0)]})
            self.write({'employee_ids': value})
        return {'domain': {'employee_ids': [('id', 'in', dd_res_lines.ids)]}}





class AssetInsuranceFollowup(models.Model):
    """

    """

    _name = "asset.insurance.followup"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Suivi Assurance"
    _rec_name = "sinister_nature"

    insurance_id = fields.Many2one("asset.insurance", track_visibility="onchange", string=_("Assurance"),index=True)
    asset_ids = fields.Many2many("asset.managment", track_visibility="onchange", string=_("Liste Patrimoines sinistrés"),index=True)
    employee_ids = fields.Many2many("hr.employee", string=_("Personnels"))
    sinister_nature = fields.Char(string=_("Nature du Sinistre"), track_visibility="onchange", help="")
    date_occurence = fields.Date(string=_("Date Survenance"), help="")
    date_period_occurrence = fields.Char(string=_("Date ou Période Survenance "), help="")
    date_period_declaration = fields.Char(string=_("Date ou Période Déclaration "), help="")
    procedure_level = fields.Char(string=_("Niveau de la procédure"), help="")
    amount_ttc_recovered = fields.Float(string=_("Montant TTC Recouvré"), track_visibility="onchange",)
    date_recovered = fields.Date(string=_("Date Recouvrement"), track_visibility="onchange",)
    observation = fields.Text(string=_("Observation"), help="")
    active = fields.Boolean(string=_("Actif"), default=True)
    doc_number = fields.Integer(string=_("Nb Documents"), compute="_get_attachment_number")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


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
                             'default_name': self.name, }
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action


    @api.onchange("insurance_id")
    def onchange_insurancee_employee(self):
        dd_res_lines = None
        value = []
        dd_res_lines = self.env['hr.employee'].search([('id', 'in', self.insurance_id.employee_ids.ids)])
        for ob in dd_res_lines:
            value.append(
                (4, ob.id)
            )
        self.write({'employee_ids': [(5, 0)]})
        self.write({'employee_ids': value})
        return {'domain': {'employee_ids': [('id', 'in', dd_res_lines.ids)]}}


    @api.onchange("insurance_id")
    def onchange_insurancee_asset(self):
        asset_res_lines = None
        value = []
        asset_res_lines = self.env['asset.managment'].search([('category_id', 'in', self.insurance_id.asset_categ_ids.ids)])
        for ob in asset_res_lines:
            value.append(
                (4, ob.id)
            )
        self.write({'asset_ids': [(5, 0)]})
        # self.write({'asset_ids': value})
        return {'domain': {'asset_ids': [('id', 'in', asset_res_lines.ids)]}}