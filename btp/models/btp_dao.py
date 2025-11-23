# -*- coding: utf-8 -*-

'''
Created on 05 August. 2019

@author: DESTER
'''
import base64
import unicodedata
from odoo import api, models, fields, exceptions, _
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from odoo.exceptions import UserError
from . import integerToWord
from odoo import exceptions

import logging
_logger = logging.getLogger(__name__)

class DAO(models.Model):
    """
    Appel d'Offres
    """

    _inherit = 'dao.appeloffre'

    @api.model
    def create(self, vals):
        res = super(DAO, self).create(vals)
        if res.project_id:
            res.project_id.write({'project_nature_id': res.project_nature_id.id,
                              'project_programme_id': res.project_programme_id.id,
                              'project_type': res.project_type,
                              'financial_type': res.financial_type,
                               'funder_partner_id': res.funder_partner_id.id,
                               'ministry_tutel_id': res.ministry_tutel_id.id,  })
        return res


    project_nature_id = fields.Many2one("btp.project.nature", string=_("Nature Projet"), help="")
    project_programme_id = fields.Many2one("btp.project.programme", string=_("Programme Projet"), help="")
    project_type = fields.Selection([('particular', 'Particulier'),
                                     ('administration', 'Administration')], string=_("Type projet"), help="")
    financial_type = fields.Selection([('particular', 'Particulier'),
                                       ('country_budget', "Budget de l'Etat"),
                                       ('funder', "Bailleur de fonds"),
                                       ('company_prived','Société Privée')], string=_("Type de Financement"), help="")
    funder_partner_id = fields.Many2one("res.partner", string=_("Bailleur de fonds"), help="")
    ministry_tutel_id = fields.Many2one("res.partner", string=_("Ministère de tutel"), help="")


    def btp_site_construction_action(self):
        btp_action = self.env.ref('btp.btp_site_construction_action')
        action = btp_action.read()[0]
        action['context'] = {'default_appeloffre_id':self.id,'default_dao_cmd_number':self.code,'default_is_btp':True,'default_partner_id':self.partner_id.id}
        action['domain'] = str([('appeloffre_id', '=', self.id)])
        return action


class DAOSimulationCost(models.Model):
    """

    """
    _inherit = "dao.simulationcost"

    btp_resource_id = fields.Many2one("btp.task.resource", string=_("Ressource Tâche"), help="")


    def button_confirm(self):
        res = super(DAOSimulationCost, self).button_confirm()
        self.btp_resource_id.write({'price_unit_prev':self.final_price_unit})
        self.resource_id.write({'price_unit':self.final_price_unit})
        return res


    @api.onchange("btp_resource_id")
    def onchange_btp_resource_id(self):
        self.resource_id = self.btp_resource_id.resource_id.id



class DAOMarket(models.Model):
    """
    Appel d'Offres
    """

    _inherit = 'dao.market'

    caution_ids = fields.One2many("btp.caution", "project_id", string=_("Cautions"), help="")

    # Permet de creer le premier avancement de demarrage
    def action_create_decompte_advance(self):
        sale = self.env['sale.order'].search([('project_id', '=', self.id), ('is_avenant', '=', False)])
        if sale:
            # self.sale_order_id.create_product_product_line_section()
            decompte_adv = self.env['decompte.advance.invoice'].create(
                {'name': self.env['ir.sequence'].next_by_code('btp.decompte.advance.number'),
                 'project_id': self.id,
                 'sale_order_id': sale.id,
                 'decompte_id': False,
                 'date': date.today(),
                 })
            total = 0
            cpt = 1
            for line in sale.order_line:
                total += line.price_unit * line.product_uom_qty
                if line.display_type == "line_section":
                    line_advance = self.env['decompte.advance.invoice.line'].create(
                        {'product_id': self.get_product_product(self.env.ref("btp.prod_decompte_line_section").id).id,
                         'rate': 0,
                         'name': line.name,
                         'amount_total': self.get_subtotal_sale_order(line.name, sale),
                         'amount_to_paid': 0,
                         'item': cpt,
                         'decompte_advance_id': decompte_adv.id,
                         })
                    cpt = cpt + 1
            # def btp_invoice_action(self):

            action_vals = {
                'name': _('Decompte advance paiement'),
                'domain': [('id', 'in', decompte_adv.ids)],
                'res_model': 'decompte.advance.invoice',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(decompte_adv) == 1:
                action_vals.update({'res_id': decompte_adv[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals
        else:
            raise UserError(_("Devis non existant !!"))

    def print_get_budget_monitoring_data(self):
        if self.project_id:
            return self.env.ref('btp.btp_budget_monitoring_report').report_action(self.project_id.id)
        else:
            raise UserWarning("Attention, ce marché doit être attaché à un projet valide !!")