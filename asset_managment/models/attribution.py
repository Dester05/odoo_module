# -*- coding: utf-8 -*-

'''
Created on 09 Octobre. 2022

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
from odoo.addons import decimal_precision as dp
import logging
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)


class RequestNeddAsset(models.Model):
    """
    Class Asset Managment
    """
    _name = "request.need.asset"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin','image.mixin']
    _description = "Besoin patrimoine"

    name = fields.Char(string=_("Libellé"),index=True,tracking=True, help="")
    responsible_id = fields.Many2one("res.users", string=_("Responsable/Superieur Hiérachique"), tracking=True, help="")
    user_id = fields.Many2one('res.users', string='Utilisateur', index=True,
                              tracking=True, default=lambda self: self.env.user)
    date = fields.Date(string=_("Date demande") , default=date.today(), tracking=True,)
    minister_id = fields.Many2one("hr.minister", string=_("Ministère"), index=True)
    department_id = fields.Many2one("hr.department", string=_("Direction"),tracking=True, index=True)
    service_id = fields.Many2one("hr.service", string=_("Structure"),tracking=True, index=True)
    state = fields.Selection([('draft','Brouillon'),
                              ('submit', 'Soumis'),
                              ('approved', 'Approuvé'),
                              ('refused', 'Refusé'),
                              ('close', 'Validé'),
                              ], default='draft', string=_("Etat"), readonly=True,tracking=True)
    request_line_ids = fields.One2many("request.need.asset.line", "request_id", string=_("Liste besoin"), help="")
    active = fields.Boolean('Active', default=True, tracking=True,)
    doc_number = fields.Integer(string=_("Doc Number"), compute="_get_attachment_number")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    motif_refus = fields.Text(string=_("Motif Refus"), tracking=True,)

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name, }
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    def action_draft(self):
        for rec in self:
            rec.write({'state': 'draft', })

    def action_close(self):
        for rec in self:
            rec.write({'state': 'close', })


    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)


    def action_submit(self):
        for rec in self:
            if len(rec.request_line_ids) == 0:
                raise ValidationError(_("Attention, vous devriez ajouter au moins une ligne de besoin souhaité"))
            rec.write({'state':'submit'})
            res_users = self.env['res.users'].search([])

            template = self.env.ref('asset_managment.email_template_request_need_submit')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(rec.id, force_send=True)

            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("asset_managment.group_request_need").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                partner_to_subscribe.add(rec.user_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                self.message_post_with_view('asset_managment.request_need_template',
                                            values={'name': rec.name,
                                                    'responsible': (rec.responsible_id.partner_id.name or ""),
                                                    'user': (rec.user_id.partner_id.name or ""),
                                                    'date': rec.date.strftime('%d-%m-%Y')})

            except:
                self.env.user.notify_ValidationError(
                    _("Impossible d'envoyer la notification aux responsables Pour approbation !"))

    def action_approuve(self):
        for rec in self:
            rec.write({'state':'approved'})

            template = self.env.ref('asset_managment.email_template_request_need_validated')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(rec.id, force_send=True)


            try:

                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("asset_managment.group_request_need").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                partner_to_subscribe.add(rec.user_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                self.message_post_with_view('asset_managment.request_need_submit_template',
                                            values={'name': rec.name,
                                                    'responsible': (rec.responsible_id.partner_id.name or ""),
                                                    'user': (rec.user_id.partner_id.name or ""),
                                                    'date': rec.date.strftime('%d-%m-%Y')})

            except:
                self.env.user.notify_ValidationError(
                    _("Impossible d'envoyer la notification aux responsables Pour approbation !"))

    def action_refused(self):
        for rec in self:
            rec.write({'state':'refused'})

            template = self.env.ref('asset_managment.email_template_request_need_validated')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(rec.id, force_send=True)


            try:

                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("asset_managment.group_request_need").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                partner_to_subscribe.add(rec.user_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                self.message_post_with_view('asset_managment.email_template_request_need_refused',
                                            values={'name': rec.name,
                                                    'responsible': (rec.responsible_id.partner_id.name or ""),
                                                    'user': (rec.user_id.partner_id.name or ""),
                                                    'date': rec.date.strftime('%d-%m-%Y')})

            except:
                self.env.user.notify_ValidationError(
                    _("Impossible d'envoyer la notification aux responsables Pour approbation !"))

    def get_list_mail_partner(self):
        res_users = self.env['res.users'].search([])
        partner_to_subscribe = set()
        list_mail = ""
        for rs in res_users:
            if self.env.ref("asset_managment.group_request_need").id in rs.groups_id.ids or self.env.ref(
                    "base.group_system").id in rs.groups_id.ids:
                list_mail = list_mail + str(rs.partner_id.id) + ","
        return list_mail

    def action_get_purchase_order(self):
        purchase_action = self.env.ref('purchase.purchase_rfq')
        action = purchase_action.read()[0]
        action['context'] = {'default_request_need_ids': [(4,self.id)],
                             'default_origin': "BESOIN - ASSET",
                             }
        action['domain'] = str([('request_need_ids', '=', self.ids)])
        return action



class RequestNeddAsset(models.Model):
    """
    Class Asset Managment
    """
    _name = "request.need.asset.line"

    request_id = fields.Many2one("request.need.asset", string=_("Demande"), help="")
    product_id = fields.Many2one("product.product", string=_("Produit"))
    asset_id = fields.Many2one("asset.managment", string=_("Patrimoine"))
    quantity = fields.Float(string=_("Quantité"))
    quantity_in_stock = fields.Float(string=_("Qty En Stock"), compute="get_quantity_available", store=True)
    observation = fields.Char(string=_("Observation"), help="")

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        product = self.env['product.product'].browse(id_product).product_tmpl_id
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)


    @api.depends("product_id")
    def get_quantity_available(self):
        for rec in self:
            if rec.product_id:
                rec.quantity_in_stock = rec.product_id.product_tmpl_id.qty_available





class AttributionAsset(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.attribution"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin','image.mixin']
    _description = "Attribution patrimoine"


    def _default_location(self):
        loc = self.env['stock.location'].search([('usage','=','internal')])
        for lc in loc:
            return lc.id
        return False

    name = fields.Char(string=_("Libellé"), index=True, default="Attribution", tracking=True, help="")
    date = fields.Date(string=_("Date Attribution"), default=date.today(), tracking=True, help="")
    request_id = fields.Many2one("request.need.asset", string=_("Besoin"),tracking=True , help="")
    asset_id = fields.Many2one("asset.managment", string=_("Patrimoine"),tracking=True , help="")
    quantity = fields.Float(string=_("Quantité initial"))
    quantity_rest = fields.Float(string=_("Quantité Restante"))
    location_id = fields.Many2one("stock.location", default=_default_location, string=_("Magasin"), help="")
    responsible_id = fields.Many2one("res.users", string=_("Responsable/Superieur Hiérachique"), tracking=True, help="")
    user_id = fields.Many2one('res.users', string='Utilisateur', index=True,
                              tracking=True, default=lambda self: self.env.user)
    employee_id = fields.Many2one("hr.employee", string=_("Detenteur"), tracking=True , help="")
    minister_id = fields.Many2one("hr.minister", string=_("Ministère"), index=True)
    department_id = fields.Many2one("hr.department", string=_("Direction"),tracking=True,  index=True)
    service_id = fields.Many2one("hr.service", string=_("Structure"),tracking=True, index=True)

    state = fields.Selection([('draft', 'Brouillon'),
                              ('validated', 'Validé'),
                              ('cancel', 'Annulé'),
                              ], default='draft', string=_("Etat"), readonly=True, tracking=True)

    type = fields.Selection([('attribution', 'Attribution'),
                              ('re_attribution', 'Ré-Attribution'),
                              ],  string=_("Type"),  tracking=True)

    code = fields.Char(string=_("Code Attribution"),tracking=True, help="")
    doc_number = fields.Integer(string=_("Doc Number"), compute="_get_attachment_number")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    active = fields.Boolean('Active', default=True, tracking=True, )
    document_id = fields.Many2one("ir.attachment", string=_("Fiche d'attibution"))
    last_attribution_id = fields.Many2one("asset.attribution", string=_("Attribution Précedente"))

    picking_id = fields.Many2one("stock.picking", string=_("Sortie"), help="")

    old_asset_ids = fields.Many2many("asset.managment", string=_("Ancien Patrimoine à remplacer"), help="")


    def print_fiche_attribution(self):
        if self.type == "attribution":
            return self.env.ref('asset_managment.fiche_attribution_asset_report').report_action(self.id)

    def print_fiche_re_attribution(self):
        if self.type == "re_attribution":
            return self.env.ref('asset_managment.fiche_re_attribution_asset_report').report_action(self.id)


    def generate_ref_immo(self):
        if not self.asset_id.financial_source_id:
            raise ValidationError(_("Vous devriez renseigner le champ Source de finance sur le patrimoine avant la genération de la reference patrimoine !"))
        if self.asset_id and not self.code:
            seq = (self.asset_id.category_id.code  or "")+ "/" + (self.department_id.code or "")+ "/" + (self.service_id.code or "")+ "/" + (self.asset_id.financial_source_id.code or "") + "/" + self.env["ir.sequence"].next_by_code("assert.assert.number")
            self.code = seq
            self.asset_id.account_asset_ref = seq
            self.asset_id.generate_qr_code()


    @api.onchange("employee_id")
    def onchange_employee_department_id(self):
        department_lines = self.env['hr.department'].search([('id', '=', self.employee_id.department_id.id)])
        return {'domain': {'department_id': [('id', 'in', department_lines.ids)]}}


    # @api.onchange("employee_id")
    # def onchange_employee_service_id(self):
    #     service_lines = self.env['hr.service'].search([('id', '=', self.employee_id.service_id.id)])
    #     return {'domain': {'service_id': [('id', 'in', service_lines.ids)]}}


    @api.onchange("employee_id","type")
    def onchange_employee_asset_id(self):
        asset_lines = []
        if self.type == "attribution":
            asset_lines = self.env['asset.managment'].search([('is_attrib', '=', False)])
        else:
            asset_lines = self.env['asset.managment'].search([('is_re_attrib', '=', False)])
        return {'domain': {'asset_id': [('id', 'in', asset_lines.ids)]}}



    def get_list_mail_partner(self):
        res_users = self.env['res.users'].search([])
        partner_to_subscribe = set()
        list_mail = ""
        for rs in res_users:
            if self.env.ref("asset_managment.group_attribution_asset").id in rs.groups_id.ids or self.env.ref(
                    "base.group_erp_manager").id in rs.groups_id.ids or self.env.ref(
                    "asset_managment.group_manager").id in rs.groups_id.ids:
                list_mail = list_mail + str(rs.partner_id.id) + ","
        return list_mail

    def action_notification(self):
        for rec in self:

            template = self.env.ref('asset_managment.email_template_asset_attribution_submit')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(rec.id, force_send=True)

            try:

                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("base.group_erp_manager").id in rs.groups_id.ids or self.env.ref(
                            "asset_managment.group_manager").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                if rec.user_id:
                    partner_to_subscribe.add(rec.user_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                self.message_post_with_view('asset_managment.asset_attribution_submit_template',
                                            values={'asset_name': rec.asset_id.product_id.name,
                                                    'responsible': (rec.responsible_id.partner_id.name or ""),
                                                    'asset_user': (rec.employee_id.name or ""),
                                                    'date': rec.date.strftime('%d-%m-%Y')})

            except:
                self.env.user.notify_ValidationError(
                    _("Impossible d'envoyer la notification aux responsables !"))



    @api.onchange("employee")
    def onchange_employee(self):
        for rec in self:
            rec.user_id = rec.employee_id.user_id.id

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name, }
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action


    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)


    def action_validated(self):
        for rec in self:
            if not rec.document_id:
                raise ValidationError(_("Vous ne pouvez pas valider sans attacher la fiche d'attribution visée par le détenteur"))

            rec.write({'state':'validated',})
            rec.asset_id.write({'holder_id': rec.employee_id.id,
                                'holder_partner_id':rec.employee_id.address_id.id,
                                'department_id':rec.department_id.id,
                                'service_id':rec.service_id.id,
                                'is_attrib':True,
                                'commissioning_date':self.date,
                                })

            # sequence_number = self.env['ir.sequence'].next_by_code('assert.attribution.number')
            # sequence_number = rec.asset_id.account_asset_ref

            rec.generate_ref_immo()

            rec.write({'quantity_rest':rec.quantity})

            #Sortie Magasin
            if rec.type == "attribution" and rec.asset_id.product_id.type == "product":
                rec.asset_id.write({'is_attrib':True})
                picking_type_out = self.env['stock.picking.type'].search(
                    [('code', 'in', ['outgoing']), ('default_location_src_id', '=', rec.location_id.id)], limit=1)

                picking_out = self.env['stock.picking'].create({'location_id': rec.location_id.id,
                                                                'location_dest_id': self.env.ref('stock.stock_location_customers').id,
                                                                'picking_type_id': picking_type_out.id,
                                                                'origin': "ATTRIBUTION-"+rec.code or "",
                                                                'user_id': rec.responsible_id.id,
                                                                })
                if rec.quantity > 0:
                    picking_out.write({'move_ids_without_package': [(0, 0, {'product_id': rec.asset_id.product_id.id,
                                                                                'name': rec.asset_id.product_id.name,
                                                                                'product_uom_qty': rec.quantity,
                                                                                'quantity': rec.quantity,
                                                                                'product_uom': rec.asset_id.product_id.uom_id.id,
                                                                                'location_id': picking_out.location_id.id,
                                                                                'location_dest_id': picking_out.location_dest_id.id,
                                                                                })]})
                    rec.write({'picking_id':picking_out})
                    rec.picking_id.action_confirm()
                    rec.picking_id.button_validate()
                else:
                    raise ValidationError(_("Attention, la quantité doit être superieure à zero !!!"))

            if rec.type == "re_attribution" and rec.asset_id.product_id.type == "product":
                rec.asset_id.write({'is_re_attrib': True})

                if rec.last_attribution_id.quantity_rest - rec.quantity >= 0:
                    rec.write({'quantity_rest': rec.last_attribution_id.quantity_rest - rec.quantity})
                else:
                    raise ValidationError(_("La quantité à réattribuer ne doit pas être supérieure à la quantité initiale !!! "))



            # res_users = self.env['res.users'].search([])
            # try:
            #     # template = self.env.ref('asset_managment.email_template_request_need_submit')
            #     # mail_template = self.env['mail.template'].sudo().browse(template.id)
            #     # mail_template.send_mail(rec.id, force_send=True)
            #
            #     partner_to_subscribe = set()
            #     for rs in res_users:
            #         if self.env.ref("base.group_erp_manager").id in rs.groups_id.ids or self.env.ref(
            #                 "asset_managment.group_manager").id in rs.groups_id.ids:
            #             partner_to_subscribe.add(rs.partner_id.id)
            #
            #     partner_to_subscribe.add(rec.responsible_id.partner_id.id)
            #     if rec.user_id:
            #         partner_to_subscribe.add(rec.user_id.partner_id.id)
            #     self.message_subscribe(partner_ids=list(partner_to_subscribe))
            #
            #     self.message_post_with_view('asset_managment.asset_attribution_template',
            #                                 values={'asset_name': rec.asset_id.product_id.name,
            #                                         'responsible': (rec.responsible_id.partner_id.name or ""),
            #                                         'asset_user': (rec.employee_id.name or ""),
            #                                         'date': rec.date.strftime('%d-%m-%Y')})
            #
            # except:
            #     self.env.user.notify_ValidationError(
            #         _("Impossible d'envoyer la notification aux responsables !"))



    def action_cancel(self):
        for rec in self:
            rec.write({'state': 'cancel', })
            rec.asset_id.write({'holder_id': False, 'holder_partner_id': False})

    def action_draft(self):
        for rec in self:
            rec.write({'state': 'draft', })


    def print_fiche_detenteur(self):
        return self.env.ref('asset_managment.fiche_detenteur_report').report_action(self.employee_id.id)



class AssetAttributionDocumentsLoading(models.Model):
    """
    """

    _inherit = 'ir.attachment'

    @api.model
    def create(self, vals):
        res = super(AssetAttributionDocumentsLoading, self).create(vals)
        if res.res_model and res.res_model == "asset.attribution":
            if res.res_model and res.res_id:
                obj = self.env[res.res_model].search([('id', '=', res.res_id)])
                if obj:
                    obj.write({'document_id':res.id})
        return res

