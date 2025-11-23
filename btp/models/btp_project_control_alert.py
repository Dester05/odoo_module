# -*- coding: utf-8 -*-

'''
Created on 14 Dec. 2022

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import exceptions
import logging
import json
import uuid
_logger = logging.getLogger(__name__)

class BTPProjectControlAlert(models.Model):
    """

    """
    _name = "project.control.alert"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = "date desc"


    name = fields.Char(string=_("Libellé"), default="Alerte du Contrôle", index=True)
    task_id = fields.Many2one("project.task",  copy=True, string=_("Tâches"),tracking=True,help="")
    project_id = fields.Many2one("project.project", ondelete='cascade', copy=True, string=_("Projet"), compute="_compute_project", store=True, index=True, help="")
    activity_id = fields.Many2one("project.activity",  copy=True, string=_("Activité"), index=True, help="")
    lot_id = fields.Many2one("btp.project.lot.section", string=_("Lot/Section"),tracking=True,)
    date = fields.Date(string=_("Date"), default=date.today())
    observation = fields.Text(string=_("Observation"),tracking=True,)
    conclusion = fields.Text(string=_("Recommandation"),tracking=True,)
    date_conclusion = fields.Date(string=_("Date Recommandation"),tracking=True,)
    state = fields.Selection([('untreated',"Non traité"),('treated',"Traité")], readonly=True, default="untreated", string=_("state"),tracking=True,)
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    sequence = fields.Integer(string=_("Séquence"), default=1, help="")
    doc_count = fields.Integer(string=_("Nb Documents"), help="")

    origin_alert = fields.Selection([('office_control',"Bureau de contrôle"),
                                   ('focal_point',"Point Focal"),
                                   ('other',"Autres"),
                                   ], default="office_control",tracking=True, string=_("Origine"))

    type_alert = fields.Selection([('general_alert','Alerte Générale'),
                                     ('specific_alert','Alerte Spécifique')], default="general_alert", tracking=True, string=_("Type"))
    alert_level = fields.Selection([('level_1',"Alert niveau 1"),
                                    ('level_2', "Alert niveau 2"),
                                    ('level_3', "Alert niveau 3"),
                                    ], string=_("Niveau d'alerte"), default="level_1")



    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), help="")


    @api.depends("task_id","activity_id")
    def _compute_project(self):
        for rec in self:
            if rec.task_id:
                rec.project_id = rec.task_id.project_id.id
            if rec.activity_id:
                rec.project_id = rec.activity_id.project_id.id



    @api.onchange("task_id")
    def onchange_task(self):
        for rec in self:
            if rec.task_id:
                rec.project_id = rec.task_id.project_id.id

            if rec.task_id.activity_id:
                rec.activity_id = rec.task_id.activity_id.id

            if rec.task_id.lot_id:
                rec.lot_id = rec.lot_id.id


    @api.onchange("origin_alert","project_id")
    def onchange_origin_alert(self):
        for rec in self:
            if rec.project_id and rec.project_id.office_control_id:
                rec.partner_id = rec.project_id.office_control_id.id



    @api.onchange("activity_id")
    def onchange_activity(self):
        for rec in self:
            if rec.activity_id:
                rec.project_id = rec.activity_id.project_id.id


    @api.onchange("date","task_id","activity_id","project_id","observation")
    def compute_name(self):
        for rec in self:
            if rec.date:
                rec.name = "Alerte du Contrôle du "+rec.date.strftime('%Y-%m-%d')+""

    def set_treated(self):
        for rec in self:
            rec.write({'state':'treated'})

    def set_untreated(self):
        for rec in self:
            rec.write({'state':'untreated'})

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_count = attach_data.get(record.id, 0)


    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': "Document " + self.name, 'default_partner_id': self.project_id.partner_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action



