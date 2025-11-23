# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, modules,  _
from odoo.addons import decimal_precision as dp
from odoo.exceptions import *
from datetime import time, date, timedelta, datetime
import time
import uuid
from dateutil import parser

import logging
_logger = logging.getLogger(__name__)

def get_default_img(directory,file_path_name):
    with open(modules.get_module_resource('hotel', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('hotel', directory, file_path_name),'r',encoding="utf8")



class ProductProduct(models.Model):

    _inherit = "product.product"

    isroom = fields.Boolean("Is Room")
    iscategid = fields.Boolean("Is Categ")
    isservice = fields.Boolean("Is Service")
    istoken_product = fields.Boolean(default=False, string=_("Is Totken Product"))
    token_id = fields.Char(string=_("Token ID"))
    room_id = fields.Integer(string=_("Room ID"))
    folio_id = fields.Integer(string=_("Folio ID"))

    agence_id = fields.Many2one("res.branch",string=_("Agence"), default=lambda self: self.env.user.branch_id )  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    # def update_default_code_product(self):
    #     obpd = self.env['product.template'].search([])
    #     for p in obpd:
    #         if p.type == "product":
    #             p.write({'available_in_pos': True})
    #     return {}
    #
    # def update_name_product(self):
    #     products = self.env['product.template'].search([])
    #     for p in products:
    #         chn = p.name.split("]")
    #         if len(chn) == 2:
    #             p.write({'name':chn[1]})
    #
    # def set_type_product(self):
    #     obpd = self.env['product.template'].search([])
    #     for p in obpd:
    #         p.write({'type':'product'})

class ProductCategoryStatistique(models.Model):
    """ """
    _name = "product.category.statistique"
    _description = "Product Categ Stat"
    _order = "sequence"

    name = fields.Char(string=_("Nom"), help="")
    sequence = fields.Integer(default=1, string=_("Séquence/Ordre"))
    is_totalisable = fields.Boolean(default=True, string=_("Est Totalisable"))
    is_display = fields.Boolean(default=True, string=_("Display"))
    objective_mensuel = fields.Float(string=_("Objective Mensuel"))
    active = fields.Boolean(default=True, string=_("Archivé"))
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)  #
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class ProductTemplate(models.Model):

    _inherit = "product.template"

    # @api.model
    # def create(self, vals):
    #
    #     if self.env.ref("hotel.group_chef_comptable").id not in self.env.user.groups_id.ids:
    #         raise UserError(_("Désolé, vous n'avez pas le droit de créer un article, veuillez contacter votre hierachie ou les responsables économats !"))
    #
    #     p = self.env['product.template'].search([('name', '=', vals.get('name'))])
    #     if p:
    #         raise UserWarning(_("Le produit " + str(p.name) + " existe déjà !"))
    #
    #     res = super(ProductTemplate, self).create(vals)
    #
    #     return res

    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Catégorie Statistique"), help="")

    def update_token_product(self):
        products = self.env['product.product'].search([('istoken_product','=',True)])
        for p in products:
            if not p.token_id:
                p.write({'token_id': uuid.uuid4().hex,
                         'barcode': str(round(time.time() * 1000)),
                         'sale_ok': True,
                         'available_in_pos':True,
                         'list_price':0,
                         'description':uuid.uuid4().hex,
                         'purchase_ok': False,})
            else:
                p.write({'description':p.token_id})


    # Loading product NTPH
    def get_udm(self, name):
        if len(str(name)) != 0:
            uom = self.env['uom.uom'].search([('name', '=', 'carton de ' + str(name))])
            if not uom:
                uom = self.env['uom.uom'].create({'name': 'carton de ' + str(name),
                                                  'category_id': self.env.ref('uom.product_uom_categ_unit').id,
                                                  'factor_inv': int(name),
                                                  'uom_type': 'bigger'})
        self.env.cr.commit()
        return self.env.ref('uom.product_uom_unit').id


    def get_categ_parent_product(self, categ_name):
        categ= self.env['product.category'].search([('name', '=', categ_name)])
        if not categ:
            categ_obj = self.env['product.category'].create({'name': categ_name})
            return categ_obj.id
        for cat in categ:
            return cat.id
        return False

    #Hierachie 1
    def get_categ_product_nivo1(self, categ_name, categ_parent1):
        categ = self.env['product.category'].search([('name', '=', categ_name)])
        categ.write({'parent_id': self.get_categ_parent_product(categ_parent1)})
        if not categ:
            categ_obj = self.env['product.category'].create({'name': categ_name,
                                                             'parent_id':self.get_categ_parent_product(categ_parent1)})
            return categ_obj.id
        for cat in categ:
            return cat.id
        return False

    # Hierachie 2
    def get_categ_product_nivo2(self, categ_name, categ_parent_nivo1, cated_parent_nivo2):
        categ = self.env['product.category'].search([('name', '=', categ_name)])
        parent_1 = self.get_categ_parent_product(categ_parent_nivo1)
        parent_2 = self.get_categ_parent_product(cated_parent_nivo2)
        parent_1.write({'parent_id':parent_2})
        if not categ:
            categ_obj = self.env['product.category'].create({'name': categ_name,
                                                             'parent_id': parent_1})
            return categ_obj.id
        for cat in categ:
            return cat.id
        return False


    def loading_product_ntph(self):
        file_data_csv = get_open_file_module("data", "base_produit_ntph.txt")
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            hotel_service = self.env['hotel.services'].search([('name', '=', tab_ligne[2].strip())])
            prod_temp = self.env['product.template'].search([('name', '=', tab_ligne[2].strip())])
            if not hotel_service and not prod_temp:
                services = self.env['hotel.services'].create({
                                                            'name': tab_ligne[2].strip(),
                                                            'isservice':True,
                                                            'list_price':  float(
                                                                tab_ligne[3].strip().replace(',', '.')),
                                                            'service_categ_id': self.env.ref('hotel.hotel_service_type_variable').id,
                })
                services.product_id.write({'name': tab_ligne[2].strip(),
                                                            'sale_ok': True,
                                                            'purchase_ok': True,
                                                            'type': 'product',
                                                            'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                            'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                            'categ_id': self.get_categ_parent_product(tab_ligne[6].strip()),
                                                            'default_code': tab_ligne[1].strip(),
                                                            'list_price': float(
                                                                tab_ligne[3].strip().replace(',', '.')),
                                                            'standard_price': float(
                                                                tab_ligne[3].strip().replace(',', '.')),
                                                            'price_unit_limit': float(
                                                                tab_ligne[3].strip().replace(',', '.')),
                                                            })
                print("CPT...........CREATE..........." + str(cpt) + ".......")
                _logger.info("CPT........CREATE.............." + str(cpt) + ".......")
                print(tab_ligne[2].strip())
                _logger.info(tab_ligne[2].strip())
                cpt += 1
            else:
                if hotel_service:
                    hotel_service.product_id.write({
                        'uom_id': self.env.ref('uom.product_uom_unit').id,
                            'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                            'list_price': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'standard_price': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'price_unit_limit': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'categ_id': self.get_categ_parent_product(tab_ligne[6].strip()),
                            })
                else:
                    if prod_temp:
                        prod_temp.write({
                            'uom_id': self.env.ref('uom.product_uom_unit').id,
                            'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                            'list_price': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'standard_price': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'price_unit_limit': float(
                                tab_ligne[3].strip().replace(',', '.')),
                            'categ_id': self.get_categ_parent_product(tab_ligne[6].strip()),
                            })
                print("CPT........UPDATE.............."+str(cpt)+".......")
                _logger.info("CPT......UPDATE................"+str(cpt)+".......")
                print(tab_ligne[2].strip())
                _logger.info(tab_ligne[2].strip())
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def update_categ_product_ntph(self):
        file_data_csv = get_open_file_module("data", "categ_produit_pe.txt")
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            prod_temp = self.env['product.template'].search([('name', '=', tab_ligne[0].strip())])
            if prod_temp:
                prod_temp.write({'categ_id': int(tab_ligne[2].strip())})

                print("CPT........UPDATE.............." + str(cpt) + ".......")
                _logger.info("CPT......UPDATE................" + str(cpt) + ".......")
                print(tab_ligne[1].strip())
                _logger.info(tab_ligne[1].strip())
                cpt += 1
        file_data_csv.close()
        self.env.cr.commit()
        return {}




    def get_company_partner(self, name, city):
        company = self.env['res.partner'].search([('name','=',name)])
        if not company:
            company = self.env['res.partner'].create({'name': name ,
                                                          'type': 'contact',
                                                          'country_id': self.env.user.company_id.country_id.id,
                                                          'city': city ,
                                                          'company_type': 'company' ,
                                                          })
            return company.id
        for c in company:
            return c.id
        return False



    def loading_partner_ntph(self):
        file_data_csv = get_open_file_module("data", "liste_client_ntph.txt")
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            partner_type = ""
            partner_sexe = ""
            if tab_ligne[4].strip() == "Homme":
                partner_sexe = "male"
            else:
                partner_sexe = "female"

            if tab_ligne[5].strip() == "ENTREPRISE":
                partner_type = "company"
            else:
                partner_type = "person"

            partner_emp = self.env['res.partner'].create({'name': tab_ligne[2].strip().upper() +" "+tab_ligne[3].strip() ,
                                                          'type': 'contact',
                                                          'country_id': self.env.user.company_id.country_id.id,
                                                          'city': tab_ligne[11].strip() ,
                                                          'partner_ref': tab_ligne[1].strip() ,
                                                          'company_type': partner_type ,
                                                          'phone':  tab_ligne[6].strip(),
                                                          'mobile':  tab_ligne[7].strip(),
                                                          'email':  tab_ligne[8].strip(),
                                                          'identification':tab_ligne[19].strip(),
                                                          'parent_id': self.get_company_partner(tab_ligne[13].strip(), tab_ligne[11].strip()),
                                                          })

            print("CPT......................" + str(cpt) + ".......")
            _logger.info("CPT......................" + str(cpt) + ".......")
            print(tab_ligne[2].strip())
            _logger.info(tab_ligne[2].strip())
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def get_partner(self, name):
        partner = self.env['res.partner'].search([('name','=',name)])
        if not partner:
            p = self.env['res.partner'].create({'name':name})
            return p
        for p in partner:
            return p
        return False

    def get_payment_folio(self,partner, amount, date):
        payment = False
        journal = self.env['account.journal'].search(
            [('type', 'in', ['cash'])], limit=1)
        payment = self.env['account.payment'].create({'payment_type': 'inbound',
                                                      'partner_type': 'customer',
                                                      'amount': amount,
                                                      'partner_id': partner.id,
                                                      'journal_id': journal.id,
                                                      'payment_date': date,
                                                      'payment_method_id': self.env.ref(
                                                          'account.account_payment_method_manual_in').id,
                                                      'communication': "",
                                                      })

        return payment


    def loading_folio(self):
        file_data_csv = get_open_file_module("data", "base_folio.txt")
        cpt = 1
        print("INTA..................")
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            partner_name = tab_ligne[2].split('/')[0].strip()
            partner = self.get_partner(partner_name)
            room = self.env['hotel.room'].search([('name','=',tab_ligne[6].split(' ')[1].replace('-',''))])
            if partner and room:
                folio = self.env['hotel.folio'].search([('partner_id','=',partner.id)])
                if not folio:
                    print(tab_ligne[7].strip())
                    date_eng = datetime.strptime(str(tab_ligne[7].strip()), "%d/%m/%Y %H:%M")
                    date_debut = datetime.strptime(str(tab_ligne[7].strip())[0:10]+" 12:00", "%d/%m/%Y %H:%M")
                    date_fin = datetime.strptime(str(tab_ligne[8].strip())[0:10]+" 12:00", "%d/%m/%Y %H:%M")

                    ff = self.env['hotel.folio'].create({'date_from':date_eng,
                                            'partner_id': partner.id,
                                            'date_order': date_eng,
                                            'checkin_date':date_debut,
                                            'checkout_date':date_fin
                                                         })
                    ff_line = self.env['hotel.folio.line'].create({
                        'folio_id': ff.id,
                        'product_id': room.product_id.id,
                        'name': room.name,
                        'price_unit': float(tab_ligne[9].strip().replace(',', '.')),
                        'product_uom_qty': (date_fin - date_debut).days,
                        'checkin_date':date_debut,
                        'checkout_date':date_fin,
                    })

                    ff.confirm_folio()

                    date_paiement = datetime.strptime(tab_ligne[7].strip()[0:10], "%d/%m/%Y").strftime('%Y-%m-%d')
                    amount = float(tab_ligne[4].strip().replace(',', '.'))
                    if amount > 0:
                        payment = self.get_payment_folio(partner, amount, date_paiement)
                        payment.write({'folio_id':ff.id})

                    ff.update_compute()

                    print("CPT....CREATE.................." + str(cpt) + ".......")
                    _logger.info("CPT....CREATE.................." + str(cpt) + ".......")
                    print(tab_ligne[2].strip())
                    _logger.info(tab_ligne[2].strip())
                    cpt += 1

                else:
                    date_eng = datetime.strptime(str(tab_ligne[7].strip()), "%d/%m/%Y %H:%M")
                    date_debut = datetime.strptime(str(tab_ligne[7].strip())[0:10] + " 12:00", "%d/%m/%Y %H:%M")
                    date_fin = datetime.strptime(str(tab_ligne[8].strip())[0:10] + " 12:00", "%d/%m/%Y %H:%M")

                    for line in folio.room_line_ids:
                        line.write({'product_uom_qty':(date_fin-date_debut).days,
                                    'checkin_date': date_debut,
                                    'checkout_date': date_fin,
                                    })
                    folio.write({
                        'date_order': date_eng,
                        'checkin_date': date_debut,
                        'checkout_date': date_fin,
                    })

                    folio.update_compute()
                    amount = float(tab_ligne[4].strip().replace(',', '.'))
                    if folio.payment_amount < amount:
                        payment = self.get_payment_folio(partner, (amount - folio.payment_amount), date_paiement)
                        payment.write({'folio_id': ff.id})
                    folio.update_compute()

                    print("CPT.......UPDATE..............." + str(cpt) + ".......")
                    _logger.info("CPT......UPDATE................" + str(cpt) + ".......")
                    print(tab_ligne[2].strip())
                    _logger.info(tab_ligne[2].strip())
                    cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def delete_categorie(self):
        prods = self.env['product.template'].search([])
        list_cat = []
        for p in prods:
            list_cat.append(p.categ_id.id)

        prod_cats = self.env['product.category'].search([])
        for c in prod_cats:
            if c.id not in list_cat:
                c.sudo().unlink()
        self.env.cr.commit()






    def update_room_service(self):
        rooms=self.env['hotel.room'].search([])
        services=self.env['hotel.services'].search([])
        products=self.env['product.product'].search([])
        for p in products:
            for room in rooms:
                if p.name == room.name:
                    room.write({'product_id':p.id})
                    break
            for ser in services:
                if p.name == ser.name:
                    ser.write({'product_id':p.id})
                    break

        self.env.cr.commit()


    def loading_account_partner(self):
        # file_data_csv = get_open_file_module("data", file_name)

        cpt = 1

        partner_exist = self.env['res.partner'].search([('company_type','=','company')])
        for p in partner_exist:
            accounts_four = self.env['account.account'].search([('code', '=ilike', "401100%")])
            for ac in accounts_four:
                accounts_exist = self.env['account.account'].search([('code', '=', "401"+p.name.upper() )])
                if accounts_exist:
                    p.write({'property_account_payable_id': accounts_exist.id})
                else:
                    account_new = ac.copy({'code': "401"+p.name.upper()})
                    p.write({'property_account_payable_id': account_new.id})
                    self.env.cr.commit()
                break

            accounts_client = self.env['account.account'].search([('code', '=ilike', "411100%")])
            for ac in accounts_client:
                accounts_exist = self.env['account.account'].search([('code', '=', "411"+p.name.upper() )])
                if accounts_exist:
                    p.write({'property_account_receivable_id': accounts_exist.id})
                else:
                    account_new = ac.copy({'code': "411"+p.name.upper()})
                    p.write({'property_account_receivable_id': account_new.id})
                    self.env.cr.commit()
                break

            print("CPT..........."+str(cpt))
            cpt +=1

        self.env.cr.commit()
        return {}


    def loading_service_data(self):
        file_data_csv = get_open_file_module("data", "service_data.txt")
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            ref = tab_ligne[0].strip()
            name = tab_ligne[1].strip()
            price_unit = float(tab_ligne[2].strip().replace(',', '.'))
            services = self.env['hotel.services'].create({
                'name': name,
                'isservice':True,
                'list_price':  price_unit,
                'service_categ_id': self.env.ref('hotel.hotel_service_type_variable').id,
            })
            services.product_id.write({'name': name,
                                       'sale_ok': True,
                                       'purchase_ok': False,
                                       'can_be_expensed': False,
                                       'available_in_pos': True,
                                       'type': 'service',
                                       'default_code':ref,
                                       'uom_id': self.env.ref('uom.product_uom_unit').id,
                                       'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                       'categ_id': 36,
                                       'categ_stat_id': 14,
                                       'pos_categ_id': 2,
                                       'list_price': price_unit,
                                       'standard_price': 0,
                                       })
            print("CPT...........CREATE..........." + str(cpt) + ".......")
            print(name)
            cpt += 1

        self.env.cr.commit()
        return {}

    def get_account_account(self, code, name):
        account_exist = self.env['account.account'].search([('code', '=', code), ('company_id', '=', 1)])
        for acc in account_exist:
            acc.write({'name':name})
            return acc.id

        rad = code[0:6]
        s_code = code[0:4]+"%"
        cod = rad + "%"
        s_cod = code[0:4] +"%"

        account_exist = self.env['account.account'].search([('code', '=like', cod), ('company_id', '=', 1)])
        for acc in account_exist:
            acc.write({'code':code,'name':name})
            return acc.id

        account_new = self.env['account.account'].search([('code', '=like', s_cod), ('company_id', '=', 1)])
        for acc_new in account_new:
            r = acc_new.copy({'name': name,'code':code})
            return r.id

        s_cod = code[0:2] +"%"
        account_new = self.env['account.account'].search([('code', '=like', s_cod), ('company_id', '=', 1)])
        for acc_new in account_new:
            r = acc_new.copy({'name': name,'code':code})
            return r.id
        return False

    def get_account_account_2(self, code):
        code = code + "%"
        account_exist = self.env['account.account'].search([('code', '=like', code), ('company_id', '=', 1)])
        for acc in account_exist:
            return acc.id
        return False


    def update_account_account_name(self):
        account_exist = self.env['account.account'].search([('company_id', '=', 1)])
        for acc in account_exist:
            name_new = acc.name[0].upper()+acc.name[1:len(acc.name)]
            acc.write({'name':name_new})
            print("ACCOUNT.........."+str(acc.name))
            self.env.cr.commit()

        return {}


    def get_partner2(self, partner_name, identification):
        partner_exist = self.env['res.partner'].search([])
        for p in partner_exist:
            if p.name.upper() == partner_name.upper():
                return p.id

        for p in partner_exist:
            return p.id
        if len(partner_name) != 0:
            partner = self.env['res.partner'].create({'name': partner_name ,
                                                          'type': 'contact',
                                                          'country_id': self.env.user.company_id.country_id.id,
                                                          'city': "Garoua" ,
                                                          'zip': False ,
                                                          'company_type': "person",
                                                          'identification': identification,
                                                           })
            return partner.id
        return False

    def get_partner3(self, partner_name):
        partner_exist = self.env['res.partner'].search([])
        for p in partner_exist:
            if p.name.upper() == partner_name.upper():
                return p.id

        if len(partner_name) != 0:
            partner = self.env['res.partner'].create({'name': partner_name ,
                                                      'type': 'contact',
                                                      'country_id': self.env.user.company_id.country_id.id,
                                                      'city': "Garoua" ,
                                                      'zip': False ,
                                                      'company_type': "company",
                                                      })
            return partner.id
        return 1

    def loading_assert_data(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            amount = 0

            if tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) > 1:
                amount = float(tab_ligne[7].strip().replace(',', '.').replace(' ',''))


            dte = False
            if len(tab_ligne[6].strip()) == 10:
                dte = tab_ligne[6].strip()[6:10]+"-"+tab_ligne[6].strip()[3:5]+"-"+tab_ligne[6].strip()[0:2]

            assert_account = self.get_account_account(tab_ligne[0].strip(),tab_ligne[4].strip())
            depreciation_account = self.get_account_account(tab_ligne[1].strip(),tab_ligne[4].strip())
            depreciation_expense_account = self.get_account_account(tab_ligne[2].strip(),tab_ligne[4].strip())

            observation = tab_ligne[12].strip()
            piece_number = tab_ligne[10].strip()
            partner = False
            if len(tab_ligne[11].strip()) != 0:
                partner = self.get_partner3(tab_ligne[11].strip())

            ref = "IMMO"+tab_ligne[0].strip()[0:3]+self.env["ir.sequence"].next_by_code("assert.assert.number")
            if amount != 0:
                asset_asset = self.env['account.asset'].create({'name':tab_ligne[5].strip(),#"["+ref+"]"+
                                                                      'original_value': amount,
                                                                      'salvage_value': 0,
                                                                      'acquisition_date':dte,
                                                                      'method': 'linear',
                                                                      'asset_type': 'purchase',
                                                                      'method_number':int(tab_ligne[9].strip().replace(',', '.').replace(' ','')),
                                                                      'method_period': '1',
                                                                      'prorata': True,
                                                                      'prorata_date': dte,
                                                                      'account_asset_id':  assert_account,
                                                                      'account_depreciation_id':  depreciation_account,
                                                                      'account_depreciation_expense_id':  depreciation_expense_account,
                                                                      'state': 'draft',
                                                                       'ref':ref,
                                                                       'observation':observation,
                                                                       'piece_number':piece_number,
                                                                      'journal_id':15,
                                                                      'is_import':True,
                                                                        'partner_id': partner,
                                                                      })
                asset_asset._onchange_account_asset_id()
                asset_asset._onchange_prorata()
                asset_asset._compute_value()
                asset_asset.compute_depreciation_board()
                asset_asset.write({'prorata_date': dte})
                self.env.cr.commit()

            print ("CPT...............ASSET..." + str(cpt) + ".........." + str(tab_ligne[4].strip()))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()


    def create_uom(self):
        cpt = 2
        while cpt <= 200:
            factor_inv = cpt
            uom = self.env['uom.uom'].search([('name', '=',"X "+str(cpt))])
            if not uom:
                uom = self.env['uom.uom'].create({'name': "X "+str(cpt),
                                                  'category_id': self.env.ref('uom.product_uom_categ_unit').id,
                                                  'factor_inv': factor_inv,
                                                  'uom_type': 'bigger'})
                self.env.cr.commit()
                print ("CPT............" + str(cpt))
            cpt = cpt + 1
        return {}

    def loading_report_caisse_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        piece_number = ""
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")

            code_compte = ""
            nom_compte = ""

            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[1].strip()
                nom_compte = tab_ligne[2].strip()

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account(code_compte, nom_compte)
                if account:
                    list_account_rad.append(code_compte[0])

            dte = False
            partner = False

            if len(tab_ligne[6].strip()) == 0:
                partner = self.get_partner3("FOURNISSEUR DIVERS")
            else:
                partner = self.get_partner3(tab_ligne[6].strip())

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[0].strip()) == 10:
                dte = tab_ligne[0].strip()[6:10]+"-"+tab_ligne[0].strip()[3:5]+"-"+tab_ligne[0].strip()[0:2]
                dte_move = dte
                print("LIGNE....DATE...."+str(dte))

            if tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                debit = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1:
                credit = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))

            if debit != 0 and credit == 0 and account: #debit
                if code_compte[0] == "2":
                    value_imo.append((0,0,{'account_id': account,
                                       'name':tab_ligne[2].strip(),
                                       'partner_id':self.get_partner3("FOURNISSEUR D'INVESTISSEMENT"),
                                       'debit': debit,}))
                    somme_imo += debit
                    piece_number +=piece_number + tab_ligne[5].strip()+"/"

                else:
                    value.append((0,0,{'account_id': account,
                                           'name':tab_ligne[2].strip(),
                                           'partner_id':partner,
                                           'debit': debit,}))
                    piece_number +=piece_number + tab_ligne[5].strip()+"/"


                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                         'name':tab_ligne[2].strip(),
                                         'partner_id':partner,
                                         'credit': credit,}))
                piece_number +=piece_number + tab_ligne[5].strip()+"/"
                credit = 0
                test_in = True

            if (len(tab_ligne[1].strip()) == 0) and test_in: #or (len(tab_ligne[3].strip()) == 0 and len(tab_ligne[4].strip()) == 0)
                name_piece = tab_ligne[2].strip()
                if "2" in list_account_rad:
                    journal = 15
                    print("LIGNE....DATE..MOVE.."+str(dte_move))
                    piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                    'date':dte_move,
                                                                    'journal_id':journal,
                                                                    'objet':piece_number,
                                                                    'agence_id': 1,
                                                                    'branch_id': 1,
                                                                    'is_import': True,
                                                                    })
                    value_imo.append((0,0,{'account_id': self.get_account_account("481000","FOURNISSEUR D'INVESTISSEMENT"),
                                           'name':"Immobilisation",
                                           'partner_id':self.get_partner3("FOURNISSEUR D'INVESTISSEMENT"),
                                           'credit': somme_imo,}))

                    print("XXXXXXXXXX.........Vals Imo......"+str(value_imo))
                    piece_compta.write({'line_ids': value_imo})
                    print("Piece "+str(name_piece)+"......crée...."+str(cpt))

                    #Creation move caisse
                    journal = 8
                    piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                    'date':dte_move,
                                                                    'journal_id':journal,
                                                                    'objet':piece_number,
                                                                    'agence_id': 1,
                                                                    'branch_id': 1,
                                                                    'is_import': True,
                                                                    })

                    value.append((0,0,{'account_id': self.get_account_account("481000","FOURNISSEUR D'INVESTISSEMENT"),
                                           'name':"Immobilisation",
                                           'partner_id':partner,
                                           'debit': somme_imo,}))

                    print("XXXXXXXXXX.........Vals......"+str(value))
                    piece_compta.write({'line_ids': value})
                    print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                    value = []
                    value_imo = []
                    debit = 0
                    credit = 0
                    somme_imo = 0
                    cpt += 1
                    list_account_rad = []
                    test_in = False
                    piece_number = ""
                else:
                    journal = 8
                    piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                    'date':dte_move,
                                                                    'journal_id':journal,
                                                                    'objet':piece_number,
                                                                    'agence_id': 1,
                                                                    'branch_id': 1,
                                                                    'is_import': True,
                                                                    })

                    print("XXXXXXXXXX.........Vals......"+str(value))
                    piece_compta.write({'line_ids': value})
                    print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                    value = []
                    value_imo = []
                    debit = 0
                    credit = 0
                    somme_imo = 0
                    list_account_rad = []
                    test_in = False
                    piece_number = ""
                    cpt += 1
        file_data_csv.close()
        self.env.cr.commit()
        return {}



    def loading_report_banque_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")

            code_compte = ""
            nom_compte = ""
            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[1].strip()
                nom_compte = tab_ligne[2].strip()

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account(code_compte, nom_compte)
                if account:
                    list_account_rad.append(code_compte[0])
            dte = False

            partner = False
            if len(code_compte) != 0 and code_compte[0] == "5":
                partner = self.get_partner3("CLIENT ESPECES")
            if len(code_compte) != 0 and code_compte[0] == "4":
                partner = self.get_partner3("CLIENT ESPECES")

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[0].strip()) == 10:
                dte = tab_ligne[0].strip()[6:10]+"-"+tab_ligne[0].strip()[3:5]+"-"+tab_ligne[0].strip()[0:2]
                dte_move = dte
                print("LIGNE....DATE...."+str(dte))

            if tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                debit = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1:
                credit = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))

            if debit != 0 and credit == 0 and account: #debit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':False, #self.get_partner3(""),
                                   'debit': debit,}))

                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':False, #self.get_partner3(""),
                                   'credit': credit,}))
                credit = 0
                test_in = True

            if len(tab_ligne[0].strip()) == 0 and len(tab_ligne[1].strip()) == 0 and test_in:
                name_piece = "PIECE BANQUE DU "+str(dte_move)
                journal = 12
                piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                'date':dte_move,
                                                                'journal_id':journal,
                                                                'agence_id': 1,
                                                                'branch_id': 1,
                                                                'is_import': True,
                                                                })

                print("XXXXXXXXXX.........Vals......"+str(value))
                piece_compta.write({'line_ids': value})
                print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                value = []
                value_imo = []
                debit = 0
                credit = 0
                somme_imo = 0
                list_account_rad = []
                test_in = False
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_report_vente_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            code_compte = ""
            nom_compte = ""
            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[1].strip()
                nom_compte = tab_ligne[2].strip()

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account(code_compte, nom_compte)
                if account:
                    list_account_rad.append(code_compte[0])
            dte = False
            partner = False
            if len(code_compte) != 0 and code_compte[0] == "5":
                partner = self.get_partner3("CLIENT ESPECES")
            if len(code_compte) != 0 and code_compte[0] == "4":
                partner = self.get_partner3("CLIENT ESPECES")

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[0].strip()) == 10:
                dte = tab_ligne[0].strip()[6:10]+"-"+tab_ligne[0].strip()[3:5]+"-"+tab_ligne[0].strip()[0:2]
                dte_move = dte
                print("LIGNE....DATE...."+str(dte))

            if tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                debit = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1:
                credit = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))

            if debit != 0 and credit == 0 and account: #debit

                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':partner,
                                   'debit': debit,}))

                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':partner,
                                   'credit': credit,}))
                credit = 0
                test_in = True

            if len(tab_ligne[0].strip()) == 0 and len(tab_ligne[1].strip()) == 0 and test_in:
                name_piece = "PIECE VENTE DU "+str(dte_move)
                journal = 1
                piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                'date':dte_move,
                                                                'journal_id':journal,
                                                                'agence_id': 1,
                                                                'branch_id': 1,
                                                                'is_import': True,
                                                                })

                print("XXXXXXXXXX.........Vals......"+str(value))
                piece_compta.write({'line_ids': value})
                print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                value = []
                value_imo = []
                debit = 0
                credit = 0
                somme_imo = 0
                list_account_rad = []
                test_in = False
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_report_od_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")

            code_compte = ""
            nom_compte = ""
            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[1].strip()
                nom_compte = tab_ligne[2].strip()

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account(code_compte, nom_compte)
                if account:
                    list_account_rad.append(code_compte[0])
            dte = False

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[0].strip()) == 10:
                dte = tab_ligne[0].strip()[6:10]+"-"+tab_ligne[0].strip()[3:5]+"-"+tab_ligne[0].strip()[0:2]
                dte_move = dte
                print("LIGNE....DATE...."+str(dte))

            if tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                debit = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))


            if tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1:
                credit = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))


            if debit != 0 and credit == 0 and account: #debit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':False,
                                   'debit': debit,}))

                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':False,
                                   'credit': credit,}))
                credit = 0
                test_in = True

            if len(tab_ligne[0].strip()) == 0 and len(tab_ligne[1].strip()) == 0 and test_in:
                # name_piece = "PIECE OD DU "+str(dte_move)
                name_piece = "OD-"+tab_ligne[2].strip()
                journal = 3
                piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                'date':dte_move,
                                                                'journal_id':journal,
                                                                'agence_id': 1,
                                                                'branch_id': 1,
                                                                'is_import': True,
                                                                })

                print("XXXXXXXXXX.........Vals......"+str(value))
                piece_compta.write({'line_ids': value})
                print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                value = []
                value_imo = []
                debit = 0
                credit = 0
                somme_imo = 0
                list_account_rad = []
                test_in = False
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_report_salaire_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            code_compte = ""
            nom_compte = ""
            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[1].strip()
                nom_compte = tab_ligne[2].strip()

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account(code_compte, nom_compte)
                if account:
                    list_account_rad.append(code_compte[0])
            dte = False
            partner = False

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[0].strip()) == 10:
                dte = tab_ligne[0].strip()[6:10]+"-"+tab_ligne[0].strip()[3:5]+"-"+tab_ligne[0].strip()[0:2]
                dte_move = dte
                print("LIGNE....DATE...."+str(dte))

            if tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                debit = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1:
                credit = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))

            if debit != 0 and credit == 0 and account: #debit

                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':partner,
                                   'debit': debit,}))

                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[2].strip(),
                                   'partner_id':partner,
                                   'credit': credit,}))
                credit = 0
                test_in = True

            if len(tab_ligne[0].strip()) == 0 and len(tab_ligne[1].strip()) == 0 and test_in:
                name_piece = "PIECE SALAIRE DU "+str(dte_move)
                journal = 11
                piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                'date':dte_move,
                                                                'journal_id':journal,
                                                                'agence_id': 1,
                                                                'branch_id': 1,
                                                                'is_import': True,
                                                                })

                print("XXXXXXXXXX.........Vals......"+str(value))
                piece_compta.write({'line_ids': value})
                print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                value = []
                value_imo = []
                debit = 0
                credit = 0
                somme_imo = 0
                list_account_rad = []
                test_in = False
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def confirm_import_invoice(self):
        invoices = self.env['account.move'].search([('is_import','=',True),('state','=','draft')])
        cpt = 1
        for inv in invoices:
            print ("...........ID......"+str(inv.id)+"........"+inv.name)
            inv.action_post()
            print ("...........cpt......"+str(cpt)+"........"+inv.name)
            cpt +=1
            self.env.cr.commit()
        return {}


    def confirm_import_asset(self):
        assets = self.env['account.asset'].search([('is_import','=',True),('state','=','draft')])
        cpt = 1
        for ass in assets:
            print ("...........ID......"+str(ass.id)+"........"+ass.name)
            ass.validate()
            print ("...........cpt......"+str(cpt)+"........"+ass.name)
            for line in ass.depreciation_move_ids:
                if datetime.strptime(line.date.strftime('%Y-%m-%d'), '%Y-%m-%d') <= datetime.strptime('2022-02-28', '%Y-%m-%d') :
                    line.action_post()
                    print ("...........LINE ASSET MOVE......"+str(cpt)+"........"+line.name)
            cpt +=1
            self.env.cr.commit()
        return {}


    def update_asset_original_value(self):
        assets = self.env['account.asset'].search([])
        somme = 0
        for ass in assets:
            moves = self.env['account.move'].search([('asset_id','=',ass.id)], limit = 1)
            for mv in moves:
                somme = mv.asset_remaining_value + mv.asset_depreciated_value
            ass.write({'original_value':somme})
            somme = 0
            self.env.cr.commit()
        return {}

    def get_job(self,name_job):
        if len(name_job) == 0:
            return False
        name_job = name_job.upper()
        job = self.env['hr.job'].search([('name','=',name_job)])
        for j in job:
            return j.id
        job = self.env['hr.job'].create({'name':name_job})
        return job.id

    def get_res_bank(self,code):
        bks = self.env['res.bank'].search([('bic','=',code)])
        for bk in bks:
            return bk.id
        return False

    def get_res_bank_agence(self,code):
        bks = self.env['res.bank.agency'].search([('bic','=',code)])
        for bk in bks:
            return bk.id
        return False

    def get_compte_bank(self,emp, num_compte):
        num_compte = num_compte.strip().split(' ')
        if len(num_compte) == 4:
            test_exit = self.env['res.partner.bank'].search([('acc_number','=',num_compte[2]+' '+num_compte[3])])
            if len(test_exit) != 0:
                return False
            num_cpt = self.env['res.partner.bank'].create({'acc_number': num_compte[2]+' '+num_compte[3],
                                                           'partner_id': emp.address_home_id.id,
                                                           'bank_id': self.get_res_bank(num_compte[0]),
                                                           'res_bank_agency_id': self.get_res_bank_agence(num_compte[1])})
            return num_cpt.id
        else:
            return False

    def get_conjoint(self, conjoint):
        cojtns = self.env['hr.employee.conjoints'].create({'name':conjoint})
        return cojtns.id

    def get_diplome(self,emp, name):
        name = name.upper()
        diplome = self.env['hr.resume.line'].search([('name','=',name)])
        for dip in diplome:
            return dip.id
        diplome_create = self.env['hr.resume.line'].create({'name':name,
                                                            'line_type_id':2,
                                                            'display_type':'classic',
                                                            'employee_id':emp.id,
                                                            'date_start':date.today()})
        return diplome_create.id


    def get_gestionaire(self, name):
        gest = self.env['hr.employee'].search([('name','=',name)])
        for g in gest:
            return g.id
        return False



    def generate_employee_file(self, file_name):
        cpt = 1
        file_data_csv = get_open_file_module("data", file_name)
        wage = 0
        prime_assuidite = 0
        logement = 0
        transport = 0
        dte_emboche = "2020-10-01"
        for line in file_data_csv:
            tab_ligne = str(line).split(";")

            emp = False
            emp_exist = self.env['hr.employee'].search([('active','=', True)])
            name = tab_ligne[0].strip()
            cnps = tab_ligne[18].strip().replace('-','')
            matricule = tab_ligne[19].strip()
            for ep in emp_exist:
                if ep.name.upper().strip() == name.upper() or ep.x_ref_cnps == cnps:
                    emp = ep
                    break

            partner_emp = False
            if not emp:
                # partner_emp = self.env['res.partner'].create({'name':  name,
                #                                               'type': 'contact',
                #                                               'country_id': self.env.user.company_id.country_id.id,
                #                                               'city': 'Garoua',
                #                                               'company_type': 'person'})
                t = True
            gender = "" #tab_ligne[3].strip()
            payment_method = False
            # if tab_ligne[5].strip() == "virement" or tab_ligne[5].strip() == "Virement":
            #     payment_method = self.env.ref('myrapayroll.hr_payment_method_2').id
            # if tab_ligne[5].strip() == "ESPECES" or tab_ligne[5].strip() == "Espèce":
            #     payment_method = self.env.ref('myrapayroll.hr_payment_method_1').id
            # if tab_ligne[5].strip() == "CHECK":
            #     payment_method = self.env.ref('myrapayroll.hr_payment_method_3').id

            # if len(tab_ligne[6].strip()) != 0:
            #     wage = float(tab_ligne[6].strip().replace(',', '.').replace(' ',''))
            # if len(tab_ligne[7].strip()) != 0:
            #     prime_assuidite = float(tab_ligne[7].strip().replace(',', '.').replace(' ',''))
            # if len(tab_ligne[8].strip()) != 0:
            #     logement = float(tab_ligne[8].strip().replace(',', '.').replace(' ',''))
            # if len(tab_ligne[9].strip()) != 0:
            #     transport = float(tab_ligne[9].strip().replace(',', '.').replace(' ',''))
            #
            # if len(tab_ligne[10].strip()) == 10:
            #     dte_emboche = tab_ligne[10].strip()[6:10]+"-"+tab_ligne[10].strip()[3:5]+"-"+tab_ligne[10].strip()[0:2]
            if not emp:
                # emp = self.env['hr.employee'].create({'name': str(name),
                #                                       'resource_calendar_id': self.env.ref(
                #                                        'resource.resource_calendar_std').id,
                #                                       'x_city': "Garoua",
                #                                       'address_home_id': partner_emp.id,
                #                                       'country_id': self.env.user.company_id.country_id.id,
                #                                       'x_ref_cnps': tab_ligne[4].strip(),
                #                                       'payment_mode': payment_method,
                #                                       'grh_group_id': self.env.ref('myrapayroll.group_visibly_cadre').id,
                #                                       'work_location': "Garoua",
                #                                       'address_id': self.env.user.company_id.id,
                #                                       'gender':gender ,
                #                                       'parent_id': self.env.ref('hr.employee_admin').id,
                #                                       })
                # _logger.info("..EMPLOYEE .....CREATE........" + emp.name)
                _logger.info("..EMPLOYEE .....NOT EXIST........" + name)
            else:
                emp.write({'state':'open'})
                if gender == "male":
                    nb_day_leave = 1.5
                else:
                    nb_day_leave = 2
                region = ""
                department = ""
                arrondissement = ""
                if len(tab_ligne[9]) != 0:
                    region = tab_ligne[9].strip().upper()
                if len(tab_ligne[10]) != 0:
                    department = tab_ligne[10].strip().upper()
                if len(tab_ligne[11]) != 0:
                    arrondissement = tab_ligne[11].strip().upper()
                dte_issue = False
                if len(tab_ligne[13].strip()) == 10:
                    dte_issue = tab_ligne[13].strip()[6:10] + "-" + tab_ligne[13].strip()[3:5] + "-" + tab_ligne[13].strip()[0:2]
                place_issue = ""
                if len(tab_ligne[14]) != 0:
                    place_issue = tab_ligne[14].strip().upper()
                children = 0
                if len(tab_ligne[28].strip()) != 0 and tab_ligne[28].strip() != '' :
                    children = int(tab_ligne[28].strip().upper())

                nb_conjoints = 0
                if len(tab_ligne[29].strip()) != 0 and tab_ligne[29].strip() != '' :
                    nb_conjoints = int(tab_ligne[29].strip().upper())

                date_birthday = False
                if len(tab_ligne[15].strip()) == 10:
                    date_birthday = tab_ligne[15].strip()[6:10] + "-" + tab_ligne[15].strip()[3:5] + "-" + tab_ligne[
                                                                                                           15].strip()[
                                                                                                       0:2]
                place_birth = ""
                if len(tab_ligne[24]) != 0:
                    place_birth = tab_ligne[24].strip().upper()
                districk_birth = ""
                if len(tab_ligne[22]) != 0:
                    districk_birth = tab_ligne[22].strip().upper()
                department_birth = ""
                if len(tab_ligne[21]) != 0:
                    department_birth = tab_ligne[21].strip().upper()
                diplome = ""
                if len(tab_ligne[32]) != 0 and tab_ligne[32].strip() != "0":
                    diplome = tab_ligne[32].strip().upper()
                conjoint = ""
                if len(tab_ligne[36]) != 0 and tab_ligne[36].strip() != "0":
                    conjoint = tab_ligne[36].strip().upper()

                emp.write({'work_phone':tab_ligne[1].strip(),
                           'mobile_phone':tab_ligne[2].strip(),
                           'mobile_phone':tab_ligne[2].strip(),
                           'x_phone_personnel':tab_ligne[3].strip(),
                           'country_of_birth':self.env.ref('base.cm').id,
                           'x_region_birthday':region,
                           'x_department_birthday':department,
                           'x_arrondissement_birthday':arrondissement,
                           'identification_id': tab_ligne[12].strip(),
                           'x_date_of_issue':dte_issue,
                           'x_place_of_issue':place_issue,
                           'birthday': date_birthday,
                           'place_of_birth': place_birth,
                           'job_id': self.get_job(tab_ligne[16].strip()),
                           'parent_id': self.get_gestionaire(tab_ligne[17].strip()),
                           'bank_account_id': self.get_compte_bank(emp,tab_ligne[20].strip()),
                           'x_districk_birthday': districk_birth,
                           'x_department_birthday': department_birth,
                           'x_mother_name': tab_ligne[26].strip(),
                           'x_father_name': tab_ligne[27].strip(),
                           'children':children,
                           'x_conjoints_number':nb_conjoints,
                           'resume_line_ids': [(4, self.get_diplome(emp, diplome))],
                           'emergency_contact': tab_ligne[35].strip(),
                           'x_conjoints_ids': [(4, self.get_conjoint(conjoint))]
                           })

                if len(matricule) != 0:
                    emp.write({'registration_number':matricule,'x_matricule':matricule})

                # contract = self.env['hr.contract'].search([('employee_id','=',emp.id)])
                # for ct in contract:
                #     ct.write({'date_start':dte_emboche,
                #               })

                _logger.info("..EMPLOYEE .....UPDATE........" + emp.name)


            struct = False
            base_wage = 0
            struct = self.env.ref("l10n_cmr_hr_payroll.cmr_structure_employe_cadre")
            date_contrat = dte_emboche
            # contrat = self.env['hr.contract'].create({'name': 'Contrat ' + str(name),
            #                                           'employee_id': emp.id,
            #                                           'contract_group_id': self.env.ref('myrapayroll.group_visibly_cadre').id,
            #                                           'structure_type_id': struct.type_id.id,
            #                                           'struct_id': struct.id,
            #                                           'date_start': date_contrat,
            #                                           'resource_calendar_id': self.env.ref('resource.resource_calendar_std').id,
            #                                           'wage': wage,
            #                                           'state': 'open',
            #                                           })
            #
            # contrat.write(
            #     {'x_contract_line_ids': [(0, 0, {'name': self.env.ref('myrapayroll.hr_contract_advantage_transp').id,
            #                                      'type': 'financier',
            #                                      'amount_rate': 0,
            #                                      'amount': transport,
            #                                      'state': 'enabled',
            #                                      'hr_salary_template_id': self.env.ref(
            #                                          'myrapayroll.hr_rule_ind_transport').id})]})
            #
            # contrat.write(
            #     {'x_contract_line_ids': [(0, 0, {'name': self.env.ref('myrapayroll.hr_contract_advantage_logemt').id,
            #                                      'type': 'financier',
            #                                      'amount_rate': 0,
            #                                      'amount': logement,
            #                                      'state': 'enabled',
            #                                      'hr_salary_template_id': self.env.ref(
            #                                          'myrapayroll.hr_rule_ind_logement').id}
            #                               )]})
            # contrat.write(
            #     {'x_contract_line_ids': [(0, 0, {'name': self.env.ref('myrapayroll.hr_contract_advantage_assiduite').id,
            #                                      'type': 'financier',
            #                                      'amount_rate': 0,
            #                                      'amount': prime_assuidite,
            #                                      'state': 'enabled',
            #                                      'hr_salary_template_id': self.env.ref('myrapayroll.hr_rule_prime_assiduite').id}
            #                               )]})

            # emp.write({'state': 'validated'})
            print("COMPTEUR............" + str(cpt))
            cpt = cpt + 1


        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def get_job(self, name):
        if len(name) == 0:
            return False
        job = self.env['hr.job'].search([('name','=',name.upper())])
        for j in job:
            return j.id
        job = self.env['hr.job'].create({'name':name.upper(),'description': name})
        return job.id


    def update_employee_file(self, file_name):
        cpt = 1
        file_data_csv = get_open_file_module("data", file_name)
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            emp = False
            nb_day_leave = 0
            emp_exist = self.env['hr.employee'].search([])
            matricule = tab_ligne[0].strip()
            name = tab_ligne[2].strip()
            fonction_name = tab_ligne[6].strip()
            cnps = tab_ligne[7].strip()
            gender = tab_ligne[4].strip()
            for ep in emp_exist:
                if ep.name.upper() == name.upper():
                    emp = ep
                    break
            if len(tab_ligne[1].strip()) == 10:
                dte_emboche = tab_ligne[1].strip()[6:10]+"-"+tab_ligne[1].strip()[3:5]+"-"+tab_ligne[1].strip()[0:2]
            if emp:
                if gender == "male":
                    nb_day_leave = 1.5
                else:
                    nb_day_leave = 2
                emp.write({'gender':gender ,
                           'x_ref_cnps': cnps,
                           'registration_number': matricule,
                           'number_leave_days_fixed':nb_day_leave,
                            'x_matricule': matricule,
                            'job_id':self.get_job(fonction_name)
                           })
                contract = self.env['hr.contract'].search([('employee_id','=',emp.id)])
                for ct in contract:
                    ct.write({'date_start':dte_emboche,
                              })
                print("HHHHHHH........."+str(emp.name))
        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def update_employee(self):

        emplyees = self.env['hr.employee'].search([])
        for emp in emplyees:
            chn = emp.name.split(";")
            if len(chn) >= 2:
                name = chn[0]+" "+chn[1]
                emp.write({'name':name})
                print("NAME................"+str(name))

        self.env.cr.commit()
        return {}

    def update_contract_line(self):
        c_lines = self.env['hr.contract.line'].search([])
        for c_l in c_lines:
            if c_l.hr_salary_template_id.id == self.env.ref('myrapayroll.hr_rule_prime_assiduite').id:
                c_l.write({'name':15,'amount_rate':5})
            if c_l.hr_salary_template_id.id == self.env.ref('myrapayroll.hr_rule_ind_logement').id:
                c_l.write({'name':2,'amount_rate':25})
            if c_l.hr_salary_template_id.id == self.env.ref('myrapayroll.hr_rule_ind_transport').id:
                c_l.write({'name':1,'amount_rate':5})

            print("XXXXXX..."+str(c_l.id))

        self.env.cr.commit()
        return {}


    def delete_create_move_vente(self):
        moves = self.env['account.move'].search([('journal_id','=',1),('date','<=','2021-12-31')])
        print("LEN.............."+str(moves))
        test_debit = False
        test_credit = False
        for mv in moves:
            for m_line in mv.line_ids:
                if m_line.account_id.code[0:2] == "58" and m_line.debit != 0:
                    print("CODE......DEBIT..."+str(m_line.account_id.code[0:2]))
                    test_debit = True

                if m_line.account_id.code[0:2] == "57" and m_line.credit != 0:
                    print("CODE....CREDIT....."+str(m_line.account_id.code[0:2]))
                    test_credit = True

            if test_credit and test_debit:
                mv_copie = mv.copy({'journal_id': 12,'is_import': True,'date':mv.date,'state':'draft'})
                mv.write({'to_delete':True})
                print("TO DELETE........."+str(mv.name))
                print("CODE........."+str(m_line.account_id.code[0:2]))

                # mv.unlink()
                test_credit = False
                test_debit = False

        self.env.cr.commit()
        return {}

    def delete_move_banque(self):
        moves = self.env['account.move'].search([('journal_id','=',12),('date','>=','2021-01-04'),('date','<=','2021-12-31')])
        for mv in moves:
            mv.write({'to_delete':True})
            print("TO DELETE........."+str(mv.name))
            self.env.cr.commit()
        return {}

    def confirm_import_move_to_delete(self):
        moves = self.env['account.move'].search([('to_delete','=',True)])
        cpt = 1
        for mv in moves:
            print ("...........DELETE......"+str(cpt)+"........"+mv.name)
            mv.unlink()
            cpt +=1
            self.env.cr.commit()
        return {}


    def update_partner_nam(self):
        moves = self.env['account.move'].search([]) #('journal_id','=',12)
        print("LEN.............."+str(moves))
        for mv in moves:
            for m_line in mv.line_ids:
                if not m_line.partner_id:
                    if "F'seur" in m_line.name and m_line.account_id.code[0:4] == "4000":
                        p = self.get_partner3(m_line.name.replace("F'seur","").strip())
                        m_line.write({'partner_id':p})
                        print("DDD........"+str(mv.name))
                        print("DDD........"+str(m_line.partner_id.name))
        self.env.cr.commit()
        return {}



    def update_move_line_to_delete(self, file_name):
        cpt = 1
        file_data_csv = get_open_file_module("data", file_name)
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            ref = tab_ligne[3].strip()
            moves = self.env['account.move'].search([('name','=',ref)])
            for mv in moves:
                mv.write({'to_delete': True})
                print("TO DELETE........." + str(mv.name))
                print("CPT............"+str(cpt))
                cpt += 1
        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_report_vente_data(self,name_file):
        file_data_csv = get_open_file_module("data", name_file)
        cpt = 1
        value = []
        value_imo = []
        debit = 0
        credit = 0
        somme_imo = 0
        list_account_rad = []
        test_in = False
        dte_move = date.today()
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            code_compte = ""
            nom_compte = ""
            if len(tab_ligne[1].strip()) != 0:
                code_compte = tab_ligne[0].strip()
                code_compte = code_compte[0:8]

            account = False
            if len(code_compte) != 0:
                account = self.get_account_account_2(code_compte)

            dte = False
            partner = False
            if len(code_compte) != 0 and code_compte[0] == "5":
                partner = self.get_partner3("CLIENT ESPECES")
            if len(code_compte) != 0 and code_compte[0] == "4":
                partner = self.get_partner3("CLIENT ESPECES")

            print("LIGNE........"+str(tab_ligne[2].strip()))
            if len(tab_ligne[1].strip()) == 10:
                # dte = tab_ligne[1].strip()[6:10]+"-"+tab_ligne[1].strip()[3:5]+"-"+tab_ligne[1].strip()[0:2]
                dte_move = tab_ligne[1].strip()
                print("LIGNE....DATE...."+str(tab_ligne[1].strip()))

            if tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) > 1:
                debit = float(tab_ligne[7].strip().replace(',', '.').replace(' ',''))

            if tab_ligne[8].strip() != "-" and len(tab_ligne[8].strip()) > 1:
                credit = float(tab_ligne[8].strip().replace(',', '.').replace(' ',''))

            if debit != 0 and credit == 0 and account: #debit

                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[6].strip(),
                                   'partner_id':partner,
                                   'debit': debit,}))

                debit = 0
                test_in = True

            if debit == 0 and credit != 0 and account: #Credit
                value.append((0,0,{'account_id': account,
                                   'name':tab_ligne[6].strip(),
                                   'partner_id':partner,
                                   'credit': credit,}))
                credit = 0
                test_in = True

            if len(tab_ligne[0].strip()) == 0 and len(tab_ligne[1].strip()) == 0 and test_in:
                name_piece = "PIECE VENTE DU "+str(dte_move)
                journal = 1
                piece_compta = self.env['account.move'].create({'ref':name_piece,
                                                                'date':dte_move,
                                                                'journal_id':journal,
                                                                'agence_id': 1,
                                                                'branch_id': 1,
                                                                'is_import': True,
                                                                })

                print("XXXXXXXXXX.........Vals......"+str(value))
                piece_compta.write({'line_ids': value})
                print("Piece "+str(name_piece)+"......crée...."+str(cpt))
                value = []
                value_imo = []
                debit = 0
                credit = 0
                somme_imo = 0
                list_account_rad = []
                test_in = False
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}








