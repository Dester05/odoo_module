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
    btp_task_id = fields.Many2one("btp.project.task", string=_("Tâche de base"), help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mesure Tâche"), help="")
    quantity = fields.Float(string=_("Quantité"), help="")
    type_task_link = fields.Selection(TYPE_TASK_LINK, string=_("Type Ajout"), default="task", help="")
    template_task_id = fields.Many2many("btp.project.task.template", string=_("Activité/Block Tâches"))
    resource_ids = fields.Many2many("task.resource.line", string=_("Ressources"), help="")
    budget_post_id = fields.Many2one('account.budget.post', string=_('Poste Budgetaire'), index=True,
                                     help="Indique le poste ou la posotion budgetaire de depense")
    sequence = fields.Integer(string=_("Séquence/Item"), default=1, help="")

    @api.onchange("btp_task_id")
    def onchange_btp_task_id(self):
        self.name = self.btp_task_id.name
        self.date_deadline = self.project_id.date_close
        if self.btp_task_id.uom_id:
            self.uom_id = self.btp_task_id.uom_id.id
            self.resource_ids = self.btp_task_id.resource_ids.ids

    @api.onchange("template_task_id")
    def onchange_template_task_id(self):
        if self.type_task_link == "task_template":
            self.name = "CHARGEMENT MODELE DE TACHES"

    def validate(self):
        if self.project_id.budget_id.state in ['draft','check']:
            self.env.user.notify_info(message=_(u"Le Budget attaché à ce projet n'est pas encore validé !"),
                                      title="ATTENTION", sticky="red")

        if self.type_task_link == "task":
            task = self.env["project.task"].create({'name':self.btp_task_id.name,
                                         'project_id':self.project_id.id,
                                         'uom_id':self.uom_id.id,
                                         'quantity':self.quantity,
                                         'tag_ids':self.btp_task_id.tag_ids.ids,
                                         'btp_task_id': self.btp_task_id.id,
                                         'task_time_unit': self.btp_task_id.time_unit,
                                         'partner_id':self.project_id.partner_id.id,
                                         'user_id':self.project_id.user_id.id,
                                         'date_deadline': self.date_deadline,
                                         'budget_post_id':self.budget_post_id.id})
            total_time = 0
            for res in self.resource_ids:
                price_unit = res.price_unit
                resource_time = res.time_unit
                total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                task.write({'btp_resource_ids': [(0, 0, {'task_id':task.id,
                                                        'resource_id':res.resource_id.id,
                                                        'btp_task_id':self.btp_task_id.id,
                                                        'project_id':self.project_id.id,
                                                        'coefficient':res.resource_id.coefficient,
                                                         'quantity_unit': res.quantity,
                                                         'quantity': res.quantity,
                                                        'uom_id': res.uom_time_resource_id.id,
                                                        'price_unit_prev':price_unit,
                                                        'price_unit_reel':price_unit,
                                                        'sale_amount':price_unit * (1+(self.project_id.margin_rate/100)),
                                                        'resource_time_prev':resource_time,
                                                         'resource_time_reel':resource_time,} )] })
            # task.write({'task_time_unit':total_time})
            #Ajout poste budgetaire au budget
            list_id_post = []
            for bdg in self.project_id.budget_id.crossovered_budget_line:
                list_id_post.append(bdg.general_budget_id.id)
            for res in self.resource_ids:
                if res.resource_id.account_budget_post_id.id not in list_id_post:
                    self.project_id.budget_id.write({'crossovered_budget_line':[(0, 0, {'general_budget_id':res.resource_id.account_budget_post_id.id,
                                                                                        'practical_consumed_amount': 0,
                                                                                       'theoritical_consumed_amount': 0,
                                                                                        'unit_price':1.0,
                                                                                        'planned_qty':1,
                                                                                        'theoritical_consumed_qty':0,
                                                                                        'practical_consumed_qty':0,
                                                                                         'planned_amount': 0,
                                                                                        'analytic_account_id':(self.project_id.analytic_account_id.id or False),                                                                                   'date_from':self.project_id.budget_id.date_from,
                                                                                        'date_to':self.project_id.budget_id.date_to} )]})
                    list_id_post.append(res.resource_id.account_budget_post_id.id)



        if self.type_task_link == "task_template":
            for template_task in self.template_task_id:
                if template_task.subtask == False: #Template sans tache parent
                    for btp_task in template_task.btp_task_ids:
                        task = self.env["project.task"].create({'name': btp_task.name,
                                                                'project_id': self.project_id.id,
                                                                'uom_id': btp_task.uom_id.id,
                                                                'quantity': btp_task.quantity,
                                                                'tag_ids': btp_task.tag_ids.ids,
                                                                'task_time_unit': btp_task.time_unit,
                                                                'partner_id': self.project_id.partner_id.id,
                                                                'user_id': self.project_id.user_id.id,
                                                                'btp_task_id': btp_task.id,
                                                                'date_deadline': self.date_deadline,
                                                                'budget_post_id': self.budget_post_id.id})
                        total_time = 0
                        for res in btp_task.resource_ids:
                            total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                            price_unit = res.price_unit
                            resource_time = res.time_unit
                            task.write({'btp_resource_ids': [(0, 0, {'task_id': task.id,
                                                                     'resource_id': res.resource_id.id,
                                                                     'btp_task_id': btp_task.id,
                                                                     'project_id': self.project_id.id,
                                                                     'coefficient':res.resource_id.coefficient,
                                                                     'quantity_unit':res.quantity,
                                                                     'quantity':res.quantity,
                                                                     'uom_id': res.uom_time_resource_id.id,
                                                                     'price_unit_prev': price_unit,
                                                                     'price_unit_reel': price_unit,
                                                                     'sale_amount': price_unit * (1 + (self.project_id.margin_rate / 100)),
                                                                     'resource_time_prev': resource_time,
                                                                     'resource_time_reel': resource_time})]})
                        # task.write({'task_time_unit': total_time})

                if template_task.subtask == True:  # Template avec tache parent (Activité et sous tâche)
                    task_parent = self.env["project.activity"].create({'name': template_task.btp_task_parent_id.name,
                                                                'project_id': self.project_id.id,
                                                                # 'uom_id': template_task.btp_task_parent_id.uom_id.id,
                                                                # 'quantity': 1.0,
                                                                'partner_id': self.project_id.partner_id.id,
                                                                'responsible_id': self.project_id.user_id.id,
                                                                'date_open': self.project_id.date_open,
                                                                'date_close': self.project_id.date_close,
                                                                'btp_task_id': template_task.btp_task_parent_id.id,
                                                                'sequence': self.sequence, # template_task.btp_task_parent_id.sequence,
                                                                 'item': self.sequence,
                                                                'budget_post_id': self.budget_post_id.id,
                                                                 }) #'task_activity':True
                    for btp_task in template_task.btp_task_ids:
                        task = self.env["project.task"].create({'name': btp_task.name,
                                                                'project_id': self.project_id.id,
                                                                'uom_id': btp_task.uom_id.id,
                                                                'quantity': btp_task.quantity,
                                                                'tag_ids': btp_task.tag_ids.ids,
                                                                'task_time_unit': btp_task.time_unit,
                                                                'activity_id':task_parent.id,
                                                                'partner_id': self.project_id.partner_id.id,
                                                                'user_id': self.project_id.user_id.id,
                                                                'btp_task_id': btp_task.id,
                                                                'date_deadline': self.date_deadline,
                                                                'budget_post_id': self.budget_post_id.id})
                        total_time = 0
                        for res in btp_task.resource_ids:
                            total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
                            price_unit = res.price_unit
                            resource_time = res.time_unit
                            task.write({'btp_resource_ids': [(0, 0, {'task_id': task.id,
                                                                     'resource_id': res.resource_id.id,
                                                                     'btp_task_id': btp_task.id,
                                                                     'project_id': self.project_id.id,
                                                                     'coefficient':res.resource_id.coefficient,
                                                                     'quantity_unit': res.quantity,
                                                                     'quantity': res.quantity,
                                                                     'uom_id': res.uom_time_resource_id.id,
                                                                     'price_unit_prev': price_unit,
                                                                     'price_unit_reel': price_unit,
                                                                     'sale_amount': price_unit * (
                                                                                 1 + (self.project_id.margin_rate / 100)),
                                                                     'resource_time_prev': resource_time,
                                                                     'resource_time_reel': resource_time})]})
                        # task.write({'task_time_unit': total_time})
                        # Ajout poste budgetaire au budget
                        list_id_post = []
                        for bdg in self.project_id.budget_id.crossovered_budget_line:
                            list_id_post.append(bdg.general_budget_id.id)
                        for res in btp_task.resource_ids:
                            if res.resource_id.account_budget_post_id.id not in list_id_post:
                                self.project_id.budget_id.write({'crossovered_budget_line': [
                                    (0, 0, {'general_budget_id': res.resource_id.account_budget_post_id.id,
                                            'practical_consumed_amount': 0,
                                            'theoritical_consumed_amount': 0,
                                            'unit_price': 1.0,
                                            'planned_qty': 1,
                                            'theoritical_consumed_qty': 0,
                                            'practical_consumed_qty': 0,
                                            'planned_amount': 0,
                                            'date_from': self.project_id.budget_id.date_from,
                                            'date_to': self.project_id.budget_id.date_to,
                                            'analytic_account_id': (self.project_id.analytic_account_id.id or False),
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