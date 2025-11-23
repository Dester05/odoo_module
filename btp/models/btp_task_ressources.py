# -*- coding: utf-8 -*-

'''
Created on 26 Juin. 2019
@author: DESTER
'''


from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from odoo.addons import decimal_precision as dp


import logging
_logger = logging.getLogger(__name__)


class BTPResource(models.Model):
    """
        resource resource
    """

    _name = "resource.resource"
    _inherit = ['resource.resource','portal.mixin', 'mail.thread', 'mail.activity.mixin']

    def _default_uom(self):
        return self.env.ref("uom.product_uom_unit").id


    @api.model
    def create(self, vals_list):
        res = super(BTPResource, self).create(vals_list)
        
        if res.coefficient > 1 or res.coefficient < 0:
            raise exceptions.ValidationError("Vous devriez definir un coefficient d'intervention compris entre 0 et 1")
        return res

    # resource_type = fields.Selection(selection_add=[('financial', 'Financier')] ) # , string=_('Type Resource'),default='user',required=True

    resource_type = fields.Selection(selection_add=[
        ('material', 'Matérial'),
        ('financial', 'Financier')], string=_('Type Resource'),
        ondelete={'material': 'set default', 'financial':'set default'}, required=True)

    category_id = fields.Many2one("resource.category", string=_("Catégorie resource"), help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), default=_default_uom, help="")
    price_unit = fields.Float(string=_("Coût Unitaire"), help="")
    resource_time = fields.Float(string=_("Temps Unitaire"), default=1.0,
                                 store=True, help="Indique le temps global de la ressource sur la tâche")
    uom_2_id = fields.Many2one("uom.uom", string=_("Unité de mésure 2"), default=_default_uom, help="")
    price_unit2 = fields.Float(string=_("Coût Unitaire 2"), help="")
    price_unit_negoicied = fields.Float(string=_("Coût Unitaire négocié"), help="")
    resource_time2 = fields.Float(string=_("Temps Unitaire 2"), default=1.0,
                                 store=True, help="Indique le temps global de la ressource sur la tâche")
    product_id = fields.Many2one("product.product", string=_("Article"), help=u"")
    partner_id = fields.Many2one("res.partner", string=_("Partenaire/Employé"), help="")
    coefficient = fields.Float(string=_("Coefficient d'Intervention"), digits='btp_coef', default=1.0)
    time_efficiency = fields.Float(
        string=_("Facteur d'efficacité"), default=100, required=True,
        help="Ce champ permet de calculer la durée prévue d'un bon de travail sur ce centre de travail. Par exemple, si un ordre de travail prend une heure et que le facteur d'efficacité est de 100%, la durée prévue sera d'une heure. Si le facteur d'efficacité est de 200%, la durée prévue sera de 30 minutes.")
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    account_budget_post_id = fields.Many2one("account.budget.post", string=_("Position/Poste Budgetaire"), index=True,
                                             help="Indique le poste budgetaire de la categorie de ressource")
    analytic_tag_ids = fields.Many2many("account.analytic.tag", string=_("Etiquettes analytiques"), copy=True, help=("Indiques les étiquettes analytiques de la ressource"))
    analytic_line_id = fields.Many2many("account.analytic.line", string=_("Ligne Compte analytique"), copy=True, help=("Indiques la ligne analytiques de la ressource"))

    # === Analytic fields === #
    analytic_line_ids = fields.One2many(
        comodel_name='account.analytic.line', inverse_name='move_line_id',
        string='Ligne Analityc',
    )

    analytic_distribution = fields.Json(
    )  # # add the inverse function used to trigger the creation/update of the analytic lines accordingly (field originally defined in the analytic mixin)


    @api.onchange("account_budget_post_id")
    def onchange_account_budget_post_id(self):
        self.analytic_tag_ids = self.account_budget_post_id.analytic_tag_ids.ids


    # @api.onchange("category_id")
    # def onchange_category_id(self):
    #     self.is_dry_disburse = self.category_id.is_dry_disburse



class BTPCategoryresource(models.Model):
    """
        BTP resource Category
    """

    _name = "resource.category"
    _description = "BTP resource Category"
    _order  = "sequence asc"


    name = fields.Char(string=_("Nom Catégorie"), index=True, translate=True, help="")
    account_budget_post_id = fields.Many2one("account.budget.post", string=_("Position/Poste Budgetaire"), index=True, help="Indique le poste budgetaire de la categorie de ressource")
    sequence = fields.Integer(string=_("Séquence") , default=1, help="Indique la séquence d'une catégorie")
    # is_dry_disburse = fields.Boolean(default=False, string=_("Dépense à debourser"), help="")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)


class BTPBudgetPost(models.Model):

    _inherit = 'account.budget.post'

    analytic_tag_ids = fields.Many2many("account.analytic.tag", string=_("Etiquettes analytiques"), help=("Indiques les étiquettes analytiques de la ressource"))


    @api.model
    def _get_default_expense_account_id(self):
        acc_exp = False
        acc = self.env['account.account'].search([('code','=like','6011%'),('company_id','=',self.env.user.company_id.id)])
        for a in acc:
            acc_exp = a.id
        return acc_exp

    @api.model
    def _get_default_income_account_id(self):
        acc_inc = False
        acc = self.env['account.account'].search(
            [('code', '=like', '7011%'), ('company_id', '=', self.env.user.company_id.id)])
        for a in acc:
            acc_inc = a
        return acc_inc.id

    expense_account_id = fields.Many2one(comodel_name='account.account', default=_get_default_expense_account_id, string='General accounting expense account',
                                         required=False)
    income_account_id = fields.Many2one(comodel_name='account.account', default=_get_default_income_account_id, string='General accounting income account',
                                        required=False)


class BTPTaskResourceSupervisor(models.Model):
    """
        BTP Task resource supervisor
    """

    _name = "btp.task.resource.supervisor"
    _description = "BTP Task resource supervisor"
    _rec_name = "resource_id"

    resource_id = fields.Many2one("resource.resource", string=_("resource"), help="")
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâches de base"), help="")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    task_id = fields.Many2one("project.task", ondelete='cascade', string=_("Tâches"), help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("Projet"), index=True,
                                 help="")  # related="task_id.project_id",  store=True,
    resource_type = fields.Selection([
        ('user', 'Humain'),
        ('material', 'Matériel'),
        ('financial', 'Financier')], string=_('Type Resource'),
        related="resource_id.resource_type", store=True)
    resource_supervised_id = fields.Many2many("resource.resource", string=_("resource supervisé"), help="")
    coefficient = fields.Float(string=_("Coef"), default=1.0, digits='btp_coef', help="Coefficient")
    price_unit = fields.Float(string=_("PU"), default=1.0, help="Prix Unitaire")
    resource_time = fields.Float(string=_("Tps Unit"), default=0.0, digits='btp_coef', compute="_compute_resource_time",
                                      store=True, help="Indique le temps de la ressource superviseur")
    resource_supervised_time = fields.Float(string=_("Tps Res Supervisé"), default=0.0, digits='btp_coef',
                                  help="Indique le temps global de la ressource sur la ressource supervisé")

    amount = fields.Float(string=_("Total"), compute="_compute_amount", store=True )


    def get_resource_supervised_time(self):
        for rec in self:
            btp_resources = self.env['btp.task.resource'].search([('project_id','=',rec.project_id.id),
                                                                  ('task_id', '!=', False),
                                                                  ])
            som = 0
            for res in btp_resources:
                for line in rec.resource_supervised_id:
                    if res.resource_id.id == line.id:
                        som += res.total_resource_time_prev
            rec.resource_supervised_time = som


    @api.depends("resource_supervised_time","coefficient")
    def _compute_resource_time(self):
        for rec in self:
            rec.resource_time = rec.resource_supervised_time * rec.coefficient

    @api.depends("resource_time","price_unit")
    def _compute_amount(self):
        for rec in self:
            rec.amount = rec.price_unit * rec.resource_time



class BTPTaskresource(models.Model):
    """
        BTP Task resource
    """

    _name = "btp.task.resource"
    _description = "BTP Task resource"
    _rec_name = "resource_id"

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspend', "Suspendue"),
        ('finished', "Terminée"),
    ]

    @api.model
    def create(self, vals_list):
        res = super(BTPTaskresource, self).create(vals_list)
        if res.coefficient > 1 or res.coefficient < 0:
            raise exceptions.ValidationError("Vous devriez definir un coefficient d'intervention compris entre 0 et 1")
        if res.task_id:
            res.write({'project_id':res.task_id.project_id.id})
        return res

    resource_id = fields.Many2one("resource.resource", string=_("resource"), help="")
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâches de base"), help="")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    task_id = fields.Many2one("project.task", ondelete='cascade', string=_("Tâches"), help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("BTP Chantier"), index=True, help="") # related="task_id.project_id",  store=True,
    btp_resource_stock_consumed_ids = fields.One2many("btp.resource.stock.consumed", "btp_resource_id", string=_("Consommation Stock"), help="")
    coefficient = fields.Float(string=_("Coef"), default=1.0, digits='btp_coef', help="Coefficient d'intervention de la ressource")
    quantity_unit = fields.Float(string=_("Qté/BQ unitaire"), default=1.0, digits='btp_coef', help="")
    quantity = fields.Float(string=_("Quantité"), default=1.0, help="")
    task_unit_time = fields.Float(string=_("Tps Execution Unit"), related="task_id.task_time_unit", help="")
    quantity_reel = fields.Float(string=_("Quantité Réel"), default=1.0, help="")
    uom_id = fields.Many2one("uom.uom", string=_("UdM"), help="")
    price_unit_prev = fields.Float(string=_("Prix Unit prévu"), help="")
    price_unit_reel = fields.Float(string=_("Prix Unit réel"), help="")
    resource_time_prev = fields.Float(string=_("Tps Unit prévu"), default=1.0, digits='btp_coef', store=True, help="Indique le temps global de la ressource sur la tâche" )
    resource_time_reel = fields.Float(string=_("Tps Unit réel"), default=1.0, digits='btp_coef', store=True, help="Indique le temps global de la ressource sur la tâche" )
    total_resource_time_prev = fields.Float(string=_("Tps prévu total"), digits='btp_coef', compute="_compute_total_resource_time_prev", default=1.0, store=True, help="Indique le temps global de la ressource sur la tâche" )
    total_resource_time_reel = fields.Float(string=_("Tps réel total"), digits='btp_coef', compute="_compute_total_resource_time_reel", default=1.0, store=True, help="Indique le temps global de la ressource sur la tâche" )
    total_amount_prev = fields.Float(string=_("Total prévu"), compute="_compute_total_amount_prev", store=True, index=True, help="")
    total_amount_reel = fields.Float(string=_("Total réel"), compute="_compute_total_amount_reel", store=True, index=True, help="")
    sale_amount = fields.Float(string=_("Prix de vente"), store=True)
    total_sale_amount = fields.Float(string=_("Total Prix de vente"), compute="_compute_total_sale_amount", store=True) # compute="_compute_total_sale_amount", store=True
    rate = fields.Float(string=_("Taux"), default=0.0, help="") # compute="_compute_rate", store=True, readonly=False,
    calendar_id = fields.Many2one("resource.calendar", string=_('Planning resource'),default=lambda self: self.env.company.resource_calendar_id,
        required=True, help="Définir le planning de la resource")
    state = fields.Selection(STATES, string=_("Etat"), default="open", readonly=True,  help="")
    color = fields.Integer(string=_("Couleur"), default=3, compute="_compute_color", store=True)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,  help="")
    category_id = fields.Many2one("resource.category", string=_("Catégorie resource"),related="resource_id.category_id", store=True, help="")
    resource_type = fields.Selection([
        ('user', 'Humain'),
        ('material', 'Matériel'),
        ('financial', 'Financier')], string=_('Type Resource'),
        related="resource_id.resource_type", store=True)
    task_resource_time = fields.Float(string=_("Tps global"), related="task_id.task_time_unit", store=True)
    task_employe_ids = fields.One2many("btp.task.resource.employee", "btp_resource_id",  string=_("Employé"), help="Indique l'employé qui va exécuter la tâche") #"btp_resource_id",
    task_employee_number = fields.Integer(string=_("Nb employé"), default=0, compute="_compute_task_employee_number", store=True, help="")
    resource_effective_hours = fields.Float(string=_("Temps consommé"), compute="_compute_resource_effective_hours",
                                          store=True, help="Indique le cumul de temps consommé de la ressource ressources")
    is_global_resource_project = fields.Boolean(string=_("Ressource global du projet"), default=False)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    # retourne la durée en heure d'une durée et son unité (param: id de l'unité, la valeur_de_la_duree)
    def get_time_uom_hours(self, uom_id, duration):
        t_times = duration
        if self.env.ref("uom.product_uom_day").id == uom_id:
            t_times =  self.env.ref("uom.product_uom_hour").factor * duration
        if self.env.ref("uom.product_uom_hour").id == uom_id:
            t_times = duration
        if self.env.ref("btp.product_uom_minute").id == uom_id:
            t_times = duration / 60
        return t_times

    @api.onchange("resource_id")
    def onchange_resource(self):
        for rec in self:
            rec.resource_type = rec.resource_id.resource_type
            rec.category_id = rec.resource_id.category_id

    @api.onchange("task_id.quantity","task_id.task_time_unit")
    def onchange_task_quantity(self):
        for rec in self:
            rec.coefficient = rec.resource_id.coefficient
            # if rec.resource_id.id in [self.env.ref("btp.resource_ouvrier").id,
            #                            self.env.ref("btp.resource_manoeuvre").id,
            #                            self.env.ref("btp.resource_technicien").id]:
            if rec.resource_id.id in [self.env.ref("btp.resource_ctf_project").id,self.env.ref("btp.resource_ctf_activite").id, self.env.ref("btp.resource_ctf_supervisor").id]: # and rec.task_id
                rec.quantity = 1 # * rec.quantity_unit
            else:
                if rec.task_id:
                    rec.quantity = rec.task_id.quantity # * rec.quantity_unit


    #évaluation temps unitaire prévisionnel pour une ressource
    @api.onchange("resource_id","coefficient", "task_resource_time","task_id.task_time_unit","quantity")
    def onchange_coefficient_prev(self):
        if self.coefficient != 0:
            if self.task_id:
                self.resource_time_prev = self.get_time_uom_hours(self.uom_id.id ,self.task_id.task_time_unit) * self.coefficient * self.quantity * self.quantity_unit
            # else:
            #     self.resource_time_prev = self.get_time_uom_hours(self.uom_id.id ,1) * self.coefficient * self.quantity

    # évaluation temps unitaire réel pour une ressource
    @api.onchange("coefficient", "task_resource_time","task_id.task_time_unit")
    def onchange_coefficient_reel(self):
        if self.coefficient != 0:
            if self.task_id:
                self.resource_time_reel = self.get_time_uom_hours(self.uom_id.id ,self.task_id.task_time_unit) * self.coefficient * self.quantity * self.quantity_unit
            else:
                self.resource_time_reel = self.get_time_uom_hours(self.uom_id.id ,1) * self.coefficient * self.quantity * self.quantity_unit

    # évaluation temps total prévisionnel pour une ressource
    
    @api.depends("resource_time_prev", "task_id.quantity","quantity","coefficient")
    def _compute_total_resource_time_prev(self):
        for rec in self:
            if rec.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                if rec.task_id:
                    rec.resource_time_prev = self.get_time_uom_hours(rec.uom_id.id,rec.task_id.task_time_unit) * rec.coefficient
                # else:
                #     rec.resource_time_prev = self.get_time_uom_hours(rec.uom_id.id,1) * rec.coefficient

                rec.total_resource_time_prev =  rec.resource_time_prev * rec.quantity * rec.quantity_unit # * rec.coefficient #rec.task_id.quantity
            else:
                rec.total_resource_time_prev = 0

    # évaluation temps total réel pour une ressource
    
    @api.depends("resource_time_reel","task_id.quantity","quantity","coefficient")
    def _compute_total_resource_time_reel(self):
        for rec in self:
            rec.total_resource_time_reel =  rec.resource_time_reel #rec.task_id.quantity



    @api.depends("sale_amount","quantity","total_resource_time_prev","coefficient")
    def _compute_total_sale_amount(self):
        for rec in self:
            if rec.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                if not rec.task_id:
                    rec.total_sale_amount = rec.sale_amount * rec.total_resource_time_prev
            else:
                if not rec.task_id:
                    rec.total_sale_amount = rec.quantity * rec.quantity_unit * rec.sale_amount * rec.coefficient


    def compute_price_unit_prev(self):
        for rec in self:
            # if rec.project_id:
            if rec.price_unit_prev == 0 and rec.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]: # and rec.task_id:
                rec.price_unit_prev = rec.resource_id.price_unit

    # évaluation coût total prévisionnel ressource
    
    # @api.depends("coefficient", "price_unit_prev","rate","resource_time_prev", "task_resource_time","task_id.task_time_unit","quantity","task_id.quantity")
    def _compute_total_amount_prev(self):
        for rec in self:
            rec.compute_price_unit_prev()
            rec.onchange_task_quantity()

            if rec.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                rec.total_amount_prev = rec.price_unit_prev * rec.total_resource_time_prev
            else:
                rec.total_amount_prev = rec.price_unit_prev * rec.quantity * rec.quantity_unit *  rec.coefficient


    # évaluation coût total prévisionnel ressource
    
    @api.depends("coefficient", "price_unit_reel", "resource_time_reel","task_id.task_time_unit","quantity")
    def _compute_total_amount_reel(self):
        for rec in self:
            if rec.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                rec.total_amount_reel = rec.price_unit_reel * rec.total_resource_time_reel
            else:
                rec.total_amount_reel = rec.price_unit_reel * rec.quantity * rec.quantity_unit

    # obtenir unité et coût unitaire prévisionnel/réel ressource
    @api.onchange("resource_id")
    def onchange_resource_id(self):
        self.uom_id = self.resource_id.uom_id.id
        self.coefficient = self.resource_id.coefficient
        self.price_unit_prev = self.resource_id.price_unit
        self.price_unit_reel = self.resource_id.price_unit


    def btp_resource_employee_action(self):
        res_emp_action = self.env.ref('btp.btp_task_resource_employee_action')
        # res_emp_action = self.env.ref('btp.btp_task_resource_action')
        action = res_emp_action.read()[0]
        action['context'] = {'default_btp_resource_id': self.id,
                            'default_task_id':self.task_id.id,
                            'default_price_unit':self.price_unit_prev}
        action['domain'] = str([('btp_resource_id', '=', self.id)])
        return action



    def btp_resource_dao_simulation_action(self):
        res_emp_action = self.env.ref('appeldoffre.dao_simulationcost_action')
        action = res_emp_action.read()[0]
        action['context'] = {'default_btp_resource_id': self.id,'default_appeloffre_id':self.project_id.appeloffre_id.id,
                             'default_partner_price': self.price_unit_prev}
        action['domain'] = str([('btp_resource_id', '=', self.id)])
        return action

    def btp_resource_stock_consumed_action(self):
        stock_res_action = self.env.ref('btp.btp_resource_stock_consumed_action')
        action = stock_res_action.read()[0]
        action['context'] = {'default_btp_resource_id': self.id,'default_project_id':self.project_id.id,'default_task_id':self.task_id.id,
                             'default_quantity_consumed': self.quantity,'default_product_id': self.resource_id.product_id.id}
        action['domain'] = str([('btp_resource_id', '=', self.id)])
        return action


    def btp_resource_action(self):
        res_action = self.env.ref('btp.btp_resource_record_wizard_action')
        if self.resource_type in ['user']:
            self._compute_task_employee_number()
            if self.task_employee_number == 0:
                raise ValidationError(_("Attention, vous devriez attacher au moins un employé à la ligne ressource"))
            res_action = self.env.ref('btp.btp_resource_record_wizard_action')
        else:
            res_action = self.env.ref('btp.btp_resource_record_wizard_other_action')
        action = res_action.read()[0]
        action['context'] = {'default_task_resource_id': self.id,
                             'task_resource_id':self.id,
                             'default_project_id':self.project_id.id,
                             'default_task_id':self.task_id.id,
                             'task_id': self.task_id.id,
                             'default_quantity_consumed': self.quantity,
                             'default_price_unit': self.price_unit_prev,
                             'default_product_id': self.resource_id.product_id.id}
        action['domain'] = str([('btp_resource_id', '=', self.id)])
        return action


    
    @api.depends("task_employe_ids")
    def _compute_task_employee_number(self):
        for rec in self:
            rec.task_employee_number = len(rec.task_employe_ids)



    
    @api.depends("task_id.effective_hours")
    def _compute_resource_effective_hours(self):
        for rec in self:
            time_sheet = self.env['account.analytic.line'].search([('task_resource_id','=',rec.id)])
            som = 0
            for t in time_sheet:
                som += t.unit_amount
            rec.resource_effective_hours = som


    def get_cumul_res_prev_amount(self):
        som = 0
        for task in self.project_id.task_ids:
            for res in task.btp_resource_ids:
                if res.resource_id.category_id.id != self.env.ref("btp.btp_resource_cat_fg").id:
                    som += res.total_amount_prev
        return som

    
    @api.depends("price_unit_prev","quantity","coefficient")
    def _compute_rate(self):
        for rec in self:
            if rec.resource_id.category_id.id == self.env.ref("btp.btp_resource_cat_fg").id and rec.project_id.get_cumul_res_prev_amount() != 0:
                rec.rate = (rec.total_amount_prev / rec.project_id.get_cumul_res_prev_amount())*100

    @api.onchange("rate")
    def onchange_rate(self):
        self.quantity = 1
        self.price_unit_prev = self.project_id.get_cumul_res_prev_amount() * self.rate / 100





class BTPSubtaskRessource(models.Model):
    """

    """
    _name = "btp.subtask.resource"
    _description = "BTP Subtask ressource"

    task_id = fields.Many2one("project.task", ondelete='cascade', string=_("Tâche"),index=True, help="")
    resource_id = fields.Many2one("resource.resource", string=_("resource"), help="")
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâches de base"), help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("BTP Chantier"),
                                 related="task_id.project_id", store=True, index=True, help="")
    coefficient = fields.Float(string=_("Coef Intervention"), default=1.0, help="")
    quantity = fields.Float(string=_("Quantitée"), default=1.0, help="")
    uom_id = fields.Many2one("uom.uom", string=_("UdM"), help="")
    price_unit_prev = fields.Float(string=_("Prix Unit prévu"), help="")
    price_unit_reel = fields.Float(string=_("Prix Unit réel"), help="")
    resource_time_prev = fields.Float(string=_("Tps Unit prévu"), default=1.0, store=True,
                                      help="Indique le temps global de la ressource sur la tâche")
    resource_time_reel = fields.Float(string=_("Tps Unit réel"), default=1.0, store=True,
                                      help="Indique le temps global de la ressource sur la tâche")
    total_resource_time_prev = fields.Float(string=_("Tps total"),
                                            default=1.0, store=True,
                                            help="Indique le temps global de la ressource sur la tâche") #compute="_compute_total_resource_time_prev",
    total_resource_time_reel = fields.Float(string=_("Tps total"),
                                            default=1.0, store=True,
                                            help="Indique le temps global de la ressource sur la tâche") #compute="_compute_total_resource_time_reel",
    total_amount_prev = fields.Float(string=_("Total prévu"),  store=True,
                                     index=True, help="") #compute="_compute_total_amount_prev",
    total_amount_reel = fields.Float(string=_("Total réel"),  store=True,
                                     index=True, help="") #compute="_compute_total_amount_reel",
    calendar_id = fields.Many2one("resource.calendar", string=_('Planning resource'), default=lambda self: self.env.company.resource_calendar_id,
                                  required=True, help="Définir le planning de la resource")
    color = fields.Integer(string=_("Couleur"), default=3, store=True)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    category_id = fields.Many2one("resource.category", string=_("Catégorie resource"),
                                  related="resource_id.category_id", store=True, help="")
    resource_type = fields.Selection([
        ('user', 'Humain'),
        ('material', 'Matériel'),
        ('financial', 'Financier')], string=_('Type Resource'),
        related="resource_id.resource_type", store=True)
    task_resource_time = fields.Float(string=_("Tps global"), store=True)
    task_employe_ids = fields.Many2many("btp.task.resource.employee",string=_("Employé"),
                                       help="Indique l'employé qui va exécuter la tâche") # "btp_resource_id",
    task_employee_number = fields.Integer(string=_("Nb employé"), default=0, help="")
    sale_amount = fields.Float(string=_("Prix de vente"), store=True)
    total_sale_amount = fields.Float(string=_("Total Prix de vente"), help="")
    rate = fields.Float(string=_("Taux"), default=0.0, help="")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)




class BTPTaskResourceEmploye(models.Model):
    """

    """
    _name = "btp.task.resource.employee"
    _description = "BTP Task Resource"
    _rec_name = "employee_id"

    btp_resource_id = fields.Many2one("btp.task.resource", ondelete='cascade', string=_("Ressource"), help="")
    employee_id = fields.Many2one("hr.employee", string=_("Employé"), help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), help="")
    price_unit = fields.Float(string=_("Coût Unitaire"), help="")
    task_id = fields.Many2one("project.task", ondelete='cascade', related="btp_resource_id.task_id", store=True, string=_("Tâches"), help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', string=_("Projet"),
                                 related="task_id.project_id", store=True, index=True, help="")

    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)

    @api.onchange("btp_resource_id")
    def onchange_btp_resource_id(self):
        self.uom_id = self.btp_resource_id.uom_id.id
        if self.env.ref("uom.product_uom_day").id == self.uom_id.id and self.env.ref("uom.product_uom_hour").factor != 0:
            self.price_unit = self.btp_resource_id.price_unit_prev / self.env.ref("uom.product_uom_hour").factor
        if self.env.ref("uom.product_uom_hour").id == self.uom_id.id:
            self.price_unit = self.btp_resource_id.price_unit_prev
        if self.env.ref("btp.product_uom_minute").id == self.uom_id.id:
            self.price_unit = self.btp_resource_id.price_unit_prev * 60



