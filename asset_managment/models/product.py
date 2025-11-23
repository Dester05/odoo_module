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
    with open(modules.get_module_resource('asset_managment', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('asset_managment', directory, file_path_name),'r',encoding="utf8")



class productTemplate(models.Model):
    """
    Product Product
    """
    _inherit = "product.template"

    @api.model
    def create(self, vals):

        if self.env.ref("base.group_erp_manager").id not in self.env.user.groups_id.ids:
                raise UserError(_("Désolé, vous n'avez pas le droit de créer un article, veuillez contacter votre hierachie ou les responsables économats !"))

        p = self.env['product.template'].search([('name', '=', vals.get('name'))])
        if p:
            raise Warning(_("Le produit " + str(p.name) + " existe déjà !"))

        res = super(productTemplate, self).create(vals)

        self.update_default_code_product()
        return res

    def _default_uom_inventory(self):
        return self.env.ref('uom.product_uom_unit').id


    default_code = fields.Char(string=("Référence Interne"), index=True, )
    uom_inventory_id = fields.Many2one("uom.uom", string=_("Unité d'inventaire"), default=_default_uom_inventory)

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

    
    # @api.depends("categ_id.x_code","name","categ_id")
    def update_default_code_product(self):
        # for record in self:
        nb = 1
        if self.id:
            nb = self.id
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

    def update_default_code_product_all(self):
        # for record in self:
        products = self.env['product.template'].search([])
        for prod in products:
            nb = 1
            if prod.id:
                nb = prod.id
            cod = ""
            if len(str(nb)) == 1:
                if prod.categ_id.x_code == False:
                    cod = ""+"00"+str(nb)
                else:
                    cod = prod.categ_id.x_code+"00"+str(nb)
            else:
                if len(str(nb)) == 2:
                    if prod.categ_id.x_code == False:
                        cod = ""+"0"+str(nb)
                    else:
                        cod = prod.categ_id.x_code+"0"+str(nb)
                else:
                    if prod.categ_id.x_code == False:
                        cod = ""+str(nb)
                    else:
                        cod = prod.categ_id.x_code+str(nb)
            prod.default_code = cod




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


    def get_product_reference(self):
        self.update_default_code_product()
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

    def get_account_account(self, code, name):
        print("CODE........................." + str(code))
        account_exist = self.env['account.account'].search([('code', '=', code), ])
        for acc in account_exist:
            if name and len(name) != 0:
                acc.write({'name': name})
            self.env.cr.commit()
            return acc.id
        return False

    def get_account_account2(self, code, name):
        print("CODE........................." + str(code))
        account_exist = self.env['account.account'].search([('code', '=', code), ])
        for acc in account_exist:
            acc.write({'name': name})
            self.env.cr.commit()
            return acc.id

        cod = code[0:8] + "%"
        account_exist = self.env['account.account'].search([('code', '=like', cod), ])
        for acc in account_exist:
            acc.write({'code': code, 'name': name})
            self.env.cr.commit()
            return acc.id

        cod = code[0:7] + "%"
        account_exist = self.env['account.account'].search([('code', '=like', cod), ])
        for acc in account_exist:
            acc.write({'code': code, 'name': name})
            self.env.cr.commit()
            return acc.id

        cod = code[0:6] + "%"
        account_exist = self.env['account.account'].search([('code', '=like', cod), ])
        for acc in account_exist:
            acc.write({'code': code, 'name': name})
            self.env.cr.commit()
            return acc.id

        cod = code[0:5] + "%"
        account_exist = self.env['account.account'].search([('code', '=like', cod), ])
        for acc in account_exist:
            acc.write({'code': code, 'name': name})
            return acc.id

        s_cod = code[0:4] + "%"
        account_new = self.env['account.account'].search([('code', '=like', s_cod), ])
        for acc_new in account_new:
            r = acc_new.copy({'name': name, 'code': code})
            self.env.cr.commit()
            return r.id

        s_cod = code[0:3] + "%"
        account_new = self.env['account.account'].search([('code', '=like', s_cod), ])
        for acc_new in account_new:
            r = acc_new.copy({'name': name, 'code': code})
            return r.id

        s_cod = code[0:2] + "%"
        account_new = self.env['account.account'].search([('code', '=like', s_cod), ])
        for acc_new in account_new:
            r = acc_new.copy({'name': name, 'code': code})
            self.env.cr.commit()
            return r.id
        return False


    def loading_account_account(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            code = tab_ligne[1].strip()
            nom = tab_ligne[4].strip()
            type = tab_ligne[0].strip()
            if type == "Détail":
                acc = self.get_account_account(code,nom)
                print("ACC............"+str(acc))
                print("CPT............"+str(cpt))
                cpt = cpt + 1
                self.env.cr.commit()
        file_data_csv.close()
        self.env.cr.commit()


    def update_account_account_len(self):
        acc = self.env['account.account'].search([])
        cpt = 1
        for ac in acc:
            code = ac.code
            if len(code) == 6:
                code = code+"0000000"
                ac.write({'code':code})
                self.env.cr.commit()
                print("CPT.............."+str(cpt))
                cpt += 1

    def update_prorata_date(self):
        assets = self.env['account.asset'].search([])
        for asset_asset in assets:
            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if asset_asset.acquisition_date:
                day = str(asset_asset.acquisition_date.day)
                month = str(asset_asset.acquisition_date.month)
                year = str(asset_asset.acquisition_date.year)
                if len(day) == 1:
                    day = "0" + day
                if len(month) == 1:
                    month = "0" + month
                if len(year) == 2:
                    year = "20" + year

                dte_start_prorata = year + "-" + month + "-01"
                asset_asset._onchange_account_asset_id()
                asset_asset._onchange_prorata()
                asset_asset._compute_value()
                asset_asset.write({'prorata_date': dte_start_prorata})
                asset_asset.compute_depreciation_board()
                asset_asset.generate_move_line_acquisition_import()
                self.env.cr.commit()
                print("asset_asset......"+str(asset_asset.name))


    def loading_compte_analytic(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:

            tab_ligne = str(line).split(";")
            type = tab_ligne[0].strip()
            code = tab_ligne[1].strip()
            name = tab_ligne[3].strip()
            cpte_anal = self.env['account.analytic.account'].search(['|', ('name','=',name),('code','=',code)])
            if len(code) > 3 or type == 'Détail':
                if len(cpte_anal) == 0:
                    c = self.env['account.analytic.account'].create({'name':name,
                                                                     'code':code})
                print("Comote anal..........."+str(cpt))
                cpt = cpt + 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_asset_update_sector_antenna(self, file_name, id_secteur, id_antenne=0):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            secteur = self.env['asset.place.sector'].browse(id_secteur)
            tab_ligne = str(line).split(";")
            if len(tab_ligne) != 0:
                name_asset_list = tab_ligne[0].strip()
                name_asset_list = name_asset_list.split("#")
                name_asset = name_asset_list[0]
                # print(tab_ligne)
                dte_start = ""
                if len(tab_ligne) >= 2 and len(tab_ligne[1].strip()) >= 6:
                    dd = tab_ligne[1].strip().split("/")
                    day = dd[0]
                    month = dd[1]
                    year = dd[2]
                    if len(day) == 1:
                        day = "0" + day
                    if len(month) == 1:
                        month = "0" + month
                    if len(year) == 2:
                        year = "20" + year

                    dte_start = year + "-" + month + "-" + day

                pat_name = name_asset + " du " + dte_start
                patrimoine = self.env['asset.managment'].search([('name', '=', pat_name)])

                antenne = False
                pat_name_l = pat_name.split(' ')
                antennes = self.env['asset.place.antenna'].search([('name','in',pat_name_l)])
                if antennes:
                    for ant in antennes:
                        antenne = ant

                print("........Id...antenne....")
                print(id_antenne)

                if id_antenne  != 0:
                    antenne = self.env['asset.place.antenna'].browse(id_antenne)

                print("...........antenne....")
                print(antenne)
                for p in patrimoine:
                    p.write({'sector_id': secteur.id,
                             'delegation_id': secteur.delegation_id.id,
                             'direction_id': secteur.delegation_id.direction_id.id,
                             'city': secteur.name,
                             'country_id':self.env.ref("base.cm").id,
                             })
                    if antenne:
                        p.write({'antenna_id': antenne.id,
                                 'place_now':antenne.name})
                    asset = self.env['account.asset'].search([('name', '=', name_asset),
                                                              ('asset_managment_id', '=', p.id),

                                                              ])
                    for ss in asset:
                        ss.write({'sector_id': secteur.id,
                                'delegation_id': secteur.delegation_id.id,
                                'direction_id': secteur.delegation_id.direction_id.id,
                                  })
                        if antenne:
                            ss.write({'antenna_id': antenne.id})

                    asset_run = self.env['asset.running'].search([('name', '=', pat_name),
                                                              ('asset_id', '=', p.id),
                                                              ])

                    for run in asset_run:
                        run.write({'sector_id': secteur.id,
                                'delegation_id': secteur.delegation_id.id,
                                'direction_id': secteur.delegation_id.direction_id.id,
                                  })
                        if antenne:
                            run.write({'antenna_id': antenne.id})

                    p.geo_localize()

                    print("Patrimoine..........."+str(cpt))
                    cpt = cpt + 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_asset_update_vo_new_vo(self, file_name, id_famille_parent, code_account_asert, code_account_depre,
                                code_account_expense, is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            name_asset_list = tab_ligne[0].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]

            old_amount = 0
            new_amount = 0
            amount = 0
            taux = 0

            old_original_value = 0
            new_original_value = 0
            amort_anterieur_value = 0
            new_amort_anterieur_value = 0
            duree_restante = 0
            amort_value_exo = 0

            if len(tab_ligne) >= 7 and tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) >= 1:
                new_amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ', ''))
                new_original_value = float(tab_ligne[3].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 7 and tab_ligne[2].strip() != "-" and len(tab_ligne[2].strip()) >= 1:
                old_amount = float(tab_ligne[2].strip().replace(',', '.').replace(' ', ''))
                old_original_value = float(tab_ligne[2].strip().replace(',', '.').replace(' ', ''))

            print("tab_ligne[7].strip().............."+str(tab_ligne[7].strip()))
            if len(tab_ligne) >= 7 and tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) >= 1:
                taux = float(tab_ligne[7].strip().replace(',', '.').replace(' ', '').replace('%', '').strip())
                print("taux....."+str(taux))
                if taux != 0:
                    taux = int(100 / taux)


            if new_amount != 0:
                amount = new_amount
            else:
                if old_amount != 0:
                    amount = old_amount

            if len(tab_ligne) >= 8 and tab_ligne[8].strip() != "-" and len(tab_ligne[8].strip()) >= 1:
                duree_restante = float(tab_ligne[8].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 9 and tab_ligne[9].strip() != "-" and len(tab_ligne[9].strip()) >= 1:
                amort_anterieur_value = float(tab_ligne[9].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 10 and tab_ligne[10].strip() != "-" and len(tab_ligne[10].strip()) >= 1:
                new_amort_anterieur_value = float(tab_ligne[10].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 11 and tab_ligne[11].strip() != "-" and len(tab_ligne[11].strip()) >= 1:
                amort_value_exo = float(tab_ligne[11].strip().replace(',', '.').replace(' ', ''))


            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[1].strip()) >= 6:
                dd = tab_ligne[1].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0" + day
                if len(month) == 1:
                    month = "0" + month
                if len(year) == 2:
                    year = "20" + year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            print("Pat.......DTE........." + str(dte_start))
            print("Pat.......DTE.....AMOUNT...." + str(amount))
            if dte_start:
                pat_name = name_asset + " du " + dte_start
                patrimoine = self.env['asset.managment'].search([('name', '=', pat_name)])
                for p in patrimoine:
                    p.write({'original_value': old_amount,
                             'new_original_value': new_amount,
                             'old_original_value': old_original_value,
                             'amort_anterieur_value': amort_anterieur_value,
                             'new_amort_anterieur_value': new_amort_anterieur_value,
                             'duree_restante': duree_restante,
                             'amort_value_exo': amort_value_exo,
                             })
                    asset = self.env['account.asset'].search([('name','=',name_asset),
                                                              ('asset_managment_id','=',p.id),
                                                              ('original_value','=',amount),

                                                              ])
                    for ss in asset:
                        ss.write({'method_number':taux,
                                  'old_original_value': old_original_value,
                                  'new_original_value': new_original_value,
                                  'amort_anterieur_value': amort_anterieur_value,
                                  'new_amort_anterieur_value': new_amort_anterieur_value,
                                  'duree_restante': duree_restante,
                                  'amort_value_exo': amort_value_exo,
                                  'acquisition_date': dte_start,
                                  })
                        ss._compute_value()
                        # print('asset...................'+str(ss.name))
                        # ss.write(
                        #     {'prorata_date': dte_start_prorata, 'first_depreciation_date': first_dte_start})
                        ss.compute_depreciation_board()
                        self.env.cr.commit()

                        print("Pat Name................"+str(p.name))
                        print("Asset Name................"+str(name_asset))

                print ("CPT.................." + str(cpt) + ".........." + str(taux))
                cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_assert_data(self, file_name,id_famille_parent,code_account_asert,code_account_depre,code_account_expense,is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            old_amount = 0
            new_amount = 0
            amount = 0
            name_asset_list = tab_ligne[0].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]
            taux = 0

            if len(tab_ligne) >= 7 and tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))
                new_amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 7 and tab_ligne[2].strip() != "-" and len(tab_ligne[2].strip()) > 1 and amount == 0:
                amount = float(tab_ligne[2].strip().replace(',', '.').replace(' ',''))


            if len(tab_ligne) >= 7 and tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) >= 1:
                taux = float(tab_ligne[7].strip().replace(',', '.').replace(' ','').replace('%','').strip())
                if taux != 0:
                    taux = int(100/taux)

            # number = 0
            # if tab_ligne[5].strip() != '-' and len(tab_ligne[5].strip()) > 1:
            #     nb = tab_ligne[5].strip()
            #     nb = nb[0:len(nb)-3]
            #     number = int(nb.strip().replace(',', '.').replace(' ', ''))

            # dte = False
            # if len(tab_ligne[1].strip()) == 10:
            #     dte = tab_ligne[1].strip()[6:10]+"-"+tab_ligne[1].strip()[3:5]+"-"+tab_ligne[1].strip()[0:2]

            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[1].strip()) >= 6:
                dd = tab_ligne[1].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0"+day
                if len(month) == 1:
                    month = "0"+month
                if len(year) == 2:
                    year = "20"+year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            # if not dte_start:
            #     dte_start = dte


            # observation = tab_ligne[3].strip()
            piece_number = "" #tab_ligne[10].strip()
            partner = False

            asset_categ_parent = self.env['asset.managment.category'].browse(id_famille_parent)
            # asset_categ = self.env['asset.managment.category'].browse(id_famille)


            assert_account = self.get_account_account(code_account_asert, asset_categ_parent.name)
            depreciation_account = self.get_account_account(code_account_depre, asset_categ_parent.name)
            depreciation_expense_account = self.get_account_account(code_account_expense, asset_categ_parent.name)
            print(".........AMOUNT..."+str(amount))
            print(".........DTE..."+str(dte_start))
            print(".........DTE.PRORATA.."+str(dte_start_prorata))
            print(".........assert_account..."+str(assert_account))

            # code_asset_parent = ""
            if len(name_asset_list) == 2:
                code_asset_parent = name_asset_list[1]
            if len(code_asset_parent) == 0:
                code_asset_parent = code_account_asert

            print("code account asset........................."+str(code_asset_parent))
            assert_account_parent = self.get_account_account(code_asset_parent, asset_categ_parent.name)
            if not dte_start and len(name_asset) > 2 and len(tab_ligne[2].strip()) == 0 and len(tab_ligne[3].strip()) == 0:
                asset_categ_exits = self.env['asset.managment.category'].search([('name','=',name_asset),
                                                                                 ('parent_id','=',id_famille_parent)])
                if asset_categ_exits:
                    for ast in asset_categ_exits:
                        asset_categ = ast
                else:
                    asset_categ = self.env['asset.managment.category'].create({'name': name_asset,
                                                                           'parent_id': id_famille_parent,
                                                                           'method': 'linear',
                                                                           'method_number': 4,
                                                                           'method_period': "12",
                                                                           'account_asset_id':assert_account_parent,
                                                                           'account_depreciation_id':depreciation_account,
                                                                           'account_depreciation_expense_id':depreciation_expense_account,
                                                                           'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                           })
            asset_categ.set_compute_child_all()
            ref = "" # "IMMO"+tab_ligne[0].strip()[0:3]+self.env["ir.sequence"].next_by_code("assert.assert.number")
            if amount != 0 and dte_start:
                print(".........ASSET..CATEG....RUNING." + str(asset_categ.name)+"..ID..."+ str(asset_categ.id))
                print(".........INAT..." + str(amount))
                # asset_categ = self.env['asset.managment.category'].browse(id_famille)
                pat_name = name_asset +" du "+ dte_start
                patrimoine = self.env['asset.managment'].search([('name','=',pat_name)])
                print("PAT.........."+str(patrimoine))
                if not asset_categ:
                    asset_categ = asset_categ_parent
                if not patrimoine or len(patrimoine) == 0:
                    prod = False
                    prod_exist = prod_temp = self.env['product.template'].search([('name','=',name_asset)])
                    if not prod_exist:

                        prod_temp = self.env['product.template'].create({'name': name_asset,
                                                                         'sale_ok': True,
                                                                         'purchase_ok': True,
                                                                         'type': 'product',
                                                                         'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'categ_id': asset_categ.categ_id.id,
                                                                         'default_code': tab_ligne[0].strip()[0:8],
                                                                         'list_price': 0,
                                                                         'property_account_expense_id':asset_categ.account_asset_id.id,
                                                                         })
                        product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_temp.id)])
                        for pp in product_product:
                            prod = pp
                    else:
                        for pp in prod_exist:
                            prod = pp
                    patrimoine = self.env['asset.managment'].create({'product_id': prod.id,
                                                                     'name': pat_name,
                                                                     'status': 'good',
                                                                     'type': prod.type,
                                                                     'category_id': asset_categ.id,
                                                                     'original_value': amount,
                                                                     'new_original_value': new_amount,
                                                                     'acquisition_date':dte_start,
                                                                     'commissioning_date':dte_start,
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     })
                    if is_encours:
                        patrimoine.write({'is_account_asset':True})
                        asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                         'asset_id': patrimoine.id,
                                                                         'state': 'draft',
                                                                         'date_open':dte_start,
                                                                         'original_value': old_amount,
                                                                         'new_original_value': amount,
                                                                         'category_id': asset_categ.id,
                                                                         'is_import':True,
                                                                         })
                        asset_runing.generate_move_line_acquisition()
                    print("PAT.........." + str(patrimoine))
                    if not is_encours:
                        asset_asset = self.env['account.asset'].create({'name': name_asset,
                                 'asset_type': 'purchase',
                                 'asset_managment_id':patrimoine.id,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                 'asset_type': 'purchase',
                                 'original_value': amount,
                                 'method': asset_categ.method,
                                 'method_number': taux,
                                 'method_period': asset_categ.method_period,
                                 'method_progress_factor': asset_categ.method_progress_factor,
                                 'prorata': True,
                                 'acquisition_date': dte_start,
                                 'first_depreciation_date': first_dte_start,
                                 'prorata_date': dte_start_prorata,
                                 'account_asset_id': asset_categ.account_asset_id.id,
                                 'account_depreciation_id': depreciation_account,
                                 'account_depreciation_expense_id': depreciation_expense_account,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                        'is_import':True,
                                 })
                        asset_asset._onchange_account_asset_id()
                        asset_asset._onchange_prorata()
                        asset_asset._compute_value()
                        asset_asset.write({'prorata_date': dte_start_prorata, 'first_depreciation_date': first_dte_start})
                        if amount < 500000:
                            asset_asset.write({'prorata': False})
                        asset_asset.compute_depreciation_board()
                        asset_asset.generate_move_line_acquisition_import()
                        self.env.cr.commit()
                        print("CPT...............ASSET..CREATE......CREATE......" + str(cpt) + ".........." + str(name_asset))
                else:
                    if patrimoine:
                        print("PAT.........." + str(patrimoine))
                        if is_encours:
                            patrimoine.write({'is_account_asset':True,
                                              'new_original_value':new_amount})

                            asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                             'asset_id': patrimoine.id,
                                                                             'state': 'draft',
                                                                             'date_open':dte_start,
                                                                             'original_value': old_amount,
                                                                              'new_original_value': amount,
                                                                             'category_id': asset_categ.id,
                                                                             'is_import': True,
                                                                             })
                            asset_runing.generate_move_line_acquisition()
                            self.env.cr.commit()
                        if not is_encours:
                            asset_asset = self.env['account.asset'].create({'name': name_asset,
                                                                            'asset_type': 'purchase',
                                                                            'asset_managment_id': patrimoine.id,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'asset_type': 'purchase',
                                                                            'original_value': amount,
                                                                            'method': asset_categ.method,
                                                                            'method_number': taux,
                                                                            'method_period': asset_categ.method_period,
                                                                            'method_progress_factor': asset_categ.method_progress_factor,
                                                                            'prorata': True,
                                                                            'acquisition_date': dte_start,
                                                                            'first_depreciation_date': first_dte_start,
                                                                            'prorata_date': dte_start_prorata,
                                                                            'account_asset_id': assert_account,
                                                                            'account_depreciation_id': depreciation_account,
                                                                            'account_depreciation_expense_id': depreciation_expense_account,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'is_import': True,
                                                                            })
                            asset_asset._onchange_account_asset_id()
                            asset_asset._onchange_prorata()
                            asset_asset._compute_value()
                            asset_asset.write({'prorata_date': dte_start_prorata, 'first_depreciation_date': first_dte_start})
                            if amount < 500000:
                                asset_asset.write({'prorata': False})
                            asset_asset.compute_depreciation_board()
                            asset_asset.generate_move_line_acquisition_import()
                            self.env.cr.commit()

                    print ("CPT...............ASSET..CREATE.......UPDATE........." + str(cpt) + ".........." + str(name_asset))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_assert_data_update(self, file_name,id_famille_parent,code_account_asert,code_account_depre,code_account_expense,is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            old_amount = 0
            new_amount = 0
            amount = 0
            amount2 = 0
            name_asset_list = tab_ligne[0].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]

            old_amount = 0
            new_amount = 0
            taux = 0

            old_original_value = 0
            new_original_value = 0
            amort_anterieur_value = 0
            new_amort_anterieur_value = 0
            duree_restante = 0
            amort_value_exo = 0

            if len(tab_ligne) >= 7 and tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) >= 1:
                new_amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ', ''))
                new_original_value = float(tab_ligne[3].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 7 and tab_ligne[2].strip() != "-" and len(tab_ligne[2].strip()) >= 1:
                old_amount = float(tab_ligne[2].strip().replace(',', '.').replace(' ', ''))
                old_original_value = float(tab_ligne[2].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 7 and tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) >= 1:
                amount2 = float(tab_ligne[4].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 7 and tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) >= 1:
                taux = float(tab_ligne[7].strip().replace(',', '.').replace(' ', '').replace('%', '').strip())
                print("taux....." + str(taux))
                if taux != 0:
                    taux = int(100 / taux)

            if amount2 != 0:
                amount = amount2
            else:
                if new_amount != 0:
                    amount = new_amount
                else:
                    amount = old_amount

            if len(tab_ligne) >= 8 and tab_ligne[8].strip() != "-" and len(tab_ligne[8].strip()) >= 1:
                duree_restante = float(tab_ligne[8].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 9 and tab_ligne[9].strip() != "-" and len(tab_ligne[9].strip()) >= 1:
                amort_anterieur_value = float(tab_ligne[9].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 10 and tab_ligne[10].strip() != "-" and len(tab_ligne[10].strip()) >= 1:
                new_amort_anterieur_value = float(tab_ligne[10].strip().replace(',', '.').replace(' ', ''))

            if len(tab_ligne) >= 11 and tab_ligne[11].strip() != "-" and len(tab_ligne[11].strip()) >= 1:
                amort_value_exo = float(tab_ligne[11].strip().replace(',', '.').replace(' ', ''))

            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[1].strip()) >= 6:
                dd = tab_ligne[1].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0"+day
                if len(month) == 1:
                    month = "0"+month
                if len(year) == 2:
                    year = "20"+year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            # if not dte_start:
            #     dte_start = dte


            # observation = tab_ligne[3].strip()
            piece_number = "" #tab_ligne[10].strip()
            partner = False

            asset_categ_parent = self.env['asset.managment.category'].browse(id_famille_parent)
            # asset_categ = self.env['asset.managment.category'].browse(id_famille)


            assert_account = self.get_account_account(code_account_asert, asset_categ_parent.name)
            depreciation_account = self.get_account_account(code_account_depre, asset_categ_parent.name)
            depreciation_expense_account = self.get_account_account(code_account_expense, asset_categ_parent.name)
            print(".........AMOUNT..."+str(amount))
            print(".........DTE..."+str(dte_start))
            print(".........DTE.PRORATA.."+str(dte_start_prorata))
            print(".........assert_account..."+str(assert_account))
            print(".........assert_name..."+str(name_asset))

            # code_asset_parent = ""
            if len(name_asset_list) == 2:
                code_asset_parent = name_asset_list[1]
            if len(code_asset_parent) == 0:
                code_asset_parent = code_account_asert

            print("code account asset........................."+str(code_asset_parent))
            assert_account_parent = self.get_account_account(code_asset_parent, asset_categ_parent.name)
            if not dte_start and len(name_asset) > 2 and len(tab_ligne[2].strip()) == 0 and len(tab_ligne[3].strip()) == 0:
                asset_categ_exits = self.env['asset.managment.category'].search([('name','=',name_asset),
                                                                                 ('parent_id','=',id_famille_parent)])
                if asset_categ_exits:
                    for ast in asset_categ_exits:
                        asset_categ = ast
                else:
                    asset_categ = self.env['asset.managment.category'].create({'name': name_asset,
                                                                           'parent_id': id_famille_parent,
                                                                           'method': 'linear',
                                                                           'method_number': 4,
                                                                           'method_period': "12",
                                                                           'account_asset_id':assert_account_parent,
                                                                           'account_depreciation_id':depreciation_account,
                                                                           'account_depreciation_expense_id':depreciation_expense_account,
                                                                           'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                           })

            asset_categ.set_compute_child_all()
            ref = "" # "IMMO"+tab_ligne[0].strip()[0:3]+self.env["ir.sequence"].next_by_code("assert.assert.number")
            if amount != 0 and dte_start:
                print(".........ASSET..CATEG....RUNING." + str(asset_categ.name)+"..ID..."+ str(asset_categ.id))
                print(".........INAT..." + str(amount))
                # asset_categ = self.env['asset.managment.category'].browse(id_famille)
                pat_name = name_asset +" du "+ dte_start
                patrimoine = self.env['asset.managment'].search([('name','=',pat_name)])
                print("PAT.........."+str(patrimoine))
                if not asset_categ:
                    asset_categ = asset_categ_parent
                if not patrimoine or len(patrimoine) == 0:
                    prod = False
                    prod_exist = prod_temp = self.env['product.template'].search([('name','=',name_asset)])
                    if not prod_exist:
                        prod_temp = self.env['product.template'].create({'name': name_asset,
                                                                         'sale_ok': True,
                                                                         'purchase_ok': True,
                                                                         'type': 'product',
                                                                         'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'categ_id': asset_categ.categ_id.id,
                                                                         'default_code': tab_ligne[0].strip()[0:8],
                                                                         'list_price': 0,
                                                                         'property_account_expense_id':asset_categ.account_asset_id.id,
                                                                         })
                        product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_temp.id)])
                        for pp in product_product:
                            prod = pp
                    else:
                        for pp in prod_exist:
                            prod = pp

                    patrimoine = self.env['asset.managment'].create({'product_id': prod.id,
                                                                     'name': pat_name,
                                                                     'status': 'good',
                                                                     'type': prod.type,
                                                                     'category_id': asset_categ.id,
                                                                     'original_value': amount,
                                                                     'new_original_value': new_amount,
                                                                     'acquisition_date':dte_start,
                                                                     'commissioning_date':dte_start,
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     'new_original_value': new_amount,
                                                                     'old_original_value': old_original_value,
                                                                     'amort_anterieur_value': amort_anterieur_value,
                                                                     'new_amort_anterieur_value': new_amort_anterieur_value,
                                                                     'duree_restante': duree_restante,
                                                                     'amort_value_exo': amort_value_exo,
                                                                     })
                    if is_encours:
                        patrimoine.write({'is_account_asset':True})
                        asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                         'asset_id': patrimoine.id,
                                                                         'state': 'draft',
                                                                         'date_open':dte_start,
                                                                         'original_value': old_amount,
                                                                         'new_original_value': amount,
                                                                         'category_id': asset_categ.id,
                                                                         'is_import':True,
                                                                         })
                        asset_runing.generate_move_line_acquisition()
                    print("PAT.........." + str(patrimoine))
                    if not is_encours:
                        asset_asset = self.env['account.asset'].create({'name': name_asset,
                                 'asset_type': 'purchase',
                                 'asset_managment_id':patrimoine.id,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                 'asset_type': 'purchase',
                                 'original_value': amount,
                                 'method': asset_categ.method,
                                 'method_number': taux,
                                 'method_period': asset_categ.method_period,
                                 'method_progress_factor': asset_categ.method_progress_factor,
                                 'prorata': True,
                                 'acquisition_date': dte_start,
                                 'first_depreciation_date': first_dte_start,
                                 'prorata_date': dte_start_prorata,
                                 'account_asset_id': asset_categ.account_asset_id.id,
                                 'account_depreciation_id': depreciation_account,
                                 'account_depreciation_expense_id': depreciation_expense_account,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                        'is_import':True,
                                                                        'old_original_value': old_original_value,
                                                                        'new_original_value': new_original_value,
                                                                        'amort_anterieur_value': amort_anterieur_value,
                                                                        'new_amort_anterieur_value': new_amort_anterieur_value,
                                                                        'duree_restante': duree_restante,
                                                                        'amort_value_exo': amort_value_exo,
                                                                        })
                        print("CPT...............ASSET..CREATE......CREATE......" + str(cpt) + ".........." + str(name_asset))
                        asset_asset._onchange_account_asset_id()
                        asset_asset._onchange_prorata()
                        asset_asset._compute_value()
                        asset_asset.write({'prorata_date': dte_start_prorata, 'first_depreciation_date': first_dte_start})

                        if amount < 500000:
                            asset_asset.write({'prorata': False})

                        asset_asset.compute_depreciation_board()
                        asset_asset.generate_move_line_acquisition_import()
                        self.env.cr.commit()

                    print ("CPT...............ASSET..CREATE.......UPDATE........." + str(cpt) + ".........." + str(name_asset))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_assert_data_22(self, file_name,id_famille_parent,code_account_asert,code_account_depre,code_account_expense,is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            old_amount = 0
            amount = 0
            name_asset_list = tab_ligne[0].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]
            taux = 0

            if len(tab_ligne) >= 7 and tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 7 and tab_ligne[2].strip() != "-" and len(tab_ligne[2].strip()) > 1:
                old_amount = float(tab_ligne[2].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 7 and tab_ligne[4].strip() != "-" and len(tab_ligne[4].strip()) > 1 and amount == 0 and old_amount == 0:
                old_amount = float(tab_ligne[4].strip().replace(',', '.').replace(' ',''))


            if len(tab_ligne) >= 7 and tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) >= 1:
                taux = float(tab_ligne[7].strip().replace(',', '.').replace(' ','').replace('%','').strip())
                if taux != 0:
                    taux = int(100/taux)

            # number = 0
            # if tab_ligne[5].strip() != '-' and len(tab_ligne[5].strip()) > 1:
            #     nb = tab_ligne[5].strip()
            #     nb = nb[0:len(nb)-3]
            #     number = int(nb.strip().replace(',', '.').replace(' ', ''))

            # dte = False
            # if len(tab_ligne[1].strip()) == 10:
            #     dte = tab_ligne[1].strip()[6:10]+"-"+tab_ligne[1].strip()[3:5]+"-"+tab_ligne[1].strip()[0:2]

            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[1].strip()) >= 6:
                dd = tab_ligne[1].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0"+day
                if len(month) == 1:
                    month = "0"+month
                if len(year) == 2:
                    year = "20"+year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            # if not dte_start:
            #     dte_start = dte


            # observation = tab_ligne[3].strip()
            piece_number = "" #tab_ligne[10].strip()
            partner = False

            asset_categ_parent = self.env['asset.managment.category'].browse(id_famille_parent)
            # asset_categ = self.env['asset.managment.category'].browse(id_famille)


            assert_account = self.get_account_account(code_account_asert, asset_categ_parent.name)
            depreciation_account = self.get_account_account(code_account_depre, asset_categ_parent.name)
            depreciation_expense_account = self.get_account_account(code_account_expense, asset_categ_parent.name)
            print(".........AMOUNT..."+str(amount))
            print(".........DTE..."+str(dte_start))
            print(".........DTE.PRORATA.."+str(dte_start_prorata))
            print(".........assert_account..."+str(assert_account))

            # code_asset_parent = ""
            if len(name_asset_list) == 2:
                code_asset_parent = name_asset_list[1]
            if len(code_asset_parent) == 0:
                code_asset_parent = code_account_asert

            print("code account asset........................."+str(code_asset_parent))
            assert_account_parent = self.get_account_account(code_asset_parent, asset_categ_parent.name)

            if not dte_start and len(name_asset) > 2 and len(tab_ligne[2].strip()) == 0 and len(tab_ligne[3].strip()) == 0:
                asset_categ_exits = self.env['asset.managment.category'].search([('name','=',name_asset),
                                                                                 ('parent_id','=',id_famille_parent)])
                if asset_categ_exits:
                    for ast in asset_categ_exits:
                        asset_categ = ast
                else:
                    asset_categ = self.env['asset.managment.category'].create({'name': name_asset,
                                                                           'parent_id': id_famille_parent,
                                                                           'method': 'linear',
                                                                           'method_number': 4,
                                                                           'method_period': "12",
                                                                           'account_asset_id':assert_account_parent,
                                                                           'account_depreciation_id':depreciation_account,
                                                                           'account_depreciation_expense_id':depreciation_expense_account,
                                                                           'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                           })
            if asset_categ:
                asset_categ.set_compute_child_all()
            ref = "" # "IMMO"+tab_ligne[0].strip()[0:3]+self.env["ir.sequence"].next_by_code("assert.assert.number")
            if (amount != 0 or old_amount != 0) and dte_start:
                print(".........ASSET..CATEG....RUNING." + str(asset_categ.name)+"..ID..."+ str(asset_categ.id))
                print(".........INAT..." + str(amount))
                # asset_categ = self.env['asset.managment.category'].browse(id_famille)
                pat_name = name_asset +" du "+ dte_start
                patrimoine = self.env['asset.managment'].search([('name','=',pat_name)])
                print("PAT.........."+str(patrimoine))
                if not asset_categ:
                    asset_categ = asset_categ_parent
                if not patrimoine or len(patrimoine) == 0:
                    prod = False
                    prod_exist = prod_temp = self.env['product.template'].search([('name','=',name_asset)])
                    if not prod_exist:

                        prod_temp = self.env['product.template'].create({'name': name_asset,
                                                                         'sale_ok': True,
                                                                         'purchase_ok': True,
                                                                         'type': 'product',
                                                                         'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'categ_id': asset_categ.categ_id.id,
                                                                         'default_code': tab_ligne[0].strip()[0:8],
                                                                         'list_price': 0,
                                                                         'property_account_expense_id':asset_categ.account_asset_id.id,
                                                                         })
                        product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_temp.id)])
                        for pp in product_product:
                            prod = pp
                    else:
                        for pp in prod_exist:
                            prod = pp
                    patrimoine = self.env['asset.managment'].create({'product_id': prod.id,
                                                                     'name': pat_name,
                                                                     'status': 'good',
                                                                     'type': prod.type,
                                                                     'category_id': asset_categ.id,
                                                                     'original_value': amount,
                                                                     'acquisition_date':dte_start,
                                                                     'commissioning_date':dte_start,
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     })
                    if is_encours:
                        patrimoine.write({'is_account_asset':True})
                        asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                         'asset_id': patrimoine.id,
                                                                         'state': 'draft',
                                                                         'date_open':dte_start,
                                                                         'original_value': old_amount,
                                                                         'new_original_value': amount,
                                                                         'category_id': asset_categ.id,
                                                                         'is_import':True,
                                                                         })
                        # asset_runing.generate_move_line_acquisition()
                    print("PAT.........." + str(patrimoine))
                    if not is_encours:
                        asset_asset = self.env['account.asset'].create({'name': name_asset,
                                 'asset_type': 'purchase',
                                 'asset_managment_id':patrimoine.id,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                 'asset_type': 'purchase',
                                 'original_value': amount,
                                 'method': asset_categ.method,
                                 'method_number': taux,
                                 'method_period': asset_categ.method_period,
                                 'method_progress_factor': asset_categ.method_progress_factor,
                                 'prorata': True,
                                 'acquisition_date': dte_start,
                                 'first_depreciation_date': first_dte_start,
                                 'prorata_date': dte_start_prorata,
                                 'account_asset_id': asset_categ.account_asset_id.id,
                                 'account_depreciation_id': depreciation_account,
                                 'account_depreciation_expense_id': depreciation_expense_account,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                        'is_import':True,
                                 })
                        asset_asset._onchange_account_asset_id()
                        asset_asset._onchange_prorata()
                        asset_asset._compute_value()
                        asset_asset.write({'prorata_date': dte_start, 'first_depreciation_date': first_dte_start})
                        asset_asset.compute_depreciation_board()
                        asset_asset.generate_move_line_acquisition_import()
                        self.env.cr.commit()
                        print("CPT...............ASSET..CREATE......CREATE......" + str(cpt) + ".........." + str(name_asset))
                else:
                    if patrimoine:
                        print("PAT.........." + str(patrimoine))
                        if is_encours:
                            patrimoine.write({'is_account_asset':True})

                            asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                             'asset_id': patrimoine.id,
                                                                             'state': 'draft',
                                                                             'date_open':dte_start,
                                                                             'original_value': old_amount,
                                                                              'new_original_value': amount,
                                                                             'category_id': asset_categ.id,
                                                                             'is_import': True,
                                                                             })
                            # asset_runing.generate_move_line_acquisition()
                            self.env.cr.commit()
                        if not is_encours:
                            asset_asset = self.env['account.asset'].create({'name': name_asset,
                                                                            'asset_type': 'purchase',
                                                                            'asset_managment_id': patrimoine.id,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'asset_type': 'purchase',
                                                                            'original_value': amount,
                                                                            'method': asset_categ.method,
                                                                            'method_number': taux,
                                                                            'method_period': asset_categ.method_period,
                                                                            'method_progress_factor': asset_categ.method_progress_factor,
                                                                            'prorata': True,
                                                                            'acquisition_date': dte_start,
                                                                            'first_depreciation_date': first_dte_start,
                                                                            'prorata_date': dte_start_prorata,
                                                                            'account_asset_id': assert_account,
                                                                            'account_depreciation_id': depreciation_account,
                                                                            'account_depreciation_expense_id': depreciation_expense_account,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'is_import': True,
                                                                            })
                            asset_asset._onchange_account_asset_id()
                            asset_asset._onchange_prorata()
                            asset_asset._compute_value()
                            asset_asset.write({'prorata_date': dte_start, 'first_depreciation_date': first_dte_start})
                            asset_asset.compute_depreciation_board()
                            asset_asset.generate_move_line_acquisition_import()
                            self.env.cr.commit()

                    print ("CPT...............ASSET..CREATE.......UPDATE........." + str(cpt) + ".........." + str(name_asset))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def loading_assert_data_21(self, file_name,id_famille_parent,code_account_asert,code_account_depre,code_account_expense,is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            old_amount = 0
            amount = 0
            name_asset_list = tab_ligne[0].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]
            taux = 0

            if len(tab_ligne) >= 7 and tab_ligne[3].strip() != "-" and len(tab_ligne[3].strip()) > 1:
                amount = float(tab_ligne[3].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 7 and tab_ligne[2].strip() != "-" and len(tab_ligne[2].strip()) > 1 and amount == 0:
                amount = float(tab_ligne[2].strip().replace(',', '.').replace(' ',''))


            if len(tab_ligne) >= 7 and tab_ligne[7].strip() != "-" and len(tab_ligne[7].strip()) >= 1:
                taux = float(tab_ligne[7].strip().replace(',', '.').replace(' ','').replace('%','').strip())
                if taux != 0:
                    taux = int(100/taux)

            # number = 0
            # if tab_ligne[5].strip() != '-' and len(tab_ligne[5].strip()) > 1:
            #     nb = tab_ligne[5].strip()
            #     nb = nb[0:len(nb)-3]
            #     number = int(nb.strip().replace(',', '.').replace(' ', ''))

            # dte = False
            # if len(tab_ligne[1].strip()) == 10:
            #     dte = tab_ligne[1].strip()[6:10]+"-"+tab_ligne[1].strip()[3:5]+"-"+tab_ligne[1].strip()[0:2]

            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[1].strip()) >= 6:
                dd = tab_ligne[1].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0"+day
                if len(month) == 1:
                    month = "0"+month
                if len(year) == 2:
                    year = "20"+year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            # if not dte_start:
            #     dte_start = dte


            # observation = tab_ligne[3].strip()
            piece_number = "" #tab_ligne[10].strip()
            partner = False

            asset_categ_parent = self.env['asset.managment.category'].browse(id_famille_parent)
            # asset_categ = self.env['asset.managment.category'].browse(id_famille)


            assert_account = self.get_account_account(code_account_asert, asset_categ_parent.name)
            depreciation_account = self.get_account_account(code_account_depre, asset_categ_parent.name)
            depreciation_expense_account = self.get_account_account(code_account_expense, asset_categ_parent.name)
            print(".........AMOUNT..."+str(amount))
            print(".........DTE..."+str(dte_start))
            print(".........DTE.PRORATA.."+str(dte_start_prorata))
            print(".........assert_account..."+str(assert_account))

            # code_asset_parent = ""
            if len(name_asset_list) == 2:
                code_asset_parent = name_asset_list[1]
            if len(code_asset_parent) == 0:
                code_asset_parent = code_account_asert

            print("code account asset........................."+str(code_asset_parent))
            assert_account_parent = self.get_account_account(code_asset_parent, asset_categ_parent.name)
            if not dte_start and len(name_asset) > 2 :
                asset_categ_exits = self.env['asset.managment.category'].search([('name','=',name_asset),
                                                                                 ('parent_id','=',id_famille_parent)])
                if asset_categ_exits:
                    for ast in asset_categ_exits:
                        asset_categ = ast
                else:
                    asset_categ = self.env['asset.managment.category'].create({'name': name_asset,
                                                                           'parent_id': id_famille_parent,
                                                                           'method': 'linear',
                                                                           'method_number': 4,
                                                                           'method_period': "12",
                                                                           'account_asset_id':assert_account_parent,
                                                                           'account_depreciation_id':depreciation_account,
                                                                           'account_depreciation_expense_id':depreciation_expense_account,
                                                                           'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                           })
            asset_categ.set_compute_child_all()
            ref = "" # "IMMO"+tab_ligne[0].strip()[0:3]+self.env["ir.sequence"].next_by_code("assert.assert.number")
            if amount != 0 and dte_start:
                print(".........ASSET..CATEG....RUNING." + str(asset_categ.name)+"..ID..."+ str(asset_categ.id))
                print(".........INAT..." + str(amount))
                # asset_categ = self.env['asset.managment.category'].browse(id_famille)
                pat_name = name_asset +" du "+ dte_start
                patrimoine = self.env['asset.managment'].search([('name','=',pat_name)])
                print("PAT.........."+str(patrimoine))
                if not asset_categ:
                    asset_categ = asset_categ_parent
                if not patrimoine or len(patrimoine) == 0:
                    prod = False
                    prod_exist = prod_temp = self.env['product.template'].search([('name','=',name_asset)])
                    if not prod_exist:

                        prod_temp = self.env['product.template'].create({'name': name_asset,
                                                                         'sale_ok': True,
                                                                         'purchase_ok': True,
                                                                         'type': 'product',
                                                                         'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'categ_id': asset_categ.categ_id.id,
                                                                         'default_code': tab_ligne[0].strip()[0:8],
                                                                         'list_price': 0,
                                                                         'property_account_expense_id':asset_categ.account_asset_id.id,
                                                                         })
                        product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_temp.id)])
                        for pp in product_product:
                            prod = pp
                    else:
                        for pp in prod_exist:
                            prod = pp
                    patrimoine = self.env['asset.managment'].create({'product_id': prod.id,
                                                                     'name': pat_name,
                                                                     'status': 'good',
                                                                     'type': prod.type,
                                                                     'category_id': asset_categ.id,
                                                                     'original_value': amount,
                                                                     'acquisition_date':dte_start,
                                                                     'commissioning_date':dte_start,
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     })
                    if is_encours:
                        patrimoine.write({'is_account_asset':True})
                        asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                         'asset_id': patrimoine.id,
                                                                         'state': 'draft',
                                                                         'date_open':dte_start,
                                                                         'original_value': old_amount,
                                                                         'new_original_value': amount,
                                                                         'category_id': asset_categ.id,
                                                                         'is_import':True,
                                                                         })
                        asset_runing.generate_move_line_acquisition()
                    print("PAT.........." + str(patrimoine))
                    if not is_encours:
                        asset_asset = self.env['account.asset'].create({'name': name_asset,
                                 'asset_type': 'purchase',
                                 'asset_managment_id':patrimoine.id,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                 'asset_type': 'purchase',
                                 'original_value': amount,
                                 'method': asset_categ.method,
                                 'method_number': taux,
                                 'method_period': asset_categ.method_period,
                                 'method_progress_factor': asset_categ.method_progress_factor,
                                 'prorata': True,
                                 'acquisition_date': dte_start,
                                 'first_depreciation_date': first_dte_start,
                                 'prorata_date': dte_start_prorata,
                                 'account_asset_id': asset_categ.account_asset_id.id,
                                 'account_depreciation_id': depreciation_account,
                                 'account_depreciation_expense_id': depreciation_expense_account,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                        'is_import':True,
                                 })
                        asset_asset._onchange_account_asset_id()
                        asset_asset._onchange_prorata()
                        asset_asset._compute_value()
                        asset_asset.write({'prorata_date': dte_start, 'first_depreciation_date': first_dte_start})
                        asset_asset.compute_depreciation_board()
                        asset_asset.generate_move_line_acquisition_import()
                        self.env.cr.commit()
                        print("CPT...............ASSET..CREATE......CREATE......" + str(cpt) + ".........." + str(name_asset))
                else:
                    if patrimoine:
                        print("PAT.........." + str(patrimoine))
                        if is_encours:
                            patrimoine.write({'is_account_asset':True})

                            asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                             'asset_id': patrimoine.id,
                                                                             'state': 'draft',
                                                                             'date_open':dte_start,
                                                                             'original_value': old_amount,
                                                                              'new_original_value': amount,
                                                                             'category_id': asset_categ.id,
                                                                             'is_import': True,
                                                                             })
                            asset_runing.generate_move_line_acquisition()
                            self.env.cr.commit()
                        if not is_encours:
                            asset_asset = self.env['account.asset'].create({'name': name_asset,
                                                                            'asset_type': 'purchase',
                                                                            'asset_managment_id': patrimoine.id,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'asset_type': 'purchase',
                                                                            'original_value': amount,
                                                                            'method': asset_categ.method,
                                                                            'method_number': taux,
                                                                            'method_period': asset_categ.method_period,
                                                                            'method_progress_factor': asset_categ.method_progress_factor,
                                                                            'prorata': True,
                                                                            'acquisition_date': dte_start,
                                                                            'first_depreciation_date': first_dte_start,
                                                                            'prorata_date': dte_start,
                                                                            'account_asset_id': assert_account,
                                                                            'account_depreciation_id': depreciation_account,
                                                                            'account_depreciation_expense_id': depreciation_expense_account,
                                                                            'journal_id': self.env.ref(
                                                                                'asset_managment.immo_account_journal').id,
                                                                            'is_import': True,
                                                                            })
                            asset_asset._onchange_account_asset_id()
                            asset_asset._onchange_prorata()
                            asset_asset._compute_value()
                            asset_asset.write({'prorata_date': dte_start, 'first_depreciation_date': first_dte_start})
                            asset_asset.compute_depreciation_board()
                            asset_asset.generate_move_line_acquisition_import()
                            self.env.cr.commit()

                    print ("CPT...............ASSET..CREATE.......UPDATE........." + str(cpt) + ".........." + str(name_asset))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def get_antenne(self, antenne):
        if antenne and len(antenne) != 0:
            motif = antenne
            if len(antenne) >= 4:
                motif = antenne[0:4]
            motif = motif+"%"
            obj=self.env['asset.place.antenna'].search([('name','ilike',motif)])
            for ob in obj:
                return ob
        return self.env['asset.place.antenna'].browse(1)

    def get_direction(self, direction):
        if direction and len(direction) != 0:
            motif = direction
            if len(direction) >= 4:
                motif = direction[0:4]
            motif = motif+"%"
            obj=self.env['asset.place.direction'].search(['|',('code','ilike',motif),('name','ilike',motif)])
            for ob in obj:
                return ob
        return self.env['asset.place.direction'].browse(1)

    def get_delegation(self, delegation):
        _logger.info("delegation..........."+str(delegation))
        if delegation and len(delegation) != 0:
            motif = delegation
            motif = motif+"%"
            _logger.info("motif..........." + str(motif))

            obj=self.env['asset.place.delegation'].search(['|',('code','ilike',motif),('name','ilike',motif)])
            for ob in obj:
                return ob
        return self.env['asset.place.delegation'].browse(1)

    def get_categ(self, name):
        if name == "Petit matériel":
            return self.env['asset.managment.category'].browse(64)
        if name == "Matériel et mobilier":
            return self.env['asset.managment.category'].browse(30)

        return self.env['asset.managment.category'].browse(30)


    def get_supplier_partner_id(self, partner_name):
        p = self.env['res.partner'].search([('name','=',partner_name)])
        for pp in p:
            return pp.id
        if partner_name != 'NA':
            pp = self.env['res.partner'].create({'name':partner_name,
                                                 'company_type':'company'})
            return pp.id
        else:
            return False


    def loading_assert_data_cln(self, file_name,id_famille,is_encours=False):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        asset_categ = False
        code_asset_parent = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            print(tab_ligne)
            old_amount = 0
            new_amount = 0
            amount = 0

            old_original_value = 0
            amort_anterieur_value = 0
            new_amort_anterieur_value = 0
            amort_value_exo = 0


            code_asset = tab_ligne[0].strip()
            assert_account_chn = tab_ligne[1].strip()
            depreciation_account_chn = tab_ligne[2].strip()
            depreciation_expense_account_chn = tab_ligne[3].strip()
            code_asset2 = ""
            name_asset_list = tab_ligne[4].strip()
            name_asset_list = name_asset_list.split("#")
            name_asset = name_asset_list[0]
            taux = 0
            description = tab_ligne[4].strip()

            dte_start = tab_ligne[5].strip()
            supplier_partner = tab_ligne[7].strip()
            type_defini = tab_ligne[8].strip()
            etat = tab_ligne[9].strip()
            delegation_chn = tab_ligne[11].strip()  # delegation
            antenne_chn = tab_ligne[12].strip()
            service_chn = tab_ligne[13].strip()
            city = tab_ligne[12].strip()  # delegation
            localisation = tab_ligne[14].strip()
            fonction = tab_ligne[15].strip()
            detenteur = tab_ligne[16].strip()
            agence = "" #tab_ligne[7].strip()


            description = description + " - "+code_asset2

            if not etat or len(etat) == 0:
                etat = "Bon état"


            if amount == 0 and len(tab_ligne) >= 22 and tab_ligne[17].strip() != "-" and len(tab_ligne[17].strip()) > 1: # and amount == 0:
                amount = float(tab_ligne[17].strip().replace(',', '.').replace(' ',''))
                old_original_value = float(tab_ligne[17].strip().replace(',', '.').replace(' ',''))
                old_amount = float(tab_ligne[17].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 22 and tab_ligne[18].strip() != "-" and len(tab_ligne[18].strip()) > 1:
                new_amount = float(tab_ligne[18].strip().replace(',', '.').replace(' ',''))
                amount = float(tab_ligne[18].strip().replace(',', '.').replace(' ',''))


            if len(tab_ligne) >= 22 and tab_ligne[19].strip() != "-" and len(tab_ligne[19].strip()) > 1:
                amort_value_exo = float(tab_ligne[19].strip().replace(',', '.').replace(' ',''))

            if len(tab_ligne) >= 22 and tab_ligne[24].strip() != "-" and len(tab_ligne[24].strip()) > 1:
                amort_anterieur_value = float(tab_ligne[24].strip().replace(',', '.').replace(' ', ''))

            if new_amort_anterieur_value == 0 and len(tab_ligne) >= 22 and tab_ligne[25].strip() != "-" and len(tab_ligne[25].strip()) > 1:
                new_amort_anterieur_value = float(tab_ligne[25].strip().replace(',', '.').replace(' ', ''))

            if amount == 0 and amort_value_exo != 0:
                amount = amort_value_exo


            if len(tab_ligne) >= 22 and tab_ligne[22].strip() != "-" and len(tab_ligne[22].strip()) >= 1:
                taux = float(tab_ligne[22].strip().replace(',', '.').replace(' ','').replace('%','').strip())
                if taux != 0:
                    taux = int(100/taux)

            is_attrib = False
            detenteur = self.get_employee_by_code(detenteur)
            if detenteur:
                is_attrib = True
            service = self.get_service_by_code(service_chn,1,service_chn)

            s_partner = False
            if supplier_partner:
                s_partner = self.get_supplier_partner_id(supplier_partner)

            dte_start = False
            first_dte_start = False
            dte_start_prorata = False
            if len(tab_ligne[5].strip()) >= 6:
                dd = tab_ligne[5].strip().split("/")
                day = dd[0]
                month = dd[1]
                year = dd[2]
                if len(day) == 1:
                    day = "0"+day
                if len(month) == 1:
                    month = "0"+month
                if len(year) == 2:
                    year = "20"+year

                dte_start = year + "-" + month + "-" + day
                first_dte_start = year + "-12-31"
                dte_start_prorata = year + "-" + month + "-01"

            # if not dte_start:
            #     dte_start = dte

            if not dte_start:
                dte_start = "2023-01-01"
                first_dte_start = "2022-12-31"
                dte_start_prorata = "2023-01-01"

            # observation = tab_ligne[3].strip()
            piece_number = "" #tab_ligne[10].strip()
            partner = False



            # asset_categ_parent = self.get_categ(categ)
            asset_categ_parent = self.env['asset.managment.category'].browse(id_famille)
            asset_categ = asset_categ_parent # self.env['asset.managment.category'].browse(id_famille)

            if taux == 0:
                taux = asset_categ_parent.method_number

            assert_account = self.get_account_account(assert_account_chn, asset_categ_parent.account_asset_id.name)
            depreciation_account = self.get_account_account(depreciation_account_chn, asset_categ_parent.account_depreciation_id.name)
            depreciation_expense_account = self.get_account_account(depreciation_expense_account_chn, asset_categ_parent.account_depreciation_expense_id.name)

            print(".........NAME..."+str(name_asset))
            print(".........CODE..."+str(code_asset))
            print(".........AMOUNT..."+str(amount))
            print(".........DTE..."+str(dte_start))
            print(".........DTE.PRORATA.."+str(dte_start_prorata))
            print(".........assert_account..."+str(assert_account))

            code_asset_parent = ""

            print("code account asset........................."+str(code_asset_parent))
            assert_account_parent = self.get_account_account(code_asset_parent, asset_categ_parent.name)
            asset_categ.set_compute_child_all()

            # direction = self.get_direction(direction)
            delegation = self.get_delegation(delegation_chn)
            ant = self.get_antenne(antenne_chn)
            if agence != "" and ant:
                sector = ant.sector_id.id
                ant = ant.id
            else:
                ant = False
                sector = False

            if ant:
                city = ant.city

            if dte_start:#amount != 0 and
                print(".........ASSET..CATEG....RUNING." + str(asset_categ.name)+"..ID..."+ str(asset_categ.id))
                print(".........INAT.AMOUNT.." + str(amount))
                # asset_categ = self.env['asset.managment.category'].browse(id_famille)
                pat_name = name_asset #+" du "+ dte_start
                patrimoine = self.env['asset.managment'].search([('account_asset_ref','=',code_asset)])#('name','=',pat_name),
                print("PAT.........."+str(patrimoine))
                if not asset_categ:
                    asset_categ = asset_categ_parent
                if not patrimoine or len(patrimoine) == 0:
                    prod = False
                    prod_exist = prod_temp = self.env['product.template'].search([('name','=',name_asset)])
                    if not prod_exist:

                        prod_temp = self.env['product.template'].create({'name': name_asset,
                                                                         'sale_ok': True,
                                                                         'purchase_ok': True,
                                                                         'type': 'product',
                                                                         'uom_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'uom_po_id': self.env.ref('uom.product_uom_unit').id,
                                                                         'categ_id': asset_categ.categ_id.id,
                                                                         'default_code': tab_ligne[0].strip()[0:8],
                                                                         'list_price': 0,
                                                                         'property_account_expense_id':asset_categ.account_asset_id.id,
                                                                         })
                        product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_temp.id)])
                        for pp in product_product:
                            prod = pp
                    else:
                        for pp in prod_exist:
                            prod = pp

                    # direction = self.get_direction(direction)
                    delegation = self.get_delegation(delegation_chn)
                    ant = self.get_antenne(antenne_chn)
                    if agence != "" and ant:
                        sector = ant.sector_id.id
                        ant = ant.id
                    else:
                        ant = False
                        sector = False
                    if ant:
                        city = ant.city

                    patrimoine = self.env['asset.managment'].create({'product_id': prod.id,
                                                                     'name': pat_name,
                                                                     'status': 'good',
                                                                     'type': prod.type,
                                                                     'category_id': asset_categ.id,
                                                                     'original_value': amount,
                                                                     'new_original_value': new_amount,
                                                                     'old_original_value': old_original_value,
                                                                     'amort_anterieur_value': amort_anterieur_value,
                                                                     'new_amort_anterieur_value': new_amort_anterieur_value,
                                                                     'amort_value_exo': amort_value_exo,
                                                                     'acquisition_date':dte_start,
                                                                     'commissioning_date':dte_start,
                                                                     'account_asset_ref':code_asset,
                                                                     'description': description,
                                                                     'status_defini': etat,
                                                                     'place_now': localisation,
                                                                     'antenna_id':ant,
                                                                     'sector_id': sector,
                                                                     'delegation_id': delegation.id,
                                                                     'direction_id': delegation.direction_id.id,
                                                                     'holder_partner_id': detenteur,
                                                                     'city': city,
                                                                     'service_id': service,
                                                                     'is_attrib': is_attrib,
                                                                     'type_defini':type_defini,
                                                                     'supplier_partner_id': s_partner,
                                                                     'user_id': 196,
                                                                     'financial_source_id': self.env.ref('asset_managment.asset_finance_01').id,
                                                                     })
                    if is_encours:
                        patrimoine.write({'is_account_asset':True})
                        asset_runing = self.env['asset.running'].create({'name':pat_name,
                                                                         'asset_id': patrimoine.id,
                                                                         'state': 'draft',
                                                                         'date_open':dte_start,
                                                                         'original_value': old_amount,
                                                                         'new_original_value': amount,
                                                                         'category_id': asset_categ.id,
                                                                         'is_import':True,
                                                                         })
                        asset_runing.generate_move_line_acquisition()
                    print("PAT.........." + str(patrimoine))
                    if not is_encours and amount != 0:
                        asset_asset = self.env['account.asset'].create({'name': name_asset,
                                 'asset_type': 'purchase',
                                 'asset_managment_id':patrimoine.id,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                 'asset_type': 'purchase',
                                 'original_value': amount,

                                'old_original_value': old_original_value,
                                'new_original_value': new_amount,
                                'amort_anterieur_value': amort_anterieur_value,
                                'new_amort_anterieur_value': new_amort_anterieur_value,
                                'amort_value_exo': amort_value_exo,

                                 'method': asset_categ.method,
                                 'method_number': taux,
                                 'method_period': asset_categ.method_period,
                                 'method_progress_factor': asset_categ.method_progress_factor,
                                 'prorata': True,
                                 'acquisition_date': dte_start,
                                 'first_depreciation_date': first_dte_start,
                                 'prorata_date': dte_start_prorata,
                                 'account_asset_id': asset_categ.account_asset_id.id,
                                 'account_depreciation_id': depreciation_account,
                                 'account_depreciation_expense_id': depreciation_expense_account,
                                 'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                                                                        'is_import':True,
                                 })
                        asset_asset._onchange_account_asset_id()
                        asset_asset._onchange_prorata()
                        asset_asset._compute_value()
                        asset_asset.write({'prorata_date': dte_start_prorata, 'first_depreciation_date': first_dte_start})
                        if amount < 500000:
                            asset_asset.write({'prorata': False})
                        asset_asset.compute_depreciation_board()
                        asset_asset.generate_move_line_acquisition_import()
                        self.env.cr.commit()
                    print("CPT...............ASSET..CREATE......CREATE......" + str(cpt) + ".........." + str(name_asset))
                else:
                    # patrimoine.write({'name': pat_name,
                    #                                                  'status': 'good',
                    #                                                  'category_id': asset_categ.id,
                    #                                                  'original_value': amount,
                    #                                                  'new_original_value': new_amount,
                    #                                                  'old_original_value': old_original_value,
                    #                                                  'amort_anterieur_value': amort_anterieur_value,
                    #                                                  'new_amort_anterieur_value': new_amort_anterieur_value,
                    #                                                  'amort_value_exo': amort_value_exo,
                    #                                                  'acquisition_date': dte_start,
                    #                                                  'commissioning_date': dte_start,
                    #                                                  'account_asset_ref': code_asset,
                    #                                                  'description': description,
                    #                                                  'status_defini': etat,
                    #                                                  'place_now': localisation,
                    #                                                   'city': city,
                    #                                                  'antenna_id': ant,
                    #                                                  'sector_id': sector,
                    #                                                  'delegation_id': delegation.id,
                    #                                                  'direction_id': delegation.direction_id.id,
                    #                                                  'holder_partner_id': detenteur,
                    #                                                  'service_id': service,
                    #                                                  'is_attrib': is_attrib,
                    #                                                   'type_defini': type_defini,
                    #                                                   'supplier_partner_id': s_partner,
                    #                                                     'user_id':  196,
                    #                                                  'financial_source_id': self.env.ref(
                    #                                                      'asset_managment.asset_finance_01').id,
                    #                                                  })
                    # asset_exist = self.env['account.asset'].search([('asset_managment_id','=',patrimoine.id)],limit = 1)
                    # if asset_exist:
                    #     asset_exist.write({'name': name_asset,
                    #              'asset_type': 'purchase',
                    #              'asset_managment_id':patrimoine.id,
                    #              'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                    #              'asset_type': 'purchase',
                    #              'original_value': amount,
                    #
                    #             'old_original_value': old_original_value,
                    #             'new_original_value': new_amount,
                    #             'amort_anterieur_value': amort_anterieur_value,
                    #             'new_amort_anterieur_value': new_amort_anterieur_value,
                    #             'amort_value_exo': amort_value_exo,
                    #
                    #              'method': asset_categ.method,
                    #              'method_number': taux,
                    #              'method_period': asset_categ.method_period,
                    #              'method_progress_factor': asset_categ.method_progress_factor,
                    #              'prorata': True,
                    #              'acquisition_date': dte_start,
                    #              'first_depreciation_date': first_dte_start,
                    #              'prorata_date': dte_start_prorata,
                    #              'account_asset_id': asset_categ.account_asset_id.id,
                    #              'account_depreciation_id': depreciation_account,
                    #              'account_depreciation_expense_id': depreciation_expense_account,
                    #              'journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                    #                                                     'is_import':True,
                    #              })

                    print ("CPT...............ASSET........UPDATE........." + str(cpt) + ".........." + str(name_asset))
            cpt += 1

        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def confirm_import_asset(self):
        assets = self.env['account.asset'].search([('is_import','=',True),('state','=','draft')])
        cpt = 1
        for ass in assets:
            ass.compute_depreciation_board()
            print ("...........ID......"+str(ass.id)+"........"+ass.name)
            ass.validate()
            print ("...........cpt......"+str(cpt)+"........"+ass.name)
            cpt +=1
            ass.confirm_import_asset()
            ass.generate_move_line_acquisition_import()
            self.env.cr.commit()
        return {}

    def generate_move_line_acquisition_import_asset(self):
        assets = self.env['account.asset'].search([('is_import','=',True)]) #('state','=','draft')
        cpt = 1
        for ass in assets:
            ass.generate_move_line_acquisition_import()
            self.env.cr.commit()
            print("...........cpt......" + str(cpt) + "........" + ass.name)
            cpt += 1
        return {}

    def generate_move_line_acquisition_import_running(self):
        assets = self.env['asset.running'].search([('is_import','=',True)]) #('state','=','draft')
        cpt = 1
        for ass in assets:
            ass.generate_move_line_acquisition_import()
            self.env.cr.commit()
            print("...........cpt......" + str(cpt) + "........" + ass.name)
            cpt += 1
        return {}


    def get_job(self,name_job):
        if len(name_job) == 0:
            return False
        name_job = name_job.upper()
        job = self.env['hr.job'].search([('name','=',name_job)])
        for j in job:
            return j.id
        job = self.env['hr.job'].create({'name':name_job.upper()})
        return job.id

    def get_department_by_code(self,name_dep,code):
        if len(name_dep) == 0:
            return False
        name_dep = name_dep.upper()
        job = self.env['hr.department'].search([('code','=',code)])
        for j in job:
            return j.id
        job = self.env['hr.department'].create({'name':name_dep.upper(),
                                                'code': code})
        return job.id

    def get_service_by_code(self,name_service, id_depart, code):
        if len(name_service) == 0 or name_service == 'NA':
            return False
        name_service = name_service.upper()
        ser = self.env['hr.service'].search([('code','=',code,)])
        for j in ser:
            return j.id
        ser = self.env['hr.service'].create({'name':name_service.upper(),
                                             'code': code.upper(),
                                             'department_id': id_depart})
        return ser.id

    def get_employee_by_code(self, code):
        if code == 'NA':
            return False
        emp = self.env['hr.employee'].search([('code_user','=', code)])
        for ep in emp:
            return ep.id
        return False


    def loading_employee_file_cln(self, file_name):
        cpt = 1
        file_data_csv = get_open_file_module("data", file_name)
        wage = 0
        prime_assuidite = 0
        logement = 0
        transport = 0
        dte_emboche = "2020-01-01"
        for line in file_data_csv:
            tab_ligne = str(line).split(";")

            emp = False
            emp_exist = False # self.env['hr.employee'].search([('active','=', True)])

            matricule = tab_ligne[1].strip()
            surname = tab_ligne[2].strip()
            name = tab_ligne[3].strip()
            department = tab_ligne[4].strip()
            city = tab_ligne[6].strip()
            service = tab_ligne[7].strip()
            job_name = tab_ligne[8].strip()
            fontion = tab_ligne[9].strip()
            code_user = tab_ligne[10].strip()
            login_part1 = ""
            login_part2 = ""
            if len(surname.split(' ')) > 1:
                login_part1 = surname.split(' ')[0].lower()+"."
            else:
                login_part1 = surname.lower()+"."

            if len(name.split(' ')) > 1:
                login_part2 = name.split(' ')[0].lower()
            else:
                login_part2 = name.lower()

            login = login_part1 + login_part2 + "@sic.cm"
            user_seach = self.env['res.users'].search([('login','=',login)])

            dep = self.get_department_by_code(department,department)
            ser = self.get_service_by_code(service,2,service)
            job = self.get_job(job_name)

            if not user_seach:
                user = self.env['res.users'].sudo().create({'name': (name or "")+ " " + (surname or ""),
                                                     'login': login})
                user.set_group_user()
                user.sudo().write({'groups_id': [(6, 0, [self.env.ref('asset_managment.group_manager').id] )]})
                # user.action_create_employee()
                emp = self.env['hr.employee'].create({'name': (name or "")+ " " + (surname or ""),
                                                      'resource_calendar_id': self.env.ref('resource.resource_calendar_std').id,
                                                      'address_home_id': user.partner_id.id,
                                                      'country_id': self.env.user.company_id.country_id.id,
                                                      'department_id':dep,
                                                      'service_id':ser,
                                                      'job_id':job,
                                                      'job_title':fontion,
                                                      'code_user': code_user,
                                                      'work_location': "Garoua",
                                                      'address_id': self.env.user.company_id.id,
                                                      'parent_id': 2,
                                                      'user_id': user.id,
                                                      })
                emp.write({'job_title':fontion})
                _logger.info("CREATE........."+str(emp.name))
            else:
                user_seach.sudo().write({'name': (name or "")+ " " + (surname or ""),
                                                     'login': login})
                emp = self.env['hr.employee'].search([('user_id','=',user_seach.id)], limit=1)
                emp.sudo().write({'name': (name or "")+ " " + (surname or ""),
                                                      'resource_calendar_id': self.env.ref('resource.resource_calendar_std').id,
                                                      'country_id': self.env.user.company_id.country_id.id,
                                                      'department_id':dep,
                                                      'service_id':ser,
                                                      'job_id':job,
                                                      'job_title':fontion,
                                                      'code_user': code_user,
                                                      'work_location': "Garoua",
                                                      'address_id': self.env.user.company_id.id,
                                                      'parent_id': 2,
                                                      })
                _logger.info("UPDATE........." + str(emp.name))

            print("COMPTEUR.......XXXX....." + str(cpt))
            cpt = cpt + 1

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
    code_insert = fields.Char(string=_("Code Insert"), help="")

    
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




