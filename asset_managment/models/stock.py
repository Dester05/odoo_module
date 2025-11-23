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
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)
from odoo.addons import decimal_precision as dp


class StockLocation(models.Model):
    """ """
    _inherit = "stock.location"

    @api.model
    def create(self, vals):
        res = super(StockLocation, self).create(vals)
        if self.env.ref("base.group_erp_manager").id not in self.env.user.groups_id.ids:
            raise UserError(
                _("Désolé, vous n'avez pas le droit de creer cet élement, veuillez contacter votre hierachie !"))
        return res

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")

    responsible_ids = fields.Many2many("res.users", string=_("Responsable Entré"), help="Indique la liste des responsable de l'emplacement/Dépot")
    responsible_out_ids = fields.Many2many("res.users", "responsible_out_res_users_rel","user_id","stock_location_id", string=_("Responsable Sortie"), help="Indique la liste des responsable de l'emplacement/Dépot")
    users_id = fields.Many2one("res.users", string=_("Utilisateur"), help="")

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        product = self.env['product.product'].browse(id_product).product_tmpl_id
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return total

    def get_qty_in_prod(self, id_stock_location, id_product, date_deb, date_fin):
        qty_moved_in = 0
        product = self.env['product.product'].browse(id_product).product_tmpl_id
        stock_line_in = self.env['stock.move.line'].search([('date', '>=', date_deb), ('date', '<=', date_fin), ('product_id', '=', id_product),('location_dest_id','=',id_stock_location)])
        for st_in in stock_line_in:
            stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
            for value in stock_picking_in:
                if value.picking_type_id.code in ["incoming", "internal", "mrp_operation"]:
                    qty_moved_in += st_in.qty_done
        return qty_moved_in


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

                #Stock En Sortie (User concerné uniquement)
                stock_picking_out = self.env['stock.picking'].search([('name', '=', stock_line.reference)])
                if stock_picking_out.picking_type_id.code == "outgoing":
                    qty_moved_out += stock_line.qty_done

            actual_qty =  self.get_product_qty(self.id, p.id)  #p.qty_available

            old_qty = actual_qty - (qty_moved_in - qty_moved_out)

            if qty_moved_out != 0 or qty_moved_in != 0 or actual_qty != 0:
                ligne.append( {'product': p.name,'uom':p.uom_inventory_id.name,
                         'old_qty': old_qty, 'qty_moved_in': qty_moved_in,'qty':qty,
                         'qty_moved_out': qty_moved_out, 'pu': pu, 'discount': discount, 'sous_total': sous_total,
                         'actual_qty': actual_qty,'actual_qty_uom': round(actual_qty/p.uom_inventory_id.factor_inv,2),'pv': p.list_price })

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

    def set_ch_fr_eng(self,a):
        a = str(a)
        a = a.replace('é', 'e')
        a = a.replace('à', 'a')
        a = a.replace('è', 'e')
        a = a.replace('ù', 'u')
        a = a.replace('â', 'a')
        a = a.replace('ê', 'e')
        a = a.replace('î', 'i')
        a = a.replace('ô', 'o')
        a = a.replace('û', 'u')
        a = a.replace('ç', 'c')
        a = a.replace('°', 'o')
        return a


    def get_stock_location_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_stock_location()

        file_name = "stock_location"+(self.name or "");

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
            u'Designation;SI;Entre;Sortie;S.F'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        data_line_value = data[0].get('ligne')
        for line in data_line_value:
            file_line =(
                str(self.set_ch_fr_eng(line['product'] or ""))+";"+
                str(self.set_ch_fr_eng(line['old_qty'] or ""))+";"+
                str(self.set_ch_fr_eng(line['qty_moved_in'] or ""))+";"+
                str(self.set_ch_fr_eng(line['qty_moved_out'] or ""))+";"+
                str(self.set_ch_fr_eng(line['actual_qty'] or ""))+";"+"\n"

            )
            full_doc.write(file_line)

        full_doc.close()

        full_doc = open(full_doc_path, "r", encoding="utf8")
        attach_data['name'] = file_name + ".csv"
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = self._name
        attach_data['res_id'] = self.id
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['db_datas'] = full_doc.read().encode('utf8')
        attachment = ir_attachment_model.create(attach_data)

        full_doc.close()
        return {
            'type': 'ir.actions.act_url',
            'name': 'mouvement_produit',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/%s.csv?download=true' % (attachment.id, file_name),
        }



    def print_get_stock_location(self):
        return self.env.ref('asset_managment.stock_location_report').report_action(self.id)


    def print_get_stock_empty_location(self):
        return self.env.ref('asset_managment.stock_location_empty_report').report_action(self.id)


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
            seq_out = self.env['ir.sequence'].sudo().create({'name':'Picking INT '+str(self.name),
                                                     'code':'stock.picking.out'+self.name.split(' ')[1][0:3].upper(),
                                                     'prefix':'INT'+self.name.split(' ')[1][0:3].upper(),
                                                     'padding':5,
                                                     'company_id': self.company_id.id,
                                                     })
            seq_out.write({'company_id': self.company_id.id})
            type_op_deliver = self.env['stock.picking.type'].sudo().create({'name': 'Livraison-' + (self.name.split(' ')[1] or ""),
                                                             'sequence_id': seq_out.id,
                                                             'barcode': 'WH-DELIVERY',
                                                             'code': 'outgoing',
                                                             'sequence_code':'OUT.'+self.name.split(' ')[1][0:3].upper(),
                                                             'company_id': self.company_id.id,

                                                             'return_picking_type_id': False})
            type_op_deliver.write({'company_id': self.company_id.id,
                                   'default_location_src_id': self.id,
                                   'agence_id':self.agence_id.id,
                                   'work_place_id': self.work_place_id.id,
                                   })

            seq_in = self.env['ir.sequence'].sudo().create({'name': 'Picking OUT ' + str(self.name),
                                                     'code': 'stock.picking.in' + self.name.split(' ')[1][0:3].upper(),
                                                     'prefix': 'OUT' + self.name.split(' ')[1][0:3].upper(),
                                                     'padding': 5,
                                                     'company_id': self.company_id.id,
                                                     })
            seq_in.write({'company_id': self.company_id.id})
            type_op_receipt = self.env['stock.picking.type'].sudo().create({'name':'Reception-'+(self.name.split(' ')[1] or ""),
                                                             'sequence_id': seq_in.id,
                                                             'barcode':'WH-RECEIPTS',
                                                             'code':'incoming',
                                                             'sequence_code': 'IN.'+self.name.split(' ')[1][0:3].upper(),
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
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return round(total,2)

    @api.depends("product_id","product_uom","product_uom_qty")
    def _compute_actual_qty(self):
        for rec in self:
            rec.actual_qty = 0
            if rec.picking_id.picking_type_id.code in ["internal","outgoing"]:
                rec.actual_qty = rec.get_product_qty(rec.picking_id.location_id.id, rec.product_id.id)
            if rec.picking_id.picking_type_id.code in ["incoming"]:
                rec.actual_qty = rec.get_product_qty(rec.picking_id.location_dest_id.id, rec.product_id.id)


    @api.onchange("product_id","product_uom","product_uom_qty")
    def onchange___product(self):
        for rec in self:
            rec.product_uom = rec.product_id.uom_inventory_id.id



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
        return total

    @api.depends("state")
    def _compute_actual_qty(self):
        for rec in self:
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
                #
                # if rec.location_id.usage in ['supplier'] or rec.location_dest_id.usage in ['supplier', 'customer','internal']:
                #     rec.actual_qty_src = self.get_product_qty(rec.location_id.id, rec.product_id.id)
                #     rec.actual_qty_dest = self.get_product_qty(rec.location_dest_id.id, rec.product_id.id)



class StockPicking(models.Model):
    """ """
    _inherit = "stock.picking"

    @api.model
    def create(self, vals):

        if "name" in vals and len(vals.get('name')) <= 13:
            vals.update({'name': self.env['ir.sequence'].next_by_code('stock.picking.default.number')})
        res = super(StockPicking, self).create(vals)
        if not res.name:
            res.name = str(time.time())[0:15]
        if res.name[0:11] == "WH/OTH.DFLT" or len(res.name) <= 8:
            if res.location_id.usage in ['internal'] and res.location_dest_id.usage in ['internal']:
                res.name = self.env['ir.sequence'].next_by_code('stock.picking.default.tr.number')
                return res

            if res.location_id.usage in ['internal'] and res.location_dest_id.usage in ['supplier','customer']:
                res.name = self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
                return res

            if res.location_id.usage in ['supplier']:
                res.name = self.env['ir.sequence'].next_by_code('stock.picking.default.in.number')
                return res

            res.name = self.env['ir.sequence'].next_by_code('stock.picking.default.number')

        return res


    def _default_name(self):
        # context = dict(self._context or {})
        # picking_type = context.get('picking_type_id', False)
        # if picking_type:
        #     pk_type = self.env['stock.picking.type'].browse(picking_type)
        #     if pk_type.code in ["incoming", "internal", "mrp_operation"]:
        #         self.env['ir.sequence'].next_by_code('stock.picking.default.in.number')
        #     else:
        #         self.env['ir.sequence'].next_by_code('stock.picking.default.out.number')
        # return self.env['ir.sequence'].next_by_code('stock.picking.default.number')
        # stock = self.env['stock.picking.type'].search([])
        return "New"+str(time.time())[0:13]

    name = fields.Char(
        'Reference', default=_default_name,
        copy=False, index=True, readonly=True)

    agence_id = fields.Many2one("res.branch", string=_("Agence"), copy=True, default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"), default=lambda self: self.env.user.work_place_id, help="")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    amount_total = fields.Float(string=_("Montant Total"), compute="_compute_amount_total", store=True, help="")

    @api.depends("state", "move_line_ids_without_package", "write_date")
    def _compute_amount_total(self):
        for rec in self:
            som = 0
            for line in rec.move_line_ids_without_package:
                som += line.product_id.list_price * line.quantity
            rec.amount_total = som

    def update_amount_total(self):
        for rec in self:
            som = 0
            for line in rec.move_line_ids_without_package:
                som += line.product_id.list_price * line.quantity
            rec.amount_total = som


    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(self.name)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    # def get_partner_origin(self):
    #     sale = self.env['sale.order'].search([('name','=',self.origin)])
    #     purchase = self.env['purchase.order'].search([('name','=',self.origin)])
    #     for s in sale:
    #         return s.partner_id
    #     for p in purchase:
    #         return p.partner_id
    #     return False

    def print_get_stock_pincking(self):
        return self.env.ref('asset_managment.stock_picking_report').report_action(self.id)


    @api.onchange("picking_type_id","location_id")
    def onchange_picking_type_id(self):
        if self.location_id and self.user_id.id not in self.location_id.responsible_ids.ids:
            self.env.user.notify_warning(message=_("Vous ne pouvez choisir que le dépot/Magasin dont vous êtes responsable"), title="ATTENTION", sticky="red")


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

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].sudo().search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return total

    # def button_validate(self):
    #     if self.picking_type_id.code in ["internal"] and self.location_id.id == self.location_dest_id.id:
    #         raise Warning(_("Vous ne pouvez pas faire un transfert interne dans le même Magasin"))
    #
    #     # Check stock disponible
    #     factor_inv = 1
    #     for order in self.move_ids_without_package:
    #         if order.product_uom.factor_inv != 0:
    #             factor_inv = order.product_uom.factor_inv
    #
    #         if self.picking_type_id.code in ["outgoing"]:
    #             product_qty_actual = self.get_product_qty(self.location_id.id,order.product_id.id)
    #
    #             if order.product_id.type == "product" and product_qty_actual - (order.quantity_done * factor_inv) < 0:
    #                 raise Warning(_("Stock " + order.product_id.name + " insuffisant. Stock disponible: " + str( product_qty_actual )) )

        # if self.picking_type_id.code in ["outgoing"]:
        #     sale = self.env["sale.order"].search([('name','=',self.origin)], limit = 1)
        #     if self.location_id:
        #         if sale and (sale.user_id.id not in self.location_id.responsible_out_ids.ids and sale.create_uid.id not in self.location_id.responsible_out_ids.ids and self.env.user.id not in self.location_id.responsible_out_ids.ids): #self.env.user.id not in self.location_id.responsible_out_ids.ids or
        #             self.env.user.notify_warning(message=_(
        #                 "Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en sortie du dépot/Magasin source"),
        #                 title="ATTENTION", sticky="red")
        #             raise Warning(
        #                 _("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en sortie du dépot/Magasin source"))
        #
        #         if not sale and (self.env.user.id not in self.location_dest_id.responsible_out_ids.ids and self.env.user.id not in self.location_id.responsible_out_ids.ids):
        #             self.env.user.notify_warning(message=_(
        #                 "Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en sortie du dépot/Magasin "),
        #                 title="ATTENTION", sticky="red")
        #             raise Warning(
        #                 _("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en sortie du dépot/Magasin "))

        #
        # if self.picking_type_id.code in ["incoming", "internal"]:
        #     if self.location_dest_id and self.location_dest_id.usage in [
        #         'internal'] and self.env.user.id not in self.location_dest_id.responsible_ids.ids:
        #         self.env.user.notify_warning(message=_(
        #             "Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en entré du dépot/Magasin destination"),
        #             title="ATTENTION", sticky="red")
        #         raise Warning(_(
        #             "Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable en entré du dépot/Magasin destination"))

        # res = super(StockPicking, self).button_validate()

        # for line in self.move_line_ids_without_package:
        #     if self.picking_type_id.code in ["outgoing"] and line.location_id.id != self.location_id.id:
        #         raise Warning(_("Attention le depot source du mouvement n'est pas correct !!"))
        #
        #     if self.picking_type_id.code in ["internal"] and (
        #             line.location_dest_id.id != self.location_dest_id.id or line.location_id.id != self.location_id.id):
        #         raise Warning(_("Attention le depot source ou destination du mouvement n'est pas correct !!"))

        # picking_supply = self.env['stock.supply.order'].search([('picking_id', '=', self.id)])
        # for pick in picking_supply:
        #     pick.write({'state': 'done'})
        #
        # self.generate_qr_code()
        # return res

    def set_draft(self):
        for rec in self:
            rec.write({'state':'draft','is_locked':False})

    def get_sale_order(self):
        sale = self.env['sale.order'].search([('name', '=', self.origin)], limit=1)
        if sale:
            return sale
        return False

    def get_sale_order_number(self):
        sale = self.env['sale.order'].search([('name', '=', self.origin)], limit=1)
        if sale:
            return sale.sale_number
        return self.origin

    def do_unreserve_deblok_inherit(self):
        pickings = self.env['stock.picking'].browse(self.id)
        list_picking = []
        for pkg in pickings:
            for line in pkg.move_ids_without_package:
                if self.picking_type_id.code in ["outgoing","internal"]:
                    st_qt = self.env['stock.quant'].search([('product_id','=',line.product_id.id),
                                                            ('location_id','=',self.location_id.id)])
                    for stq in st_qt:
                        test = stq.quantity - int(stq.quantity)
                        if test != 0:
                            stq.write({'reserved_quantity':0,'quantity': stq.quantity + 0.1})

    def get_data_move_ids_without_package(self):
        list_all = []
        if self.state in ['done']:
            for line in self.move_ids_without_package:
                list_all.append({'code_product':line.product_id.default_code,
                                 'product': line.product_id.name.upper(),
                                 'qty':line.quantity_done,
                                 'uom': line.product_uom.name,
                                 'pu': round(line.product_id.list_price),
                                 'total': round(line.product_id.list_price * line.quantity_done)})

        if self.state not in ['done']:
            for line in self.move_ids_without_package:
                list_all.append({'code_product':line.product_id.default_code,
                                 'product': line.product_id.name.upper(),
                                 'qty':line.product_uom_qty,
                                 'uom': line.product_uom.name,
                                 'pu': round(line.product_id.list_price),
                                 'total': round(line.product_id.list_price * line.product_uom_qty)})

        return list_all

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

    def button_set_quantity_done(self):
        stocks = self.env['stock.picking'].browse(self.id)
        for st in stocks:
            _logger.info("ST.............."+str(st.name))
            for line in st.move_ids_without_package:
                line.quantity_done = line.product_uom_qty
        return {}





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


    name = fields.Char(string=_("nom"), compute="_compute_name", track_visibility='onchange', store=True)
    code = fields.Char(string=_("Code"), default="New", track_visibility='onchange', help="")
    date_order = fields.Datetime(string=_("Date demande"), default=datetime.now(), track_visibility='onchange', help="")
    state = fields.Selection([('draft','Brouillon'),('open','Encours'),('done','Terminé')], track_visibility='onchange', default='draft', string=_("Status"))
    responsible_id = fields.Many2one("res.users", string=_("Demandeur"), default=lambda self: self.env.user )
    user_dest_id = fields.Many2one("res.users", string=_("Responsable dépot source"), required=True, help="" )
    line_ids = fields.One2many("stock.supply.order.line", "stock_supply_id", track_visibility='onchange', help="")
    location_src_id = fields.Many2one("stock.location", string=_("Magasin Source"), required=True, help="")
    location_dest_id = fields.Many2one("stock.location", string=_("Magasin Destination"), required=True, help="")
    picking_type_id = fields.Many2one("stock.picking.type", string=_("Type d'opération "), help="")
    picking_id = fields.Many2one("stock.picking", string=_("Picking"),track_visibility='onchange', help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")

    def set_draft(self):
        self.write({'state':'draft'})

    def set_refused(self):
        self.write({'state':'draft'})

    def set_done(self):
        self.write({'state':'done'})

    # @api.onchange("location_dest_id","location_src_id")
    # def onchange_location_dest_id(self):
    #     for rec in self:
    #         if rec.location_dest_id:
    #             picking_type = self.env['stock.picking.type'].search([('code','in',['internal'])]) #('default_location_src_id','=',rec.location_dest_id.id),
    #             for pkg in picking_type:
    #                 rec.picking_type_id = pkg.id
    #                 break


    def submit(self):
        # SEND  MAIL
        # template = self.env.ref('hotel.email_template_hotel_room_hs')
        # mail_template = self.env['mail.template'].sudo().browse(template.id)
        # mail_template.send_mail(self.id, force_send=True)
        for rec in self:
            for line in rec.line_ids:
                if line.actual_qty < line.qty_to_need:
                    raise Warning(_("Attention stock article "+line.product_id.name+" indisponible dans le magasin source, veuillez modifier !!"))

        self.write({'state':'open'})
        self.code = self.env['ir.sequence'].next_by_code('stock.supply.order.number')
        try:

            partner_to_subscribe = set()
            partner_to_subscribe.add(self.user_dest_id.partner_id.id)
            for rs in res_users:
                if self.env.ref("asset_managment.group_manager").id in rs.groups_id.ids or self.env.ref(
                        "asset_managment.group_wh_manager").id in rs.groups_id.ids or self.env.ref("stock.group_stock_manager").id in rs.groups_id.ids:
                    partner_to_subscribe.add(rs.partner_id.id)
            self.message_subscribe(partner_ids=list(partner_to_subscribe))

            self.message_post_with_view('asset_managment.stock_supply_order_template',
                                        values={'user': self.responsible_id.partner_id.name,
                                                'depot_source': self.location_src_id.name,
                                                'depot_dest': self.location_dest_id.name,
                                                'date': self.date_order.strftime('%d-%m-%Y')})


        except:
            self.env.user.notify_warning(_("Impossible d'envoyer la notification aux responsables !"))

    def action_get_picking_view(self):
        # picking_action = self.env.ref('stock.action_picking_tree_all')
        # action = picking_action.read()[0]
        # action['context'] = {}
        # action['domain'] = str([('id', 'in', self.picking_id.ids)])

        picking = self.env['stock.picking'].search( [('id', 'in', self.picking_id.ids)])

        action_vals = {
            'name': _('Picking'),
            'domain': [('id', 'in', picking.ids)],
            'res_model': 'stock.picking',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(picking) == 1:
            action_vals.update({'res_id': picking[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals



    def stock_supply_order_transform_to_stock_picking(self):

        if self.location_src_id and self.env.user.id not in self.location_src_id.responsible_ids.ids:
            self.env.user.notify_warning(message=_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"), title="ATTENTION",sticky="red")
            raise Warning(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"))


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
                                                                   'product_uom':line.uom_id.id,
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


    def validate_all(self):
        if self.location_src_id and self.env.user.id not in self.location_src_id.responsible_ids.ids:
            self.env.user.notify_warning(message=_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"), title="ATTENTION",sticky="red")
            raise Warning(_("Vous ne pouvez pas valider l'opération car vous n'êtes pas responsable du dépot/Magasin Source"))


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
                                                                   'product_uom':line.uom_id.id,
                                                                   'location_id':self.location_src_id.id,
                                                                   'location_dest_id': self.location_dest_id.id,
                                                                   })]})

        # if picking_new.state not in ['done', 'cancel']:
        #     for line in picking_new.move_ids_without_package:
        #         line.write({'quantity_done': line.product_uom_qty})
        #     picking_new.button_validate()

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


    def print_get_stock_pincking(self):
        if self.picking_id and self.picking_id.state in ['done']:
            return self.env.ref('asset_managment.stock_supplier_order_report').report_action(self.id)
        else:
            raise UserError(_("Attention Transfert non existant ou non validé !"))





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
    uom_id = fields.Many2one("uom.uom",string=_("Unité"),)
    actual_qty = fields.Float(string=_("Qté actuelle "), compute="_compute_actual_qty", store=True)
    location_src_id = fields.Many2one("stock.location", string=_("Magasin Source"),
                                        related="stock_supply_id.location_src_id", store=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    @api.onchange("product_id")
    def onchange_product(self):
        self.uom_id = self.product_id.product_tmpl_id.uom_inventory_id.id

    def get_product_qty(self, id_stock_location, id_product):
        total = 0
        stock_quant = self.env['stock.quant'].search([('location_id','=',id_stock_location),('product_id','=',id_product)])
        for st in stock_quant:
            total += st.quantity
        return total


    @api.depends("product_id","location_src_id")
    def _compute_actual_qty(self):
        for rec in self:
            total = 0
            stock_quant = self.env['stock.quant'].search([('location_id', '=', rec.location_src_id.id), ('product_id', '=', rec.product_id.id)])
            for st in stock_quant:
                total += st.quantity
            rec.actual_qty = total


class StockScrap(models.Model):

    _inherit = "stock.scrap"

    date_reel = fields.Date('Date réel', default=date.today())

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")
    scrap_list_id = fields.Many2one("stock.scrap.list", string=_("Liste rebut"), help="")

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




class StockScrapList(models.Model):

    _name = "stock.scrap.list"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Stock scrap list"

    name = fields.Char(string=_("Nom liste"), help="", index=True,  track_visibility='onchange',)
    code = fields.Char(string=_("Code"), help="", default="New", index=True,  track_visibility='onchange',)
    date_reel = fields.Date(string=_("Date Réel"), default=date.today(),  track_visibility='onchange', help="")
    date_done = fields.Date(string=_("Date"), default=date.today(),  track_visibility='onchange', help="")
    location_id = fields.Many2one("stock.location",  track_visibility='onchange', string=_("Emplacement d'origine"), help="")
    scrap_location_id = fields.Many2one("stock.location", string=_("Emplacement de rebut"), help="")
    line_ids = fields.One2many("stock.scrap", "scrap_list_id", string=_("Ligne rebut"), help="" )
    state = fields.Selection([('draft','Brouillon'),('done','Fait')],  track_visibility='onchange', default='draft', string=_("Etat"))
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string=_("Lieu de travail"),
                                    default=lambda self: self.env.user.work_place_id, help="")

    def action_validate(self):
        for line in self.line_ids:
            line.action_validate()
        seq_number = self.env['ir.sequence'].next_by_code('stock.scrap.list.number')
        self.write({'state':'done','date_done':date.today(),'code':seq_number})

    def print_order_scrap_stock(self):
        return self.env.ref('sale_lgd.stock_scrap_list_report').report_action(self.id)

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



# class StockInventory(models.Model):
#
#     _inherit = "stock.inventory"
#
#     def do_unreserve_deblok_inherit(self):
#         for prod in self.product_ids:
#             for loc in self.location_ids:
#                 st_qt = self.env['stock.quant'].search([('product_id','=',prod.id),
#                                                             ('location_id','=',loc.id)])
#                 for stq in st_qt:
#                     test = stq.quantity - int(stq.quantity)
#                     if test != 0:
#                         stq.sudo().write({'reserved_quantity':0,'quantity': stq.quantity + 0.1})
#         if not self.product_ids or len(self.product_ids) == 0:
#             for line in self.line_ids:
#                 for loc in self.location_ids:
#                     st_qt = self.env['stock.quant'].search([('product_id','=',line.product_id.id),
#                                                             ('location_id','=',loc.id)])
#                     for stq in st_qt:
#                         test = stq.quantity - int(stq.quantity)
#                         if test != 0:
#                             stq.sudo().write({'reserved_quantity':0,'quantity': stq.quantity + 0.1})
