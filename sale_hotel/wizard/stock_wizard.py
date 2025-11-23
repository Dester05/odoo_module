# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from datetime import datetime, timedelta, date
import time
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)


class HotelRoomStockWizard(models.TransientModel):
    """ """
    _name = "stock.wizard"
    _description = "Stock Wizard"

    name = fields.Char(string=_("Nom"), default="Stock Categorie Produit", help="")
    product_categ_id = fields.Many2one("product.category", string=_("Catégorie"), help="")
    stock_location_id = fields.Many2one("stock.location", string=_("Dépot/Magasin"), help="")
    product_id = fields.Many2one("product.product", string=_("Article"), help="")
    pricelist_id = fields.Many2one("product.pricelist", string=_("Liste de prix"), help="")

    date_start = fields.Date(string=_("Date début"), default=date.today())
    date_end = fields.Date(string=_("Date fin"), default=date.today())
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, )

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    def get_product_qty(self,product):
        total = 0
        if self.stock_location_id:
            stock_quant = self.env['stock.quant'].search([('location_id','=',self.stock_location_id.id),('product_id','=',product.id)])
            for st in stock_quant:
                total += st.quantity
        else:
            total = product.qty_available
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

    def get_get_stock_location_categ_excel(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/categ/stock/emplacement/excel_report/%s' % (self.id),
            'target': 'new',
        }

    #
    # def get_get_stock_location_excel(self):
    #     # redirect to /btp/excel_report controller to generate the excel file
    #     if self.stock_location_id:
    #         return self.stock_location_id.get_get_stock_location_excel()

    def get_get_stock_location_excel(self):
        if not self.stock_location_id:
            raise ValidationError("Vous devriez choisir un magasin")
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/stock/emplacement/excel_report/%s' % (self.id),
            'target': 'new',
        }


    def get_price_unit_in_pricelist(self, id_prod_temp, id_pricelist):
        prod = self.env['product.template'].browse(id_prod_temp)
        pricelistitem = self.env['product.pricelist.item'].search([('pricelist_id','=',id_pricelist),
                                                               ('product_tmpl_id','=',id_prod_temp)])
        for line in pricelistitem:
            return line.fixed_price
        return prod.list_price


    def get_product_qty_location(self, id_stock_location, id_product):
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
        purcharses = self.env['purchase.order'].search([('state', 'not in', ['draft','cancel'])],order="id desc")
        for p in purcharses:
            for line in p.order_line:
                if line.product_id.id == product.id:
                    factor_inv = 1
                    if line.product_uom.factor_inv != 0:
                        factor_inv = line.product_uom.factor_inv
                    return round(line.price_unit/factor_inv,2)
        return 0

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

                qty_moved_in = self.get_qty_in_prod(self.stock_location_id.id, p.id, j_v_in, j_v_out)
                # _logger.info("PRODUIT....." + stock_line.product_id.name + "...QTY.IN.." + str(qty_moved_in))

                #Stock En Sortie (User concerné uniquement)
                stock_picking_out = self.env['stock.picking'].search([('name', '=', stock_line.reference)])
                if stock_picking_out.picking_type_id.code == "outgoing":
                    qty_moved_out += stock_line.qty_done

            actual_qty =  self.get_product_qty_location(self.stock_location_id.id, p.id)  #p.qty_available

            old_qty = actual_qty - (qty_moved_in - qty_moved_out)

            if actual_qty > 0:# qty_moved_out != 0 or qty_moved_in != 0 or actual_qty != 0:
                # p_purchase = self.get_last_purchase_product(p)
                # if p_purchase:
                #     pa = p_purchase.pri
                pv = self.get_price_unit_in_pricelist(p.product_tmpl_id.id, self.pricelist_id.id)
                pa = self.get_last_purchase_product(p) or p.product_tmpl_id.standard_price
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
                                'pv': pv,
                                'pa': pa,
                                'marge': (pv * actual_qty) - (pa * actual_qty),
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


    def get_stock_location_old(self):

        j = date.today()

        j_v_in = j.strftime("%Y-%m-%d %H:%M:%S")
        j_v_out = j.strftime("%Y-%m-%d %H:%M:%S")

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

        products = self.env['product.product'].search(['|',('categ_id','=',self.product_categ_id.id),('categ_id','=',self.product_categ_id.parent_id.id),('type','=','product')], order="name asc")
        for p in products:
            list_stock_line_prod = self.env['stock.move.line'].search([ '|', ('location_id', '=', self.id), ('location_dest_id', '=', self.id), ('product_id','=',p.id),('date', '>=', j_v_in), ('date', '<=', j_v_out)])
            # POS VENTE
            for stock_line in list_stock_line_prod:

                #Stock En Entree (User Manager)
                # stock_line_in = self.env['stock.move.line'].search([('date', '>=', j_v_in), ('date', '<=', j_v_out),('location_dest_id', '=', self.id),('product_id','=',stock_line.product_id.id)])
                # for st_in in stock_line_in:
                #     stock_picking_in = self.env['stock.picking'].search([('name', '=', st_in.reference)])
                #     if stock_picking_in.picking_type_id.code in ["incoming" ,"internal","mrp_operation"]:
                #         qty_moved_in += st_in.qty_done

                stock_location_id = False
                if self.stock_location_id:
                    stock_location_id = self.stock_location_id.id
                else:
                    stock_location_id = self.env.ref("stock.warehouse0").id

                qty_moved_in = self.get_qty_in_prod( stock_location_id , p.id, j_v_in, j_v_out)
                # _logger.info("PRODUIT....." + stock_line.product_id.name + "...QTY.IN.." + str(qty_moved_in))

                #Stock En Sortie (User concerné uniquement)
                stock_picking_out = self.env['stock.picking'].search([('name', '=', stock_line.reference)])
                if stock_picking_out.picking_type_id.code == "outgoing":
                    qty_moved_out += stock_line.qty_done

            actual_qty =  self.get_product_qty(p)  #p.qty_available

            old_qty = actual_qty - (qty_moved_in - qty_moved_out)

            if qty_moved_out != 0 or qty_moved_in != 0 or actual_qty != 0:
                ligne.append( {'product': p.name,'code':p.default_code,
                         'old_qty': old_qty, 'qty_moved_in': qty_moved_in,'qty':qty,
                         'qty_moved_out': qty_moved_out, 'pu': pu, 'discount': discount, 'sous_total': sous_total,
                         'actual_qty': actual_qty,'pv': p.list_price })

            qty_moved_in = 0
            qty_moved_out = 0
            old_qty = 0
            actual_qty = 0
            qty = 0
            pu = 0
            discount = 0
            sous_total = 0

        list_all.append({'ligne': ligne,'categ':(self.product_categ_id.name or ""), 'location': (self.stock_location_id.name or "")})
        return list_all


    def print_stock(self):
        return self.env.ref('sale_hotel.stock_location_categ_report').report_action(self.id)


    def get_get_stock_location_all_excel(self):
        # redirect to /btp/excel_report controller to generate the excel file
        return {
            'type': 'ir.actions.act_url',
            'url': '/stock/emplacement/all/excel_report/%s' % (self.id),
            'target': 'new',
        }

    def get_stock_location_by_all_new(self):
        ligne = []
        list_all = []

        stock_quant = self.env['stock.quant'].search([])
        for st in stock_quant:
            if st.location_id.usage in ['internal']:
                ligne.append({'product': st.product_id.product_tmpl_id.name,
                              'product_id': st.product_id.product_tmpl_id.id,
                              'categ': st.product_id.product_tmpl_id.categ_id.name,
                              'ref_prod': st.product_id.product_tmpl_id.default_code,
                              'uom': st.product_uom_id.name,
                              'quantity': st.quantity,
                              'pu': st.product_id.product_tmpl_id.list_price,
                              'location':st.location_id.name,
                              })

        list_all.append({'ligne': ligne})
        return list_all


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



    def print_stock_single(self):
        if self.stock_location_id:
            return self.env.ref('sale_hotel.stock_location_report').report_action(self.stock_location_id.id)


    def get_stock_move_line(self):
        ligne = []
        list_all = []
        factor_inv = 1
        moveline = self.env['stock.move.line'].sudo().search([], order="date asc")
        if self.stock_location_id:
            moveline = self.env['stock.move.line'].sudo().search(['|',('location_id','=',self.stock_location_id.id),('location_dest_id','=',self.stock_location_id.id)],  order="date asc")

        if self.product_id:
            moveline = self.env['stock.move.line'].sudo().search([('product_id','=',self.product_id.id)],  order="date asc")

        if self.product_id and self.stock_location_id:
            moveline = self.env['stock.move.line'].sudo().search(['|', ('location_id', '=', self.stock_location_id.id),
                                                           ('location_dest_id', '=', self.stock_location_id.id),
                                                           ('product_id', '=', self.product_id.id)], order="date asc")
        factor_uom_qty_moved = 1
        stock_f = 0
        for m_line in moveline:
            if datetime.strptime(m_line.date.strftime("%Y-%m-%d"), "%Y-%m-%d")  >= datetime.strptime(self.date_start.strftime("%Y-%m-%d"), "%Y-%m-%d") and datetime.strptime(m_line.date.strftime("%Y-%m-%d"), "%Y-%m-%d") <= datetime.strptime(self.date_end.strftime("%Y-%m-%d"), "%Y-%m-%d") :
                if m_line.product_id.product_tmpl_id.uom_inventory_id.factor_inv != 0:
                    factor_inv = m_line.product_id.product_tmpl_id.uom_inventory_id.factor_inv

                factor_uom_qty_moved = m_line.move_id.product_uom.factor_inv

                if m_line.location_id.id == self.stock_location_id.id:
                    stock_f = m_line.actual_qty_src
                else:
                    if m_line.location_dest_id.id == self.stock_location_id.id:
                        stock_f = m_line.actual_qty_dest
                    else:
                        stock_f = m_line.actual_qty_src

                ligne.append({'libelle': m_line.product_id.name.lower(),
                              'ref': m_line.reference,
                              'doc_origin': m_line.picking_id.origin,
                              'date': m_line.date.strftime('%d-%m-%Y %H:%M:%S'),
                              'src': m_line.location_id.name.lower(),
                              'dest':m_line.location_dest_id.name.lower(),
                              'qty_move': m_line.qty_done,
                              'qty_move_cond': round(m_line.qty_done * factor_uom_qty_moved /factor_inv,2),
                              'uom': m_line.move_id.product_uom.name.lower(),
                              'sf_src':round(m_line.actual_qty_src),
                              'sf':round(stock_f),
                              'sf_cond':round(stock_f / factor_inv, 2),
                              'sf_dest':round(m_line.actual_qty_dest),
                              'sf_uom_cond': m_line.product_id.product_tmpl_id.uom_inventory_id.name.lower(),
                              'sf_src_cond': round(m_line.actual_qty_src / factor_inv, 2),
                              'sf_dest_cond': round(m_line.actual_qty_dest / factor_inv, 2),
                })

        return ligne

    def print_move_stock(self):
        return self.env.ref('sale_hotel.stock_move_line_report').report_action(self.id)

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

    def get_ligne_mouvement_product_csv(self):
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        attach_data = {}
        value = str(time.time()) + "csv" + self.env.user.name
        bin_data = value.encode('utf8')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        attachment = None

        data = self.get_stock_move_line()

        file_name = "mouvement_produit_"+(self.stock_location_id.name or "")+"_"+self.date_start.strftime('%d-%m-%Y')+"_"+self.date_end.strftime('%d-%m-%Y');

        full_doc = open(full_doc_path, "w", encoding="utf8")

        #add titre
        file_line = (
            u'Designation;Ref;Num Piece;Date;Src;Dest;Unite;Qte mouv;Qte mouv Cd;Sf;Sf Cd;Obs'+"\n"
        )

        full_doc.write(file_line)

        #ADD CONTENT
        # ADD CONTENT
        data_line_value = data
        for line in data_line_value:
            file_line = (
                    str(self.set_ch_fr_eng(line['libelle'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['ref'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['doc_origin'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['date'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['src'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['dest'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['uom'] or "")) + ";" +
                    str(self.set_ch_fr_eng(line['qty_move'] or "")).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['qty_move_cond'] or "").replace('.', ',') + " " + str(
                        self.set_ch_fr_eng(line['sf_uom_cond'] or ""))) + ";" +
                    str(self.set_ch_fr_eng(line['sf'] or "")).replace('.', ',') + ";" +
                    str(self.set_ch_fr_eng(line['sf_cond'] or "").replace('.', ',') + " " + str(
                        self.set_ch_fr_eng(line['sf_uom_cond'] or ""))) + ";;" + "\n"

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