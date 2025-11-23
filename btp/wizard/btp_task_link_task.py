# -*- coding: utf-8 -*-

'''
Created on 15 Juil. 2019
@author: DESTER
'''


from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)


class BTPTaskLinkTaskResource(models.TransientModel):
    """

    """
    _name = "btp.task.link.task"
    _description = "Btp Task link Task"

    TYPE_TASK_LINK = [
        ("task", "Une Tâche"),
        ("task_template", "Block Tâches/Activité"),
    ]

    name = fields.Char(string=_("Nom"))
    date_deadline = fields.Date(string=_("Date limite"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="Indique le projet concerné par la Taĉhe ")
    activity_id = fields.Many2one("project.activity", string=_("Activité Existante"), help="Indique l'activité concerné par la Taĉhe ")
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâche de base"), help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mesure Tâche"), help="")
    quantity = fields.Float(string=_("Quantité"), help="")
    type_task_link = fields.Selection(TYPE_TASK_LINK, string=_("Type Ajout"), default="task", help="")
    template_task_ids = fields.Many2many("btp.project.task.template",  string=_("Activité/Block Tâches"))
    template_task_id = fields.One2many("btp.task.link.activity", "link_task_id", string=_("Activité/Block Tâches"))
    resource_ids = fields.Many2many("task.resource.line", string=_("Ressources"), help="")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la posotion budgetaire de depense")
    task_avenant = fields.Boolean(string=_("Tâche avenant"), default=False)
    sequence = fields.Integer(string=_("Séquence/Item"), default=1, help="")
    lot_section_id = fields.Many2one("btp.project.lot.section", string=_("Lot/Section"), help="")

    @api.onchange("btp_task_id")
    def onchange_btp_task_id(self):
        for rec in self:
            rec.name = rec.btp_task_id.name
            rec.date_deadline = rec.project_id.date_close
            if rec.btp_task_id.uom_id:
                rec.uom_id = rec.btp_task_id.uom_id.id
                rec.resource_ids = rec.btp_task_id.resource_ids.ids


    def loading_template_link_activity_view(self):
        for rec in self:
            for line in rec.template_task_ids:
                rec.template_task_id.write({'btp_task_activity_id':line.id,'quantity':1})


    @api.onchange("template_task_id")
    def onchange_template_task_id(self):
        for rec in self:
            if rec.type_task_link == "task_template":
                rec.name = "CHARGEMENT MODELE DE TACHES"

    def action_get_template_link_activity_view(self):
        template_link_action = self.env.ref('btp.action_template_link_activity')
        action = template_link_action.read()[0]
        action['context'] = {'default_link_task_id':self.id}
        action['domain'] = str([('link_task_id', '=', self.id)])
        return action

    def validate(self):
        for record in self:
            # if record.project_id.budget_id.state in ['draft','check']:
            #     self.env.user.notify_info(message=_(u"Le Budget attaché à ce projet n'est pas encore validé !"),
            #                               title="ATTENTION", sticky="red")
            activity_obj = False
            if record.type_task_link == "task":
                if record.activity_id:
                    activity_obj = record.activity_id.id
                task = self.env["project.task"].create({'name':record.btp_task_id.name,
                                             'project_id':record.project_id.id,
                                             'activity_id':activity_obj,
                                             'uom_id':record.uom_id.id,
                                             'quantity':record.quantity,
                                             'tag_ids':record.btp_task_id.tag_ids.ids,
                                             'btp_task_id': record.btp_task_id.id,
                                             'task_time_unit': record.btp_task_id.time_unit,
                                             'partner_id':record.project_id.partner_id.id,
                                             'user_id':record.project_id.user_id.id,
                                             'date_deadline': record.date_deadline,
                                             'task_avenant': record.task_avenant,
                                             'item': record.btp_task_id.sequence,
                                             'item_chn': record.btp_task_id.sequence_chn,
                                             'description':record.btp_task_id.description,
                                             'budget_post_id':record.budget_post_id.id})
                total_time = 0
                #Methodologie
                if len(record.btp_task_id.execution_methode_ids) != 0:
                    for method in record.btp_task_id.execution_methode_ids:
                        task.write({'execution_methode_ids': [(4, method.id)]})

                for res in record.resource_ids:
                    price_unit = res.price_unit
                    resource_time = res.time_unit
                    total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                    task.write({'btp_resource_ids': [(0, 0, {'task_id':task.id,
                                                            'resource_id':res.resource_id.id,
                                                            'btp_task_id':record.btp_task_id.id,
                                                            'project_id':record.project_id.id,
                                                            'coefficient':res.resource_id.coefficient,
                                                             'quantity_unit': res.quantity,
                                                             'quantity': res.quantity,
                                                            'uom_id': res.uom_time_resource_id.id,
                                                            'price_unit_prev':price_unit,
                                                            'price_unit_reel':price_unit,
                                                            'sale_amount':price_unit * (1+(record.project_id.margin_rate/100)),
                                                            'resource_time_prev':resource_time,
                                                             'resource_time_reel':resource_time,} )] })
                # task.write({'task_time_unit':total_time})
                #Ajout poste budgetaire au budget
                list_id_post = []
                for bdg in record.project_id.budget_id.crossovered_budget_line:
                    list_id_post.append(bdg.general_budget_id.id)
                for res in record.resource_ids:
                    if res.resource_id.account_budget_post_id and res.resource_id.account_budget_post_id.id not in list_id_post:
                        record.project_id.budget_id.write({'crossovered_budget_line':[(0, 0, {'general_budget_id':res.resource_id.account_budget_post_id.id,
                                                                                            'unit_price': 1.0,
                                                                                            'planned_qty': 1,
                                                                                            'theoritical_consumed_qty': 0,
                                                                                            'practical_consumed_qty': 0,
                                                                                            'planned_amount': 0,
                                                                                            'analytic_account_id':(record.project_id.analytic_account_id.id or False),                                                                                   'date_from':record.project_id.budget_id.date_from,
                                                                                            'date_to':record.project_id.budget_id.date_to} )]})
                        list_id_post.append(res.resource_id.account_budget_post_id.id)



            if record.type_task_link == "task_template":
                for activity in record.template_task_id:
                    for template_task in activity.btp_task_activity_id:
                        if template_task.subtask == False: #Template sans tache parent
                            if record.activity_id:
                                activity_obj = record.activity_id.id
                            for btp_task in template_task.btp_task_ids:
                                task = self.env["project.task"].create({'name': btp_task.name,
                                                                        'project_id': record.project_id.id,
                                                                        'activity_id': activity_obj,
                                                                        'uom_id': btp_task.uom_id.id,
                                                                        'item': btp_task.sequence,
                                                                        'item_chn': btp_task.sequence_chn,
                                                                        # 'quantity': activity.quantity,
                                                                        'quantity': btp_task.quantity,
                                                                        'tag_ids': btp_task.tag_ids.ids,
                                                                        'task_time_unit': btp_task.time_unit,
                                                                        'partner_id': record.project_id.partner_id.id,
                                                                        'user_id': record.project_id.user_id.id,
                                                                        'btp_task_id': btp_task.id,
                                                                        'lot_id': self.lot_section_id.id,
                                                                        'date_deadline': record.date_deadline,
                                                                        'description':btp_task.description,
                                                                        'budget_post_id': record.budget_post_id.id})
                                total_time = 0
                                # Methodologie
                                if len(btp_task.execution_methode_ids) != 0:
                                    for method in btp_task.execution_methode_ids:
                                        task.write({'execution_methode_ids': [(4, method.id)]})

                                for res in btp_task.resource_ids:
                                    total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                                    price_unit = res.price_unit
                                    resource_time = res.time_unit
                                    task.write({'btp_resource_ids': [(0, 0, {'task_id': task.id,
                                                                             'resource_id': res.resource_id.id,
                                                                             'btp_task_id': btp_task.id,
                                                                             'project_id': record.project_id.id,
                                                                             'coefficient':res.resource_id.coefficient,
                                                                             'quantity_unit':res.quantity,
                                                                             'quantity':res.quantity,
                                                                             'uom_id': res.uom_time_resource_id.id,
                                                                             'price_unit_prev': price_unit,
                                                                             'price_unit_reel': price_unit,
                                                                             'sale_amount': price_unit * (1 + (record.project_id.margin_rate / 100)),
                                                                             'resource_time_prev': resource_time,
                                                                             'resource_time_reel': resource_time})]})
                                # task.write({'task_time_unit': total_time})

                        if template_task.subtask == True:  # Template avec tache parent (Activité et sous tâche)
                            activity_parent = False
                            if template_task.btp_activity_parent_id:
                                activity_parent_ob = self.env["project.activity"].search([('btp_task_id','=',template_task.btp_activity_parent_id.id),('project_id','=',self.project_id.id)],limit=1)
                                if not activity_parent_ob:
                                    activity_parent_ob = self.env["project.activity"].create(
                                        {'name': template_task.btp_activity_parent_id.name,
                                         'project_id': record.project_id.id,
                                         # 'uom_id': template_task.btp_task_parent_id.uom_id.id,
                                         # 'quantity': 1.0,
                                         'partner_id': record.project_id.partner_id.id,
                                         'responsible_id': record.project_id.user_id.id,
                                         'date_open': record.project_id.date_open,
                                         'date_close': record.project_id.date_close,
                                         'btp_task_id': template_task.btp_activity_parent_id.id,
                                         'sequence': record.sequence,  # template_task.btp_task_parent_id.sequence,
                                         'item': template_task.btp_activity_parent_id.sequence,
                                         'item_chn': template_task.btp_activity_parent_id.sequence_chn,
                                         'budget_post_id': record.budget_post_id.id,
                                         'lot_id': self.lot_section_id.id,
                                         })  # 'task_activity':True
                                    activity_parent = activity_parent_ob.id

                                else:
                                    activity_parent = activity_parent_ob.id
                            task_parent = self.env["project.activity"].create({'name': template_task.btp_task_parent_id.name,
                                                                        'project_id': record.project_id.id,
                                                                        # 'uom_id': template_task.btp_task_parent_id.uom_id.id,
                                                                        # 'quantity': 1.0,
                                                                        'partner_id': record.project_id.partner_id.id,
                                                                        'responsible_id': record.project_id.user_id.id,
                                                                        'date_open': record.project_id.date_open,
                                                                        'date_close': record.project_id.date_close,
                                                                        'btp_task_id': template_task.btp_task_parent_id.id,
                                                                        'sequence': template_task.btp_task_parent_id.sequence,#record.sequence, #
                                                                         # 'item': record.sequence,
                                                                         'item': template_task.btp_task_parent_id.sequence,
                                                                         'item_chn': template_task.btp_task_parent_id.sequence_chn,
                                                                        'budget_post_id': record.budget_post_id.id,
                                                                        'parent_id': activity_parent,
                                                                               'lot_id': self.lot_section_id.id,
                                                                         }) #'task_activity':True
                            self.lot_section_id.write({'activity_ids': [(4, task_parent.id)]})
                            for btp_task in template_task.btp_task_ids:
                                task = self.env["project.task"].create({'name': btp_task.name,
                                                                        'project_id': record.project_id.id,
                                                                        'uom_id': btp_task.uom_id.id,
                                                                        'quantity':btp_task.quantity,
                                                                        'tag_ids': btp_task.tag_ids.ids,
                                                                        'task_time_unit': btp_task.time_unit,
                                                                        'activity_id':task_parent.id,
                                                                        'partner_id': record.project_id.partner_id.id,
                                                                        'user_id': record.project_id.user_id.id,
                                                                        'btp_task_id': btp_task.id,
                                                                        'date_deadline': record.date_deadline,
                                                                        'description':btp_task.description,
                                                                        'lot_id': self.lot_section_id.id,
                                                                        'item': btp_task.sequence,
                                                                        'item_chn': btp_task.sequence_chn,
                                                                        'budget_post_id': record.budget_post_id.id})

                                # Methodologie
                                if len(btp_task.execution_methode_ids) != 0:
                                    for method in btp_task.execution_methode_ids:
                                        task.write({'execution_methode_ids': [(4, method.id)]})

                                total_time = 0
                                for res in btp_task.resource_ids:
                                    total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                                    price_unit = res.price_unit
                                    resource_time = res.time_unit
                                    task.write({'btp_resource_ids': [(0, 0, {'task_id': task.id,
                                                                             'resource_id': res.resource_id.id,
                                                                             'btp_task_id': btp_task.id,
                                                                             'project_id': record.project_id.id,
                                                                             'coefficient':res.resource_id.coefficient,
                                                                             'quantity_unit': res.quantity,
                                                                             'quantity': res.quantity,
                                                                             'uom_id': res.uom_time_resource_id.id,
                                                                             'price_unit_prev': price_unit,
                                                                             'price_unit_reel': price_unit,
                                                                             'sale_amount': price_unit * (
                                                                                         1 + (record.project_id.margin_rate / 100)),
                                                                             'resource_time_prev': resource_time,
                                                                             'resource_time_reel': resource_time})]})
                                for line in task.btp_resource_ids:
                                    line._compute_total_amount_prev()
                                task._compute_provisional_total_amount()

                                # task.write({'task_time_unit': total_time})
                                # Ajout poste budgetaire au budget
                                list_id_post = []
                                for bdg in record.project_id.budget_id.crossovered_budget_line:
                                    list_id_post.append(bdg.general_budget_id.id)
                                _logger.info("Ajout Buget Post......................"+str("..........."))
                                for res in btp_task.resource_ids:
                                    _logger.info("Ajout Buget Post...........check2..........." + str("..........."))
                                    _logger.info("Ajout Buget Post...........res.resource_id.account_budget_post_id..........." + str(res.resource_id.account_budget_post_id))
                                    _logger.info("Ajout Buget Post...........list_id_post.........." + str(list_id_post))
                                    if res.resource_id.account_budget_post_id and res.resource_id.account_budget_post_id.id not in list_id_post:
                                        _logger.info("Ajout Buget Post...........check3..........." + str("..........."))
                                        record.project_id.budget_id.write({'crossovered_budget_line': [
                                            (0, 0, {'general_budget_id': res.resource_id.account_budget_post_id.id,
                                                    'unit_price': 1.0,
                                                    'planned_qty': 1,
                                                    'theoritical_consumed_qty': 0,
                                                    'practical_consumed_qty': 0,
                                                    'planned_amount': 0,
                                                    'date_from': record.project_id.budget_id.date_from,
                                                    'date_to': record.project_id.budget_id.date_to,
                                                    'analytic_account_id': (record.project_id.analytic_account_id.id or False),
                                                    })]})
                                        list_id_post.append(res.resource_id.account_budget_post_id.id)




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


class LinkActivity(models.TransientModel):
    _name = "btp.task.link.activity"
    _description = "Link Tash Activity"

    link_task_id  = fields.Many2one("btp.task.link.task", string=_("Link Task"))
    btp_task_activity_id = fields.Many2one("btp.project.task.template", string=_("activity template"))
    quantity = fields.Float(string=_("Quantité"), default=1)


