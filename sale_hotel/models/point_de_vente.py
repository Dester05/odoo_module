# -*- coding: utf-8 -*-

'''
Created on 17 Nov. 2020

@author: DESTER
'''

from odoo import api, fields, models, tools, _
from odoo.tools import float_is_zero
from odoo.exceptions import UserError
from odoo.http import request
from odoo.osv.expression import AND
import base64

from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . import function
import logging
import json
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class PosConfig(models.Model):

    _inherit = 'pos.config'

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), help="")
    branch_name = fields.Char(string="Branch Name", store=True,
                              help='Branch name',
                              related='agence_id.name')


class PosSession(models.Model):


    _inherit = 'pos.session'
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place",string=_("Lieu de travail"), related="config_id.work_place_id", store=True, help="")


    def set_open(self):
        for rec in self:
            rec.write({'state':'opened'})


class PosOrder(models.Model):

    _name = "pos.order"
    _inherit = ['pos.order', 'portal.mixin', 'mail.thread', 'mail.activity.mixin']

    @api.model
    def create(self, vals):
        res = super(PosOrder, self).create(vals)
        return res

    state = fields.Selection(
        [('draft', 'New'), ('cancel', 'Cancelled'), ('paid', 'Paid'), ('done', 'Posted'), ('invoiced', 'Invoiced')],
        'Status', readonly=True, copy=False, default='draft', track_visibility="onchange",)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), related="session_id.work_place_id", store=True,  help="")
    agence_name = fields.Char(string=_("Agence Name"), compute="_compute_agence_name", store=True)
    # group de visibilité
    visibly_group_id = fields.Many2one("group.category.visibly",
                                       copy=True, string=_("Groupe d'accès")) #default=lambda self: self.env.user.visibly_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)
    paiement_method_name = fields.Char(string=_("Moyen de paiement"), compute="_compute_paiement_method_name", store=True)
    is_open_to_update = fields.Boolean(default=False)
    picking_cancel_id = fields.Many2one("stock.picking", string=_("Picking Cancel"))


    @api.depends("agence_id","state")
    def _compute_agence_name(self):
        for rec in self:
            if rec.agence_name:
                rec.agence_name = rec.agence_id.name


    @api.depends("payment_ids","state","amount_paid")
    def _compute_paiement_method_name(self):

        for rec in self:
            chn = ""
            for pay in rec.payment_ids:
                chn = chn + pay.payment_method_id.name+"/"
            rec.paiement_method_name = chn
            chn = ""

    def compute_paiement_method_name(self):
        pos = self.env['pos.order'].search([])
        for rec in pos:
            chn = ""
            for pay in rec.payment_ids:
                chn = chn + pay.payment_method_id.name + "/"
            rec.write({'paiement_method_name':chn})


    def set_draft(self):
        for rec in self:
            rec.state = "draft"
            rec.is_open_to_update = True

    def set_cancel(self):
        for rec in self:
            # rec.state = "cancel"
            if rec.session_id.state == "opened":
                self.create_picking_return_to_cancel()
                rec.state = "cancel"
            else:
                raise UserWarning(_("Vous ne pouvez pas annuler une commande d'une session non encours !!!"))

    def set_paid(self):
        for rec in self:
            rec.state = "paid"
            rec.is_open_to_update = False

    def set_posted(self):
        for rec in self:
            rec.state = "done"
            rec.is_open_to_update = False

    def set_invoiced(self):
        for rec in self:
            rec.state = "invoiced"
            rec.is_open_to_update = False



    @api.depends("visibly_group_id", "date_order", "amount_total")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.visibly_group_id.group_doc_ids.ids
            list_id.sort()
            if len(rec.visibly_group_id.group_doc_ids) != 0:
                for d in list_id:
                    liste.append(d)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False


    def update_group_visibly(self):
        sales = self.env['pos.order'].search([])
        for s in sales:
            s.write({'visibly_group_id': False})
            s.compute_group_doc()

    def create_picking_return_to_cancel(self):
        """Create a picking for each order and validate it."""
        Picking = self.env['stock.picking']
        # If no email is set on the user, the picking creation and validation will fail be cause of
        # the 'Unable to log message, please configure the sender's email address.' error.
        # We disable the tracking in this case.
        if not self.env.user.partner_id.email:
            Picking = Picking.with_context(tracking_disable=True)
        Move = self.env['stock.move']
        StockWarehouse = self.env['stock.warehouse']
        for order in self:
            if not order.lines.filtered(lambda l: l.product_id.type in ['product', 'consu']):
                continue
            address = order.partner_id.address_get(['delivery']) or {}
            picking_type = order.picking_type_id
            return_pick_type = order.picking_type_id.return_picking_type_id or order.picking_type_id
            order_picking = Picking
            return_picking = Picking
            moves = Move
            location_id = picking_type.default_location_src_id.id
            if order.partner_id:
                destination_id = order.partner_id.property_stock_customer.id
            else:
                if (not picking_type) or (not picking_type.default_location_dest_id):
                    customerloc, supplierloc = StockWarehouse._get_partner_locations()
                    destination_id = customerloc.id
                else:
                    destination_id = picking_type.default_location_dest_id.id

            if picking_type:
                message = _("This transfer has been created from the point of sale session: <a href=# data-oe-model=pos.order data-oe-id=%d>%s</a>") % (order.id, order.name)
                picking_vals = {
                    'origin': order.name,
                    'partner_id': address.get('delivery', False),
                    'user_id': False,
                    'date_done': order.date_order,
                    'picking_type_id': picking_type.id,
                    'company_id': order.company_id.id,
                    'move_type': 'direct',
                    'note': order.note or "",
                    'location_id': location_id,
                    'location_dest_id': destination_id,
                }
                # pos_qty = any([x.qty > 0 for x in order.lines if x.product_id.type in ['product', 'consu']])
                # if pos_qty:
                #     order_picking = Picking.create(picking_vals.copy())
                #     if self.env.user.partner_id.email:
                #         order_picking.message_post(body=message)
                #     else:
                #         order_picking.sudo().message_post(body=message)
                neg_qty = any([x.qty > 0 for x in order.lines if x.product_id.type in ['product', 'consu']])
                if neg_qty:
                    return_vals = picking_vals.copy()
                    return_vals.update({
                        'location_id': destination_id,
                        'location_dest_id': return_pick_type != picking_type and return_pick_type.default_location_dest_id.id or location_id,
                        'picking_type_id': return_pick_type.id
                    })
                    return_picking = Picking.create(return_vals)
                    if self.env.user.partner_id.email:
                        return_picking.message_post(body=message)
                    else:
                        return_picking.sudo().message_post(body=message)

            for line in order.lines.filtered(lambda l: l.product_id.type in ['product', 'consu'] and not float_is_zero(l.qty, precision_rounding=l.product_id.uom_id.rounding)):
                moves |= Move.create({
                    'name': line.name,
                    'product_uom': line.product_id.uom_id.id,
                    'picking_id':  return_picking.id,
                    'picking_type_id': return_pick_type.id,
                    'product_id': line.product_id.id,
                    'product_uom_qty': abs(line.qty),
                    'state': 'draft',
                    'location_id': destination_id,
                    'location_dest_id': return_pick_type.default_location_dest_id.id or location_id,
                })

            # prefer associating the regular order picking, not the return
            order.write({'picking_cancel_id': return_picking.id})

            if return_picking:
                order._force_picking_done(return_picking)

            # when the pos.config has no picking_type_id set only the moves will be created
            if moves and not return_picking and not order_picking:
                moves._action_assign()
                moves.filtered(lambda m: m.product_id.tracking == 'none')._action_done()
        return True


    def _force_picking_done(self, picking):
        """Force picking in order to be set as done."""
        self.ensure_one()
        picking.action_assign()
        picking.button_validate()

    def compute_all(self):
        total = 0
        total_ht = 0
        total_tax = 0
        for order in self:
            for line in order.lines:
                line.price_subtotal = line.qty * line.price_unit
                line.price_subtotal_incl = line.qty * line.price_unit + sum(tax.amount/100 for tax in  order.lines.tax_ids)

                total_ht = total_ht + line.price_subtotal
                total = total + line.price_subtotal_incl

            for tax in order.lines.tax_ids:
                total_tax = total_tax + tax.amount / 100
            order.amount_tax = total_tax
            order.amount_total = total + total_tax


    def _get_default_line_to_return(self):
        value = []
        for line in self.lines:
            value.append((0,0, {'product_id':line.product_id.id,
                                'name':line.name,
                                'price_unit':-line.price_unit,
                                'qty': -line.qty,
                                'discount': -line.discount,
                                'price_subtotal': -line.price_subtotal,
                                'price_subtotal_incl': -line.price_subtotal_incl,
                                'tax_ids':line.tax_ids.ids,
                                'order_line_id':line.id,
                                }))
        return value




    def refund_by_choice_product(self):
        self.ensure_one()
        order_transient = False

        context = dict(self.env.context or {})
        context['default_lines'] = self._get_default_line_to_return()
        context['default_partner_id'] = self.partner_id.id
        context['default_order_id'] = self.id
        context['default_pricelist_id'] = self.pricelist_id.id
        context['default_fiscal_position_id'] = self.fiscal_position_id.id
        context['default_amount_total'] = self.amount_total

        action = {
            'name': _('Product A Retourner'),
            'view_mode': 'form',
            'res_model': 'pos.order.transientmodel',
            'view_id': self.env.ref('sale_hotel.sale_hotel_pos_order_transientmodel_views_form').id,
            'type': 'ir.actions.act_window',
            'res_id': order_transient,
            'context': context,
            'target': 'new',
        }
        return action


    def button_print_pos_order_ticket(self):
        return self.env.ref('sale_hotel.pos_order_report_ticket').report_action(self.id)


class PosOderTransientModel(models.TransientModel):
    """"""

    _name = "pos.order.transientmodel"
    _description = "Pos Order Transient"

    order_id = fields.Many2one("pos.order", string=_("POS"), help="")
    partner_id = fields.Many2one("res.partner", string=_("Partenaire"), help="")
    lines = fields.One2many("pos.order.line.transientmodel", "order_id", string=_("Order Line"), help="")
    amount_tax = fields.Float(string='Taxes', digits=0, readonly=True)
    amount_total = fields.Float(string='Total', digits=0, readonly=True,)
    amount_paid = fields.Float(string='Paid', states={'draft': [('readonly', False)]},
                               readonly=True, digits=0)
    amount_return = fields.Float(string='Returned', digits=0, readonly=True)
    pricelist_id = fields.Many2one('product.pricelist', string='Pricelist', states={
        'draft': [('readonly', False)]}, readonly=True)

    # payment_ids = fields.One2many('pos.payment', 'pos_order_id', string='Payments', readonly=True)

    fiscal_position_id = fields.Many2one(
        comodel_name='account.fiscal.position', string='Fiscal Position',
        readonly=True,
        states={'draft': [('readonly', False)]},
    )


    @api.onchange('lines','order_id')
    def _onchange_amount_all(self):
        total = 0
        for order in self:
            for line in order.lines:
                total = total + line.price_subtotal
            order.amount_total = total

    def compute_amount_all(self):
        total = 0
        total_tax = 0
        for order in self:
            for line in order.lines:
                total = total + line.price_subtotal
            order.amount_total = total
            for tax in order.lines.tax_ids:
                total_tax = total_tax + tax.amount/100
            order.amount_tax = total_tax


    def validated(self):
        refund_orders = self.env['pos.order']
        for order in self:
            # When a refund is performed, we are creating it in a session having the same config as the original
            # order. It can be the same session, or if it has been closed the new one that has been opened.
            current_session = order.order_id.session_id #.config_id.current_session_id
            # if not current_session:
            #     raise UserError(_(
            #         'To return product(s), you need to open a session in the POS %s') % order.order_id.session_id.config_id.display_name)
            refund_order = order.order_id.copy({
                'name': order.order_id.name + _(' REFUND'),
                'session_id': current_session.id,
                'date_order': fields.Datetime.now(),
                'pos_reference': order.order_id.pos_reference,
                'lines': False,
                'amount_tax': -order.amount_tax,
                'amount_total': -order.amount_total,
                'amount_paid': 0,
            })
            for line in order.lines:
                PosOrderLineLot = self.env['pos.pack.operation.lot']
                for pack_lot in line.order_line_id.pack_lot_ids:
                    PosOrderLineLot += pack_lot.copy()
                order_line = self.env['pos.order.line'].create({'product_id': line.product_id.id,
                    'price_unit': -line.price_unit,
                    'name': (line.name or "") + _(' REFUND'),
                    'qty': line.qty,
                    'discount':line.discount,
                    'tax_ids': line.tax_ids.ids,
                    'order_id': refund_order.id,
                    'price_subtotal': -line.price_subtotal,
                    'price_subtotal_incl': -line.price_subtotal_incl,
                    'pack_lot_ids': PosOrderLineLot,
                })
                order_line._compute_amount_line_all()
            refund_order._onchange_amount_all()
            refund_orders |= refund_order
            refund_order.compute_all()
        return {
            'name': _('Return Products'),
            'view_mode': 'form',
            'res_model': 'pos.order',
            'res_id': refund_orders.ids[0],
            'view_id': False,
            'context': self.env.context,
            'type': 'ir.actions.act_window',
            'target': 'current',
        }

class PosOderLineTransientModel(models.TransientModel):
    """"""

    _name = "pos.order.line.transientmodel"
    _description = "Pos Order Transient"

    name = fields.Char(string='Line No', required=True, copy=False)
    order_id = fields.Many2one("pos.order.transientmodel", string=_("POS"), help="")
    order_line_id = fields.Many2one("pos.order.line", string=_("Order line"), help="")
    product_id = fields.Many2one('product.product', string='Product', domain=[('sale_ok', '=', True)], required=True,
                                 )
    price_unit = fields.Float(string='Prix Unitaire', digits=0)
    qty = fields.Float('Quantité', digits='Product Unit of Measure', default=1)
    tax_ids = fields.Many2many('account.tax', string='Taxes', readonly=True)
    price_subtotal = fields.Float(string='Subtotal w/o Tax', digits=0,
                                  readonly=True,)
    price_subtotal_incl = fields.Float(string='Subtotal', digits=0,
                                       readonly=True)
    discount = fields.Float(string='Discount (%)', digits=0, default=0.0)

    @api.onchange('price_unit', 'tax_ids', 'qty', 'discount', 'product_id')
    def _onchange_amount_line_all(self):
        for line in self:
            line.price_subtotal = line.qty * line.price_unit
            line.price_subtotal_incl = line.qty * line.price_unit



class PosOrderLine(models.Model):

    _inherit = "pos.order.line"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    related="order_id.work_place_id", store=True, help="")
    state = fields.Selection(
        [('draft', 'New'), ('cancel', 'Cancelled'), ('paid', 'Paid'), ('done', 'Posted'), ('invoiced', 'Invoiced')],
        'Status', readonly=True, copy=False, default='draft', related="order_id.state", store=True)
    user_id = fields.Many2one("res.users", string=_("Caissier"), related="order_id.user_id", store=True)


class HrEmployee(models.Model):

    _inherit = 'hr.employee'

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)


class PosPaymentMethod(models.Model):
    """"""

    _inherit = "pos.payment.method"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")
    is_treso_reel = fields.Boolean(default=True, string=_("Tresorerie réelle"))
    active = fields.Boolean(default=True, string=_("Archivé"))


class PosPayment(models.Model):
    """"""
    _inherit = "pos.payment"

    amount = fields.Monetary(string='Amount', required=True, currency_field='currency_id', help="Total amount of the payment.")
    employee_id = fields.Many2one('hr.employee', related="pos_order_id.employee_id", store=True, help="Person who uses the cash register. It can be a reliever, a student or an interim employee.", states={'done': [('readonly', True)], 'invoiced': [('readonly', True)]})

