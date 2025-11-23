# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from ..models import integerToWord

class BtpReportWizard(models.TransientModel):
    """

    """
    _name = "btp.report.wizard"
    _description = "Report  banque des tâches wizard"

    @api.model
    def _default_project_id(self):
        context = dict(self._context or {})
        project_id = context.get('project_id', False)
        return project_id

    name = fields.Char(string=_("Nom"), default="Repporting")
    project_id = fields.Many2one("project.project",string=_("Projet"), default=_default_project_id)
    tag_ids = fields.Many2many("project.tags", string=_("Etiquette"), help="Indique l'étiquette du projet")
    type_methodology_to_print = fields.Selection([('all_task',"Imprimer Tous Les Tâches de la banque"),
                                                  ('project_task',"Imprimer Tâches Projet Encours"),
                                                  ('check_task',"Imprimer Les Tâches Suivantes")], default="check_task", string=_("Type Impression"))
    task_ids = fields.Many2many("btp.project.task", string=_("Tâches"))


    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    def get_name(self):
        if self.type_methodology_to_print == "all_task":
            return "liste_methodologie_all_taches_banques_"
        if self.type_methodology_to_print == "project_task":
            return "liste_methodologies_project_"+(self.project_id.name or "")
        if self.type_methodology_to_print == "check_task":
            return "liste_methodologies"
        return "liste_methodologies"

    def get_task(self):
        list_task = []
        if self.type_methodology_to_print == "all_task":
            tasks = self.env['btp.project.task'].search([])
            for tsk in tasks:
                if len(tsk.execution_methode_ids.ids) != 0:
                    if len(self.tag_ids) == 0:
                        list_task.append(tsk)
                    else:
                        for tag in self.tag_ids:
                            if tag.id in tsk.tag_ids.ids:
                                list_task.append(tsk)

        if self.type_methodology_to_print == "project_task":
            if not self.project_id:
                raise ValidationError("Attention, vous devriez choisir un projet !!! ")
            else:
                tasks = self.project_id.get_tasks_unique_for_sdpu()
                for tsk in tasks:
                    if len(tsk.btp_task_id.execution_methode_ids.ids) != 0:
                        if len(self.tag_ids) == 0:
                            list_task.append(tsk.btp_task_id)
                        else:
                            for tag in self.tag_ids:
                                if tag.id in tsk.btp_task_id.tag_ids.ids:
                                    list_task.append(tsk.btp_task_id)

        if self.type_methodology_to_print == "check_task":
            if len(self.task_ids) == 0:
                raise ValidationError("Attention, vous devriez choisir au moins une tâches")

            if len(self.tag_ids) == 0:
                for tsk in self.task_ids:
                    list_task.append(tsk)
            else:
                for tsk in self.task_ids:
                    for tag in self.tag_ids:
                        if tag.id in tsk.tag_ids.ids:
                            list_task.append(tsk)

        return list_task


    def get_list_methodologie_project(self, id_task):
        list_all = []
        list_task = []
        bloc_task = []
        bloc_human = []
        bloc_mat = []
        bloc_financial = []
        bloc_charge_com = []
        ligne_bloc = []
        ligne_bloc_human = []
        ligne_bloc_mat = []
        ligne_bloc_financial = []
        ligne_bloc_charge_com = []
        total_bloc = 0
        total_bloc_human = 0
        total_bloc_mat = 0
        total_bloc_finan = 0
        total_bloc_charge_com = 0

        # for actvity in self.activity_ids:
        tasks = self.env['btp.project.task'].browse(id_task)
        for task in tasks:
            for method in task.execution_methode_ids:

                ligne_bloc.append({'name': method.name,
                                         'methodologie':method.methodologie,
                                         'outillage': method.outillage,
                                         'personnel_control': method.personnel_control,
                                         'meteriaux_use': method.meteriaux_use,
                                         'btp_task_id': method.btp_task_id.name,
                                         'task_id': method.task_id.name,
                                         })
            tag_chn = ""
            for tag in task.tag_ids:
                tag_chn = tag_chn + tag.name + " / "

            list_task.append({'ligne': ligne_bloc,
                              'task': task.name,
                              'tag_chn': tag_chn,
                              'sequence_chn': task.sequence_chn,
                              'sequence': task.sequence})
            ligne_bloc = []
        return list_task

    def print_list_methodologie_project(self):
        if self.type_methodology_to_print == "project_task":
            if not self.project_id:
                raise ValidationError("Attention, vous devriez choisir un projet !!! ")
        if self.type_methodology_to_print == "check_task":
            if len(self.task_ids) == 0:
                raise ValidationError("Attention, vous devriez choisir au moins une tâches")
        return  self.env.ref('btp.project_list_methodology_report').report_action(self.id)