# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _
from odoo.exceptions import *

class ResCompany(models.Model):

    _inherit = "res.company"

    additional_hours = fields.Integer(
        "Additional Hours",
        help="Provide the min hours value for \
                                      check in, checkout days, whatever the \
                                      hours will be provided here based on \
                                      that extra days will be calculated.",
    )




class ResPartner(models.Model):

    _inherit = "res.partner"

    @api.model
    def create(self, vals):

        partner = self.env['res.partner'].search([])
        for p in partner:
            if (vals.get('company_type') == "company" and p.name and p.name.lower() == vals.get('name','').lower()) or ((vals.get('company_type') == "person") and (p.name and p.name.lower() == vals.get('name','').lower()  )): #or (p.identification and p.identification.lower() == vals.get('identification','').lower())
                raise Warning(_("Le contact "+str(p.name or "")+" de la pièce d'identication "+ (p.identification or "XXXX") +" existe déjà !"))

        res = super(ResPartner, self).create(vals)
        nb = res.id
        cod = str(nb)
        if len(str(nb)) == 1:
            cod = "0000" + str(nb)
        if len(str(nb)) == 2:
            cod = "000" + str(nb)
        if len(str(nb)) == 3:
            cod = "00" + str(nb)
        if len(str(nb)) == 4:
            cod = "0" + str(nb)
        res.write({'partner_ref': cod})
        return res

    maiden_name = fields.Char(string=_("Nom de Jeune fille"), help="")
    birthday = fields.Date(string=_("Date Naissance"), help="")
    place_birthday = fields.Char(string=_("Lieu de naissance"), help="")
    country_resident_id = fields.Many2one("res.country", string=_("Pays de résidance"))
    identification = fields.Char(string=_("Identification"), placeholder="CNI, PASSPORT, CS", help="")
    date_deliver = fields.Date(string=_("Date délivrance"), help="")
    identification_place_deliver = fields.Char(string=_("Lieu délivrance"), help="")
    alias = fields.Char(string=_("Alias"), index=True)
    is_employee = fields.Boolean(default=False, string=_("Est Un employé"))

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    partner_ref = fields.Char("Ref", index=True, help="")

    folio = fields.Char(string=_("Folio"), help="")
    room = fields.Char(string=_("Chambre"), help="")
    loyal = fields.Selection([
        ('0', 'Normal'),
        ('1', 'Fidèle'),
    ], default='0', index=True, string="Fidelité")


    def update_code_ref_partner(self):
        obpd = self.env['res.partner'].search([])
        for p in obpd:
            nb = p.id
            cod = str(nb)
            if len(str(nb)) == 1:
                cod = "0000" + str(nb)
            if len(str(nb)) == 2:
                cod = "000" + str(nb)
            if len(str(nb)) == 3:
                cod = "00" + str(nb)
            if len(str(nb)) == 4:
                cod = "0" + str(nb)
            p.write({'partner_ref': cod})


    def add_room_to_partner(self):
        context = dict(self.env.context or {})
        context['default_partner_id'] = self.id
        context['default_company_id'] = self.env.user.company_id.id
        return {
            'name': 'hotel Folio',
            'res_model': 'hotel.folio',
            'view_mode': 'form',
            'view_id': False,
            'res_id': False,
            'context': context,
            'type': 'ir.actions.act_window',
            'target': 'current'  # will open a popup with mail.message list
        }
        return action


    def set_partner_customer_supplier(self):
        sale = self.env['sale.order'].search([('partner_id', '=', self.id)])
        pos = self.env['pos.order'].search([('partner_id', '=', self.id)])
        purchase = self.env['purchase.order'].search([('partner_id', '=', self.id)])
        if len(sale) != 0 or len(pos) != 0:
            if self.customer_rank == 0:
                self.write({'customer_rank': self.customer_rank + 1})
        if len(purchase) != 0:
            if self.supplier_rank == 0:
                self.write({'supplier_rank': self.supplier_rank + 1})


class ResContry(models.Model):

    _inherit = "res.country"

    @api.model
    def create(self, vals):
        res = super(ResContry, self).create(vals)

        if self.env.ref("base.group_system").id not in self.env.user.groups_id.ids:
            raise UserError(
                _("Désolé, vous n'avez pas le droit de créer cet objet, Can not create country !"))
        return res


class ResCompanyBranch(models.Model):
    """ """
    _inherit = "res.branch"

    def get_hotel_branches(self):
        return self.sudo().search([])


class ResUsers(models.Model):
    """ """
    _inherit = "res.users"

    code_promo = fields.Char(string=("Code Promo"))