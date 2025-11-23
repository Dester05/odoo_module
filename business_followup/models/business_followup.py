# -*- coding: utf-8 -*-
'''
Created on 11 Fev. 2021
@author: DESTER
'''
import base64

from odoo import api, models, fields, exceptions, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import *

import logging
_logger = logging.getLogger(__name__)

class BusinessFollowup(models.Model):
    """ Class Business Follow up """

    _name = "crm.business.followup"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Suivi d'affaire"
    _order = "id desc"


    @api.model
    def create(self, vals):
        res = super(BusinessFollowup, self).create(vals)
        res.business_followup_number = self.env['ir.sequence'].next_by_code('business.followup.number')
        analytic = self.env['account.analytic.account'].create({'name':res.name, 'code':self.env['ir.sequence'].next_by_code('business.followup.analytic.account')})
        res.analytic_account_id = analytic.id
        # res.create_default_budget_btp()
        return res


    name = fields.Char(string=_("Nom") , default="New")
    business_followup_number = fields.Char(string=_("N° d'Affaire"), tracking=True, default="New")
    crm_id = fields.Many2one("crm.lead", string=_("Opportunité"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    project_ids = fields.Many2many("project.project", string=_("List Projet"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Client"), tracking=True, help="")
    partner_from_id = fields.Many2one("resource.resource", string=_("Apporteur d'affaire"), tracking=True, help="")
    description = fields.Text(string=_("Description"), help="")
    date_start = fields.Date(string=_("Date Affaire"), default=date.today(), required=True, tracking=True,)
    date_end = fields.Date(string=_("Date fin"), tracking=True,)
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user)
    responsible_id = fields.Many2one("resource.resource", string=_("Responsable"))
    tag_ids = fields.Many2many("crm.tag", string=_("Etiquette"))
    color = fields.Integer(string=_("Couleur"), tracking=True, default=3)
    priority = fields.Selection([('0','Faible'),('1','Moyen'),('2','Elévé'),('3','Très Haut')], string=_("Priorité"))
    team_id = fields.Many2one("crm.team",string=_("Equipe Commerciale"), help="")
    doc_count = fields.Integer(string=_("Documents"), compute="_get_attachment_number", store=True)
    sale_order_count = fields.Integer(string=_("Cotations"), compute="_compute_count", store=True)
    purchase_order_count = fields.Integer(string=_("Achats"), compute="_compute_count", store=True)
    invoice_count = fields.Integer(string=_("Factures"), compute="_compute_count", store=True)
    expense_count = fields.Integer(string=_("Depenses"), compute="_compute_count", store=True)
    state = fields.Selection([('draft','En Attente'),('open','Encours'),('close','Terminé')], default='draft', tracking=True, string=_("Etat"))
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    active = fields.Boolean('Active', default=True, tracking=True)
    # is_btp = fields.Boolean(default=True, string=_("Is BTP"))

    # budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"), help="Indique le budget lié au projet")
    # budget_line_ids = fields.One2many("crossovered.budget.lines", related="budget_id.crossovered_budget_line", string=_("Ligne Budgetaire"), copy=True, help="Indique les differentes lignes budgetaires")

    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    # analytic_tag_account_id = fields.Many2one("account.analytic.tag", string=_("Etiquette analytique"), index=True, help="")

    payment_term_id = fields.Many2one("account.payment.term", string=_("Condition de paiement"), help="")
    delay_execution = fields.Char(string=_("Délais exécution "), help="")
    is_import = fields.Boolean(default=False)


    is_transit_create = fields.Boolean(default=False)
    is_shipping_create = fields.Boolean(default=False)
    is_fret_create = fields.Boolean(default=False)
    is_aconage_create = fields.Boolean(default=False)
    is_transport_create = fields.Boolean(default=False)

    stage_id = fields.Many2one(
        'crm.stage', string='Etape', index=True, tracking=True,
        compute='_compute_stage_id', readonly=False, store=True,
        copy=False, group_expand='_read_group_stage_ids', ondelete='restrict',
        domain="['|', ('team_id', '=', False), ('team_id', '=', team_id)]")

    #lien projet
    # btp_sale_sheet_ids = fields.Many2many("btp.sale.sheet.margin", string=_("Frais Généraux/Marge"),help="")
    # fix_cost = fields.Float(string=_("Charge Commune projet"),  help="")
    # cumul_res_sale_amount = fields.Float(string=_("Total Prix de vente HT"),
    #                                      help="Coût vente projet sans la marge")
    # cumul_res_prev_amount = fields.Float(string=_("Total Prix prévu "),help="Coût vente projet sans la marge")
    # gross_margin = fields.Float(string=_("Marge Brute"), help="")  # compute="_compute_gross_margin",
    # effective_hours_percent = fields.Float(string=_("Avancement travaux"),  tracking=True, help="")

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

    def create_default_budget_btp(self):
        if not self.budget_id:
            budget = self.env['crossovered.budget'].create({'name':'Budget '+str(self.name),
                                                            'user_id': self.env.user.id,
                                                            'date_from':self.date_start,
                                                            'date_to':(self.date_end or self.date_start + timedelta(30)),
                                                            'state':'draft'})
            self.budget_id = budget.id

    @api.onchange("crm_id")
    def onchange_crm_id(self):
        for rec in self:
            rec.name = rec.crm_id.name
            rec.partner_id = rec.crm_id.partner_id.id
            rec.description = rec.crm_id.description
            rec.team_id = rec.crm_id.team_id.id
            rec.tag_ids = rec.crm_id.tag_ids.ids
            rec.priority = rec.crm_id.priority
            rec.user_id = rec.crm_id.user_id.id
            rec.date_start = rec.crm_id.date_deadline

    @api.depends('team_id','state')
    def _compute_stage_id(self):
        for business in self:
            if not business.stage_id:
                business.stage_id = business._stage_find(domain=[('fold', '=', False)]).id

    @api.model
    def _read_group_stage_ids(self, stages, domain, order):
        # retrieve team_id from the context and write the domain
        # - ('id', 'in', stages.ids): add columns that should be present
        # - OR ('fold', '=', False): add default columns that are not folded
        # - OR ('team_ids', '=', team_id), ('fold', '=', False) if team_id: add team columns that are not folded
        team_id = self._context.get('default_team_id')
        if team_id:
            search_domain = ['|', ('id', 'in', stages.ids), '|', ('team_id', '=', False), ('team_id', '=', team_id)]
        else:
            search_domain = ['|', ('id', 'in', stages.ids), ('team_id', '=', False)]

        # perform search
        stage_ids = stages._search(search_domain, order=order, access_rights_uid=SUPERUSER_ID)
        return stages.browse(stage_ids)

    def _stage_find(self, team_id=False, domain=None, order='sequence'):
        """ Determine the stage of the current business with its teams, the given domain and the given team_id
            :param team_id
            :param domain : base search domain for stage
            :returns crm.stage recordset
        """
        # collect all team_ids by adding given one, and the ones related to the current business
        team_ids = set()
        if team_id:
            team_ids.add(team_id)
        for business in self:
            if business.team_id:
                team_ids.add(business.team_id.id)
        # generate the domain
        if team_ids:
            search_domain = ['|', ('team_id', '=', False), ('team_id', 'in', list(team_ids))]
        else:
            search_domain = [('team_id', '=', False)]
        # AND with the domain in parameter
        if domain:
            search_domain += list(domain)
        # perform search, return the first found
        return self.env['crm.stage'].search(search_domain, order=order, limit=1)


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
            record.doc_count = attach_data.get(record.id, 0)


    def crm_business_purchase_action(self):
        purchase_action = self.env.ref('purchase.purchase_form_action')
        action = purchase_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id,}
        action['domain'] = str([('business_followup_id', '=', self.id)])
        return action

    def crm_business_sale_action(self):
        sale_action = self.env.ref('sale.action_quotations_with_onboarding')
        action = sale_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id,'default_partner_id':self.partner_id.id}
        action['domain'] = str([('business_followup_id', '=', self.id)])
        return action

    def crm_business_expense_action(self):
        expense_action = self.env.ref('hr_expense.hr_expense_actions_my_unsubmitted')
        action = expense_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id}
        action['domain'] = str([('business_followup_id', '=', self.id)])
        return action

    def crm_business_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id, 'default_type': 'out_invoice'}
        action['domain'] = str([('business_followup_id', '=', self.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
        return action

    def crm_business_invoice_supplier_action(self):
        invoice_action = self.env.ref('account.action_move_in_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id, 'default_type': 'in_invoice'}
        action['domain'] = str([('business_followup_id', '=', self.id), ('move_type', 'in', ['in_invoice', 'in_refund'])])
        return action

    def crm_business_project_action(self):

        btp_action = self.env.ref('btp.btp_site_construction_action')
        action = btp_action.read()[0]
        action['context'] = {'default_name': self.name}
        action['domain'] = str( [('id', '=', self.project_id.id)])
        project = self.project_id

        if len(project) == 1:
            action.update({'res_id': project[0].id, 'view_mode': 'form'})
        else:
            action['view_mode'] = 'tree,form'
        return action

    def crm_project_repartition_action(self):
        expense_action = self.env.ref('business_followup.project_finance_repartition_action')
        action = expense_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id}
        action['domain'] = str([('business_followup_id', '=', self.id)])
        return action

    def crm_calendar_planning_action(self):
        calendar_action = self.env.ref('calendar.action_calendar_event')
        action = calendar_action.read()[0]
        action['context'] = {'default_business_followup_id': self.id}
        action['domain'] = str([])
        return action


    @api.depends("name","write_date")
    def _compute_count(self):
        for rec in self:
            sales = self.env['sale.order'].search([('business_followup_id','=',rec.id)])
            purchases = self.env['purchase.order'].search([('business_followup_id','=',rec.id)])
            expenses = self.env['hr.expense'].search([('business_followup_id','=',rec.id)])
            invoices = self.env['account.move'].search([('business_followup_id','=',rec.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
            # invoices_supplier = self.env['account.move'].search([('business_followup_id','=',rec.id), ('move_type', 'in', ['in_invoice', 'in_refund'])])
            rec.sale_order_count = len(sales)
            rec.purchase_order_count = len(purchases)
            rec.invoice_count = len(invoices)
            rec.expense_count = len(expenses)

    def compute_count(self):
        for rec in self:
            sales = self.env['sale.order'].search([('business_followup_id','=',rec.id)])
            purchases = self.env['purchase.order'].search([('business_followup_id','=',rec.id)])
            expenses = self.env['hr.expense'].search([('business_followup_id','=',rec.id)])
            invoices = self.env['account.move'].search([('business_followup_id','=',rec.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
            # invoices_supplier = self.env['account.move'].search([('business_followup_id','=',rec.id), ('move_type', 'in', ['in_invoice', 'in_refund'])])
            rec.sale_order_count = len(sales)
            rec.purchase_order_count = len(purchases)
            rec.invoice_count = len(invoices)
            rec.expense_count = len(expenses)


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

    def generate_budget_line(self):
        return {}

    def update_budget_line(self):
        return {}

    def generate_sale_order_all(self):
        return {}



    def print_project_sale_order_bm(self):
        if self.project_id and self.project_id.sale_order_id:
            return self.env.ref('btp.btp_sale_report2').report_action(self.project_id.sale_order_id.id)
        else:
            raise Warning(_("Attention, vous devriez d'abord générer un projet "))

    def print_project_budget_bm(self):
        if self.project_id:
            return self.env.ref('btp.btp_budget_monitoring_report').report_action(self.project_id.id)
        else:
            raise Warning(_("Attention, vous devriez d'abord générer un projet "))

    def print_project_sale_sheet(self):
        if self.project_id:
            return self.env.ref('btp.btp_sale_sheet_report').report_action(self.project_id.id)
        else:
            raise Warning(_("Attention, vous devriez d'abord générer un projet "))

