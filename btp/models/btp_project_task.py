# -*- coding: utf-8 -*-

'''
Created on 14 Juin. 2018

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import json
import uuid
from . import integerToWord
import logging
_logger = logging.getLogger(__name__)

class BTPProjectTask(models.Model):
    """

    """
    _inherit = "project.task"
    _order = "sequence asc"

    @api.model
    def create(self, vals_list):
        res = super(BTPProjectTask, self).create(vals_list)
        if len(res.btp_task_id) == 0:
            tsk = self.env["btp.project.task"].create({'name':res.name})
            tsk.loading_default_resource()
            res.write({'btp_task_id':tsk.id})
        return res

    STATES = [
        ('draft', "Brouillon"),
        ('open', "Encours"),
        ('suspended', "Suspendu"),
        ('blocked', "Bloqué"),
        ('close', "Fermé"),
        ('finished', "Terminé"),
    ]


    @api.model
    def _default_task_group_id(self):
        return self.env.ref('btp.group_visibly_single').id

    def _default_uom_task(self):
        return self.env.ref("uom.product_uom_unit").id

    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    btp_resource_ids = fields.One2many("btp.task.resource", "task_id", string=_("Resources"), copy=True ,help="")
    btp_resource_subtask_ids = fields.One2many("btp.subtask.resource", "task_id", string=_("Res Sous Tâches"),  copy=True ,help="")
    provisional_total_amount = fields.Float(string=_("Coût Prévisionnel"), compute="_compute_provisional_total_amount", default=0, store=True)
    provisional_total_amount_unit = fields.Float(string=_("Coût Prévisionnel unitaire"),  default=0,)
    provisional_subtask_amount = fields.Float(string=_("Coût Prévisionnel Sous Tâche"), compute="_compute_provisional_subtask_amount", default=0, store=True)
    provisional_subtask_sale_amount = fields.Float(string=_("Prix Vente Sous Tâche"), compute="_compute_provisional_subtask_amount", default=0, store=True)
    btp_resource_stock_consumed_ids = fields.One2many("btp.resource.stock.consumed", "task_id",
                                                      string=_("Consommation Stock"), help="")

    real_total_amount = fields.Float(string=_("Coût Réel"),  store=True) #compute="_compute_real_total_amount",
    sale_amount = fields.Float(string=_("Prix de vente"), tracking=True, help="Indique le prix de vente de la tâche") #compute="_compute_sale_amount", store=True
    sale_amount_unit = fields.Float(string=_("Prix de vente unitaire"), tracking=True, help="Indique le prix de vente unitaire de la tâche") #compute="_compute_sale_amount", store=True
    sale_amount_generate = fields.Float(string=_("Prix de vente"), help="Indique le prix de vente de la tâche") #compute="_compute_sale_amount", store=True
    # dry_disburse_amount = fields.Float(string=_("déboursé sec"), help="Montant déboursé sec")
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    prh = fields.Float(string=_("PRH"), help="")
    purchase_order_id = fields.Many2one("purchase.order", string=_("Achat"), domain="[('project_id', '=', project_id)]", index=True)
    purchase_line_id = fields.Many2one("purchase.order.line", string=_("Ligne achat"), domain="[  ('state', 'in', ['purchase'])]")

    account_invoice_id = fields.Many2one("account.move", string=_("Facture Decompte"), copy=False, help="")
    invoice_number = fields.Integer(string=_("Nb Decompte"), compute="_compute_invoice_number", help="")
    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    item_chn = fields.Char(string=_("Item chn"), default="1", help="Indique l'ordre d'affichage dans les rapports")
    # task_activity = fields.Boolean(string=_("Tâche Activité"), default=False)

    #Budget
    budget_id = fields.Many2one("crossovered.budget", string=_("Budget associé"),  help="Indique le budget lié au projet") #related="project_id.budget_id", store=True,
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True, help="Indique le poste ou la posotion budgetaire de depense")

    #Tâche de base
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), default=_default_uom_task, help="")
    quantity = fields.Float(string=_("Quantité"), default=1.0, help="")
    quantity_realise = fields.Float(string=_("Quantité réalisée"), default=0.0, help="")
    quantity_reel = fields.Float(string=_("Quantitée Réel"), default=1.0,tracking=True,  help="")
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâche de base"), help="")
    lot_id = fields.Many2one("btp.project.lot.section", string=_("Lot/Section"))
    lot = fields.Char(string=_("Lot/Section Chn"))

    resource_planned_hours = fields.Float(string=_("Heures planifiées"), compute = "_compute_resource_planned_hours",  store=True, help="Indique le cumul de temps des ressources de la tâche")
    resource_planned_days = fields.Float(string=_("Jours planifiés"), compute = "_compute_resource_planned_days",  store=True, help="Indique le cumul de temps des ressources de la tâche")
    date_open = fields.Date(string=_("Date Début"), help="")

    task_time_unit = fields.Float(string=_("Tps exécution unitaire prévisionnel (heure(s))"), help="")
    resource_used_hours = fields.Float(string=_("Heures réalisé"), compute="_compute_resource_used_hours",
                                          store=True, help="Indique le cumul de temps des ressources de la tâche")
    resource_used_days = fields.Float(string=_("Jours réalisé"), compute="_compute_resource_used_days",
                                         store=True, help="Indique le cumul de temps des ressources de la tâche")
    # subtask_count = fields.Integer(string=_("Nb Sous Tâche"), default=0, compute="_compute_subtask_count", store=True, help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help=u"")
    # fix_cost = fields.Float(string=_("coût fixe"), compute="_compute_fix_cost", store=True, help="")

    cumult_time_task = fields.Float(string=_("Cumul Temps Tâche (heure)"), compute="get_cumul_time_task", help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé "), default=0, tracking=True, help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant"), default=100, compute="_compute_rate_decompte_rest", store=True, help="")

    status = fields.Selection(STATES, string=_("Etat"), default="draft", copy=False,
                             tracking=True, help="") # related="project_id.state", store=True,
    execution_methode = fields.Html(string=_("Méthodologie d'exécution"))
    execution_methode_ids = fields.Many2many("btp.task.methodology", string=_("Méthodologies d'exécution"))

    # group de visibilité
    task_group_id = fields.Many2one("group.category.visibly", copy=True,  string=_("Groupe d'accès")) #  default=_default_task_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    task_avenant = fields.Boolean(string=_("Tâche avenant"), default=False)
    is_import = fields.Boolean(string=_("Is Import"), default=False)
    alert_control_ids = fields.One2many("project.control.alert", "task_id", string=_("Liste Alerte du Contrôle"))

    user_id = fields.Many2one("res.users", string=_("Utilisateur"),default=lambda self: self.env.user.id, help="")
    fiche_technique_ressource = fields.Html(string=_("FT"), help="")
    factor_qty_sale_order_check = fields.Boolean(default=False,string=_("Multiplicateur devis check"))

    @api.onchange("project_id")
    def onchange_project_id(self):
        for rec in self:
            rec.analytic_account_id = rec.project_id.analytic_account_id.id
            rec.budget_id = rec.project_id.budget_id.id

    # @api.onchange("task_group_id")
    # def onchange_name_g(self):
    #     self.task_group_id = self.env.ref('btp.group_visibly_single').id

    @api.onchange("sequence")
    def onchange_sequence(self):
        for rec in self:
            rec.item = rec.sequence

    @api.onchange("quantity","task_time_unit")
    def onchange_quantity(self):
        for line in self.btp_resource_ids:
            if line.resource_id.id in [self.env.ref("btp.resource_ctf_project").id,
                                      self.env.ref("btp.resource_ctf_activite").id,
                                      self.env.ref("btp.resource_ctf_supervisor").id] and line.task_id:
                line.quantity = 1
            else:
                line.quantity = self.quantity #* line.quantity_unit

    def set_open(self):
        for rec in self:
            rec.write({'stage_id': self.env.ref("btp.project_stage_data_run").id})
    
    @api.depends("task_group_id")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.task_group_id.group_doc_ids.ids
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


    @api.onchange("effective_hours")
    def set_quantity_realise_task(self):
        for rec in self:
            som = 0
            time_sheets = self.env['account.analytic.line'].search([('task_id','=',rec.id)])
            for tms in time_sheets:
                som += tms.quantity_realise
            rec.write({'quantity_realise': som})

    
    @api.depends("rate_decompte_advance","project_id.name")
    def _compute_rate_decompte_rest(self):
        for rec in self:
            rec.rate_decompte_rest = 100 - rec.rate_decompte_advance


    def compute_activity_effective_hours(self):
        total_effective = 0
        total = 0
        tasks = self.env['project.task'].search([('activity_id','=',self.activity_id.id)])
        for task in tasks:
            for time_sheet in task.timesheet_ids:
                total_effective += time_sheet.effective_hours
        self.activity_id.write({'effective_hours':total_effective})
        return total_effective


    # def _compute_remaining_hours(self):
    #     res = super(BTPProjectTask, self)._compute_remaining_hours()
    #     if self.activity_id:
    #         self.activity_id.compute_activity_effective_hours()
    #     return res

    
    def get_cumul_time_task(self):
        total = 0
        task_child = self.env['project.task'].search([('parent_id', '=', self.id)])
        for task in task_child:
            for res in task.btp_resource_ids:
                if res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12] and res.resource_id.id not in [
                    self.env.ref("btp.resource_chauffeur").id]:
                    total += res.get_time_uom_hours(res.uom_id.id, res.total_resource_time_prev)
        self.cumult_time_task = total
        if total == 0:
            return 1
        return total

    
    # # @api.depends("name","write_date")
    # def _compute_subtask_count(self):
    #     for rec in self:
    #         tasks = self.env['project.task'].search([('parent_id','=',rec.id)])
    #         rec.subtask_count = len(tasks)


    
    def _compute_invoice_number(self):
        for rec in self:
            sale = self.env['sale.order'].browse(self.project_id.sale_id)
            invoices = self.env['account.move'].search([('project_id', '=', rec.project_id.id),('invoice_origin','=',sale.name),('move_type','in',['out_invoice','out_refund'])])
            rec.invoice_number = len(invoices)


    
    def action_get_activity_tree_view(self):
        btp_activity_action = self.env.ref('btp.btp_project_activity_action')
        action = btp_activity_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id, 'default_responsible_id': self.project_id.user_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id),('id','=',self.activity_id.id)])
        return action


    #retourne la durée en heure d'une durée et son unité
    def get_time_uom_hours(self, uom_id, duration):
        t_times = duration
        if self.env.ref("uom.product_uom_day").id == uom_id:
            t_times = self.env.ref("uom.product_uom_hour").factor * duration
        if self.env.ref("uom.product_uom_hour").id == uom_id:
            t_times = duration
        if self.env.ref("btp.product_uom_minute").id == uom_id:
            t_times = duration / 60
        return t_times


    
    # @api.depends("btp_resource_ids.quantity","quantity","btp_resource_ids.coefficient","btp_resource_ids.price_unit_prev")
    def _compute_provisional_total_amount(self):
        for rec in self:
            tasks = self.env['project.task'].search([('parent_id','=',rec.id)])
            total = 0
            for res in rec.btp_resource_ids:
                res._compute_total_amount_prev()
                res._compute_total_resource_time_prev()
                # if res.resource_id.category_id.id in [self.env.ref('btp.btp_resource_cat_fix_cost').id] :

                total += res.total_amount_prev
            for task in tasks:
                task.onchange_quantity()
                for res in task.btp_resource_ids:
                    res._compute_total_amount_prev()
                    res._compute_total_resource_time_prev()
                    # if res.resource_id.category_zid.id in [self.env.ref('btp.btp_resource_cat_fix_cost').id]:
                    total += res.total_amount_prev
            rec.provisional_total_amount = int(total) # + (5 + total % 5)
            if rec.quantity:
                rec.provisional_total_amount_unit = int((total)/rec.quantity) #+ (5 + total % 5)




    # Teste si une ressource est déjà dans une liste de ressources tâches
    def test_res_in_allres(self, res_id):
        test = False
        res = 0
        for t_res in self.btp_resource_ids:
            if t_res.resource_id.id == res_id:
                test = True
                res = t_res
        return test, res

    def get_debourser_sec_task(self):
        if self.activity_id:
            self.activity_id._compute_fix_cost()
        total = 0
        for res in self.btp_resource_ids:
            if res.resource_id.id != self.env.ref('btp.resource_ctf_activite').id and res.resource_id.id != self.env.ref('btp.resource_ctf_project').id and res.resource_id.id != self.env.ref('btp.resource_ctf_supervisor').id:
                total += res.total_amount_prev
        return total

    def get_total_debourser_sec_project(self):
        total = 0
        for task in self.project_id.task_ids:
            for res in task.btp_resource_ids:
                if res.resource_id.id != self.env.ref('btp.resource_ctf_activite').id and res.resource_id.id != self.env.ref('btp.resource_ctf_project').id and res.resource_id.id != self.env.ref('btp.resource_ctf_supervisor').id:
                    total += res.total_amount_prev
        if total == 0:
            return 1
        return total


    def set_activity_sequence_order(self):
        task_activities = self.env['project.activity'].search([('project_id', '=', self.project_id.id)],
                                                          order="sequence asc")
        cpt = 1
        for activity in task_activities:
            activity.write({'item':cpt*10})
            cpt += 1



    def compute_prev_amount(self):
        #Cas  Ajout ressource pour cout fixe deboursable activité
        self._compute_provisional_total_amount()
        debourser_sec_projet = self.get_total_debourser_sec_project()
        debourser_sec_task = self.get_debourser_sec_task()
        for rec in self:
            for res in rec.btp_resource_ids:

                res._compute_total_amount_prev()

                res.onchange_task_quantity()
                res._compute_total_resource_time_prev()

        if self.project_id.state in ['draft']:
            test = self.test_res_in_allres(self.env.ref('btp.resource_ctf_activite').id)
            if self.activity_id and test[0] == True:
                t_res = test[1]
                t_res.write({'quantity':1,'price_unit_prev': round( (self.activity_id.commune_cost / debourser_sec_projet ) * debourser_sec_task ) })
            else:
                if self.activity_id and test[0] == False:
                    btp_task = self.env['btp.task.resource'].create({'resource_id':self.env.ref('btp.resource_ctf_activite').id,
                                                    'quantity':1,
                                                    'uom_id':self.env.ref('btp.resource_ctf_activite').uom_id.id,
                                                    'price_unit_prev': round( (self.activity_id.commune_cost / debourser_sec_projet ) * debourser_sec_task ),
                                                     'project_id':self.project_id.id,
                                                      'total_resource_time_prev':0,
                                                       'task_id':self.id,
                                                    })

            # Cas  Ajout ressource pour cout fixe  deboursable projet
            test2 = self.test_res_in_allres(self.env.ref('btp.resource_ctf_project').id)
            if test2[0] == True:
                t_res = test2[1]
                t_res.write({'quantity': 1, 'price_unit_prev': round( (self.project_id.commune_cost / debourser_sec_projet ) * debourser_sec_task ), })
            else:
                if test2[0] == False:
                    btp_task = self.env['btp.task.resource'].create(
                        {'resource_id': self.env.ref('btp.resource_ctf_project').id,
                         'quantity': 1,
                         'uom_id': self.env.ref('btp.resource_ctf_project').uom_id.id,
                         'price_unit_prev': round( (self.project_id.commune_cost / debourser_sec_projet ) * debourser_sec_task ),
                         'project_id': self.project_id.id,
                         'total_resource_time_prev': 0,
                         'task_id': self.id,
                         })

            # Cas  Ajout ressource pour cout fixe  deboursable projet
            test3 = self.test_res_in_allres(self.env.ref('btp.resource_ctf_supervisor').id)

            if test3[0] == True:
                t_res = test3[1]
                t_res.write({'quantity': 1, 'price_unit_prev':round(
                             (self.project_id.supervisor_cost / debourser_sec_projet) * debourser_sec_task), })
            else:
                if test3[0] == False:
                    btp_task = self.env['btp.task.resource'].create(
                        {'resource_id': self.env.ref('btp.resource_ctf_supervisor').id,
                         'quantity': 1,
                         'uom_id': self.env.ref('btp.resource_ctf_supervisor').uom_id.id,
                         'price_unit_prev': round(
                             (self.project_id.supervisor_cost / debourser_sec_projet) * debourser_sec_task),
                         'project_id': self.project_id.id,
                         'total_resource_time_prev': 0,
                         'task_id': self.id,
                         })

            self._compute_provisional_total_amount()
        else:
            raise ValidationError(_(
                "Attention, Projet déjà encours, modification de prix impossible, veuillez changer le status du projet pour continuer"))
        self._compute_provisional_total_amount()



    def compute_sale_amount(self):
        _logger.info("compute......task......................"+str(self.name))
        self.compute_prev_amount()
        # cumul_time = self.project_id.get_cumul_time_project()
        # cumul_amount = self.project_id.get_cumul_amount_prev_resource()
        self.project_id._compute_prh()

        if self.project_id.verou_compute_amount:
            raise ValidationError(
                "Attention, le calcul sur ce projet est vérouiller, veuillez devérouiller avant de relancer le calcul")

        sle_amount = self.project_id.coef_margin * self.provisional_total_amount
        if sle_amount > 0:
            self.write({'sale_amount_generate':int( sle_amount )})

            if self.quantity != 0:
                sale_amount_unit = round(sle_amount / self.quantity)
                self.write({'sale_amount_unit': sale_amount_unit}) #+ (5 - sale_amount_unit % 5)
                self.write({'sale_amount': (sale_amount_unit) * self.quantity }) #+ (5 - sale_amount_unit % 5)
                self.write({'provisional_total_amount_unit': round(self.provisional_total_amount/self.quantity)})
                self.write({'prh': self.project_id.prh})

            self.env.cr.commit()
        else:
            raise ValidationError(
                "Attention, le montant du calcul doit être un nombre positif supérieur ou égal à zero, auquel cas supprimeé la tache !!!"+str("\\n Tache concerné: "+str(self.name)+"; Activité: "+str(self.activity_id.name)))
        self.env.cr.commit()

    def generate_new_coef_by_sale_order_amount_to_obtain(self):
        for rec in self:
            _logger.info("........generate_new_coef_by_sale_order_amount_to_obtain........inta")
            _logger.info("........task........inta"+str(self.name))
            sale = self.env['sale.order'].browse(self.project_id.sale_id)

            if rec.project_id.sale_id and sale.amount_untaxed != 0 and rec.project_id.sale_order_amount_to_obtain != 0:
                #amount_untaxed to use
                amount_coef = 0
                coef = 0
                amount_with_coef = 0
                amount_total_to_use = 0 #sous total lot ou  HT with coef
                net_to_obtain = self.project_id.sale_order_amount_to_obtain

                # cumul_time = self.project_id.get_cumul_time_project()
                # cumul_amount = self.project_id.get_cumul_amount_prev_resource()

                if self.lot_id:
                    amount_total_to_use = self.project_id.get_amount_subtotal_by_lot(self.lot_id)
                    if self.lot_id.coef_eloigment != 0:
                        amount_data = self.project_id.get_data_line_coef_eloignement_by_lot(self.lot_id)
                        amount_coef = amount_data[1]
                        coef = amount_data[0]
                        amount_with_coef = self.project_id.get_amount_subtotal_by_lot_without_coef(self.lot_id)
                    else:
                        if self.lot_id.fee_supervisor_rate != 0:
                            amount_data = self.project_id.get_data_line_fee_supervisor_by_lot(self.lot_id)
                            amount_coef = amount_data[1]
                            coef = amount_data[0]
                            amount_with_coef = self.project_id.get_amount_subtotal_by_lot_without_coef(self.lot_id)

                    if self.lot_id.coef_eloigment == 0 and self.lot_id.fee_supervisor_rate == 0:
                        amount_data = (0,0)
                        amount_coef = amount_data[1]
                        coef = amount_data[0]
                        amount_with_coef = self.project_id.get_amount_subtotal_by_lot_without_coef(self.lot_id)

                if not self.lot_id:
                    amount_total_to_use = sale.amount_untaxed
                    if self.project_id.coef_eloigment != 0:
                        amount_coef = self.project_id.get_amount_cumul_coef_eloigment_all_lot()
                        coef = self.project_id.coef_eloigment
                        amount_with_coef = self.project_id.get_amount_untaxed_without_coef_eloigment()
                    else:
                        if self.project_id.fee_supervisor_rate != 0:
                            amount_coef = self.project_id.get_amount_cumul_frais_supervision_all_lot()
                            coef = self.project_id.fee_supervisor_rate
                            amount_with_coef = self.project_id.get_amount_untaxed_without_coef_eloigment()

                    if self.lot_id.coef_eloigment == 0 and self.lot_id.fee_supervisor_rate == 0:
                        amount_coef = 0
                        coef = 1
                        amount_with_coef = self.project_id.get_amount_untaxed_without_coef_eloigment()

                #new subtotal or HT with coef
                total_to_obtain = net_to_obtain / (1 + coef/100)

                _logger.info("....coef........." + str(coef))
                _logger.info("....total_to_obtain........." + str(total_to_obtain))
                _logger.info("....amount_total_to_use........." + str(amount_total_to_use))
                _logger.info("....amount_with_coef........." + str(amount_with_coef))

                proportion_generate = (rec.sale_amount / amount_with_coef) * 100

                _logger.info("....net_to_obtain........."+str(net_to_obtain))

                sle_amount_to_obtain = total_to_obtain * proportion_generate / 100
                _logger.info(".......sle_amount_to_obtain.....task..."+str(sle_amount_to_obtain))

                if ( self.project_id.coef_margin * self.provisional_total_amount) != 0:
                    new_coef = sle_amount_to_obtain /self.provisional_total_amount
                    rec.project_id.write({'coef_margin_to_use': new_coef})
                    if new_coef != 0:
                        rec.project_id.write({'margin_rate_to_use': (100 - (100/new_coef)) })

                    self.add_new_coef_project()



    def add_new_coef_project(self):
        for rec in self:
            # id coef 1545
            rate_to_set = 0
            if rec.project_id.margin_rate_to_use - rec.project_id.margin_rate > 0:
                rate_to_set = rec.project_id.margin_rate_to_use - rec.project_id.margin_rate
            else:
                rate_to_set =  (rec.project_id.margin_rate_to_use - rec.project_id.margin_rate)

            rec.project_id.write({'btp_sale_sheet_ids': [(0, 0, {'resource_id': 1545,'rate': rate_to_set})]})


    def get_amount_ressource_time_humain_task(self):
        total = 0
        for rec in self:
            for line in rec.btp_resource_ids:
                if line.resource_id.category_id.id in [self.env.ref('btp.btp_resource_cat_mc').id]:# and line.resource_id.id not in [self.env.ref("btp.resource_chauffeur").id]:
                    if line.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11,12]:
                        total += line.total_resource_time_prev
                    else:
                        total += line.quantity
        return total


    def get_amount_ressource_material_task(self):
        total = 0
        for rec in self:
            for line in rec.btp_resource_ids:
                    # if line.uom_id.category_id.id not in [self.env.ref("uom.uom_categ_wtime").id, 11,12] and line.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id,self.env.ref('btp.resource_ctf_supervisor').id]:
                if line.resource_id.category_id.id not in [self.env.ref('btp.btp_resource_cat_fg').id,self.env.ref('btp.btp_resource_cat_fo').id,self.env.ref('btp.btp_resource_cat_st').id] and line.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id,self.env.ref('btp.resource_ctf_supervisor').id]:
                    total += line.total_amount_prev
                if not line.resource_id.category_id and line.resource_id.id not in [self.env.ref('btp.resource_ctf_activite').id,self.env.ref('btp.resource_ctf_project').id,self.env.ref('btp.resource_ctf_supervisor').id]:
                    total += line.total_amount_prev
        return total


    #Calcul des element des sous tâches d'une tâche activité

    
    @api.depends("btp_resource_subtask_ids")
    def _compute_provisional_subtask_amount(self):
        for rec in self:
            total = 0
            total2 = 0
            for res in rec.btp_resource_subtask_ids:
                total += res.total_amount_prev
                total2 += res.total_sale_amount
            rec.provisional_subtask_amount = total
            rec.provisional_subtask_sale_amount = total2



    
    @api.depends("btp_resource_ids","provisional_total_amount","write_date")
    def _compute_real_total_amount(self):
        for rec in self:
            som = 0
            purchases = self.env['purchase.order.line'].search([('task_id','=',rec.id)])
            for p in purchases:
                som += p.price_subtotal
            rec.real_total_amount = som



    
    @api.depends("btp_resource_ids.coefficient", "btp_resource_ids.price_unit_prev", "name", "quantity")
    def _compute_resource_planned_hours(self):
        for rec in self:
            nb_hours = 0
            for btp_res in rec.btp_resource_ids:
                if btp_res.uom_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                    nb_hours += self.get_time_uom_hours(btp_res.uom_id.id, btp_res.total_resource_time_prev)
            rec.resource_planned_hours = nb_hours



    
    @api.depends("btp_resource_ids.coefficient", "btp_resource_ids.price_unit_reel", "name", "quantity")
    def _compute_resource_used_hours(self):
        for rec in self:
            nb_hours = 0
            for btp_res in rec.btp_resource_ids:
                nb_hours += self.get_time_uom_hours(btp_res.uom_id.id, btp_res.total_resource_time_reel)
            rec.resource_used_hours = nb_hours


    
    @api.depends("resource_planned_hours")
    def _compute_resource_planned_days(self):
        for rec in self:
            nb_res = 0
            for line in rec.btp_resource_ids:
                if line.resource_id.resource_type == 'user':
                    nb_res += 1
            if self.env.ref("uom.product_uom_hour").factor != 0 and nb_res != 0:
                # _logger.info("UOM HOUR....ID....."+str( self.env.ref("uom.product_uom_hour").id))
                # _logger.info("UOM HOUR.....FACTOR...."+str( self.env.ref("uom.product_uom_hour").factor))
                rec.resource_planned_days = rec.resource_planned_hours / (self.env.ref("uom.product_uom_hour").factor * nb_res)


    
    @api.depends("resource_used_hours")
    def _compute_resource_used_days(self):
        for rec in self:
            if self.env.ref("uom.product_uom_hour").factor != 0:
                rec.resource_used_days = rec.resource_used_hours / self.env.ref("uom.product_uom_hour").factor


    def btp_purchase_action(self):
        purchase_action = self.env.ref('purchase.purchase_form_action')
        action = purchase_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id)])
        return action


    @api.onchange("name")
    def onchange_name(self):
        if self.parent_id:
            self.budget_id = self.parent_id.budget_id.id
            self.budget_post_id = self.parent_id.budget_post_id.id
            self.date_deadline = self.parent_id.date_deadline

    @api.onchange('project_id','name')
    def onchange_project_id(self):
        tasks_lines = None
        tasks_lines = self.env['project.task'].search(
            [('project_id', '=', self.project_id.id)])
        return {'domain': {'parent_id': [('id', 'in', tasks_lines.ids)]}}


    def compute_btp_resource_subtask_ids(self):
        subtasks = self.env['project.task'].search([('parent_id','=',self.id)])
        self.sudo().btp_resource_subtask_ids.unlink()
        for task in subtasks:
            for res in task.btp_resource_ids:
                self.write({'btp_resource_subtask_ids': [(0, 0, {'task_id': self.id,
                                                             'resource_id': res.resource_id.id,
                                                             'btp_task_id': res.btp_task_id.id,
                                                             'project_id': self.project_id.id,
                                                             'coefficient': res.coefficient,
                                                             'quantity': res.quantity,
                                                             'uom_id': res.uom_id.id,
                                                             'price_unit_prev': res.price_unit_prev,
                                                             'price_unit_reel': res.price_unit_reel,
                                                             'resource_time_prev': res.resource_time_prev,
                                                             'resource_time_reel': res.resource_time_reel,
                                                             'total_resource_time_prev': res.total_resource_time_prev,
                                                             'total_resource_time_reel':res.total_resource_time_reel,
                                                                 'total_amount_prev':res.total_amount_prev,
                                                                 'total_amount_reel':res.total_amount_reel,
                                                                 'sale_amount_generate':res.sale_amount_generate,
                                                                 'sale_amount':res.sale_amount,
                                                                 'total_sale_amount':res.total_sale_amount,
                                                                 'rate':res.rate,
                                                                 })] })


    #Ajout automatique d'un poste budgetaire si non existant
    def _update_add_line_post_budget(self):
        # Ajout poste budgetaire au budget
        list_id_post = []
        for bdg in self.project_id.budget_id.crossovered_budget_line:
            list_id_post.append(bdg.general_budget_id.id)
        for res in self.btp_resource_ids:
            if res.resource_id.account_budget_post_id.id not in list_id_post:
                self.project_id.budget_id.write(
                    {'crossovered_budget_line': [(0, 0, {'general_budget_id': (res.resource_id.account_budget_post_id.id or 24),
                                                         'unit_price': 1.0,
                                                         'planned_qty': 1,
                                                         'theoritical_consumed_qty': 0,
                                                         'practical_consumed_qty': 0,
                                                         'planned_amount': 0,
                                                         'analytic_account_id': (
                                                                     self.project_id.analytic_account_id.id or False),
                                                         'date_from': self.project_id.budget_id.date_from,
                                                         'date_to': self.project_id.budget_id.date_to})]})
                list_id_post.append(res.resource_id.account_budget_post_id.id)


    #=============================================================================

    # def write(self, vals):
    #     res = super(BTPProjectTask, self).write(vals)
    #     if 'btp_resource_ids' in vals:
    #         self._update_add_line_post_budget()
    #     if self.project_id.state not in ['draft','open']:
    #         raise ValidationError(_("Vous ne pouvez pas modifier un projet qui n'est pas encours ou qui n'est pas en brouillon, veuillez contacter le gestionnaire du projet !"))
    #     return res

    #=============================================================================

    # 
    # @api.depends("btp_resource_ids.total_amount_prev" )
    # def _compute_fix_cost(self):
    #     som = 0
    #     # task_child = self.env['project.task'].search([('parent_id','=',self.id)])
    #     for fix_c in self.btp_resource_ids:
    #         som += fix_c.total_amount_prev
    #     self.fix_cost = som

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id','=',id_product_template)], limit=1)
        return product


    # def add_coefficient_eloignement_decompte(self,invoice, rate):
    #     for line in self.project_id.sale_id.order_line:
    #         if line.name == "COEFFICIENT D'ELOIGNEMENT":
    #             invoice_line = self.env['account.move.line'].create({'name': "COEFFICIENT D'ELOIGNEMENT",
    #                                                                     'display_type': 'line_section',
    #                                                                     'invoice_id': invoice.id,
    #                                                                     'sale_line_id': line.id,
    #                                                                     'item': line.item,
    #                                                                     })
    #         if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
    #             invoice_line = self.env['account.move.line'].create({'product_id': line.product_id.id,
    #                                                                     'name': line.name,
    #                                                                     'quantity': line.product_uom_qty,
    #                                                                     'rate': rate,
    #                                                                     'price_unit': round(
    #                                                                         rate * line.price_unit / 100),
    #                                                                     'discount': line.discount,
    #                                                                     'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
    #                                                                     'invoice_id': invoice.id,
    #                                                                     'sale_line_id': line.id,
    #                                                                     'invoice_line_tax_ids': [
    #                                                                         (6, 0, line.tax_id.ids)],
    #                                                                     'item': line.item,
    #                                                                     })
    #
    # def update_coefficient_eloignement_decompte(self, invoice, rate):
    #     for line in invoice.invoice_line_ids:
    #         if line.name == "COEFFICIENT D'ELOIGNEMENT":
    #             invoice_line = line
    #             invoice_line.write({'name': "COEFFICIENT D'ELOIGNEMENT",
    #                                         'display_type': 'line_section',
    #                                         'invoice_id': invoice.id,
    #                                         'item': line.item,
    #                                         })
    #         if line.product_id.id == self.get_product_product(self.env.ref("btp.prod_c_e").id).id:
    #             invoice_line = line
    #             invoice_line.write({'product_id': line.sale_line_id.product_id.id,
    #                                 'name': line.sale_line_id.name,
    #                                 'quantity': line.sale_line_id.product_uom_qty,
    #                                 'rate': rate,
    #                                 'price_unit': round(
    #                                     rate * line.sale_line_id.price_unit / 100),
    #                                 'discount': line.sale_line_id.discount,
    #                                 'account_id': line.sale_line_id.product_id.categ_id.property_account_income_categ_id.id,
    #                                 'invoice_line_tax_ids': [
    #                                     (6, 0, line.sale_line_id.tax_id.ids)],
    #                                 'item': line.sale_line_id.item,
    #                                 })


    def generate_decompte(self):
        # if self.task_activity == True:
        #     self.generate_sub_invoice(object="activity", rate=100)
        # else:
        self.generate_sub_invoice(object="task", rate=100)

    def generate_sub_invoice(self, object="", rate=""):

        if object == "task": #Ici sur une tâche simple
            if len(self.project_id.sale_id) == 0:
                raise ValidationError("Attention, vous devriez générer un devis !!")
            sale = self.env['sale.order'].browse(self.project_id.sale_id)
            if len(self.account_invoice_id) == 0:  # Facture non encore générer
                invoice = self.env['account.move'].create({'partner_id': sale.partner_id.id,
                                                              'invoice_date': sale.date_order.strftime('%Y-%m-%d'),
                                                              'invoice_date_due': sale.validity_date,
                                                              'currency_id': sale.currency_id.id,
                                                              'invoice_origin': sale.name,
                                                              'project_id': self.project_id.id,
                                                              'invoice_payment_term_id': sale.payment_term_id.id,
                                                              'journal_id': self.env['account.move']._get_default_journal().id,
                                                              'activity_decompte_id': self.activity_id.id, #Id de la tâche
                                                              'company_id': sale.company_id.id,
                                                              })
                self.account_invoice_id = invoice.id

                product = False
                if self.product_id:
                    product = self.product_id
                else:
                    if self.btp_task_id:
                        product = self.btp_task_id.product_id
                for line in sale.order_line:
                    if line.name == self.activity_id.name.upper():
                        invoice.write({'invoice_line_ids': [(0, 0, {'name': line.name,
                                                                    'display_type': 'line_section',
                                                                    'move_id': invoice.id,
                                                                    'sale_line_id': line.id,
                                                                    'item': line.item,
                                                                    })]})
                        break
                for line in sale.order_line:
                    if product.id == line.product_id.id:
                        if line.display_type != 'line_section':
                            invoice_line = self.env['account.move.line'].create({'product_id': line.product_id.id,
                                                                                'name': line.name,
                                                                                'quantity': line.product_uom_qty,
                                                                                    'product_uom_id': line.product_uom.id,
                                                                                    'rate':rate,
                                                                                'price_unit': round(rate * line.price_unit/100, 0),
                                                                                'discount': line.discount,
                                                                                'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                                'move_id': invoice.id,
                                                                                'sale_line_id':line.id,
                                                                                    'tax_ids': [(6,0,line.tax_id.ids)],
                                                                                    'item': line.item
                                                                                })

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
                                                        'rate':rate,
                                                    'price_unit': round(rate * line.price_unit/100, 0),
                                                    'discount': line.discount,
                                                    'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                    'move_id': invoice.id,
                                                        'tax_ids': [(6,0,line.tax_id.ids)],
                                                        'item': line.item
                                                        })

                                else:
                                    line_invoice.write({'name': line.name,
                                                        'display_type': 'line_section',
                                                        'move_id': invoice.id,
                                                        'sale_line_id': line.id,
                                                        'item': line.item
                                                        })
                    invoice.write({'decompte_number': self.get_decompte_invoice_number()})
                    invoice._recompute_tax_lines()
                    invoice.write({'rate_decompte_advance': rate})
                    self.project_id.update_coefficient_eloignement_decompte(invoice, rate)
                self.env.user.notify_info(message=_(u"Décompte tâche généré avec succès !"),
                                          title="INFOS", sticky="red")
        return {}


    def btp_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        sale = self.env['sale.order'].browse(self.project_id.sale_id)
        action['context'] = {'default_project_id': self.project_id.id,'default_invoice_origin':sale.name}
        action['domain'] = str([('project_id', '=', self.project_id.id),('invoice_origin','=',sale.name)])
        return action

    def btp_stock_consumed_action(self):
        stock_consumed_action = self.env.ref('btp.btp_resource_stock_consumed_action')
        action = stock_consumed_action.read()[0]
        action['context'] = {'default_task_id':self.id,'default_project_id': self.project_id.id,'default_activity_id':self.activity_id.id}
        action['domain'] = str([('task_id','=',self.id),('project_id', '=', self.project_id.id),('activity_id','=',self.activity_id.id)])
        return action


    def btp_alert_control_action(self):
        alert_action = self.env.ref('btp.project_control_alert_action')
        action = alert_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,'default_activity_id':self.activity_id.id,'default_task_id':self.id}
        action['domain'] = str([('task_id','=',self.id)])
        return action


    def get_decompte_invoice_number(self):
        accounts = self.env['account.move'].search([('project_id','=',self.project_id.id),('activity_decompte_id','!=', False),('move_type','in',['out_invoice','out_refund'])])
        nb = len(accounts)
        if self.project_id and self.project_id.sale_id:
            if len(str(nb)) == 1:
                # decompte_number = self.env['ir.sequence'].next_by_code('btp.decompte.number')
                return self.project_id.sale_id.name +".0"+str(nb+1).upper()
            else:
                return self.project_id.sale_id.name + "." + str(nb+1).upper()
        else:
            return ""


    def action_get_detail_price_view(self):
        detail_price_action = self.env.ref('btp.project_price_detail_action')
        action = detail_price_action.read()[0]
        action['context'] = {'default_project_id': self.project_id.id,
                             'default_task_id':self.id,
                             'default_activity_id':self.activity_id.id}
        action['domain'] = str([('project_id', '=', self.project_id.id),('task_id','=',self.id)])
        return action

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn


class BTPTask(models.Model):
    """
    Banque des tâches
    """

    _name = "btp.project.task"
    _description = "BTP Project Task"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    @api.model
    def default_uom_id(self):
        return self.env.ref("uom.product_uom_unit").id

    @api.model
    def create(self, vals_list):
        res = super(BTPTask, self).create(vals_list)
        if len(res.product_id) == 0:
            product = self.env['product.product'].create({'name':res.name,
                                                          'type':'service'})
            res.write({'product_id':product.id})

            product.product_tmpl_id.write({'uom_id': res.uom_id.id,
                                           'uom_po_id': res.uom_id.id, })
        return res


    name = fields.Char(string=_("Tâches Unitaire"), index=True,tracking=True, help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure Tâche"),  default=default_uom_id , help="")
    uom_time_resource_id = fields.Many2one("uom.uom", string=_("Unité de temps"), default=default_uom_id , help="")
    quantity = fields.Float(string=_("Quantité"), tracking=True, help="") #default=1.0,
    price_unit = fields.Float(string=_("Coût Unitaire"),default=0.0, tracking=True, help="")
    state = fields.Selection([('open','Ouvert'),('close','Certifié')], default="open", help="")
    time_unit = fields.Float(string=_("Temps exécution Unitaire (hrs)"), default=1.0,
                                 store=True, help="Indique le temps unitaire d'execution de la tâche")
    resource_ids = fields.One2many("task.resource.line", "btp_task_id", string=_("Ressources"), copy=True, help="")
    description = fields.Html(string=_('Description'))
    execution_methode = fields.Html(string=_("Méthodologie d'exécution"))
    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env.user.company_id)
    task_activity = fields.Boolean(string=_("Est Une Activité"), default=False)
    nature = fields.Selection([('task','Tâche'),('activity','Activité')], string=_("Nature"), default='task', compute="_compute_task_activity", store=True, help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help=u"")
    tag_ids = fields.Many2many("project.tags", string=_("Etiquette"), help="Indique l'étiquette du projet")
    provisional_total_amount = fields.Float(string=_("Coût Prévisionnel"), compute="_compute_provisional_total_amount",
                                            default=0, store=True)
    resource_planned_hours = fields.Float(string=_("Heures planifiées"), compute="_compute_resource_planned_hours",
                                          store=True, help="Indique le cumul de temps des ressources de la tâche")
    resource_planned_days = fields.Float(string=_("Jours planifiés"), compute="_compute_resource_planned_days",
                                         store=True, help="Indique le cumul de temps des ressources de la tâche")
    sequence = fields.Integer(string=_("Séquence"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    sequence_chn = fields.Char(string=_("Séquence chn"), default="1", help="Indique l'ordre d'affichage dans les rapports")
    is_macro_activity = fields.Boolean(default=False, string=_("Activité mère"))
    is_import = fields.Boolean(string=_("Is Import"), default=False)
    execution_methode_ids = fields.One2many("btp.task.methodology", "btp_task_id", string=_("Méthodologies d'exécution"))
    fiche_technique_ressource = fields.Html(string=_("FT"), help="")

    # @api.onchange("resource_ids")
    # def onchange_resource_ids(self):
    #     som = 0
    #     for r in self.resource_ids:
    #         som += r.time_unit
    #     self.time_unit = som

    
    @api.depends("task_activity")
    def _compute_task_activity(self):
        for rec in self:
            if rec.task_activity:
                rec.nature = "activity"
            else:
                rec.nature = "task"

    def set_open(self):
        for rec in self:
            rec.state = "open"

    def set_close(self):
        for rec in self:
            rec.state = "close"

    def loading_default_resource(self):
        if len(self.resource_ids) < 2:
            self.write({'resource_ids':[(0,0, {'resource_id':self.env.ref('btp.resource_manoeuvre').id,
                                               'uom_coast_id':self.env.ref('btp.resource_manoeuvre').uom_id.id,
                                               'price_unit':self.env.ref('btp.resource_manoeuvre').price_unit,
                                               'uom_time_resource_id':self.env.ref("uom.product_uom_hour").id,
                                               'time_unit':self.time_unit}),
                                        (0, 0, {'resource_id': self.env.ref('btp.resource_ouvrier').id,
                                          'uom_coast_id': self.env.ref('btp.resource_ouvrier').uom_id.id,
                                          'price_unit': self.env.ref('btp.resource_ouvrier').price_unit,
                                          'uom_time_resource_id': self.env.ref("uom.product_uom_hour").id,
                                          'time_unit': self.time_unit}),
                                        (0, 0, {'resource_id': self.env.ref('btp.resource_technicien').id,
                                          'uom_coast_id': self.env.ref('btp.resource_technicien').uom_id.id,
                                          'price_unit': self.env.ref('btp.resource_technicien').price_unit,
                                          'uom_time_resource_id': self.env.ref("uom.product_uom_hour").id,
                                          'time_unit': self.time_unit})
                                         ] })

    @api.onchange("quantity")
    def onchange_quantity(self):
        for rec in self:
            for btp_res in rec.resource_ids:
                if btp_res.uom_time_resource_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                    btp_res.quantity = rec.quantity


    @api.depends("resource_ids.quantity", "quantity", "resource_ids.coefficient",
                 "resource_ids.price_unit")
    def _compute_provisional_total_amount(self):
        for rec in self:
            total = 0
            # rec.onchange_quantity()
            for res in rec.resource_ids:
                res._compute_total_amount_prev()
                total += res.total_amount_prev
            rec.provisional_total_amount = total
            rec.product_id.write({'standard_price':total})



    @api.depends("resource_ids.coefficient", "resource_ids.price_unit", "name", "quantity")
    def _compute_resource_planned_hours(self):
        for rec in self:
            nb_hours = 0
            for btp_res in rec.resource_ids:
                if btp_res.uom_time_resource_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                    nb_hours += self.get_time_uom_hours(btp_res.uom_time_resource_id.id, btp_res.total_resource_time_prev)
            rec.resource_planned_hours = nb_hours



    @api.depends("resource_planned_hours")
    def _compute_resource_planned_days(self):
        for rec in self:
            if self.env.ref("uom.product_uom_hour").factor != 0:
                rec.resource_planned_days = rec.resource_planned_hours / self.env.ref("uom.product_uom_hour").factor

    # retourne la durée en heure d'une durée et son unité
    def get_time_uom_hours(self, uom_id, duration):
        t_times = duration
        if self.env.ref("uom.product_uom_day").id == uom_id:
            t_times = self.env.ref("uom.product_uom_hour").factor * duration
        if self.env.ref("uom.product_uom_hour").id == uom_id:
            t_times = duration
        if self.env.ref("btp.product_uom_minute").id == uom_id:
            t_times = duration / 60
        return t_times


    def write(self, vals):
        res = super(BTPTask, self).write(vals)
        if 'state' not in vals and self.state == 'close':
            # self.env.user.notify_ValidationError(message=_(u"Certaines tâche nécessite l'approbation de la hierachie avant d'être modifiée !"), title="ATTENTION", sticky="red")
            raise ValidationError("Désolé, vous ne pouvez pas modifier une tâche déjà validée, veuillez contacter le responsable projet")
        return res

    def get_tag_chn(self):
        tag_chn = ""
        for tag in self.tag_ids:
            tag_chn = tag_chn + tag.name + " / "
        return tag_chn


class BTPProjectTaskTemplate(models.Model):
    """
    """
    _name = "btp.project.task.template"
    _description = "BTP Project Task Template"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    name = fields.Char(string=_("Nom"), translate=True, help="")
    subtask = fields.Boolean(string=_("Modèle Activité"), default=False)
    btp_task_parent_id = fields.Many2one("btp.project.task", string=_("Activité"), help="")
    btp_task_ids = fields.Many2many("btp.project.task", string=_("Liste des tâches"), domain=[('task_activity','=',False)], help="")
    btp_task_count = fields.Integer(string=_("Nombre Tâches"), compute="_compute_btp_task_count")
    btp_activity_parent_id = fields.Many2one("btp.project.task", string=_("Activité Parent"), domain=[('task_activity','=',True)] )
    tag_ids = fields.Many2many("project.tags", string=_("Etiquette"), help="Indique l'étiquette du projet")


    @api.depends("btp_task_ids")
    def _compute_btp_task_count(self):
        for rec in self:
            rec.btp_task_count = len(rec.btp_task_ids)



    @api.onchange("btp_task_parent_id")
    def onchange_btp_task_parent_id(self):
        self.name = self.btp_task_parent_id.name





class BTPTaskRessourceLine(models.Model):
    """

    """
    _name = "task.resource.line"
    _description = "BTP Task ressource Line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _rec_name = "resource_id"


    @api.model
    def default_uom_id(self):
        return self.env.ref("uom.product_uom_hour").id

    btp_task_id = fields.Many2one("btp.project.task",  string=_("Tâche")) #ondelete='cascade',
    resource_id = fields.Many2one("resource.resource", string=_("Ressource"), tracking=True, help="")
    uom_coast_id = fields.Many2one("uom.uom", string=_("Unité coût"),  default=default_uom_id , help="")
    price_unit = fields.Float(string=_("Prix Unit prévu"), default=0.0, help="")
    uom_time_resource_id = fields.Many2one("uom.uom", string=_("Unité durée"), default=default_uom_id, help="")
    time_unit = fields.Float(string=_("Tps exécution unitaire (hrs)"), related="btp_task_id.time_unit",
                             store=True, help="Indique le temps global de la ressource sur la tâche")
    quantity = fields.Float(string=_("Quantité"),  help="") #default=1.0,
    coefficient = fields.Float(string=_("Coef"), related="resource_id.coefficient", digits='btp_coef', store=True, help="")

    # price_unit_prev = fields.Float(string=_("Prix Unit prévu"), help="")
    resource_time_prev = fields.Float(string=_("Tps Unit prévu"), store=True,digits='btp_coef',
                                      help="Indique le temps global de la ressource sur la tâche")
    total_resource_time_prev = fields.Float(string=_("Tps prévu total"), compute="_compute_total_resource_time_prev",
                                             store=True, digits='btp_coef',
                                             help="Indique le temps global de la ressource sur la tâche")

    total_amount_prev = fields.Float(string=_("Total prévu"), compute="_compute_total_amount_prev", store=True,
                                     index=True, help="")
    sale_amount = fields.Float(string=_("Prix de vente"), store=True)

    total_sale_amount = fields.Float(
        string=_("Total Prix de vente"))  # compute="_compute_total_sale_amount", store=True

    category_id = fields.Many2one("resource.category", string=_("Catégorie resource"),
                                  related="resource_id.category_id", store=True, help="")
    resource_type = fields.Selection([
        ('user', 'Humain'),
        ('material', 'Matériel'),
        ('financial', 'Financier')], string=_('Type Resource'),
        related="resource_id.resource_type", store=True)
    # task_resource_time = fields.Float(string=_("Tps global"), related="task_id.task_time_unit", store=True)


    currency_id = fields.Many2one('res.currency', related="company_id.currency_id", string="Currency", readonly=True)
    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env.user.company_id)


    @api.onchange("resource_id")
    def onchange_resource_id(self):
        for rec in self:
            rec.price_unit = rec.resource_id.price_unit
            rec.coefficient = rec.resource_id.coefficient
            rec.uom_time_resource_id = rec.resource_id.uom_id.id


    @api.onchange("btp_task_id.quantity")
    def onchange_project_task_quantity(self):
        for rec in self:
            if rec.uom_time_resource_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id, 11, 12]:
                rec.quantity = rec.btp_task_id.quantity


    # évaluation temps unitaire prévisionnel pour une ressource
    @api.onchange("resource_id", "coefficient", "time_unit", "btp_task_id.time_unit", "quantity")
    def onchange_coefficient_prev(self):
        if self.coefficient != 0:
            self.resource_time_prev = self.get_time_uom_hours(self.uom_time_resource_id.id,self.btp_task_id.time_unit) * self.coefficient * self.quantity


    @api.depends("resource_time_prev", "btp_task_id.quantity", "quantity","time_unit")
    def _compute_total_resource_time_prev(self):
        for rec in self:
            if rec.uom_time_resource_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                rec.resource_time_prev = self.get_time_uom_hours(rec.uom_time_resource_id.id,rec.btp_task_id.time_unit) * rec.coefficient
                rec.total_resource_time_prev = rec.resource_time_prev * rec.quantity  # rec.task_id.quantity
            else:
                rec.total_resource_time_prev = 0


    @api.depends("coefficient", "price_unit", "resource_time_prev", "time_unit",
                 "btp_task_id.time_unit", "quantity", "btp_task_id.quantity")
    def _compute_total_amount_prev(self):
        for rec in self:
            if rec.uom_time_resource_id.category_id.id in [self.env.ref("uom.uom_categ_wtime").id,11,12]:
                rec.total_amount_prev = rec.price_unit * rec.total_resource_time_prev
            else:
                rec.total_amount_prev = rec.price_unit * rec.quantity


    # retourne la durée en heure d'une durée et son unité (param: id de l'unité, la valeur_de_la_duree)
    def get_time_uom_hours(self, uom_id, duration):
        t_times = duration
        if self.env.ref("uom.product_uom_day").id == uom_id:
            t_times = self.env.ref("uom.product_uom_hour").factor * duration
        if self.env.ref("uom.product_uom_hour").id == uom_id:
            t_times = duration
        if self.env.ref("btp.product_uom_minute").id == uom_id:
            t_times = duration / 60
        return t_times



class BtpTaskMethodologie(models.Model):

    _name = "btp.task.methodology"
    _description = "Methodelogie d'execution taches"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    name = fields.Char(string=_("Libellé"), index=True, default="New", compute="_compute_name", store= True, tracking=True, help="")
    methodologie = fields.Html(string=_("Méthodologie de mise en Oeuvre"), help="")
    outillage = fields.Html(string=_("Outillage Nécessaire"), help="")
    type_personnel = fields.Html(string=_("Type de personnel"))
    personnel_control = fields.Html( string=_("Contrôleur Interne"),)
    meteriaux_use = fields.Html(string=_("Matériaux Utilisés"), )
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâche Banque"),tracking=True, help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), tracking=True, help="")
    project_id = fields.Many2one("project.project", string=_("Projet"),tracking=True, help="")

    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env.user.company_id)

    @api.depends("btp_task_id")
    def _compute_name(self):
        for rec in self:
            if rec.btp_task_id:
                rec.name = "Méthodologie "+(rec.btp_task_id.name or "")
