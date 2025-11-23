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


class BTPDecompteInvoiceWizard(models.TransientModel):
    """

    """

    _name = "btp.decompte.invoice.wizard"
    _description = "BTP Decompte Invoice"


    def _default_project_id(self):
        return self.env.context.get('id_project',None)



    name = fields.Char(string=_("Nom"), default="Génération Decompte ")
    type_decompte = fields.Selection([('decompte_qty', 'Decompte basé sur quantité'),
                                      ('decompte_rate', 'Decompte basé sur taux'),
                                      ], default="decompte_qty", string=_("Type Décompte"), help="")
    type_invoice = fields.Selection([('global_invoice','Facture globale'),
                                      ('activity_invoice','Facture activités'),
                                      ], default="global_invoice", string=_("Type Facturation"), help=""  ) #('task_invoice','Facture tâche')
    project_id = fields.Many2one("project.project", default=_default_project_id, string=_("Projet"), help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), domain=[('subtask_count','=',0)], help="")
    activity_ids = fields.Many2many("project.activity", string=_("Activités"), help="")
    rate_decompte_advance = fields.Float(string=_("Taux decompte avancé"), help="")
    rate_decompte_rest = fields.Float(string=_("Taux decompte restant "), help="")
    rate_advance = fields.Float(string=_("Taux avancement "), help="")
    sale_order_id = fields.Many2one("sale.order", string=_("Dévis"), help="Indique le devis généré du projet")


    @api.constrains("rate_advance")
    def _constraint_rate_advance(self):
        self.rate_advance > 0


    def generate_decompte(self):
        if len(self.sale_order_id) != 0:
            if self.type_decompte == "decompte_qty":
                if self.project_id:
                    self.project_id.generate_decompte_qty(self.sale_order_id)
            else:
                if self.type_invoice == "global_invoice":
                    if self.rate_advance <= self.project_id.rate_decompte_rest:
                        self.project_id.generate_decompte_rate(sale=self.sale_order_id)
                    else:
                        raise exceptions.ValidationError("Le taux entré est supérieur au taux restant, veuillez ressaisir !")
                if self.type_invoice == "activity_invoice":
                    if len(self.activity_ids) == 1:
                        if self.rate_advance <= self.activity_ids.rate_decompte_rest:
                            self.activity_ids.generate_sub_invoice(object="activity", rate=self.rate_advance, sale=self.sale_order_id)
                        else:
                            raise exceptions.ValidationError("Le taux entré est supérieur au taux restant veuillez ressaisir !")
                    else:
                        if len(self.activity_ids) > 1:
                            list_activity = []
                            for list in self.activity_ids:
                                if self.rate_advance <= list.rate_decompte_rest:
                                    # if list.task_activity:
                                    list_activity.append(list)
                                else:
                                    raise exceptions.ValidationError("Le taux entré est supérieur au taux restant veuillez ressaisir !")
                            self.project_id.generate_sub_invoice(object="activity", liste_activity=list_activity, rate=self.rate_advance, sale=self.sale_order_id)
                if self.type_invoice == "task_invoice":
                    if self.rate_advance <= self.task_id.rate_decompte_rest:
                        if len(self.task_id) != 0:
                            self.task_id.generate_sub_invoice(object="task", rate=self.rate_advance, sale=self.sale_order_id)
                    else:
                        raise exceptions.ValidationError("Le taux entré est supérieur au taux restant veuillez ressaisir !")
        else:
            raise exceptions.ValidationError("Le devis du projet n'est pas encore généré, veuillez le générer s'il vous plaît !")
        # return {}

        action_vals = {
            'name': _('Decomptes'),
            'domain': [ ('project_id', '=', self.project_id.id)],
            'res_model': 'decompte.invoice',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }

        action_vals['view_mode'] = 'tree,form'
        return action_vals
