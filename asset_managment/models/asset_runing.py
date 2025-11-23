# -*- coding: utf-8 -*-

'''
Created on 22 Juillet. 2021

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.addons import decimal_precision as dp
import logging
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)


class AssetRunning(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.running"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin','image.mixin']
    _description = "Patrimoine Encours"

    @api.model
    def create(self, vals):
        res = super(AssetRunning, self).create(vals)
        res.asset_id.is_account_asset = False
        return res


    name = fields.Char(string=_("Patrimoine Encours"), track_visibility="onchange",  help="")
    asset_id = fields.Many2one("asset.managment", string=_("Patrimoine"))
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), track_visibility="onchange",  help="")
    description = fields.Text(string=_("Description"), track_visibility="onchange",  help="")
    date_open = fields.Date(string=_("Date début"),track_visibility="onchange", default=date.today())
    date_close = fields.Date(string=_("Date fin"), track_visibility="onchange", )
    state = fields.Selection([('draft','Brouillon'),
                              ('open','Encours'),
                              ('suspend','Suspendu'),
                              ('paid','Entierement payé'),
                              ('to_sell','Cedé/Vendu'),
                              ('to_scrap','Rebut'),
                              ('cancel','Annulé')],track_visibility="onchange", default='draft', string=_("Etat"))
    status = fields.Char(string=_("Status"), compute="_compute_status", store=True)
    user_id = fields.Many2one("res.users", string=_("Gestionnaire"),track_visibility="onchange", )
    payment_ids = fields.One2many("account.payment","asset_running_id", string=_("Liste Paiement"), help="")
    cumul_payment = fields.Float(string=_("Cumul paiement"), compute="_compute_cumul_payment", store=True)
    original_value = fields.Float(string="Valeur d'origine",track_visibility="onchange", )
    new_original_value = fields.Float(string="Valeur d'origine réevaluée",track_visibility="onchange", )
    category_id = fields.Many2one("asset.managment.category", string=_("Famille"))
    active = fields.Boolean(string=_("Archivé"), default=True, track_visibility="onchange",)
    doc_number = fields.Integer(string=_("Nb Doc"), compute="_get_attachment_number")
    move_acquisition_id = fields.Many2one("account.move", string=_("Pièce d'acquisition"),)
    nb_move_acquisition = fields.Integer(string=_("Nb Pièce d'acquisition"),compute="_compute_nb_move_acquisition")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    is_import = fields.Boolean(default=False)
    categ_id = fields.Many2one("asset.running.category", string=_("Categorie"))
    invoice_cession_id = fields.Many2one("account.move", string=_("Facture Vente"))
    minister_id = fields.Many2one("hr.minister", string=_("Ministère"), index=True)
    delegation_id = fields.Many2one("asset.place.delegation", string=_("Delegation"))
    direction_id = fields.Many2one("asset.place.direction", string=_("Direction"))
    sector_id = fields.Many2one("asset.place.sector", string=_("Secteur"))
    antenna_id = fields.Many2one("asset.place.antenna", string=_("Antenne"))



    @api.onchange('direction_id')
    def onchange_direction_id(self):
        delegation_lines = None
        delegation_lines = self.env['asset.place.delegation'].search(
            [('direction_id', '=', self.direction_id.id)])
        return {'domain': {'delegation_id': [('id', 'in', delegation_lines.ids)]}}

    @api.onchange('delegation_id', 'direction_id')
    def onchange_delegation_id(self):
        sector_lines = None
        sector_lines = self.env['asset.place.sector'].search(
            [('delegation_id', '=', self.delegation_id.id)])
        return {'domain': {'sector_id': [('id', 'in', sector_lines.ids)]}}

    @api.onchange('delegation_id', 'direction_id', 'sector_id')
    def onchange_sector_id(self):
        antenna_lines = None
        antenna_lines = self.env['asset.place.antenna'].search(
            [('sector_id', '=', self.sector_id.id)])
        return {'domain': {'antenna_id': [('id', 'in', antenna_lines.ids)]}}


    @api.depends("asset_id","asset_id.status")
    def _compute_status(self):
        for rec in self:
            if rec.asset_id:
                rec.status = rec.asset_id.status


    @api.onchange("asset_id","state")
    def onchange_asset(self):
        for rec in self:
            rec.original_value = rec.asset_id.original_value
            rec.category_id = rec.asset_id.category_id.id
            rec.direction_id = rec.direction_id.id
            rec.delegation_id = rec.delegation_id.id
            rec.sector_id = rec.sector_id.id
            rec.antenna_id = rec.antenna_id.id


    @api.depends("move_acquisition_id")
    def _compute_nb_move_acquisition(self):
        for rec in self:
            rec.nb_move_acquisition = len(rec.move_acquisition_id)

    @api.depends("payment_ids","state")
    def _compute_cumul_payment(self):
        for rec in self:
            som = 0
            for line in rec.payment_ids:
                som += line.amount
            rec.cumul_payment = som

    def set_draft(self):
        for rec in self:
            rec.state = 'draft'

    def set_open(self):
        for rec in self:
            rec.state = 'open'

    def set_paid(self):
        for rec in self:
            rec.state = 'paid'

    def set_suspend(self):
        for rec in self:
            rec.state = 'suspend'

    def set_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name,}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)


    def generate_move_line_acquisition(self):
        for rec in self:
            journal_domain = [
                ('type', '=', 'purchase'),
                ('company_id', '=', self.company_id.id),
            ]
            move_acq = False
            account_asset = rec.category_id.account_asset_id
            account_suplier_vendor_id = self.env['account.account'].search([('code','ilike','4011%')], limit=1)
            default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)

            if not rec.move_acquisition_id:
                move_acq = self.env['account.move'].create({'ref':"ACQUISITION "+rec.asset_id.name +" "+(rec.asset_id.code or rec.asset_id.old_ref),
                                                            'date':rec.asset_id.acquisition_date,
                                                            # 'type':'in_invoice',
                                                            'invoice_date':rec.asset_id.acquisition_date,
                                                            'journal_id': default_journal_id.id,
                                                            'currency_id': rec.company_id.currency_id.id,
                                                            # 'partner_id': 56,
                                                            })
                value = []
                value.append((0, 0, {'account_id': account_asset.id, 'name': rec.name +" "+(rec.asset_id.code or rec.asset_id.old_ref), 'debit': rec.original_value }))
                value.append((0, 0, {'account_id': account_suplier_vendor_id.id, 'name': account_suplier_vendor_id.name, 'credit': rec.original_value}))
                move_acq.write({'line_ids': value})
                move_acq._compute_amount()
                move_acq.action_post()
                rec.write({'move_acquisition_id':move_acq.id})
            else:
                move_acq = rec.move_acquisition_id

            action_vals = {
                'name': _('Facture Achat'),
                'domain': [('id', 'in', move_acq.ids)],
                'res_model': 'account.move',
                'view_id': False,
                'type': 'ir.actions.act_window',
            }
            if len(move_acq) == 1:
                action_vals.update({'res_id': move_acq[0].id, 'view_mode': 'form'})
            else:
                action_vals['view_mode'] = 'tree,form'
            return action_vals

    def get_action_move_acquisition_tree_view(self):
        move_acq = self.move_acquisition_id
        action_vals = {
            'name': _('Facture Achat'),
            'domain': [('id', 'in', move_acq.ids)],
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(move_acq) == 1:
            action_vals.update({'res_id': move_acq[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


class AssetRunningCategorie(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.running.category"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin','image.mixin']
    _description = "Categorie Patrimoine Encours"

    name = fields.Char(string=_("Nom"), help="")
    complete_name = fields.Char(string=_("Nom Complet"), compute="_compute_complete_name")
    parent_id = fields.Many2one("asset.running.category", string=_("Parent"))
    code = fields.Char(string=_("Code"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    child_count = fields.Integer(string=_("Nb Sous Activité"), default=0, compute="_compute_child_count", store=True)
    is_parent = fields.Boolean(default=False, string=_("Est un parent"), compute="_compute_child_count", store=True)

    @api.depends('name', 'parent_id.complete_name', 'parent_id.name')
    def _compute_complete_name(self):
        for rec in self:
            if rec.parent_id:
                rec.complete_name = '%s / %s' % (rec.parent_id.name, rec.name)
            else:
                rec.complete_name = rec.name

    @api.depends('name', 'account_asset_id')
    def _compute_code_account_asset(self):
        for rec in self:
            if rec.account_asset_id:
                rec.code_account_asset = rec.account_asset_id.code[0:2]



    @api.depends("parent_id", "name")
    def _compute_child_count(self):
        for rec in self:
            childs = self.env['asset.running.category'].search([('parent_id', '=', rec.id)])
            rec.child_count = len(childs)
            if len(childs) != 0:
                rec.is_parent = True

    def set_compute_child_all(self):
        categ_all = self.env['asset.running.category'].search([])
        for categ in categ_all:
            childs = self.env['asset.running.category'].search([('parent_id', '=', categ.id)])
            categ.child_count = len(childs)
            if len(childs) != 0:
                categ.is_parent = True
            categ._compute_code_account_asset()


class AccountPayment(models.Model):

    _inherit = "account.payment"

    asset_running_id = fields.Many2one("asset.running", string=_("Patrimoine Encours"))