# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from ..models import integerToWord
import logging
_logger = logging.getLogger(__name__)
import xlrd

class BtpFusionProjetWizard(models.TransientModel):
    """

    """
    _name = "btp.fusion.project.wizard"
    _description = "Btp Fusion Projet wizard"

    @api.model
    def _default_projects_id(self):
        context = dict(self._context or {})
        project_ids = self.env['project.project'].search([('id','in',context.get('active_ids', []))])
        return [(6,0,project_ids.ids)]

    def _default_description(self):
        context = dict(self._context or {})
        project_ids = self.env['project.project'].search([('id', 'in', context.get('active_ids', []))])
        for proj in project_ids:
            return proj.description

    def _default_name_project(self):
        context = dict(self._context or {})
        project_ids = self.env['project.project'].search([('id', 'in', context.get('active_ids', []))])
        for proj in project_ids:
            return proj.name

    @api.model
    def _default_project_for_duplicate_id(self):
        context = dict(self._context or {})
        project_id = self.env['project.project'].search([('id', '=', context.get('active_id', False))])
        if project_id:
            return project_id.id
        return False

    name = fields.Char(string=_("Libellé"), default="Fusion/Duplique Projet")
    project_ids = fields.Many2many("project.project", string=_("Projets à Fusionner"), default=_default_projects_id)
    project_for_duplicate_id = fields.Many2one("project.project", string=_("Projets à Dupliquer"), default=_default_project_for_duplicate_id)
    project_id = fields.Many2one("project.project", string=_("Projet Fusion (laisser vide si projet fusion non encore crée)"))
    project_duplicate_id = fields.Many2one("project.project", string=_("Projet dupliqué (laisser vide si projet dupliqué non encore crée)"))
    project_name = fields.Char(string=_("Nom Projet Fusion"), default=_default_name_project)
    description = fields.Text(string=_("Description Projet Fusion"), default=_default_description)


    def generate_project_fusion(self):
        for res in self:
            project = res.project_id

            #create project
            for proj in res.project_ids:
                if res.project_id:
                    project = res.project_id
                    project.write({'task_ids':[(5, 0)]})
                    project.write({'activities_ids':[(5, 0)]})
                    project.write({'btp_supervisor_resource_ids':[(5, 0)]})
                    project.write({'btp_resource_ids':[(5, 0)]})
                    project.write({'lot_ids':[(5, 0)]})
                    break
                else:
                    project = self.env['project.project'].create({'name':"[FUSION] "+ (res.project_name or proj.name),
                                                                  'partner_id':proj.partner_id.id,
                                                                  'user_id':proj.user_id.id,
                                                                  'is_btp':True,
                                                                  'state':'draft',
                                                                  'object':res.description or proj.description,
                                                                  'user_id': self.env.user.id,
                                                                  'date_open':proj.date_open,
                                                                  'date_previsional_close':proj.date_previsional_close,
                                                                  'date_close':proj.date_close,
                                                                  'date_start_execution':proj.date_start_execution,
                                                                  'date_validity_sale':proj.date_validity_sale,
                                                                  'delay_execution':proj.delay_execution,
                                                                  'validity_date':proj.validity_date,
                                                                  'financial_type':proj.financial_type,
                                                                  'funder_partner_id':proj.funder_partner_id.id,
                                                                  'ministry_tutel_id':proj.ministry_tutel_id.id,
                                                                  'project_nature_id':proj.project_nature_id.id,
                                                                  'project_programme_id':proj.project_programme_id.id,
                                                                  'architect_id':proj.architect_id.id,
                                                                  'office_studies_id':proj.office_studies_id.id,
                                                                  'office_control_id':proj.office_control_id.id,
                                                                  'master_of_work_id':proj.master_of_work_id.id,
                                                                  'project_manager_id':proj.project_manager_id.id,
                                                                  'country_id':proj.country_id.id,
                                                                  'city':proj.city,
                                                                  'region':proj.region,
                                                                  'departement':proj.departement,
                                                                  'place_of_execution':proj.place_of_execution,
                                                                  'description':res.description,
                                                                  'verou_compute_amount':True
                                                                  })
                    break

            # create lot
            for proj in res.project_ids:
                for lot in proj.lot_ids:
                    # lot_exist = self.env['btp.project.lot.section'].search([('name', '=', lot.name),
                    #                                                  ('project_id', '=', project.id),
                    #                                                  ])
                    # if not lot_exist:
                    lot_proj = self.env['btp.project.lot.section'].create({'name': lot.name+" ["+str(proj.id)+"]",
                                                               'project_id': project.id,
                                                               'sequence': lot.sequence,
                                                               })

            #create activity
            for proj in res.project_ids:
                for activity in proj.activities_ids:
                    activity._compute_task_count()
                    # act_exist = self.env['project.activity'].search([('name','=',activity.name),
                    #                                            ('project_id','=',project.id),
                    #                                            ('task_count','!=',0),
                    #                                                  ])
                    # if not act_exist and activity.task_count != 0:
                    act = self.env['project.activity'].create({'name': activity.name+" ["+str(proj.id)+"]",
                                                               'project_id': project.id,
                                                               'description': activity.description,
                                                               'date_open': activity.date_open,
                                                               'date_previsional_close': activity.date_previsional_close,
                                                               'date_close': activity.date_close,
                                                               'sequence': activity.sequence,
                                                               'item': activity.item,
                                                               'item_chn': activity.item_chn,
                                                               })

            for proj in res.project_ids:
                proj.write({'project_parent_id': project.id})
                for task in proj.task_ids:
                    lot_id = False
                    activity_id = False
                    tsk = False
                    lot_check = self.env['btp.project.lot.section'].search([('name', '=', task.lot_id.name+" ["+str(proj.id)+"]"),
                                                                            ('project_id', '=', project.id),
                                                                            ], limit = 1)
                    act_check = self.env['project.activity'].search([('name', '=', task.activity_id.name+" ["+str(proj.id)+"]"),
                                                                     ('project_id', '=', project.id)
                                                                     ], limit = 1)
                    if lot_check:
                        lot_id = lot_check.id
                    if act_check:
                        activity_id = act_check.id

                    #check task exist
                    # tsk_exist = self.env["project.task"].search([('project_id','=',project.id),
                    #                                              ('activity_id','=',activity_id),
                    #                                              ('lot_id','=',lot_id),
                    #                                              ('name','=',task.name),
                    #                                              ], limit=1)
                    # if tsk_exist:
                    #     tsk = tsk_exist
                    #     tsk_exist.write({'quantity':tsk_exist.quantity + task.quantity})
                    # else:
                    tsk = self.env["project.task"].create({'name':task.name,
                                             'project_id':project.id,
                                             'activity_id':activity_id,
                                             'lot_id':lot_id,
                                             'uom_id':task.uom_id.id,
                                             'quantity':task.quantity,
                                             'tag_ids':task.tag_ids.ids,
                                             'btp_task_id': task.btp_task_id.id,
                                             'task_time_unit': task.btp_task_id.time_unit,
                                             'partner_id':project.partner_id.id,
                                             'user_id':project.user_id.id,
                                             'date_deadline': task.date_deadline,
                                             'date_open': task.date_open,
                                             'task_avenant': task.task_avenant,
                                             'sequence': task.sequence,
                                             'item': task.item,
                                             'item_chn': task.item_chn,
                                             'description':task.description,
                                             'provisional_total_amount':task.provisional_total_amount,
                                             'provisional_total_amount_unit':task.provisional_total_amount_unit,
                                             'sale_amount':task.sale_amount,
                                             'sale_amount_unit':task.sale_amount_unit,
                                             'sale_amount_generate':task.sale_amount_generate,
                                             'resource_planned_hours':task.resource_planned_hours,
                                             'resource_planned_days':task.resource_planned_days,
                                             'task_time_unit':task.task_time_unit,
                                             'product_id':task.product_id.id,
                                             'status':task.status,
                                             'execution_methode':task.execution_methode,
                                             'execution_methode_ids':task.execution_methode_ids.ids,
                                             'fiche_technique_ressource':task.fiche_technique_ressource,
                                             'budget_post_id':task.budget_post_id.id,
                                                           })
                    for tsk_res in task.btp_resource_ids:
                        # tsk_res_exist = self.env['btp.task.resource'].search([('resource_id','=',tsk_res.resource_id.id),('task_id','=',tsk.id)], limit=1)
                        #
                        # if tsk_res_exist:
                        #     tsk_res_exist.write({'quantity': tsk_res_exist.quantity + tsk_res.quantity})
                        # else:
                        tsk.write({'btp_resource_ids':[
                            (0,0, {'task_id':task.id,
                                    'resource_id':tsk_res.resource_id.id,
                                    'btp_task_id':task.btp_task_id.id,
                                    'project_id':task.project_id.id,
                                    'coefficient':tsk_res.coefficient,
                                    'quantity_unit': tsk_res.quantity,
                                    'quantity': tsk_res.quantity,
                                    'uom_id': tsk_res.uom_id.id,
                                    'price_unit_prev':tsk_res.price_unit_prev,
                                    'price_unit_reel':tsk_res.price_unit_reel,
                                    'sale_amount':tsk_res.sale_amount,
                                    'resource_time_prev':tsk_res.resource_time_prev,
                                    'resource_time_reel':tsk_res.resource_time_reel,
                                   })]})

                # charge commune
                for charge in proj.btp_resource_ids:
                    # tsk_res_exist = self.env['btp.task.resource'].search(
                    #     [('resource_id', '=', charge.resource_id.id), ('project_id', '=', project.id),('is_global_resource_project','=',True)], limit=1)
                    #
                    # if tsk_res_exist:
                    #     tsk_res_exist.write({'quantity': tsk_res_exist.quantity + charge.quantity})
                    # else:
                    project.write({'btp_resource_ids': [
                        (0, 0, {'resource_id': charge.resource_id.id,
                                'btp_task_id': charge.btp_task_id.id,
                                'project_id': project.id,
                                'coefficient': charge.coefficient,
                                'quantity_unit': charge.quantity,
                                'quantity': charge.quantity,
                                'uom_id': charge.uom_id.id,
                                'price_unit_prev': charge.price_unit_prev,
                                'price_unit_reel': charge.price_unit_reel,
                                'sale_amount': charge.sale_amount,
                                'resource_time_prev': charge.resource_time_prev,
                                'resource_time_reel': charge.resource_time_reel,
                                'is_global_resource_project': True,
                                })]})

                # charge supervision
                for sup in proj.btp_supervisor_resource_ids:
                    # tsk_res_exist = self.env['btp.task.resource.supervisor'].search(
                    #     [('resource_id', '=', sup.resource_id.id), ('project_id', '=', project.id)], limit=1)
                    #
                    # if tsk_res_exist:
                    #     tsk_res_exist.write({'resource_time': tsk_res_exist.resource_time + sup.resource_time})
                    # else:
                    project.write({'btp_supervisor_resource_ids': [
                        (0, 0, {'resource_id': sup.resource_id.id,
                                'resource_supervised_id': [(6,0,sup.resource_supervised_id.ids)],
                                'btp_task_id': sup.btp_task_id.id,
                                'project_id': project.id,
                                'coefficient': sup.coefficient,
                                'resource_type': sup.resource_type,
                                'price_unit': sup.price_unit,
                                'resource_time': sup.resource_time,
                                'resource_supervised_time': sup.resource_supervised_time,
                                'amount': sup.amount,
                                })]})

                # charge Marge Projet
                for frais in proj.btp_sale_sheet_ids:
                    frais_exist = self.env['btp.sale.sheet.margin'].search(
                        [('resource_id', '=', frais.resource_id.id), ('project_id', '=', project.id)], limit=1)

                    if frais_exist:
                        frais_exist.write({'rate': max(frais_exist.rate,frais.rate)})
                    else:
                        project.write({'btp_sale_sheet_ids': [
                            (0, 0, {'resource_id': frais.resource_id.id,
                                    'project_id': project.id,
                                    'currency_id': frais.currency_id.id,
                                    'project_price_detail_id': frais.project_price_detail_id.id,
                                    'rate': frais.rate,
                                    'amount': frais.amount,
                                    'item': frais.item,
                                    'type': frais.type,
                                    })]})


            # for activity in project.activities_ids:
            #         activity._compute_task_count()
            #         if activity.task_count == 0:
            #             activity.sudo().unlink()

            #init devis
            sale = False
            if project.sale_id == 0 or not project.sale_id:
                sale = self.env['sale.order'].create({'date_order': project.date_open,
                                                      'validity_date': project.date_validity_sale,
                                                      'state': 'draft',
                                                      'partner_id': project.partner_id.id,
                                                      'project_id': project.id,
                                                      'is_avenant': True,
                                                      'validity_date': project.date_validity_sale,
                                                      'payment_term_id': project.payment_term_id.id,
                                                      'analytic_account_id': project.analytic_account_id.id,
                                                      'pricelist_id': 1})
                project.write({'sale_id': sale.id,
                               'cmd_number':sale.name,
                               'date_cmd':sale.date_order,
                               })
            else:
                sale = project.get_sale()


            project.init_sale_order_project(sale)

            proj_action = self.env.ref('btp.btp_site_construction_action')
            action = proj_action.read()[0]
            action['context'] = {}
            action['domain'] = str([('id', '=', project.id)])
            return action


    def duplicate_project(self):
        for rec in self:
            if rec.project_for_duplicate_id:

                if rec.project_duplicate_id:
                    project = rec.project_duplicate_id
                    project.write({'task_ids': [(5, 0)]})
                    project.write({'activities_ids': [(5, 0)]})
                    project.write({'btp_supervisor_resource_ids': [(5, 0)]})
                    project.write({'btp_resource_ids': [(5, 0)]})
                    project.write({'lot_ids': [(5, 0)]})

                else:
                    project = self.env['project.project'].create({'name': "[DUPLICATA] " + (rec.project_for_duplicate_id.name),
                                                                  'partner_id': rec.project_for_duplicate_id.partner_id.id,
                                                                  'user_id': rec.project_for_duplicate_id.user_id.id,
                                                                  'is_btp': True,
                                                                  'state': 'draft',
                                                                  'object': rec.project_for_duplicate_id.object,
                                                                  'user_id': self.env.user.id,
                                                                  'date_open': rec.project_for_duplicate_id.date_open,
                                                                  'date_previsional_close': rec.project_for_duplicate_id.date_previsional_close,
                                                                  'date_close': rec.project_for_duplicate_id.date_close,
                                                                  'date_start_execution': rec.project_for_duplicate_id.date_start_execution,
                                                                  'date_validity_sale': rec.project_for_duplicate_id.date_validity_sale,
                                                                  'delay_execution': rec.project_for_duplicate_id.delay_execution,
                                                                  'validity_date': rec.project_for_duplicate_id.validity_date,
                                                                  'financial_type': rec.project_for_duplicate_id.financial_type,
                                                                  'funder_partner_id': rec.project_for_duplicate_id.funder_partner_id.id,
                                                                  'ministry_tutel_id': rec.project_for_duplicate_id.ministry_tutel_id.id,
                                                                  'project_nature_id': rec.project_for_duplicate_id.project_nature_id.id,
                                                                  'project_programme_id': rec.project_for_duplicate_id.project_programme_id.id,
                                                                  'architect_id': rec.project_for_duplicate_id.architect_id.id,
                                                                  'office_studies_id': rec.project_for_duplicate_id.office_studies_id.id,
                                                                  'office_control_id': rec.project_for_duplicate_id.office_control_id.id,
                                                                  'master_of_work_id': rec.project_for_duplicate_id.master_of_work_id.id,
                                                                  'project_manager_id': rec.project_for_duplicate_id.project_manager_id.id,
                                                                  'country_id': rec.project_for_duplicate_id.country_id.id,
                                                                  'city': rec.project_for_duplicate_id.city,
                                                                  'region': rec.project_for_duplicate_id.region,
                                                                  'departement': rec.project_for_duplicate_id.departement,
                                                                  'place_of_execution': rec.project_for_duplicate_id.place_of_execution,
                                                                  'description': rec.project_for_duplicate_id.description,
                                                                  'verou_compute_amount': True
                                                                  })

            _logger.info("project................"+str(project))
            # create lot
            for proj in rec.project_for_duplicate_id:
                for lot in proj.lot_ids:

                    lot_proj = self.env['btp.project.lot.section'].create(
                        {'name': lot.name + " [" + str(proj.id) + "]",
                         'project_id': project.id,
                         'sequence': lot.sequence,
                         })

            # create activity
            for proj in rec.project_for_duplicate_id:
                for activity in proj.activities_ids:
                    activity._compute_task_count()

                    act = self.env['project.activity'].create(
                        {'name': activity.name + " [" + str(proj.id) + "]",
                         'project_id': project.id,
                         'description': activity.description,
                         'date_open': activity.date_open,
                         'date_previsional_close': activity.date_previsional_close,
                         'date_close': activity.date_close,
                         'sequence': activity.sequence,
                         'item': activity.item,
                         'item_chn': activity.item_chn,
                         })

            for proj in rec.project_for_duplicate_id:
                proj.write({'project_parent_id': project.id})
                for task in proj.task_ids:
                    lot_id = False
                    activity_id = False
                    tsk = False
                    lot_check = self.env['btp.project.lot.section'].search(
                        [('name', '=', task.lot_id.name + " [" + str(proj.id) + "]"),
                         ('project_id', '=', project.id),
                         ], limit=1)
                    act_check = self.env['project.activity'].search(
                        [('name', '=', task.activity_id.name + " [" + str(proj.id) + "]"),
                         ('project_id', '=', project.id)
                         ], limit=1)
                    if lot_check:
                        lot_id = lot_check.id
                    if act_check:
                        activity_id = act_check.id

                    tsk = self.env["project.task"].create({'name': task.name,
                                                           'project_id': project.id,
                                                           'activity_id': activity_id,
                                                           'lot_id': lot_id,
                                                           'uom_id': task.uom_id.id,
                                                           'quantity': task.quantity,
                                                           'tag_ids': task.tag_ids.ids,
                                                           'btp_task_id': task.btp_task_id.id,
                                                           'task_time_unit': task.btp_task_id.time_unit,
                                                           'partner_id': project.partner_id.id,
                                                           'user_id': project.user_id.id,
                                                           'date_deadline': task.date_deadline,
                                                           'date_open': task.date_open,
                                                           'task_avenant': task.task_avenant,
                                                           'sequence': task.sequence,
                                                           'item': task.item,
                                                           'item_chn': task.item_chn,
                                                           'description': task.description,
                                                           'provisional_total_amount': task.provisional_total_amount,
                                                           'provisional_total_amount_unit': task.provisional_total_amount_unit,
                                                           'sale_amount': task.sale_amount,
                                                           'sale_amount_unit': task.sale_amount_unit,
                                                           'sale_amount_generate': task.sale_amount_generate,
                                                           'resource_planned_hours': task.resource_planned_hours,
                                                           'resource_planned_days': task.resource_planned_days,
                                                           'task_time_unit': task.task_time_unit,
                                                           'product_id': task.product_id.id,
                                                           'status': task.status,
                                                           'execution_methode': task.execution_methode,
                                                           'execution_methode_ids': task.execution_methode_ids.ids,
                                                           'fiche_technique_ressource': task.fiche_technique_ressource,
                                                           'budget_post_id': task.budget_post_id.id,
                                                           })
                    _logger.info("Check task....XXXXXXXXXXXXXX.......duplicate........"+str(tsk.name))
                    for tsk_res in task.btp_resource_ids:
                        # tsk_res_exist = self.env['btp.task.resource'].search([('resource_id','=',tsk_res.resource_id.id),('task_id','=',tsk.id)], limit=1)
                        #
                        # if tsk_res_exist:
                        #     tsk_res_exist.write({'quantity': tsk_res_exist.quantity + tsk_res.quantity})
                        # else:
                        tsk.write({'btp_resource_ids': [
                            (0, 0, {'task_id': task.id,
                                    'resource_id': tsk_res.resource_id.id,
                                    'btp_task_id': task.btp_task_id.id,
                                    'project_id': task.project_id.id,
                                    'coefficient': tsk_res.coefficient,
                                    'quantity_unit': tsk_res.quantity,
                                    'quantity': tsk_res.quantity,
                                    'uom_id': tsk_res.uom_id.id,
                                    'price_unit_prev': tsk_res.price_unit_prev,
                                    'price_unit_reel': tsk_res.price_unit_reel,
                                    'sale_amount': tsk_res.sale_amount,
                                    'resource_time_prev': tsk_res.resource_time_prev,
                                    'resource_time_reel': tsk_res.resource_time_reel,
                                    })]})

                # charge commune
                for charge in proj.btp_resource_ids:
                    # tsk_res_exist = self.env['btp.task.resource'].search(
                    #     [('resource_id', '=', charge.resource_id.id), ('project_id', '=', project.id),('is_global_resource_project','=',True)], limit=1)
                    #
                    # if tsk_res_exist:
                    #     tsk_res_exist.write({'quantity': tsk_res_exist.quantity + charge.quantity})
                    # else:
                    project.write({'btp_resource_ids': [
                        (0, 0, {'resource_id': charge.resource_id.id,
                                'btp_task_id': charge.btp_task_id.id,
                                'project_id': project.id,
                                'coefficient': charge.coefficient,
                                'quantity_unit': charge.quantity,
                                'quantity': charge.quantity,
                                'uom_id': charge.uom_id.id,
                                'price_unit_prev': charge.price_unit_prev,
                                'price_unit_reel': charge.price_unit_reel,
                                'sale_amount': charge.sale_amount,
                                'resource_time_prev': charge.resource_time_prev,
                                'resource_time_reel': charge.resource_time_reel,
                                'is_global_resource_project': True,
                                })]})
                    _logger.info("Check ressource global....XXXXXXXXXXXXXX.......duplicate........" + str(charge.resource_id.name))
                # charge supervision
                for sup in proj.btp_supervisor_resource_ids:

                    project.write({'btp_supervisor_resource_ids': [
                        (0, 0, {'resource_id': sup.resource_id.id,
                                'resource_supervised_id': [(6, 0, sup.resource_supervised_id.ids)],
                                'btp_task_id': sup.btp_task_id.id,
                                'project_id': project.id,
                                'coefficient': sup.coefficient,
                                'resource_type': sup.resource_type,
                                'price_unit': sup.price_unit,
                                'resource_time': sup.resource_time,
                                'resource_supervised_time': sup.resource_supervised_time,
                                'amount': sup.amount,
                                })]})

                    _logger.info("Check supervision....XXXXXXXXXXXXXX.......duplicate........" + str(
                        sup.resource_id.name))

                # charge Marge Projet
                for frais in proj.btp_sale_sheet_ids:
                    frais_exist = self.env['btp.sale.sheet.margin'].search(
                        [('resource_id', '=', frais.resource_id.id), ('project_id', '=', project.id)], limit=1)

                    if frais_exist:
                        frais_exist.write({'rate': max(frais_exist.rate, frais.rate)})
                    else:
                        project.write({'btp_sale_sheet_ids': [
                            (0, 0, {'resource_id': frais.resource_id.id,
                                    'project_id': project.id,
                                    'currency_id': frais.currency_id.id,
                                    'project_price_detail_id': frais.project_price_detail_id.id,
                                    'rate': frais.rate,
                                    'amount': frais.amount,
                                    'item': frais.item,
                                    'type': frais.type,
                                    })]})

            # for activity in project.activities_ids:
            #         activity._compute_task_count()
            #         if activity.task_count == 0:
            #             activity.sudo().unlink()

            # init devis
            sale = False
            if project.sale_id == 0 or not project.sale_id:
                sale = self.env['sale.order'].create({'date_order': project.date_open,
                                                      'validity_date': project.date_validity_sale,
                                                      'state': 'draft',
                                                      'partner_id': project.partner_id.id,
                                                      'project_id': project.id,
                                                      'is_avenant': True,
                                                      'validity_date': project.date_validity_sale,
                                                      'payment_term_id': project.payment_term_id.id,
                                                      'analytic_account_id': project.analytic_account_id.id,
                                                      'pricelist_id': 1})
                project.write({'sale_id': sale.id,
                               'cmd_number': sale.name,
                               'date_cmd': sale.date_order,
                               })
            else:
                sale = project.get_sale()

            project.init_sale_order_project(sale)

            proj_action = self.env.ref('btp.btp_site_construction_action')
            action = proj_action.read()[0]
            action['context'] = {}
            action['domain'] = str([('id', '=', project.id)])

            _logger.info("Check action....XXXXXXXXXXXXXX.......action........" + str(action))

            return action