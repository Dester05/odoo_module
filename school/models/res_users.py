# See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _


class ResUsers(models.Model):

    _inherit = "res.users"

    @api.model
    def create(self, vals):
        '''Inherit Method to create user of group teacher or parent'''
        vals.update({'employee_ids': False})
        user_rec = super(ResUsers, self).create(vals)
        if self._context.get('teacher_create', False):
            teacher_grp_id = self.env.ref('school.group_school_teacher')
            user_base_grp = self.env.ref('base.group_user')
            contact_create = self.env.ref('base.group_partner_manager')
            teacher_group_ids = [user_base_grp.id, teacher_grp_id.id,
                                 contact_create.id]
            user_rec.write({'groups_id': [(6, 0, teacher_group_ids)],
                            'company_id': self._context.get('school_id'),
                            'company_ids': [(4, self._context.get('school_id'))
                                            ]})
        return user_rec


class ResPartner(models.Model):

    _inherit = "res.partner"

    customer = fields.Boolean(string='Est un client', default=True, tracking=True,
                              help="Check this box if this contact is a customer. It can be selected in sales orders.")
    supplier = fields.Boolean(string='Est Un Fournisseur', tracking=True,
                              help="Check this box if this contact is a vendor. It can be selected in purchase orders.")

    def set_partner_customer_supplier(self):
        partners = self.env['res.partner'].search([])
        for p in partners:
            sale = self.env['account.move'].search([('partner_id', '=', p.id)])
            purchase = self.env['purchase.order'].search([('partner_id', '=', p.id)])
            p.write({'customer':False, 'supplier':False})
            if len(sale) != 0:
                p.write({'customer':True})
            if len(purchase) != 0:
                p.write({'supplier':True})