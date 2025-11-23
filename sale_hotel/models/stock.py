# -*- coding: utf-8 -*-

'''
Created on 17 Nov. 2020

@author: DESTER
'''


from odoo import models, fields, api,  _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
from . import integerToWord
from . import function
import logging
import json
import uuid
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class StockLocation(models.Model):
    """ """
    _inherit = "stock.location"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")

    responsible_ids = fields.Many2many("res.users", string=_("Responsable"), help="Indique la liste des responsable de l'emplacement/Dépot")


    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)

    def get_qty_in_prod(self, id_stock_location, id_product, date_deb, date_fin):
        qty_moved_in = 0
        stock_line_in = self.env['stock.move.line'].search([('date', '>=', date_deb), ('date', '<=', date_fin), ('product_id', '=', id_product),('location_dest_id','=',id_stock_location)])
        for st_in in stock_line_in:
            stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
            for value in stock_picking_in:
                if value.picking_type_id.code in ["incoming", "internal", "mrp_operation"]:
                    qty_moved_in += st_in.qty_done
        return qty_moved_in

    def get_last_purchase_product(self, product):
        purcharses = self.env['purchase.order'].search([('state', 'in', ['purchase'])],
                                                       order="id desc")
        for p in purcharses:
            for line in p.order_line:
                if line.product_id.id == product.id:
                    return p
        return False


    def get_get_stock_location_excel(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/stock/emplacement/excel_report/%s' % (self.id),
            'target': 'new',
        }


    def get_stock_location(self):

        j = date.today()

        j_v_in = j.strftime('%Y-%m-%d') + str(" 1:00:00")
        j_v_out = j.strftime('%Y-%m-%d') + str(" 23:00:00")

        ligne = []
        list_all = []
        total_remise = 0
        total = 0
        qty_moved_in = 0
        qty_moved_out = 0
        old_qty = 0
        actual_qty = 0
        qty = 0
        pu = 0
        discount = 0
        sous_total = 0

        products = self.env['product.product'].search([('type','=','product')], order="name asc")
        for p in products:
            list_stock_line_prod = self.env['stock.move.line'].search([ '|', ('location_id', '=', self.id), ('location_dest_id', '=', self.id), ('product_id','=',p.id),('date', '>=', j_v_in), ('date', '<=', j_v_out)])
            # POS VENTE
            for stock_line in list_stock_line_prod:

                #Stock En Entree (User Manager)
                # stock_line_in = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out),('location_dest_id', '=', self.id),('product_id','=',stock_line.product_id.id)])
                # for st_in in stock_line_in:
                #     stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
                #     if stock_picking_in.picking_type_id.code == "incoming":
                #         qty_moved_in += st_in.qty_done

                qty_moved_in = self.get_qty_in_prod(self.id, p.id, j_v_in, j_v_out)
                # _logger.info("PRODUIT....." + stock_line.product_id.name + "...QTY.IN.." + str(qty_moved_in))

                #Stock En Sortie (User concerné uniquement)
                stock_picking_out = self.env['stock.picking'].search([('name', '=', stock_line.reference)])
                if stock_picking_out.picking_type_id.code == "outgoing":
                    qty_moved_out += stock_line.qty_done

            actual_qty =  self.get_product_qty(self.id, p.id)  #p.qty_available

            old_qty = actual_qty - (qty_moved_in - qty_moved_out)

            if qty_moved_out != 0 or qty_moved_in != 0 or actual_qty != 0:
                # p_purchase = self.get_last_purchase_product(p)
                # if p_purchase:
                #     pa = p_purchase.pri
                ligne.append( {'product': p.name,
                                'code': p.default_code,
                                'old_qty': old_qty,
                                'qty_moved_in': qty_moved_in,
                                'qty':qty,
                                'qty_moved_out': qty_moved_out,
                                'pu': pu,
                                'discount': discount,
                                'sous_total': sous_total,
                                'actual_qty': actual_qty,
                                'pv': p.list_price,
                                'pa': p.standard_price,
                               })

            qty_moved_in = 0
            qty_moved_out = 0
            old_qty = 0
            actual_qty = 0
            qty = 0
            pu = 0
            discount = 0
            sous_total = 0

        list_all.append({'ligne': ligne})
        return list_all


    def print_get_stock_location(self):
        return self.env.ref('sale_hotel.stock_location_report').report_action(self.id)


    def print_get_stock_empty_location(self):
        return self.env.ref('sale_hotel.stock_location_empty_report').report_action(self.id)


    def getNameDate(self, dat):
        dat = parser.parse(dat)
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[dat.month - 1]
        d = dat.day
        y = dat.year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(nb))
        chn = chn + " " + symbol
        return chn

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s


    def create_type_operation_location(self):
        test_exit = self.env['stock.picking.type'].search([ '|', ('default_location_src_id','=',self.id),
                                                            ('default_location_dest_id','=',self.id)])
        if len(test_exit) == 0:
            seq_out = self.env['ir.sequence'].sudo().create({'name':'Picking IN '+str(self.name),
                                                     'code':'stock.picking.out'+self.name.split(' ')[0][0:3].upper(),
                                                     'prefix':'IN.'+self.name.split(' ')[0][0:3].upper(),
                                                     'padding':5,
                                                     'company_id': self.company_id.id,
                                                     })
            seq_out.write({'company_id': self.company_id.id})
            type_op_deliver = self.env['stock.picking.type'].sudo().create({'name': 'Livraison-' + (self.name.split(' ')[0] or ""),
                                                             'sequence_id': seq_out.id,
                                                             'barcode': 'WH-DELIVERY',
                                                             'code': 'outgoing',
                                                             'sequence_code':'OUT.'+self.name.split(' ')[0][0:3].upper(),
                                                             'company_id': self.company_id.id,

                                                             'return_picking_type_id': False})
            type_op_deliver.write({'company_id': self.company_id.id,
                                   'default_location_src_id': self.id,
                                   'agence_id':self.agence_id.id,
                                   'work_place_id': self.work_place_id.id,
                                   })

            seq_in = self.env['ir.sequence'].sudo().create({'name': 'Picking OUT ' + str(self.name),
                                                     'code': 'stock.picking.in' + self.name.split(' ')[0][0:3].upper(),
                                                     'prefix': 'OUT' + self.name.split(' ')[0][0:3].upper(),
                                                     'padding': 5,
                                                     'company_id': self.company_id.id,
                                                     })
            seq_in.write({'company_id': self.company_id.id})
            type_op_receipt = self.env['stock.picking.type'].sudo().create({'name':'Reception-'+(self.name.split(' ')[0] or ""),
                                                             'sequence_id': seq_in.id,
                                                             'barcode':'WH-RECEIPTS',
                                                             'code':'incoming',
                                                             'sequence_code': 'IN.'+self.name.split(' ')[0][0:3].upper(),
                                                                            'company_id': self.company_id.id,
                                                             'return_picking_type_id':type_op_deliver.id})

            type_op_receipt.write({'company_id': self.company_id.id,
                                   'default_location_dest_id':self.id,
                                   'agence_id': self.agence_id.id,
                                   'work_place_id': self.work_place_id.id,
                                   })

            type_op_deliver.write({'return_picking_type_id':type_op_receipt.id})
        return {}




class StockMove(models.Model):
    """ """
    _inherit = "stock.move"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")
    actual_qty = fields.Float(string=_("actuel"), compute="_compute_actual_qty")

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search(
            [('location_id', '=', id_stock_location), ('product_id', '=', id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)

    @api.depends("product_id", "product_uom", "product_uom_qty")
    def _compute_actual_qty(self):
        for rec in self:
            rec.actual_qty = 0
            if rec.picking_id.picking_type_id.code in ["internal", "outgoing"]:
                rec.actual_qty = rec.get_product_qty(rec.picking_id.location_id.id, rec.product_id.id)
            if rec.picking_id.picking_type_id.code in ["incoming"]:
                rec.actual_qty = rec.get_product_qty(rec.picking_id.location_dest_id.id, rec.product_id.id)



class StockMoveLine(models.Model):
    """ """
    _inherit = "stock.move.line"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")
    actual_qty_src = fields.Float(string=_("Stock final src"), compute="_compute_actual_qty", store=True, default=0)
    actual_qty_dest = fields.Float(string=_("Stock final dest"), compute="_compute_actual_qty", store=True, default=0)


    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        product = self.env['product.product'].browse(id_product).product_tmpl_id
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)

    @api.depends("state")
    def _compute_actual_qty(self):
        for rec in self:
            rec.actual_qty_dest = 0
            rec.actual_qty_src = 0
            if rec.state in ['done']:
                rec.actual_qty_dest = self.get_product_qty(rec.location_dest_id.id, rec.product_id.id)
                rec.actual_qty_src = self.get_product_qty(rec.location_id.id, rec.product_id.id)

                # if rec.location_id.usage in ['internal'] and rec.location_dest_id.usage in ['internal']:
                #     rec.actual_qty_dest = self.get_product_qty(rec.location_dest_id.id, rec.product_id.id)
                #     rec.actual_qty_src = self.get_product_qty(rec.location_id.id, rec.product_id.id)
                #
                #
                # if rec.location_id.usage in ['internal'] and rec.location_dest_id.usage in ['supplier', 'customer']:
                #     rec.actual_qty_src = self.get_product_qty(rec.location_id.id, rec.product_id.id)
                #
                # if rec.location_id.usage in ['supplier'] or rec.location_dest_id.usage in ['supplier', 'customer','internal']:
                #     rec.actual_qty_src = self.get_product_qty(rec.location_id.id, rec.product_id.id)
                #     rec.actual_qty_dest = self.get_product_qty(rec.location_dest_id.id, rec.product_id.id)


class StockPicking(models.Model):
    """ """
    _inherit = "stock.picking"

    @api.model
    def create(self, vals):
        if "name" in vals and vals.get('name') == False:
            st_name = uuid.uuid4().hex[0:10]
            vals.update({'name': "New" + str(st_name)})

        if "name" in vals and len(vals.get('name')) <= 10:
            seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.number')
            stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            while len(stpk) != 0:
                seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.number')
                stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            vals.update({'name': seq_num})
        res = super(StockPicking, self).create(vals)

        if res.picking_type_id.code in ["internal"] and res.location_id.id == res.location_dest_id.id:
            raise UserError(_("Vous ne pouvez pas faire un transfert interne dans le même Magasin"))

        # if res.name[0:11] == "WH/OTH.DFLT" or len(res.name) <= 14:
        if res.location_id.usage in ['internal'] and res.location_dest_id.usage in ['internal']:
            seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.tr.number')
            stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            while len(stpk) != 0:
                seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.tr.number')
                stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            res.name = seq_num
            return res

        if res.location_id.usage in ['internal'] and res.location_dest_id.usage in ['supplier', 'customer']:
            seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
            stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            while len(stpk) != 0:
                seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
                stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            res.name = seq_num
            return res

        if res.location_id.usage in ['supplier']:
            seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.in.number')
            stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            while len(stpk) != 0:
                seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.in.number')
                stpk = self.env['stock.picking'].search([('name', '=', seq_num)])

            res.name = seq_num
            return res

        if res.location_id.usage in ['customer']:
            seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
            stpk = self.env['stock.picking'].search([('name', '=', seq_num)])
            while len(stpk) != 0:
                seq_num = self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
                stpk = self.env['stock.picking'].search([('name', '=', seq_num)])

            res.name = seq_num
            return res

        res.name = self.env['ir.sequence'].next_by_code('stock.picking.default.number')

        return res

    def write(self, vals):
        if "name" in vals:
            picking_ref = vals.get('name')
            picking_test_exit = self.env['stock.picking'].search([('name', '=', picking_ref)])
            if len(picking_test_exit) != 0:
                while len(picking_test_exit) != 0:
                    picking_ref = self.env['ir.sequence'].next_by_code('stock.picking.default.number')
                    picking_test_exit = self.env['stock.picking'].search([('name', '=', picking_ref)])
                vals.update({'name': picking_ref})

        res = super(StockPicking, self).write(vals)
        return res

    def _default_name(self):
        st_name = uuid.uuid4().hex[0:10]
        return "New" + str(st_name)

    name = fields.Char(
        'Reference', default=_default_name,
        copy=False, index=True, readonly=True)


    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")


    # @api.onchange("picking_type_id","location_id")
    # def onchange_picking_type_id(self):
    #     if self.location_id and self.user_id.id not in self.location_id.responsible_ids.ids:
    #         self.env.user.notify_warning(message=_("Vous ne pouvez choisir que le dépot/Magasin dont vous êtes responsable"), title="ATTENTION", sticky="red")




    def button_validate(self):

        if self.picking_type_id.code in ["internal"] and self.location_id.id == self.location_dest_id.id:
            raise UserError(_("Vous ne pouvez pas faire un transfert interne dans le même Magasin"))


        if self.picking_type_id.code in  ["outgoing"] : #, "internal", "mrp_operation"]
            if self.location_id and self.env.user.id not in self.location_id.responsible_ids.ids and (self.env.user.id != self.env.ref('base.user_root').id) and (self.env.user.id != self.env.ref('base.public_user').id) :
                # self.env.user.notify_warning(message=_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin destination"), title="ATTENTION",sticky="red")
                raise UserError(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin source"))

        if self.picking_type_id.code in ["incoming","internal"]: #, "internal", "mrp_operation"]
            if self.location_dest_id and self.location_dest_id.usage in ['internal'] and self.env.user.id not in self.location_dest_id.responsible_ids.ids and (self.env.user.id != self.env.ref('base.user_root').id) and (self.env.user.id != self.env.ref('base.public_user').id):
                # self.env.user.notify_warning(message=_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin destination"), title="ATTENTION",sticky="red")
                raise UserError(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin destination"))


        res = super(StockPicking, self).button_validate()

        picking_supply = self.env['stock.supply.order'].search([('picking_id','=',self.id)])
        for pick in picking_supply:
            pick.write({'state':'done'})

        return res



class StockPickingType(models.Model):
    """ """
    _inherit = "stock.picking.type"

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")


class StockSupplyOrder(models.Model):
    """ """
    _name = "stock.supply.order"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Stock Supply Order"
    _order = "id desc"


    name = fields.Char(string=_("nom"), compute="_compute_name", tracking=True, store=True)
    code = fields.Char(string=_("Code"), default="New", tracking=True, help="")
    date_order = fields.Datetime(string=_("Date demande"), default=datetime.now(), tracking=True, help="")
    state = fields.Selection([('draft','Brouillon'),('open','Encours'),('done','Terminé')], tracking=True, default='draft', string=_("Status"))
    responsible_id = fields.Many2one("res.users", string=_("Demandeur"), default=lambda self: self.env.user )
    user_dest_id = fields.Many2one("res.users", string=_("Responsable dépot source"), required=True, help="" )
    line_ids = fields.One2many("stock.supply.order.line", "stock_supply_id", tracking=True, help="")
    location_src_id = fields.Many2one("stock.location", string=_("Magasin Source"), required=True, help="")
    location_dest_id = fields.Many2one("stock.location", string=_("Magasin Destination"), required=True, help="")
    picking_type_id = fields.Many2one("stock.picking.type", string=_("Type d'opération "), help="")
    picking_id = fields.Many2one("stock.picking", string=_("Picking"),tracking=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")

    def set_draft(self):
        self.write({'state':'draft'})

    # @api.onchange("location_dest_id","location_src_id")
    # def onchange_location_dest_id(self):
    #     for rec in self:
    #         if rec.location_dest_id:
    #             picking_type = self.env['stock.picking.type'].search([('code','in',['internal'])]) #('default_location_src_id','=',rec.location_dest_id.id),
    #             for pkg in picking_type:
    #                 rec.picking_type_id = pkg.id
    #                 break

    def set_refused(self):
        self.write({'state':'draft'})


    def submit(self):
        # SEND  MAIL
        # template = self.env.ref('hotel.email_template_hotel_room_hs')
        # mail_template = self.env['mail.template'].sudo().browse(template.id)
        # mail_template.send_mail(self.id, force_send=True)
        self.write({'state':'open'})
        self.code = self.env['ir.sequence'].next_by_code('stock.supply.order.number')
        try:

            partner_to_subscribe = set()
            partner_to_subscribe.add(self.user_dest_id.partner_id.id)
            for rs in res_users:
                if self.env.ref("sale_hotel.group_manager").id in rs.groups_id.ids or self.env.ref(
                        "sale_hotel.group_wh_manager").id in rs.groups_id.ids or self.env.ref("stock.group_stock_manager").id in rs.groups_id.ids:
                    partner_to_subscribe.add(rs.partner_id.id)
            self.message_subscribe(partner_ids=list(partner_to_subscribe))

            self.message_post_with_view('sale_hotel.stock_supply_order_template',
                                        values={'user': self.responsible_id.partner_id.name,
                                                'depot_source': self.location_src_id.name,
                                                'depot_dest': self.location_dest_id.name,
                                                'date': self.date_order.strftime('%d-%m-%Y')})



        except:
            _logger.warning(_("Impossible d'envoyer la notification aux responsables !"))

    def action_get_picking_view(self):
        picking_action = self.env.ref('stock.action_picking_tree_all')
        action = picking_action.read()[0]
        action['context'] = {}
        action['domain'] = str([('id', 'in', self.picking_id.ids)])
        return action


    def stock_supply_order_transform_to_stock_picking(self):

        if self.location_src_id and self.env.user.id not in self.location_src_id.responsible_ids.ids:
            _logger.warning(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"))
            raise UserError(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"))


        picking_new = self.env['stock.picking'].create({'picking_type_id': self.picking_type_id.id,
                                                        'location_id': self.location_src_id.id,
                                                        'location_dest_id':self.location_dest_id.id,
                                                        'origin': self.code,
                                                        'user_id': self.user_dest_id.id,
                                                        })
        for line in self.line_ids:
            picking_new.write({'move_ids_without_package':[(0, 0, {'product_id': line.product_id.id,
                                                                   'name':line.product_id.name,
                                                                   'product_uom_qty': line.qty_to_need,
                                                                   'product_uom':line.product_id.uom_id.id,
                                                                   'location_id':self.location_src_id.id,
                                                                   'location_dest_id': self.location_dest_id.id,
                                                                   })]})
        self.picking_id = picking_new.id
        action_vals = {
            'name': _('Picking'),
            'domain': [('id', 'in', picking_new.ids)],
            'res_model': 'stock.picking',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(picking_new) == 1:
            action_vals.update({'res_id': picking_new[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


    @api.depends("date_order","responsible_id")
    def _compute_name(self):
        if self.date_order and self.responsible_id:
            self.name = "Demande approvisionnement du "+str(self.date_order.strftime('%d-%m-%Y')+" de "+self.responsible_id.partner_id.name)


class StockSupplyOrderLine(models.Model):
    """ """
    _name = "stock.supply.order.line"
    _description = "Stock Supply Line"


    stock_supply_id = fields.Many2one("stock.supply.order", string=_("Demande"), help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help="")
    qty_to_need = fields.Float(string=_("Qté Demandé"))
    actual_qty = fields.Float(string=_("Qté actuelle "), compute="_compute_actual_qty", store=True)
    location_src_id = fields.Many2one("stock.location", string=_("Magasin Source"),
                                        related="stock_supply_id.location_src_id", store=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)



    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total)



    @api.depends("product_id","location_src_id")
    def _compute_actual_qty(self):
        for rec in self:
            total = 0
            stock_quant = self.env['stock.quant'].search([('location_id', '=', rec.location_src_id.id), ('product_id', '=', rec.product_id.id)])
            for st in stock_quant:
                total += st.quantity
            rec.actual_qty = total
