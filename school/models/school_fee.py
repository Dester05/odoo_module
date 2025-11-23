# -*- coding: utf-8 -*-
from odoo import models, fields, api , _
from odoo.tools import ustr
from odoo.exceptions import UserError, AccessError
from odoo.tools.translate import _
import logging
import time
import json
_logger = logging.getLogger(__name__)

class SchoolFee(models.Model):
    """This class represent school fee"""

    _name = 'school.fee'
    _inherit = ['mail.thread']
    _description = "School fee"
    #_rec_name = "code"

    def _default_company(self):
        return self.env.user.company_id.id

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False



    name = fields.Char(string=_("Nom Frais"), required=True, placeholder="Modèle de frais scolaire")
    code = fields.Char(string="code Frais", placeholder="Code frais", track_visibility=True, required=True, size=50)
    product_categ_id = fields.Many2one(string=_("Catégorie Product "), comodel_name="product.category" ,index=True, track_visibility=True, copy=False)

    begin_date = fields.Datetime(string=_("Date début"), required=False, default=fields.Datetime.now(),
                                 track_visibility=True)
    end_date = fields.Datetime(string=_("Date fin"), required=False, track_visibility=True)
    class_standard_ids = fields.Many2many("standard.standard", string=_("CLasses Standard concerné"), help="")

    fee_type = fields.Selection(selection=[('all_in_one','Tout en un'),
                                            ('pre_enrollment','Pré-inscription'),
                                            ('enrollment', 'Inscription'),
                                            ('ape', 'APE'),
                                            ('school_cafetaria',"Cafétéria de l'école"),
                                            ('library', 'Librairie'),
                                            ('school_tenus', 'Tenus Scolaire'),
                                            ('sport_tenus', 'Tenus EPS'),
                                            ('internal_lodging', 'Logement interne'),
                                            ('extra_curricular_activities', 'Activités extra-scolaires'),
                                            ('internal_exams', 'Examens internes'),
                                            ('public_exams', 'Examens publics'),
                                            ('entrance_examination',"Examen d'entrée"),
                                            ('other',"Autre frais"),
                                    ], string=_("Type de frais"), default="all_in_one", required=True)

    sex = fields.Selection(selection=[('male', 'Masculin'),
                                      ('female', 'Feminin'),
                                      ], string="Sexe", required=False, track_visibility=True)
    social_class = fields.Selection(selection=[('indigent', 'Indigente'),
                                      ('autonomous', 'Autonome'),
                                      ], string=_("Classe Social"), required=False, track_visibility=True)

    health_condition = fields.Selection(selection=[('disabled', 'Maladie handicapée ou chronique'),
                                               ('normal', 'Normale'),
                                               ], string=_("État de santé"), required=False, track_visibility=True)

    nationality = fields.Many2one(string="Nationalité", comodel_name="res.country", required=False, ondelete='restrict',
                              index=True, track_visibility=True)

    fee_details_ids = fields.One2many(string=_("details de frais"), comodel_name="school.fee.detail",inverse_name="fee",copy=False)

    total_fee_amount = fields.Float(string=_("Total montant frais"), required=True)

    fee_details_in_perc = fields.Boolean(string=_("Les frais sont-ils détaillés en pourcentage?"), default=False)

    for_worker = fields.Boolean(string=_("Pour un travailleur?"), default=False)

    for_teacher_child = fields.Boolean(string=_("Pour l'enfant d'enseignant?"), default=False)

    for_scholar = fields.Boolean(string=_("Pour un boursier?"), default=False)

    is_mandatory = fields.Boolean(string=_("Les frais sont-ils obligatoires?"), default=True)

    is_data_shareable = fields.Boolean(string=_("Les données sont-elles partageables?"), track_visibility=True)

    is_template = fields.Boolean(string=_("Est un modèle de frais?"), default=True, track_visibility=True)

    academic_year_id = fields.Many2one(string=_("Année academique"), comodel_name="academic.year", ondelete='restrict',
                              index=True, track_visibility=True, required=False,  default=_default_acedemic_year)

    class_register_ids = fields.Many2many(string=_("Classe concernés"), comodel_name="school.standard", ondelete='restrict',
                              index=True, track_visibility=True, required=False, copy=False)

    company_id = fields.Many2one(string='Company',comodel_name="res.company", default=_default_company, required=True)

    duplicate_from = fields.Many2one(string='Duplicate from', comodel_name="school.fee", required=False)

    reliquat = fields.Float(string="balance") #compute="_compute_reliquat", store=True

    priority_order_payment = fields.Integer(string=_("Priorité de paiment"), )


    @api.onchange('total_fee_amount','fee_details_ids')
    def _compute_reliquat(self):
        for rec in self:
            diff = 0
            for detail in rec.fee_details_ids:
               diff = diff + detail.fee_detail_value
            rec.reliquat = rec.total_fee_amount - diff

    
    # @api.model
    # @api.returns('self', lambda rec: rec.id)
    # def create(self, vals):
    #     fee_total = 0
    #     if vals.get('total_fee_amount',False):
    #         fee_total = vals['total_fee_amount']
    #     fee_detail = vals.get('fee_details_ids',False)
    #     if fee_detail:
    #         return super(SchoolFee, self).create(vals)
    #         # fee_detail_total = 0
    #         # for detail_bundle in vals['fee_details_ids']:
    #         #     _logger.info("XXXXXXXXX....."+str(detail_bundle))
    #         #     detail = detail_bundle[2]
    #         #     if detail and 'fee_detail_value' in detail:
    #         #         fee_detail_total = fee_detail_total + detail['fee_detail_value']
    #         #
    #         # if 'fee_details_in_perc' in vals and vals['fee_details_in_perc']:
    #         #     if fee_total != 100 and not self.env.context.get('creation_from_code',False):
    #         #         raise UserError(_('In percentage mode, fee details cumulated values should be equal to 100'))
    #         # else:
    #         #     if fee_total != fee_detail_total and not self.env.context.get('creation_from_code',False):
    #         #         raise UserError(_('Fee details cumulated values should be equal to the fee total amount (%s != %s)') % (
    #         #                 fee_total, fee_detail_total))
    #     else:
    #         raise UserError(_('The fee template must have at least one details'))
    #     return super(SchoolFee, self).create(vals)

    

    
    @api.constrains('total_fee_amount')
    def _check_total_fee_amount(self):
        for rec in self:
            if rec.total_fee_amount < 0:
                raise UserError(_('The fee total amount cannot be negative or null.'))

    @api.constrains('fee_details_ids')
    def _check_fee_details(self):
        for rec in self:
            if len(rec.fee_details_ids) <= 0 and not self.env.context.get('creation_from_code',False):
                raise UserError(_("Your fee should have at least one detail for fee %s.")%(rec.name))
            total_value = 0
            for fee_detail in rec.fee_details_ids:
                total_value = total_value + fee_detail.fee_detail_value

            if rec.fee_details_in_perc:
                if total_value != 100:
                    raise UserError(_('In percentage mode, fee details cumulated values should be equal to 100'))
            else:
                if total_value != rec.total_fee_amount and not self.env.context.get('creation_from_code',False):
                    raise UserError(_('Fee details cumulated values should be equal to the fee total amount (%s != %s)')%(rec.total_fee_amount,total_value))


    @api.onchange('nationality','fee_type','sex', 'social_class', 'health_condition', 'for_worker', 'for_scholar', 'for_teacher_child')
    def onchange_for_name(self):
        fee_type_name = ""
        country_name = ""
        sex_name = ""
        social_class_name = ""
        health_condition_name = ""
        for_scholar_name = ""
        for_worker_name = ""
        for_teacher_name = ""

        if self.for_teacher_child:
            for_teacher_name = "for teacher child,"
        if self.for_scholar:
            for_scholar_name = "for scholar,"
        if self.for_worker:
            for_worker_name = "for worker,"
        if self.fee_type:
            fee_type_name = "%s," % dict(self.env['school.fee'].fields_get(allfields=['fee_type'])['fee_type']['selection'])[self.fee_type]
        if self.nationality.id:
            country_name = "%s," % self.nationality.name
        if self.sex:
            sex_name = "%s," % dict(self.env['school.fee'].fields_get(allfields=['sex'])['sex']['selection'])[self.sex]
        if self.social_class:
            social_class_name = "%s," % dict(self.env['school.fee'].fields_get(allfields=['social_class'])['social_class']['selection'])[self.social_class]
        if self.health_condition:
            health_condition_name = "%s," % dict(self.env['school.fee'].fields_get(allfields=['health_condition'])['health_condition']['selection'])[self.health_condition]

        # session_name = ""
        # if self.session.id:
        #     session_name = self.session.name
        # if not self.name or self.name:
        #     self.name = _('%s fee for %s for category: %s %s %s %s %s %s %s')%(session_name,fee_type_name, country_name, sex_name, social_class_name,health_condition_name,for_scholar_name,for_worker_name, for_teacher_name)

    
    @api.constrains('end_date')
    def _check_end_date(self):
        for rec in self:
            if rec.end_date:
                begin_date = fields.Datetime.from_string(rec.begin_date)
                end_date = fields.Datetime.from_string(rec.end_date)
                if end_date <= begin_date:
                    raise UserError(_('Fee (%s): The end date cannot be less than the begin date'))





class SchoolFeeDetail(models.Model):

    _name = 'school.fee.detail'
    _inherit = ['mail.thread']
    _description = "School fee detail"

    def _default_company(self):
        return self.env.user.company_id.id


    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    name = fields.Char(string=_("Nom du détail des frais"), required=True, placeholder="tranche ")
    fullname = fields.Char(string=_("Nom complet des frais"), track_visibility=True, compute="_compute_fullname", store=True)

    code = fields.Char(string=_("Code de détail des frais"), placeholder="FPEF", track_visibility=True)
    fee = fields.Many2one(string="Frais", comodel_name="school.fee", ondelete='restrict',index=True, track_visibility=True)
    product_id = fields.Many2one(string=_("Product"), comodel_name="product.product", ondelete='cascade', index=True,
                                 track_visibility=True, copy=False)
    begin_date = fields.Datetime(string="Date début", required=True, default=fields.Datetime.now(),
                                 track_visibility=True)
    end_date = fields.Datetime(string="Date fin", required=True, track_visibility=True)

    fee_detail_value = fields.Float(string="Value", required=True)
    reliquat = fields.Float(string="Balance")
    is_template = fields.Boolean(string=_("Est un modèle de frais?"), track_visibility=True, related="fee.is_template",
                                 store=True)

    fee_details_in_perc = fields.Boolean(string=_("Les frais sont-ils détaillés en pourcentage?"),
                                         related="fee.fee_details_in_perc", default=False)

    academic_year_id = fields.Many2one(string=_("Année academique"), comodel_name="academic.year", ondelete='restrict',
                                       index=True, track_visibility=True, required=False,
                                       related="fee.academic_year_id"
                                       )

    company_id = fields.Many2one(string='Company', comodel_name="res.company", default=_default_company, required=True)

    duplicate_from = fields.Many2one(string='Duplicate from', comodel_name="school.fee.detail", required=False)

    is_invoiced = fields.Boolean(string="Is invoiced ?", default=False)

    priority_order_payment = fields.Integer(string=_("Priorité de paiment"), )

    
    @api.constrains('fee_detail_value')
    def _check_fee_detail_value(self):
        for rec in self:
            if rec.fee_detail_value < 0:
                raise UserError(_('The value field cannot be negative or null.'))
            if rec.fee_details_in_perc:
                if rec.fee_detail_value > 100:
                    raise UserError(_('In percentage mode, the value field cannot be greater than 100.'))

    
    @api.depends('name', 'fee')
    def _compute_fullname(self):
        for rec in self:
            if rec.fee.name:
                rec.fullname = (rec.fee.name or "") + " / " + (rec.name or "")

    
    @api.constrains('end_date')
    def _check_end_date(self):
        for rec in self:
            if rec.end_date:
                begin_date = fields.Datetime.from_string(rec.begin_date)
                end_date = fields.Datetime.from_string(rec.end_date)
                if end_date <= begin_date:
                    raise UserError(_('Fee detail (%s):The end date cannot be less than the begin date') % rec.name)