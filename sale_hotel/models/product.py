#  -*- coding: utf-8 -*-

'''
Created on 03 april. 2017

@author: DESTER
'''

from odoo import fields, models, api, modules,  _
from datetime import time, date, timedelta
from odoo.exceptions import *
import time, datetime
from dateutil import parser
import logging
_logger = logging.getLogger(__name__)

def get_default_img(directory,file_path_name):
    with open(modules.get_module_resource('sale_hotel', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('sale_hotel', directory, file_path_name),'r',encoding="utf8")


class productProduct(models.Model):
    """
    Product Product
    """
    _inherit = "product.product"

    def action_open_quants_hotel(self):
        hide_location = not self.user_has_groups('stock.group_stock_multi_locations')
        hide_lot = all(product.tracking == 'none' for product in self)
        self = self.with_context(
            hide_location=hide_location, hide_lot=hide_lot,
            no_at_date=True, search_default_on_hand=True,
        )

        # If user have rights to write on quant, we define the view as editable.
        if self.user_has_groups('stock.group_stock_manager'):
            self = self.with_context(inventory_mode=False)
            # Set default location id if multilocations is inactive
            if not self.user_has_groups('stock.group_stock_multi_locations'):
                user_company = self.env.company
                warehouse = self.env['stock.warehouse'].search(
                    [('company_id', '=', user_company.id)], limit=1
                )
                if warehouse:
                    self = self.with_context(default_location_id=warehouse.lot_stock_id.id)
        # Set default product id if quants concern only one product
        if len(self) == 1:
            self = self.with_context(
                default_product_id=self.id,
                single_product=True
            )
        else:
            self = self.with_context(product_tmpl_ids=self.product_tmpl_id.ids)
        action = self.env['stock.quant'].action_view_inventory()
        # note that this action is used by different views w/varying customizations
        if not self.env.context.get('is_stock_report'):
            action['domain'] = [('product_id', 'in', self.ids)]
            action["name"] = _('Update Quantity')
        return action


class productTemplate(models.Model):
    """
    Product Product
    """
    _inherit = "product.template"

    @api.model
    def create(self, vals):

        if self.env.ref("base.group_system").id not in self.env.user.groups_id.ids and  (self.env.user.id != self.env.ref('base.user_root').id) and (self.env.user.id != self.env.ref('base.public_user').id):
            raise UserError(_("Désolé, vous n'avez pas le droit de créer un article, veuillez contacter votre hierachie ou les responsables économats !"))

        p = self.env['product.template'].search([('name', '=', vals.get('name'))])
        if p:
            raise UserWarning(_("Le produit " + str(p.name) + " existe déjà !"))

        res = super(productTemplate, self).create(vals)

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
        res.write({'default_code': cod})
        return res

    def _default_uom_inventory(self):
        return self.env.ref('uom.product_uom_unit').id

    default_code = fields.Char(string=("Référence Interne"), index=True, )
    x_mark = fields.Char(string=_("Marque Article"), help="Indique la marque d'article")
    coefficient_margin = fields.Float(string=_("Marge Bénéficiaire"), default=15.0, tracking=True, help="")
    price_unit_limit = fields.Float(string=_("Prix Unitaire limit"), tracking=True, help="Indique le prix unitaire limit de l'article")
    list_price = fields.Float(string=_("Prix de vente"), tracking=True, help="Indique le prix de vente de l'article")
    last_date_maj_price_limit = fields.Date(string=_("Date dernier mise à jour prix limit"), tracking=True, help="")
    code_insert = fields.Char(string=_("Code Insert"), help="")
    code_family = fields.Char(string=_("Code Famille"), help="")
    uom_inventory_id = fields.Many2one("uom.uom", string=_("Unité d'inventaire"), tracking=True,
                                       default=_default_uom_inventory)
    standard_price_cost = fields.Float(string=_("Coût de revient"), index=True, help="")

    control_qty_alert = fields.Boolean(default=False, string=_("Alert Control quantité") )
    quantity_min_alert = fields.Float(default=0, string=_("quantité minimal d'alerte") )

    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")

    @api.onchange("categ_id")
    def onchange_categ_id(self):
        self.coefficient_margin = self.categ_id.coefficient_margin
        self.code_insert = self.categ_id.code_insert

    def action_open_quants_hotel(self):
        return self.product_variant_ids.filtered(lambda p: p.active or p.qty_available != 0).action_open_quants_hotel()

    # @api.onchange("name")
    # def onchange_name(self):
    #     self.type = "product"

    def set_type_product(self):
        obpd = self.env['product.template'].search([])
        for p in obpd:
            p.write({'type':'product'})

    
    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0]}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    
    @api.depends("categ_id.x_code","name","categ_id")
    def _compute_reference(self):
        # for record in self:
        prod = self.env['product.template'].search([])
        nb = 1
        cpt = 1
        for p in prod:
            nb = max(cpt, p.id)
            cpt = p.id
        nb = nb + 1
        cod = ""
        if len(str(nb)) == 1:
            if self.categ_id.x_code == False:
                cod = ""+"00"+str(nb)
            else:
                cod = self.categ_id.x_code+"00"+str(nb)
        else:
            if len(str(nb)) == 2:
                if self.categ_id.x_code == False:
                    cod = ""+"0"+str(nb)
                else:
                    cod = self.categ_id.x_code+"0"+str(nb)
            else:
                if self.categ_id.x_code == False:
                    cod = ""+str(nb)
                else:
                    cod = self.categ_id.x_code+str(nb)
        self.default_code = cod


    def update_default_code_product(self):
        obpd = self.env['product.template'].search([])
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
            p.write({'default_code': cod})
        obpd = self.env['product.template'].search([])
        for p in obpd:
            if p.type == "product":
                p.write({'available_in_pos': True})
        return {}


    def update_code_insert_categ(self):
        obpd = self.env['product.template'].search([])
        for p in obpd:
            # p.write({'code_insert': self.categ_id.code_insert})
            categ = self.env['product.category'].search([('x_code','=',p.code_family)], limit=1)
            # categ_pos = self.env['pos.category'].search([('code_insert','=',p.code_insert)], limit=1)
            # categ_public = self.env['product.public.category'].search([('code_insert','=',p.code_insert)], limit=1)
            if categ:
                p.write({'categ_id':categ.id})
            # if len(categ_pos) != 0:
            #     if len(self.pos_categ_id) == 0:
            #         p.write({'pos_categ_id':categ_pos.id})
            # if len(categ_public) != 0:
            #     if len(self.public_categ_ids) == 0:
            #         p.write({'public_categ_ids':[(4, categ_public.id)]})
            # if self.price_unit_limit == 0:
            #     p.write({'price_unit_limit': p.list_price})


    def set_all_product_website_publish(self):
        prod=self.env['product.template'].search([('type','=','product')])
        for p in prod:
            p.write({'website_published':True})


    def set_product_with_image_website_publish(self):
        prod=self.env['product.template'].search([('type','=','product')])
        for p in prod:
            p.write({'website_published': False})
            if p.image_medium != False:
                p.write({'website_published':True})

    def set_product_tax_null(self):
        prods = self.env['product.template'].search([])
        for p in prods:
            p.write({'taxes_id':[(5, 0)],'supplier_taxes_id':[(5, 0)]})


    def separateur_millier(self, n, sep = "."):
        s = str(n)
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s

    def separateur_millier_with_vide(self, n, sep = "."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1,d+1):
            s = s[:l-3*i] + sep + s[l-3*i:]
        return s



    def get_last_purchase_product(self, product):
        purcharses = self.env['purchase.order'].search([('state', 'in', ['purchase', 'deliver', 'deliver_not_paid'])],
                                                       order="id desc")
        for p in purcharses:
            for line in p.order_line:
                if line.product_id.id == product.id:
                    return p
        return False

    def get_profit_products(self):
        list_all = []
        ligne = []
        ligne_total = []
        total_global_vente = 0
        total_global_achat = 0
        total_benef = 0
        sales = self.env['sale.order'].search([('state','in',['sale','deliver','deliver_not_paid'])], order="name asc")
        products = self.env['product.template'].search([])
        for prod in products:
            purchase = self.get_last_purchase_product(prod)
            if purchase:
                quantity_sale = 0
                total_vente = 0
                price_unit_achat = 0
                qty_achat = 0
                for s in sales:
                    for line in s.order_line:
                        if line.product_id.id == prod.id:
                            quantity_sale += line.product_uom_qty
                            total_vente += line.price_subtotal

                for pur in purchase:
                    for line in pur.order_line:
                        if line.product_id.id == prod.id:
                            price_unit_achat = line.price_unit
                            qty_achat = line.product_qty

                ligne.append({'product':prod.name,
                              'ref':prod.default_code,
                              'last_achat':purchase.name,
                              'date_achat':purchase.date_order.strftime('%d-%m-%Y'),
                              'qty_achat':  qty_achat,
                              'price_unit_achat':int(price_unit_achat),
                              'qty_vendu':quantity_sale,
                              'total_achat': int(price_unit_achat * quantity_sale),
                              'total_vente': int(total_vente),
                              'benefice': int(total_vente - (price_unit_achat * quantity_sale)),
                              })
                total_global_achat += price_unit_achat * quantity_sale
                total_global_vente += total_vente
                total_benef += total_vente - (price_unit_achat * quantity_sale)

        ligne_total.append({'total_global_achat':int(total_global_achat),
                            'total_global_vente':int(total_global_vente),
                            'total_benef':int(total_benef)})
        list_all.append({'ligne':ligne,'ligne_total':ligne_total})

        return list_all

    def get_stock_product_all(self):
        list_all = []
        ligne = []
        ligne_total = []
        total_montant_vente_estimatif = 0
        total_montant_achat_estimatif = 0
        cpt = 1
        products = self.env['product.template'].search([('type','=','product')], order="name asc")
        for prod in products:
            purchase = self.get_last_purchase_product(prod)
            if purchase:
                for pur in purchase:
                    for line in pur.order_line:
                        if line.product_id.id == prod.id:
                            price_unit_achat = line.price_unit
                            qty_achat = line.product_qty

                ligne.append({'product':prod.name,
                              'ref': prod.default_code,
                              'last_achat':purchase.name,
                              'date_achat':purchase.date_order.strftime('%d-%m-%Y'),
                              'price_unit_achat':int(price_unit_achat),
                              'price_unit_vente':int(prod.list_price),
                              'quantite_en_stock': int(prod.qty_available),
                              'montant_achat_estimatif': int(price_unit_achat * prod.qty_available),
                              'montant_vente_estimatif': int(prod.list_price * prod.qty_available),
                              'item':cpt,
                              })
                cpt += 1
                total_montant_vente_estimatif += int(prod.list_price * prod.qty_available)
                total_montant_achat_estimatif += int(price_unit_achat * prod.qty_available)

        ligne_total.append({'total_montant_vente_estimatif': int(total_montant_vente_estimatif),
                            'total_montant_achat_estimatif': int(total_montant_achat_estimatif)})
        list_all.append({'ligne': ligne, 'ligne_total': ligne_total})
        return list_all

    def print_benefice_produit(self):
        return self.env.ref('sale_hotel.product_stat_benf_report').report_action(self.id)

    def print_stock_produit(self):
        return self.env.ref('sale_hotel.product_stat_stock_report').report_action(self.id)


    def update_list_price(self):
        producs = self.env['product.template'].search([])
        for p in producs:
            if p.price_unit_limit != 0 and p.list_price%25 != 0:
                price_unit = int(p.price_unit_limit)
                new_price_unit = price_unit+(25 - price_unit%25)
                p.write({'list_price':new_price_unit})
            if p.price_unit_limit == 0 and  p.list_price%25 != 0:
                price_unit = int(p.list_price)
                new_price_unit = price_unit + (25 - price_unit % 25)
                p.write({'list_price': new_price_unit})
            p.write({'coefficient_margin':p.categ_id.coefficient_margin})
        return {}

    # reçois une date de type date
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


    def update_name_product(self):
        products = self.env['product.template'].search([])
        for p in products:
            chn = p.name.split("]")
            if len(chn) == 2:
                p.write({'name':chn[1]})
            p.write({'name': (p.name or "").upper()})


    def get_product_reference(self):
        self.update_default_code_product()
        self.update_name_product()
        list_all = []
        ligne = []
        case = []
        products = self.env['product.template'].search([])
        cpt = 1
        for p in products:
            case.append({'product':p.name,
                         'code':p.default_code,
                         'pu':int(p.list_price),
                         'cpt':cpt})
            cpt = cpt + 1
            if cpt % 3 == 0:
                ligne.append({'case':case})
                case = []
        list_all.append({'ligne':ligne})
        return list_all


    def update_name_account_partner(self):
        partner_exist = self.env['res.partner'].search([])
        name = ""
        for p in partner_exist:
            if p.name:
                name = p.name.upper()
            p.property_account_receivable_id.write({'name': name})
            p.property_account_payable_id.write({'name': name})
            name = ""
            print ("PP......"+str(p.id))
        self.env.cr.commit()
        return {}

    def set_account_partner_account(self):
        partner_exist = self.env['res.partner'].search([])
        cpt = 1
        for p in partner_exist:
            accounts_four = self.env['account.account'].browse(431)
            for ac in accounts_four:
                p.write({'property_account_payable_id': ac.id})

            accounts_client = self.env['account.account'].browse(452)
            for ac in accounts_client:
                p.write({'property_account_receivable_id': ac.id})
            print(".................."+str(cpt)+"...............")
            cpt += 1
        self.env.cr.commit()
        return {}

    def set_employee_partner_account_422(self):
        employes = self.env['hr.employee'].search([]) #('id','not in',[265])
        cpt = 1
        for emp in employes:
            if emp.address_home_id:
                emp.address_home_id.write({'property_account_payable_id':484})
                print("CPT........" + str(cpt) + "............." +(emp.name or ""))
                cpt += 1
        self.env.cr.commit()
        return {}

    def cron_alert_product_quantity(self):
        message = "Ces produits vont presque fini en stock: \n <br/>"
        title = "ATTENTION - STOCK PRODUIT/MENU INSUFISANT"
        test_in = False
        products = self.env['product.template'].search([('type','=','product'),('control_qty_alert','=',True)])
        for p in products:
            product_product = self.env['product.product'].search([('product_tmpl_id', '=', p.id)])
            for p_prop in product_product:
                stock_location = self.env['stock.location'].search([('usage','in',['internal'])])
                for location in stock_location:
                    stock_quant = self.env['stock.quant'].search([('location_id','=',location.id),('product_id','=',p_prop.id)])
                    for s in stock_quant:
                        if s.quantity <= p.quantity_min_alert:
                            message = message + "Produit: "+str(p.name)+" - Depot/Magasin: "+str(location.name)+" - Stock Disponible: "+str(s.quantity)+ "\n<br/>"
                            test_in = True

        if test_in:
            self.env.user.notify_info(message=message, title=title, sticky="red")  # Envoie notification popup
        return {}

    # CHARGEMENT DES DATA FILE
    # ======================================================================================

    def get_udm(self, name):
        uom = self.env.ref('uom.product_uom_unit')
        if len(str(name)) != 0:
            uom = self.env['uom.uom'].search([('name', '=',name)])
            for u in uom:
                return u
        return uom

    def get_categ_parent_product(self, categ_name):
        categ= self.env['product.category'].search([('name', '=', categ_name)])
        if not categ:
            categ_obj = self.env['product.category'].create({'name': categ_name})
            return categ_obj.id
        for cat in categ:
            return cat.id
        return False

    def get_categ_stat_parent_product(self, categ_name):
        if categ_name == "FAUX" or categ_name == False:
            return False
        categ = self.env['product.category.statistique'].search([('name', '=', categ_name)])
        if not categ:
            cat = self.env['product.category.statistique'].create({'name':categ_name})
            return cat.id
        for cat in categ:
            return cat.id
        return False

    def get_country(self, nom):
        res = self.env['res.country'].search([('name','=',nom)])
        for rr in res:
            return rr.id
        return self.env.ref("base.cm").id

    def loading_res_partner(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            if len(tab_ligne) >= 1:

                nom = tab_ligne[0].strip()
                phone = tab_ligne[1].strip()
                email = tab_ligne[3].strip()
                country = tab_ligne[4].strip()
                city = tab_ligne[5].strip()
                ident = tab_ligne[6].strip()
                date_deliver = tab_ligne[7].strip()
                lieu_deliver = tab_ligne[8].strip()
                country_resident = tab_ligne[9].strip()
                date_birth = tab_ligne[10].strip()
                lieu_birth = tab_ligne[11].strip()
                is_employe = tab_ligne[13].strip()
                is_company = tab_ligne[14].strip()
                job = tab_ligne[17].strip()

                partner_type = "person"
                is_company = False

                if is_employe == "FAUX":
                    is_employe = False
                else:
                    is_employe = True

                if is_company == "VRAI":
                    partner_type = "company"
                    is_company = True

                if len(date_deliver) == 0:
                    date_deliver = False

                if len(date_birth) == 0:
                    date_birth = False

                partner_exist = self.env['res.partner'].search(['|',('name','=',nom),('name','=',nom.upper())])
                if not partner_exist:
                    value = {'name': nom,
                                                              'phone': phone,
                                                              'email': email,
                                                              'country_id': self.get_country(country),
                                                              'city': city,
                                                              'identification': ident,
                                                              'date_deliver': date_deliver,
                                                              'identification_place_deliver': lieu_deliver,
                                                              'country_resident_id': self.get_country(country_resident),
                                                              'birthday': date_birth,
                                                              'place_birthday': lieu_birth,
                                                              'company_type': partner_type,
                                                              'is_employee': is_employe,
                                                              'function':job,
                                                              'is_company':is_company,
                                                              }
                    print(value)
                    partner = self.env['res.partner'].create(value)
                    print("Partner.............NEW..........CREATE.."+str(nom))
                    self.env.cr.commit()
                else:
                    print("Partner..........EXIST.........."+str(nom))

                cpt += 1
                print("COMPTEUR...................."+str(cpt))

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_employee_file(self, file_name):
        cpt = 1
        file_data_csv = get_open_file_module("data", file_name)
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            name = tab_ligne[0].strip()
            login = tab_ligne[1].strip()

            emp = False
            user = False
            emp_exist = self.env['hr.employee'].search([('active','=', True)])
            for ep in emp_exist:
                if ep.name.upper() == name.upper() or ep.work_email == login:
                    emp = ep
                    user = ep.user_id
                    break

            partner_emp = False

            if not emp:
                user = self.env['res.users'].search([('login','=',login)])
                if user:
                    self.env['res.users'].write({'login': login,
                                                 'name':name,
                                                         'branch_id': 1,
                                                         'branch_ids': [(4, 1)],
                                                         'work_place_id': 1,
                                                         'work_place_ids': [(4, 1)]})
                else:
                    user = self.env['res.users'].create({'login': login,
                                                         'name': name,
                                                     'branch_id': 1,
                                                     'branch_ids': [(4, 1)],
                                                     'work_place_id': 1,
                                                     'work_place_ids': [(4, 1)]})
                partner_emp = user.partner_id

                user.partner_id.write({'name':  name,
                                          'type': 'contact',
                                          'country_id': self.env.user.company_id.country_id.id,
                                          'city': 'Garoua',
                                          'email':login,
                                          'company_type': 'person'})
                t = True
            gender = "male"
            self.env.cr.commit()
            if not emp:
                emp = self.env['hr.employee'].create({'name': str(name),
                                                      'resource_calendar_id': self.env.ref(
                                                       'resource.resource_calendar_std').id,
                                                      'address_home_id': partner_emp.id,
                                                      'country_id': self.env.user.company_id.country_id.id,
                                                      'user_id':user.id,
                                                      'address_id': self.env.user.company_id.id,
                                                      'gender':gender ,
                                                      'parent_id': self.env.ref('hr.employee_admin').id,
                                                      'work_email': login,
                                                      })
                self.env.cr.commit()
                _logger.info("..EMPLOYEE ............" + name)
            else:
                # emp.write({'name': str(name),
                #                                       'resource_calendar_id': self.env.ref(
                #                                        'resource.resource_calendar_std').id,
                #                                       'address_home_id': partner_emp.id,
                #                                       'country_id': self.env.user.company_id.country_id.id,
                #                                       'user_id':user.id,
                #                                       'address_id': self.env.user.company_id.id,
                #                                       'gender':gender ,
                #                                       'parent_id': self.env.ref('hr.employee_admin').id,
                #                                       'work_email': login,
                #                                       })
                # self.env.cr.commit()
                _logger.info("..EMPLOYEE .....UPDATE........" + emp.name)

            cpt = cpt + 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_product(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            if len(tab_ligne) >= 1:
                barcode = False
                uom =  self.env.ref('uom.product_uom_unit')
                _logger.info("tab........."+str(tab_ligne))

                ref_prod = tab_ligne[2].strip()
                nom_prod = tab_ligne[0].strip()
                price_prod = tab_ligne[1].strip()
                type_prod = tab_ligne[10].strip()
                categ_prod = tab_ligne[4].strip()
                categ_stat_prod = tab_ligne[5].strip()

                is_pdv = tab_ligne[6].strip()
                is_purchase = tab_ligne[7].strip()
                is_expense = tab_ligne[8].strip()
                is_sale = tab_ligne[9].strip()

                if len(categ_stat_prod) == 0 or categ_stat_prod == 'FAUX':
                    categ_stat_prod = False

                if is_pdv == "FAUX":
                    is_pdv = False
                else:
                    is_pdv = True

                if is_purchase == "FAUX":
                    is_purchase = False
                else:
                    is_purchase = True

                if is_expense == "FAUX":
                    is_expense = False
                else:
                    is_expense = True

                if is_sale == "FAUX":
                    is_sale = False
                else:
                    is_sale = True

                type = "service"
                if type_prod == "Produit consommable":
                    type = "consu"
                if type_prod == "Produit stockable":
                    type = "product"

                if categ_prod != 'CHAMBRE':
                    prod = self.env['product.template'].search([('name', '=', nom_prod)])
                    if not prod:
                        prod = self.env['product.template'].create({'name': nom_prod,
                                                                    'sale_ok': is_sale,
                                                                    'purchase_ok': is_purchase,
                                                                    'can_be_expensed': is_expense,
                                                                    'available_in_pos': is_pdv,
                                                                    'type': type,
                                                                    'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                    'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                    'categ_id': self.get_categ_parent_product(categ_prod),
                                                                    'categ_stat_id': self.get_categ_stat_parent_product(categ_stat_prod),
                                                                    'uom_inventory_id': uom.id,
                                                                    'default_code': ref_prod,
                                                                    'list_price': float(price_prod.replace(',', '.').replace(' ', '')),
                                                                    'standard_price': float(price_prod.replace(',', '.').replace(' ', '')),
                                                                    'price_unit_limit': float(price_prod.strip().replace(',', '.').replace(' ', '')),
                                                                    })
                        print("CPT.............CREATE........." + str(cpt) + ".......")
                    if prod:
                        prod.write({
                                    'list_price': float(price_prod.strip().replace(',', '.').replace(' ', '')),
                                    'standard_price': float(price_prod.strip().replace(',', '.').replace(' ', '')),
                                    'price_unit_limit': float(price_prod.strip().replace(',', '.').replace(' ', '')),
                                    'categ_id': self.get_categ_parent_product(categ_prod),
                                    'categ_stat_id': self.get_categ_stat_parent_product(categ_stat_prod),
                                    'available_in_pos': is_pdv,
                                    })

                        print("CPT.............UPDATE........."+str(cpt)+".......")
                        print(nom_prod)
                    cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def get_hotel_room_type(self, room_type):
        room = self.env['hotel.room.type'].search([('name','=',room_type)])
        if room:
            return room.id
        else:
            room = self.env['hotel.room.type'].create({'name':room_type})
            return room.id
        return False

    def get_agence_room(self, agence):
        agce = self.env['res.branch'].search([('name','=',agence)])
        if agce:
            return agce
        return False


    def loading_room(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            if len(tab_ligne) >= 1:
                barcode = False

                nom_room = tab_ligne[0].strip()
                price_room = tab_ligne[2].strip()
                agence_room = tab_ligne[4].strip()
                id_etage_room = ""
                type_room = tab_ligne[1].strip()
                floor = False

                agence = self.get_agence_room(agence_room)

                if agence_room == "PRINCIPALE":
                    if nom_room[0] == "0":
                        floor = self.env.ref("hotel.hotel_floor_a0").id
                    if nom_room[0] == "1":
                        floor = self.env.ref("hotel.hotel_floor_a1").id
                    if nom_room[0] == "2":
                        floor = self.env.ref("hotel.hotel_floor_a2").id
                    if nom_room[0] == "3":
                        floor = self.env.ref("hotel.hotel_floor_a3").id

                if agence_room == "ANNEXE":
                    if nom_room[2] == "0":
                        floor = self.env.ref("hotel.hotel_floor_a0").id
                    if nom_room[2] == "1":
                        floor = self.env.ref("hotel.hotel_floor_a1").id
                    if nom_room[2] == "2":
                        floor = self.env.ref("hotel.hotel_floor_a2").id
                    if nom_room[2] == "3":
                        floor = self.env.ref("hotel.hotel_floor_a3").id



                print("AGENCE.............."+str(agence.name))
                room = self.env['hotel.room'].search([('name', '=', nom_room)])
                if not room:
                    room = self.env['hotel.room'].create({'name': nom_room,
                                                                'isroom': 1,
                                                                'floor_id':floor,
                                                                'room_categ_id': self.get_hotel_room_type(type_room),
                                                                'list_price': float(price_room.strip().replace(',', '.')),
                                                                'capacity':1,
                                                                'available_in_pos':True,
                                                                'agence_id':agence.id,
                                                                 'default_code':nom_room,
                                                                })
                    print("AGENCE.............." + str(room.agence_id.name))
                    room.set_product_token()
                if room:
                    room.write({'name': nom_room,
                                  'isroom': 1,
                                  'floor_id': floor,
                                  'room_categ_id': self.get_hotel_room_type(type_room),
                                  'list_price': float(price_room.strip().replace(',', '.')),
                                  'capacity': 1,
                                  'available_in_pos': True,
                                    'agence_id': agence.id,
                                                          })

                print("CPT......................"+str(cpt)+".......")
                print(nom_room)
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_list_price_product(self, file_name,id_pricelist):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        price_list = self.env['product.pricelist'].browse(id_pricelist)

        for line in file_data_csv:
            prod = False
            tab_ligne = str(line).split(";")

            prod_name = tab_ligne[0].strip()
            price_limit = tab_ligne[6].strip()
            price_unit = tab_ligne[6].strip()

            if len(price_limit) != 0:
                price_limit = float(price_limit.replace(',', '.').replace(' ', ''))
            else:
                price_limit = 0

            if len(price_unit) != 0:
                price_unit = float(price_unit.replace(',', '.').replace(' ', ''))
            else:
                price_unit = 0

            prod_temp = self.env['product.template'].search([('name', '=', prod_name)])
            if prod_temp:
                for p in prod_temp:
                    product_product = self.env['product.product'].search([('product_tmpl_id', '=', p.id)])
                    for pp in product_product:
                        prod = pp
                    if prod:
                        price_list_item = self.env['product.pricelist.item'].create({'name':prod.name,
                                                                                      'pricelist_id':price_list.id,
                                                                                      'product_tmpl_id':p.id,
                                                                                      'product_id': prod.id,
                                                                                      'applied_on':'1_product',
                                                                                      'compute_price':'fixed',
                                                                                      'base':'list_price',
                                                                                      'fixed_price': price_unit,
                                                                                      'price_unit_limit': price_limit,
                                                                                      })

                        print("CPT........"+str(cpt)+"............."+prod.name)
                        cpt += 1
        file_data_csv.close()
        self.env.cr.commit()
        return {}

class product_category(models.Model):
    """
        Product Category
    """

    _name = 'product.category'
    _inherit = 'product.category'

    x_code = fields.Char(string=_("Code Catégorie"),compute="_compute_code_cat",readonly=False, store=True, help="Indique le code de la catégorie")
    sequence = fields.Integer(string=_("Séquence Affichage"))
    coefficient_margin = fields.Float(string=_("Marge Bénéficiaire"), default=15.0, help="")
    code_insert = fields.Char(string=_("Code Insert"), help="")
    active = fields.Boolean(string=_("Archivé"), default=True)

    
    @api.depends("name","parent_id") #,"default_code"
    def _compute_code_cat(self):
        for rec in self:
            if rec.name == False:
                tab_chn = ""
            else:
                tab_chn = rec.name.split()
            if rec.parent_id.x_code == False:
                cod = ""
            else:
                cod = rec.parent_id.x_code
            for t in tab_chn:
                if len(t) >=4:
                    if t[1] == "'":
                        cod = cod+t[2].upper()
                    else:
                        cod = cod+t[0:3].upper()
            rec.x_code = cod


class pos_category(models.Model):
    """
        POS Category
    """

    _inherit = "pos.category"

    code_insert = fields.Char(string=_("Code Insert"), help="")


class UomUom(models.Model):
    """"""
    _inherit = "uom.uom"


    @api.model
    def create(self, vals):
        res = super(UomUom, self).create(vals)
        if self.env.ref("base.group_system").id not in self.env.user.groups_id.ids:
            raise UserError(_("Désolé, vous n'avez pas le droit de créer l'unité, veuillez contacter votre hierachie !"))
        return res


    def write(self, vals):
        if "name" in vals or "factor" in vals or "factor_inv" in vals:
            if self.env.ref("base.group_erp_manager").id not in self.env.user.groups_id.ids:
                raise UserError(_("Désolé, vous n'avez pas le droit de modifier l'unité, veuillez contacter votre hierachie !"))
        res = super(UomUom, self).write(vals)
        return res



