# -*- coding: utf-8 -*-

'''
Created on 27 Octobre. 2019

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo.exceptions import *
import logging
import json
import uuid
_logger = logging.getLogger(__name__)

class BTPProjectActivity(models.Model):
    """

    """
    _name = "project.activity"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = "sequence asc"

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspend', "Suspendu"),
        ('close', "Terminé"),
    ]

    @api.model
    def create(self, vals_list):
        res = super(BTPProjectActivity, self).create(vals_list)
        if  len(res.parent_id) != 0:
            res.parent_id._compute_child_count()
        res.activity_token_identify = uuid.uuid4().hex
        return res

    @api.model
    def _default_activity_group_id(self):
        return self.env.ref('btp.group_visibly_single').id

    name = fields.Char(string=_("Nom"), index=True, required=True, translate=True,tracking=True, help="")
    parent_id = fields.Many2one("project.activity", string=_("Parent"), help="")
    task_ids = fields.One2many("project.task", "activity_id", copy=True, string=_("Tâches"), help="")
    project_id = fields.Many2one("project.project",  copy=True, string=_("BTP Chantier"), index=True, help="")  # related="task_id.project_id",  store=True,
    analytic_account_id = fields.Many2one("account.analytic.account",
                                          string=_("Compte analytique"), index=True,
                                          help="")
    lot_id = fields.Many2one("btp.project.lot.section", string=_("Lot/Section"))
    lot = fields.Char(string=_("Lot/Section Chn"))
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâches de base"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Client"), help="")
    state = fields.Selection(STATES, string=_("Etat"), default="draft", copy=False,
                             tracking=True, readonly=True, help="")
    description = fields.Html(string=_("Description"), help="")
    date_open = fields.Date(string=_("Date Ouverture"), help="")
    date_close = fields.Date(string=_("Date Fin"), help="")
    date_previsional_close = fields.Date(string=_("Date Fin Provisoire"), help="")
    duration = fields.Float(string=_("Durée prévu "), default=0, compute="_compute_duration", store=True)
    previsional_duration = fields.Float(string=_("Durée prévue"), compute="_compute_previsional_duration", store=True)
    responsible_id = fields.Many2one("res.users", string=_("Responsable"), help="")
    cumult_time_task = fields.Float(string=_("Temps Tâche (heure)"), compute="get_cumul_time_task", help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, tracking=True,
                                         help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100,
                                      compute="_compute_rate_decompte_rest", store=True, help="")
    task_planned_hours = fields.Float(string=_("Heures planifiées"), compute="_compute_task_planned_hours",
                                          store=True, help="Indique le cumul de temps des tâches")
    task_planned_days = fields.Float(string=_("Jours planifiés"), compute="_compute_task_planned_days",
                                         store=True, help="Indique le cumul de temps des tâches")
    effective_hours = fields.Float(string=_("Durée réalisée"), compute="compute_activity_effective_hours", store=True,  help="")
    effective_hours_percent = fields.Float(string=_("Avancement travaux"), compute="_compute_effective_hours_percent", store=True, tracking=True, help="")
    task_count = fields.Integer(string=_("Nb Tâches"), default=0, compute="_compute_task_count", store=True,
                                   help="")
    amount_decompte_total = fields.Float(string=_("Montant Décompte total "), compute="compute_amount_decompte_total", store=True, default=0, help="")

    provisional_total_amount = fields.Float(string=_("Coût Prévisionnel"), compute="_compute_provisional_total_amount",
                                            default=0, store=True)
    real_total_amount = fields.Float(string=_("Coût Réel"), compute="_compute_real_total_amount", store=True)  # compute="_compute_real_total_amount",
    sale_amount = fields.Float(string=_("Prix de vente"), compute="_compute_sale_amount", store=True,
                               help="Indique le prix de vente de la tâche")  # compute="_compute_sale_amount", store=True
    child_count = fields.Integer(string=_("Nb Sous Activité"), default=0, compute="_compute_child_count", store=True)
    # Budget
    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),
                                store=True, help="Indique le budget lié au projet")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la posotion budgetaire de depense")

    activity_token_identify = fields.Char(string=_("token identify project"),
                                          help="Indique l'identification unique du projet coté MOA monotoring")

    account_invoice_id = fields.Many2one("account.move", string=_("Facture Decompte"), copy=False, help="")
    invoice_number = fields.Integer(string=_("Nb Decompte"), compute="_compute_invoice_number", help="")
    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    item_chn = fields.Char(string=_("Item chn"), help="Indique l'ordre d'affichage dans les rapports")

    fix_cost = fields.Float(string=_("Charge Commune Activité"), compute="_compute_fix_cost", store=True, help="")
    commune_cost = fields.Float(string=_("Charge Commune projet"), compute="_compute_fix_cost", store=True, help="")
    btp_resource_ids = fields.One2many("btp.task.resource", "activity_id", string=_("Resources"), copy=True, help="")
    btp_resource_stock_consumed_ids = fields.One2many("btp.resource.stock.consumed", "activity_id",
                                                      string=_("Consommation Stock"), help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help=u"")
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")

    office_control_id = fields.Many2one("res.partner", string=_("Bureau de contrôle "), help="Indique le partenaire bureau de contrôle du projet")
    is_control_validated = fields.Boolean(string=_("Validation Bureau contrôle"), tracking=True, default=False, help="")

    is_synchronized = fields.Boolean(string=_("Synchronisable"), default=True, help="" )

    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    sequence = fields.Integer(string=_("Séquence"), default=1, help="")
    activity_avenant = fields.Boolean(default=False, string=_("Activité Avenant"))

    # group de visibilité
    activity_group_id = fields.Many2one("group.category.visibly",  copy=True,
                                       string=_("Groupe d'accès"))  # default=_default_activity_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)
    complete_name = fields.Char(string=_("Nom"), compute="_compute_complete_name_activity", store=True, recursive=True)
    alert_control_ids = fields.One2many("project.control.alert", "activity_id", string=_("Liste Alerte du Contrôle"))


    @api.onchange("project_id")
    def onchange_project_id(self):
        for rec in self:
            rec.analytic_account_id = rec.project_id.analytic_account_id.id
            rec.office_control_id = rec.project_id.office_control_id.id
            rec.budget_id = rec.project_id.budget_id.id

    def set_end_planning_project(self):
        for rec in self:
            rec.write({'state':'open'})

    def set_draft(self):
        for rec in self:
            rec.write({'state':'draft'})

    def set_suspend(self):
        for rec in self:
            rec.write({'state':'suspend'})

    def set_close(self):
        for rec in self:
            rec.write({'state':'close'})


    def update_uuid_code(self):
        self.project_token_identify = uuid.uuid4().hex

    def set_lot_section(self):
        for rec in self:
            if rec.lot_id:
                for task in rec.task_ids:
                    task.write({'lot_id': rec.lot_id.id})


    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name_activity(self):
        for activity in self:
            if activity.parent_id:
                activity.complete_name = '%s / %s' % (activity.parent_id.complete_name, activity.name)
            else:
                activity.complete_name = activity.name
    
    @api.depends("activity_group_id","activity_group_id.group_doc_ids")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.activity_group_id.group_doc_ids.ids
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


    
    @api.depends("parent_id","name","task_ids.provisional_total_amount")
    def _compute_child_count(self):
        for rec in self:
            activitie = self.env['project.activity'].search([('parent_id','=', rec.id)])
            rec.child_count = len(activitie)

    @api.model
    def update_child_count_all(self):
        activity = self.env['project.activity'].search([])
        for act in activity:
            act._compute_child_count()

    
    @api.depends("task_ids.provisional_total_amount")
    def _compute_provisional_total_amount(self):
        for rec in self:
            total = 0
            for res in rec.btp_resource_ids:
                total += res.total_amount_prev
            for task in rec.task_ids:
                for res in task.btp_resource_ids:
                    res._compute_total_resource_time_prev()
                    total += res.total_amount_prev
            rec.provisional_total_amount = total


    
    @api.depends("task_ids.sale_amount")
    def _compute_sale_amount(self):
        for rec in self:
            total = 0
            for t in rec.task_ids:
                total += t.sale_amount
            rec.sale_amount = total

    def compute_sale_amount(self):
        if self.project_id.verou_compute_amount:
            raise ValidationError(
                "Attention, le calcul sur ce projet est vérouiller, veuillez devérouiller avant de relancer le calcul")

        t1 = datetime.now()
        cpt = 1
        list_task_id = []
        self.project_id.compute_supervisor_value()
        self.project_id.compute_fix_cost()
        self.project_id.get_prh()

        activity_child = self.env['project.activity'].search([('parent_id','=',self.id)])
        tasks = self.env['project.task'].search(['|',('activity_id','=',self.id),('activity_id','in',activity_child.ids)])
        if self.project_id.state in ['draft']:
            for task in tasks:
                list_task_id.append(task.id)

            # _logger.info(list_task_id)
            for id in list_task_id:
                task = self.env['project.task'].browse(id)
                task.compute_sale_amount()
                _logger.info("CPT.......TASK ACTIVITY......."+str(cpt))
                cpt += 1
            t2 = datetime.now()
            _logger.info(_("AAAAAAA......Temps exécusion calcul sale amount activity...: .......... ") + str(t2 - t1))
        else:
            raise ValidationError(_("Attention, Projet déjà encours, modification de prix impossible, veuillez changer le status du projet pour continuer"))

    
    @api.depends("task_ids.account_invoice_id", "account_invoice_id", "account_invoice_id")
    def compute_amount_decompte_total(self):
        for rec in self:
            total = 0
            if self.account_invoice_id:
                total += self.account_invoice_id.amount_total
            else:
                for task in self.task_ids:
                    total += task.account_invoice_id.amount_total
            self.amount_decompte_total = total


    @api.depends("date_open", "date_close", "date_previsional_close")
    def _compute_previsional_duration(self):
        for rec in self:
            if rec.date_open and rec.date_previsional_close and rec.date_previsional_close >= rec.date_open:
                rec.previsional_duration = (rec.date_previsional_close - rec.date_open).days  # * rec.env.ref("uom.product_uom_hour").factor

    @api.depends("date_open", "date_close", "date_previsional_close")
    def _compute_duration(self):
        for rec in self:
            if rec.date_open and rec.date_close and rec.date_close >= rec.date_open:
                rec.duration = (rec.date_close - rec.date_open).days



    
    @api.depends("task_ids.real_total_amount")
    def _compute_real_total_amount(self):
        for rec in self:
            total = 0
            for t in rec.task_ids:
                total += t.real_total_amount
            rec.real_total_amount = total


    
    @api.depends("task_ids.resource_planned_hours", "name")
    def _compute_task_planned_hours(self):
        for rec in self:
            nb_hours = 0
            for t in rec.task_ids:
                nb_hours += t.resource_planned_hours
            rec.task_planned_hours = nb_hours

    
    @api.depends("task_ids.resource_planned_hours","task_planned_hours")
    def _compute_task_planned_days(self):
        for rec in self:
            rec.task_planned_days = rec.task_planned_hours / self.env.ref("uom.product_uom_hour").factor

    
    def get_cumul_time_task(self):
        total = 0
        for task in self.task_ids:
            for res in task.btp_resource_ids:
                if res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12] and res.resource_id.id not in [
                    self.env.ref("btp.resource_chauffeur").id]:
                    total += res.get_time_uom_hours(res.uom_id.id, res.total_resource_time_prev)
        self.cumult_time_task = total
        if total == 0:
            return 1
        return total

    
    @api.depends("task_planned_hours", "task_ids.effective_hours")
    def compute_activity_effective_hours(self):
        total_effective = 0
        total = 0
        for task in self.task_ids:
            for time_sheet in task.timesheet_ids:
                total_effective += time_sheet.unit_amount
        # self.write({'effective_hours':total_effective})
        self.effective_hours = total_effective


    @api.depends("effective_hours","task_planned_hours","task_ids.effective_hours")
    def _compute_effective_hours_percent(self):
        for rec in self:
            if rec.task_planned_hours != 0:
                rec.effective_hours_percent = (rec.effective_hours/rec.task_planned_hours) * 100

    
    @api.depends("rate_decompte_advance", "project_id.name")
    def _compute_rate_decompte_rest(self):
        for rec in self:
            rec.rate_decompte_rest = 100 - rec.rate_decompte_advance

    def compute_rate_decompte_advance(self):
        # total_decompte = 0
        decomptes = self.env['decompte.invoice'].search([('project_id', '=', self.id), ('state', '=', 'close')], order="id desc", limit=1)
        for dec in decomptes:
            for line in dec.decompte_invoice_line_ids:
                if line.task_id and line.task_id.quantity !=0:
                    line.task_id.write({'rate_decompte_advance': line.advance_cumul_qty/line.task_id.quantity*100})

        nb = 0
        total = 0
        for t in self.task_ids:
            total += t.rate_decompte_advance
            nb += 1
        if nb != 0:
            self.write({'rate_decompte_advance': total / nb})
        else:
            self.write({'rate_decompte_advance': 0})

    
    @api.depends("name", "task_ids")
    def _compute_task_count(self):
        for activity in self:
            tasks = self.env['project.task'].search([('activity_id', '=', activity.id)])
            activity.task_count = len(tasks)

    
    @api.depends("btp_resource_ids.total_amount_prev")
    def _compute_fix_cost(self):
        for rec in self:
            som = 0
            for fix_c in rec.btp_resource_ids:
                fix_c._compute_total_amount_prev()
                som += fix_c.total_amount_prev
            rec.fix_cost = som
            rec.commune_cost = som

    
    def action_get_activity_child_tree_view(self):
        btp_activity_action = self.env.ref('btp.btp_project_activity_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,
                             'default_parent_id':self.id,
                             'default_responsible_id': self.responsible_id.id,
                             'default_date_open': self.date_open,
                             'default_date_close': self.date_close,
                             'default_partner_id':self.partner_id.id,
                             'default_task_group_id':self.activity_group_id.id,
                             'search_default_state': 1}
        action['display_name'] = 'Sous Activité'
        action['domain'] = str([('project_id', '=', self.project_id.id),('parent_id','=',self.id)])
        return action

    
    def action_get_activity_parent_tree_view(self):
        btp_activity_action = self.env.ref('btp.btp_project_activity_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,
                             'default_responsible_id': self.responsible_id.id,
                             'default_date_open': self.date_open,
                             'default_date_close': self.date_close,
                             'default_partner_id': self.partner_id.id,
                             'search_default_state': 1}
        action['display_name'] = 'Parent'
        action['domain'] = str([('project_id', '=', self.project_id.id), ('id', '=', self.parent_id.id)])
        return action

    
    def _compute_invoice_number(self):
        for rec in self:
            sale = self.env['sale.order'].browse(self.project_id.sale_order_id)
            invoices = self.env['account.move'].search(
                [('project_id', '=', rec.project_id.id), ('invoice_origin', '=', sale.name),('move_type','in',['out_invoice','out_refund'])])
            rec.invoice_number = len(invoices)

    def btp_purchase_action(self):
        purchase_action = self.env.ref('purchase.purchase_form_action')
        action = purchase_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id)])
        return action

    
    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name, 'default_document_nature':self.activity_group_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    
    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)

    
    def action_get_task_tree_view(self):
        btp_task_action = self.env.ref('btp.btp_tasks_action')
        action = btp_task_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,'activity_id':self.id,'default_user_id': self.responsible_id.id}
        action['domain'] = str([('activity_id', 'in', self.ids), ('project_id', '=', self.project_id.id)])
        return action

    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        sale = self.env['sale.order'].browse(self.project_id.sale_order_id)
        action['context'] = {'default_project_id': self.project_id.id,'default_invoice_origin':sale.name}
        action['domain'] = str([('project_id', '=', self.project_id.id),('invoice_origin','=',sale.name)])
        return action

    def btp_alert_control_action(self):
        alert_action = self.env.ref('btp.project_control_alert_action')
        action = alert_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,'default_activity_id':self.id}
        action['domain'] = str([('activity_id','=',self.id)])
        return action

    def get_decompte_invoice_number(self):
        accounts = self.env['account.move'].search([('project_id','=',self.project_id.id),('activity_decompte_id','!=', False),('move_type','in',['out_invoice','out_refund'])])
        nb = len(accounts)
        sale = self.env['sale.order'].browse(self.project_id.sale_order_id)
        if self.project_id and self.project_id.sale_order_id:
            if len(str(nb)) == 1:
                # decompte_number = self.env['ir.sequence'].next_by_code('btp.decompte.number')

                return sale.name +".0"+str(nb+1).upper()
            else:
                return sale.name + "." + str(nb+1).upper()
        else:
            return ""


    def generate_sub_invoice(self, object="", rate=""):
        if object == "activity":  # Ici sur une tâche activité
            if len(self.project_id.sale_order_id) == 0:
                raise ValidationError("Vous devriez générer un devis avant !!")
            sale = self.env['sale.order'].browse(self.project_id.sale_order_id)
            if len(self.account_invoice_id) == 0:  # Facture non encore générer
                invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                              'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                              'invoice_date_due': sale.validity_date,
                                                              'currency_id': sale.currency_id.id,
                                                              'invoice_origin': sale.name,
                                                              'move_type': 'out_invoice',
                                                              'project_id': self.project_id.id,
                                                              'invoice_payment_term_id': sale.payment_term_id.id,
                                                              'journal_id': self.env['account.move']._get_default_journal().id,
                                                              'company_id': sale.company_id.id,
                                                              'activity_decompte_id': self.id,
                                                              })
                self.account_invoice_id = invoice.id
                for line in sale.order_line:
                    if line.name == self.name.upper():
                        invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                    'display_type': 'line_section',
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.id,
                                                                    'item': line.item,
                                                                    })]})
                        break
                task_childs = self.env['project.task'].search([('activity_id', '=', self.id)])  # Taches filles de l'activité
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
                                invoice_line = self.env['account.move.line'].create(
                                    {'product_id': line.product_id.id,
                                     'name': line.name,
                                     'quantity': line.product_uom_qty,
                                     'product_uom_id': line.product_uom.id,
                                     'rate': rate,
                                     'price_unit': round(rate * line.price_unit / 100, 0),
                                     'discount': line.discount,
                                     'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                     'move_id': invoice.id,
                                     'sale_line_id': line.id,
                                     'tax_ids': [(6, 0, line.tax_id.ids)],
                                     'item': line.item
                                     })

                                task.write({'rate_decompte_advance': rate})
                                # task.write({'rate_decompte_advance':task.rate_decompte_advance + rate})

                invoice.write({'decompte_number': self.get_decompte_invoice_number()})
                invoice._recompute_tax_lines()
                invoice.write({'rate_decompte_advance': rate})
                self.project_id.add_coefficient_eloignement_decompte(invoice, rate)
            else:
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
                                                        'price_unit': round(rate * line.price_unit / 100, 0),
                                                        'discount': line.discount,
                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'tax_ids': [(6, 0, line.tax_id.ids)],
                                                        'item': line.item
                                                        })

                                else:
                                    line_invoice.write({'name': line.name,
                                                        'display_type': 'line_section',
                                                        'move_id': invoice.id,
                                                        'sale_line_id': line.id,
                                                        'item': line.item
                                                        })
                    invoice._recompute_tax_lines()
                    invoice.write({'rate_decompte_advance': rate})
                    self.project_id.update_coefficient_eloignement_decompte(invoice, rate)
                self.env.user.notify_info(message=_(u"Décompte activité généré avec succès !"),
                                          title="INFOS", sticky="red")


    # def compute_sale_amount(self):
    #     for rec in self:
    #         rec.project_id.compute_supervisor_value()
    #         rec.project_id.compute_fix_cost()
    #         rec.project_id.get_prh()
    #         for t in rec.task_ids:
    #             t.compute_sale_amount()