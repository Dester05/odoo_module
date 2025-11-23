# -*- coding: utf-8 -*-

'''
Created on 22 Juillet. 2021

@author: DESTER
'''

from odoo import models, fields, api, _
from datetime import time, date, timedelta, datetime
import time
from dateutil import parser, relativedelta
from odoo import exceptions
from odoo.addons import decimal_precision as dp
import logging
import qrcode
import base64
from io import BytesIO
_logger = logging.getLogger(__name__)


class AssetManagment(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.managment"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin','image.mixin']
    _description = "Gestion patrimoine"


    @api.model
    def create(self, vals):
        res = super(AssetManagment, self).create(vals)
        sequence_number = self.env['ir.sequence'].next_by_code('asset.managment.number')
        res.write({'code':sequence_number})
        res.generate_qr_code()
        if res.is_maintenance:
            equipment = self.env['maintenance.equipment'].create({'name':(self._context.get('vehicle_name',False) or  res.name),
                                                                  'assign_date':date.today(),
                                                                  'model':res.model_number,
                                                                  'serial_no': res.serial_number,
                                                                  'note': res.description})
            res.equipment_id = equipment.id

        if not res.product_id.image_1920 and res.image_1920:
             res.product_id.write({'image_1920': res.image_1920})

        res.generate_old_ref()
        if res.category_id.id == 65:
            res.is_account_asset = False

        if res.acquisition_type not in ['purchase']:
            if not res.document_id:
                raise Warning(_("Vous ne pouvez pas sauvegarder sans attacher le process verbal d'évaluation "))

        return res


    product_id = fields.Many2one("product.product", string=_("Matériel"))
    name = fields.Char(string=_("Nom"), help="")
    # project_id = fields.Many2one("project.project", string=_("Projet"))
    type = fields.Selection([('consu','Consommable'),
                             ('service','Service'),
                             ('product','Stockable')], string=_
    ("Type Produit"), related="product_id.type", store=True)
    code = fields.Char(string=_("Code"), help="")
    color = fields.Integer(string=_("Couleur"), default=10)
    mouvement = fields.Selection([('in','Entrée'),('out','Sortie'),('inplace','Sur lieu')], default="in", string=_("Mouvement"),track_visibility="onchange", help="")
    place_now = fields.Char(string=_("Lieu Actuel"), track_visibility="onchange", help="")
    city = fields.Char(string=_("Ville"), track_visibility="onchange", default=lambda self: self.env.user.company_id.city, help="")
    country_id = fields.Many2one("res.country", string=_("Pays"), default=lambda self: self.env.user.company_id.country_id, help="")
    quantity = fields.Float(string=_("Quantité"), default=0)
    origin = fields.Char(string=_("Origine"), track_visibility="onchange", help="")
    destination = fields.Char(string=_("Destination"), track_visibility="onchange", help="")
    date_mouvement = fields.Date(string=_("Date mouvement"), default=date.today())
    status = fields.Selection([('good','En marche'),
                               ('bad','En panne/Défectueux'),
                               ('to_revise','A reviser'),
                               ('under_reparation','En réparation'),
                               ('to_sell','Cedé'),
                               ('to_scrap','Au rebut'),
                               ], default="good",string=_("Status"),track_visibility="onchange", help="")
    latitude = fields.Float(string=_("Latitude"), digits=dp.get_precision('asset_managment'),track_visibility="onchange")
    longitude = fields.Float(string=_("Longitude"), digits=dp.get_precision('asset_managment'),track_visibility="onchange")
    link_map = fields.Char(string=_("lien map"), compute="compute_link_map", store=True)
    material_token = fields.Char(string=_("Material token"))
    description = fields.Html(string=_("Description"))
    configuration = fields.Text(string=_("Configuration"))
    account_asset_ref = fields.Char(string=_("Ref Immobilisation"))
    category_id = fields.Many2one("asset.managment.category", string=_("Famille"))
    equipment_id = fields.Many2one("maintenance.equipment", string=_("Equipment"))
    is_maintenance = fields.Boolean(string=_("Peut être maintenue"), default=True)
    is_account_asset = fields.Boolean(string=_("Peut être amorti"), default=True, ) #    is_account_asset = fields.Boolean(string=_("Peut être amorti"), default=True, ) #
    doc_number = fields.Integer(string=_("Doc Number"), compute="_get_attachment_number")
    maintenance_count = fields.Integer(string=_("Nb Maintenance"), compute="_get_maintenance_count")
    qty_available = fields.Float(string=_("Disponible"), related="product_id.product_tmpl_id.qty_available", store=True, track_visibility="onchange",)
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, track_visibility="onchange", help="")

    serial_number = fields.Char(string=_("Numéro de serie"), track_visibility="onchange",)
    model_number = fields.Char(string=_("Modèle"), track_visibility="onchange",)
    mark = fields.Char(string=_("Marque"), track_visibility="onchange",)
    original_value = fields.Float(string="Valeur d'origine", )
    new_original_value = fields.Float(string="VO réevaluée", track_visibility="onchange", )

    acquisition_date = fields.Date(string=_("Date d'acquisition"), track_visibility="onchange", help="")
    commissioning_date = fields.Date(string=_("Date de mise en service"), track_visibility="onchange", help="")
    scrap_date = fields.Date(string=_("Date de mise au rebut"), track_visibility="onchange", help="")
    immatriculation = fields.Char(string=_("Immatriculation"), help="")
    tag_ids = fields.Many2many("asset.managment.tag",string=_("Etiquette"), help="")

    minister_id = fields.Many2one("hr.minister", string=_("Ministère"), index=True)
    department_id = fields.Many2one("hr.department", string=_("Direction"), index=True)
    service_id = fields.Many2one("hr.service", string=_("Structure"), index=True)

    holder_id = fields.Many2one("hr.employee", string=_("Employé Détenteur"),track_visibility="onchange", help="")
    holder_partner_id = fields.Many2one("res.partner", string=_("Détenteur"),track_visibility="onchange", help="")
    purchase_order_id = fields.Many2one("purchase.order", string=_("Achat"),track_visibility="onchange", help="")
    partner_locator_id = fields.Many2one("res.partner", string=_("Partner_map"), track_visibility="onchange", help="")
    request_need_id = fields.Many2one("request.need.asset", string=_("Besoins"), help="")
    asset_attribution_ids = fields.One2many("asset.attribution", "asset_id", string=_("Liste Attribution"), help="")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code", attachment=True, store=True)
    old_ref = fields.Char(string=_("Ref Manuel"))
    active = fields.Boolean(defautl=True, string=_("Archivé"))
    financial_source_id = fields.Many2one("asset.financial.source", string=_("Source de Financement"), help="")
    is_attrib = fields.Boolean(default=False, string=_('Non Attribué'))
    is_re_attrib = fields.Boolean(default=False, string=_('Non Re-Attribué'))

    status_attrib = fields.Char(string=_("Status Attrib"), compute="compute_status", store=True)
    is_asset = fields.Char(string=_("Immobilisé"), compute="compute_is_asset", store=True)

    old_original_value = fields.Float(string=_("Ancien VO"), help="")
    amort_anterieur_value = fields.Float(string=_("Amort Antérieur"), help="")
    new_amort_anterieur_value = fields.Float(string=_("Amort Antérieur Reevalué"), help="")
    duree_restante = fields.Float(string=_("Durée Restante"), help="")
    amort_value_exo = fields.Float(string=_("Valeur Exercice"), help="")
    code_asset = fields.Char(string=_("Code Compte Asset"), compute="_compute_code_asset", store=True)

    delegation_id = fields.Many2one("asset.place.delegation", string=_("Delegation"))
    direction_id = fields.Many2one("asset.place.direction",string=_("Direction"))
    sector_id = fields.Many2one("asset.place.sector", string=_("Secteur"))
    antenna_id = fields.Many2one("asset.place.antenna", string=_("Antenne"))
    status_defini = fields.Char(string=_("Status"))
    type_defini = fields.Char(string=_("Type"))
    acquisition_type = fields.Selection([('purchase',"Achat"),
                                         ('donation',"Donation"),
                                         ('sic',"Production"),
                                         ('tiers',"Affectation Tiers")], default="purchase", string=_("Type d'acquisition"))
    document_id = fields.Many2one("ir.attachment", string=_("PV évaluation"))
    supplier_partner_id = fields.Many2one("res.partner", string=_("Founisseur"),track_visibility="onchange", help="")

    def print_fiche_detenteur(self):
        if self.holder_id:
            return self.env.ref('asset_managment.fiche_detenteur_report').report_action(self.holder_id.id)

    @api.onchange('direction_id')
    def onchange_direction_id(self):
        delegation_lines = None
        delegation_lines = self.env['asset.place.delegation'].search(
            [('direction_id', '=', self.direction_id.id)])
        return {'domain': {'delegation_id': [('id', 'in', delegation_lines.ids)]}}


    @api.onchange('delegation_id')
    def onchange_delegation_id(self):

        if not self.city:
            self.city = self.delegation_id.city

        sector_lines = None
        sector_lines = self.env['asset.place.sector'].search(
            [('delegation_id', '=', self.delegation_id.id)])
        return {'domain': {'sector_id': [('id', 'in', sector_lines.ids)]}}

    @api.onchange('delegation_id', 'direction_id','sector_id')
    def onchange_sector_id(self):
        antenna_lines = None
        antenna_lines = self.env['asset.place.antenna'].search(
            [('sector_id', '=', self.sector_id.id)])
        return {'domain': {'antenna_id': [('id', 'in', antenna_lines.ids)]}}


    @api.onchange('antenna_id')
    def onchange_antenna_id(self):
        if not self.place_now:
            self.place_now = self.antenna_id.name


    @api.depends("category_id","name")
    def _compute_code_asset(self):
        for rec in self:
            if rec.category_id and rec.category_id.account_asset_id:
                rec.code_asset = rec.category_id.account_asset_id.code


    @api.onchange("category_id")
    def onchange_category(self):
        for rec in self:
            if rec.category_id.id == 65:
                rec.is_account_asset = False


    @api.depends("is_attrib","status","write_date","name")
    def compute_status(self):
        for rec in self:
            if rec.is_attrib == True:
                rec.status_attrib = "Attribué"
            else:
                rec.status_attrib = "Non Attribué"

    @api.depends("write_date","status")
    def compute_is_asset(self):
        for rec in self:
            immo_asset = self.env['account.asset'].search([('asset_managment_id','=',rec.id)])
            # asset_run = self.env['asset.running'].search([('asset_id','=',rec.id)])
            if immo_asset or len(immo_asset) != 0:
                rec.is_asset = True
            else:
                rec.is_asset = False

            # if asset_run or len(asset_run) != 0:
            #     rec.is_account_asset = False
            # else:
            #     rec.is_account_asset = False

    def set_all_equipement(self):
        assets = self.env['account.asset'].search([])
        for ass in assets:
            ass.create_update_equipement()
        return {}

    def create_update_equipement(self):
        for rec in self:
            if rec.is_maintenance:
                if rec.equipment_id:
                    rec.equipment_id.write({'name':(self._context.get('vehicle_name',False) or  rec.name),
                                                                      'assign_date':date.today(),
                                                                      'model':rec.model_number,
                                                                      'serial_no': rec.serial_number,
                                                                      'note': rec.description})
                else:
                    equipment = self.env['maintenance.equipment'].create({'name':(self._context.get('vehicle_name',False) or  rec.name),
                                                                          'assign_date':date.today(),
                                                                          'model':rec.model_number,
                                                                          'serial_no': rec.serial_number,
                                                                          'note': rec.description})
                    rec.equipment_id = equipment.id


    def generate_old_ref(self):
        for rec in self:
            cod = ""
            nb = 1
            if not rec.old_ref or len(rec.old_ref) != 0:
                nb = 1
            if rec.id:
                nb = rec.id
            if len(str(nb)) == 1:
                cod = "" + "0000" + str(nb)
            if len(str(nb)) == 2:
                cod = "" + "000" + str(nb)
            if len(str(nb)) == 3:
                cod = "" + "00" + str(nb)
            if len(str(nb)) == 4:
                cod = "" + "0" + str(nb)
            if len(str(nb)) >= 5:
                cod = "" + str(nb)
            rec.old_ref = cod

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        detenteur = ""
        acquisition_date = ""
        commissioning_date = ""
        if self.holder_id:
            detenteur = self.holder_id.name
        if self.acquisition_date:
            acquisition_date = self.acquisition_date.strftime('%d-%m-%Y')
        if self.commissioning_date:
            commissioning_date = self.commissioning_date.strftime('%d-%m-%Y')

        qr.add_data("Nom: "+(self.name or "") +"\n"+
                     "Code: "+ (self.account_asset_ref or self.code) +"\n"+
                    " Date acquisition: "+acquisition_date +"\n"+
                    " Date Mise en service: "+commissioning_date +"\n"+
                    " Description: "+str(self.description or "") +"\n"+
                    " detenteur:"+ detenteur +"\n" +
                    " Status:"+ (self.status or "") + "\n" +
                    " Etat Defini:"+ (self.status_defini or "")  + "\n" +
                    " Categorie:"+ self.category_id.name +  "\n" +
                    " Lieu Actuel/Bureau:"+ (self.place_now or "")  +"\n" +
                    " Direction :"+ (self.delegation_id.name or "")  +"\n" +
                    " Antenne :"+ (self.antenna_id.name or "")  +"\n"
                    )
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def get_patrimoine_reference(self):
        list_all = []
        patrimoines = self.env['asset.managment'].search([] )
        for p in patrimoines:
            p.generate_qr_code()
            list_all.append(p)
        return list_all


    def button_print_asset_reference_qrcode_barcode(self):
        return self.env.ref('asset_managment.report_asset_asset_qr_code').report_action(self.id)

    def set_partner_locator_id(self):
        if self.partner_locator_id:
            self.partner_locator_id.write({'name': self.name,
                                                      'city': self.city,
                                                      'street': self.place_now,
                                                      'country_id': self.country_id.id,
                                                      'type': 'other',
                                                      'partner_latitude': self.latitude,
                                                      'partner_longitude': self.longitude
                                                      })
        else:
            partner = self.env['res.partner'].create({'name': self.name,
                                                      'city': self.city,
                                                      'street': self.place_now,
                                                      'country_id': self.country_id.id,
                                                      'type': 'other',
                                                      'partner_latitude': self.latitude,
                                                      'partner_longitude': self.longitude
                                                      })
            self.write({'partner_locator_id': partner.id})


    active = fields.Boolean('Active', default=True)

    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends("longitude","latitude")
    def compute_link_map(self):
        for rec in self:
            if rec.longitude and rec.latitude:
                rec.link_map = "https://www.google.com/maps/dir//"+str(rec.latitude)+","+str(rec.longitude)


    @api.onchange("product_id")
    def onchange_product_id(self):
        if self.product_id:
            self.image_1920 = self.product_id.image_1920
            if not self.name:
                self.name = self.product_id.name



    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name,}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action


    def _get_maintenance_count(self):
        mtce = self.env['maintenance.request'].search([('equipment_id','=',self.equipment_id.id)])
        self.maintenance_count = len(mtce)

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)

    def action_get_maintenance_request(self):
        # self.create_update_equipement()
        maintenance_action = self.env.ref('maintenance.hr_equipment_request_action_link')
        action = maintenance_action.read()[0]
        action['context'] = {'default_equipment_id': self.equipment_id.id,
                             'default_name': self.name,}
        action['domain'] = str([('equipment_id', '=', self.equipment_id.id)])
        return action

    def action_get_asset_insurance(self):
        maintenance_action = self.env.ref('asset_managment.asset_insurance_action')
        action = maintenance_action.read()[0]
        action['context'] = {'default_asset_ids': [(4, self.id)],
                             'default_asset_categ_ids': [(4, self.category_id.id)],
                             'default_name': "Assurance "+ self.name,}
        action['domain'] = str([('asset_ids', '=', self.id)])
        return action


    def action_get_asset_attribution(self):
        attribution_action = self.env.ref('asset_managment.asset_attribution_action')
        action = attribution_action.read()[0]
        action['context'] = {'default_asset_id': self.id,
                             'default_name': "Attribution "+ self.name or "",
                             }
        action['domain'] = str([('asset_id', 'in', self.ids)])
        return action

    def action_get_asset_running(self):
        running_action = self.env.ref('asset_managment.asset_running_action')
        action = running_action.read()[0]
        action['context'] = {'default_asset_id': self.id,
                             'default_name': self.name or "",
                             }
        action['domain'] = str([('asset_id', 'in', self.ids)])
        return action

    def action_open_quants_lgd(self):
        domain = [('product_id', 'in', self.product_id.ids)]
        hide_location = not self.product_id.user_has_groups('stock.group_stock_multi_locations')
        hide_lot = all([product.tracking == 'none' for product in self.product_id])
        self = self.with_context(hide_location=hide_location, hide_lot=hide_lot)

        # # If user have rights to write on quant, we define the view as editable.
        # if self.user_has_groups('stock.group_stock_manager'):
        #     self = self.with_context(inventory_mode=True)
        #     # Set default location id if multilocations is inactive
        #     if not self.user_has_groups('stock.group_stock_multi_locations'):
        #         user_company = self.env.company
        #         warehouse = self.env['stock.warehouse'].search(
        #             [('company_id', '=', user_company.id)], limit=1
        #         )
        #         if warehouse:
        #             self = self.with_context(default_location_id=warehouse.lot_stock_id.id)
        # Set default product id if quants concern only one product
        if len(self) == 1:
            self = self.with_context(
                default_product_id=self.product_id.id,
                single_product=True
            )
        else:
            self = self.with_context(product_tmpl_id=self.product_id.product_tmpl_id.id)
        ctx = dict(self.env.context)
        ctx.update({'no_at_date': True, 'search_default_on_hand': True})
        return self.env['stock.quant'].with_context(ctx)._get_quants_action(domain)


    def action_get_account_asset(self):
        
        if self.status_attrib == "Non Attribué" and parser.parse(self.acquisition_date.strftime('%Y-%m-%d')) >= parser.parse("2023-06-01"):
            raise exceptions.Warning("Attention, vous ne pouvez immobilisé un patrimoine non attribué")

        account_asset_action = self.env.ref('account_asset.action_account_asset_form')
        action = account_asset_action.read()[0]
        analytic_account_id = False
        if self.sector_id and self.sector_id.analytic_account_id:
            analytic_account_id = self.sector_id.analytic_account_id.id
        if self.antenna_id and self.antenna_id.analytic_account_id:
            analytic_account_id = self.antenna_id.analytic_account_id.id

        action['context'] = {'default_name': self.name,
                             'asset_type': 'purchase',
                             'default_partner_id':self.holder_partner_id.id,
                             'default_asset_managment_id':self.id,
                             'default_journal_id': self.env.ref('asset_managment.immo_account_journal').id,
                             'default_asset_type': 'purchase',
                             'default_original_value': self.original_value,
                             'default_old_original_value': self.old_original_value,
                             'default_new_original_value': self.new_original_value,
                             'default_method': self.category_id.method,
                             'default_method_number': self.category_id.method_number,
                             'default_method_period': self.category_id.method_period,
                             'default_method_progress_factor': self.category_id.method_progress_factor,
                             'default_prorata': False, #self.category_id.prorata
                             'default_acquisition_date': self.acquisition_date,
                             'default_first_depreciation_date': self.commissioning_date,
                             'default_prorata_date': self.commissioning_date,
                             'default_account_asset_id': self.category_id.account_asset_id.id,
                             'default_account_depreciation_id': self.category_id.account_depreciation_id.id,
                             'default_account_depreciation_expense_id': self.category_id.account_depreciation_expense_id.id,
                             'default_journal_id': self.category_id.journal_id.id,
                             'default_direction_id': self.direction_id.id,
                             'default_delegation_id': self.delegation_id.id,
                             'default_sector_id': self.sector_id.id,
                             'default_antenna_id': self.antenna_id.id,
                             'account_analytic_id': analytic_account_id,
                             }
        action['domain'] = str([('asset_managment_id', 'in', self.ids)])

        asset = self.env['account.asset'].search([('asset_managment_id','in',self.ids)])
        action_vals = {
            'name': _('Immobilisation'),
            'domain': [('id', 'in', asset.ids),('asset_type', '=', 'purchase'), ('state', '!=', 'model'), ('parent_id', '=', False)],
            'res_model': 'account.asset',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(asset) == 1:
            action_vals.update({'res_id': asset[0].id, 'view_mode': 'form'})
            action_vals['context'] = action['context']
            return action_vals
        else:
            action_vals = action
        return action_vals

    def create_stage_historique(self):
        for rec in self:
            last_h = False
            last_h_name = False
            duration = 0
            last_historik = self.env['asset.managment.stage.historik'].search([('asset_id','=',rec.id)], order="id desc", limit=1)
            if last_historik:
                last_h = last_historik.current_state
                last_h_name = last_historik.current_state_name
                r = (datetime.now() - last_historik.date_maj)
                duration = round(r.total_seconds()/60)
            st_hist = self.env['asset.managment.stage.historik'].create({'asset_id':rec.id,
                                                                         'name': "Historique "+str(rec.name)+" du "+str(rec.write_date),
                                                                         'date_maj': rec.write_date,
                                                                         'current_state': rec.status,
                                                                         'current_state_name': rec.get_status_name(),
                                                                         'last_state': last_h,
                                                                         'last_state_name': last_h_name,
                                                                         'date': date.today(),
                                                                         'cumul_time_since_last_stage': duration,
                                                                         })


    def get_status_name(self):
        for rec in self:
            if rec.status == "good":
                return "En Marche"
            if rec.status == "bad":
                return "En panne/Défectueux"
            if rec.status == "to_revise":
                return "A reviser"
            if rec.status == "under_reparation":
                return "En réparation"
            if rec.status == "to_sell":
                return "Cedé"
            if rec.status == "to_scrap":
                return "Au rebut"
            return ""

    def write(self, vals):
        if 'status' in vals:
            if vals.get('status') == "good":  # vert
                vals.update({'color': 10})
            if vals.get('status') == "bad":  # rouge
                vals.update({'color': 1})
            if vals.get('status') == "to_revise":  # jaune
                vals.update({'color': 3})
            if vals.get('status') == "under_reparation":  #
                vals.update({'color': 11})
            if vals.get('status') == "to_scrap":  # rouge
                vals.update({'color': 1})

        test_in = False
        if 'status' in vals:
            test_in = True
        res = super(AssetManagment, self).write(vals)
        if test_in:
            self.create_stage_historique()

        if self.acquisition_type not in ['purchase']:
            if not self.document_id:
                raise Warning(_("Vous ne pouvez pas sauvegarder sans attacher le process verbal d'évaluation "))
        return res


    def geo_localize(self):
        # We need country names in English below
        result = None
        if not self.partner_locator_id:
            self.set_partner_locator_id()
        self.with_context(lang='en_US')
        result = self.env.ref("base.partner_admin")._geo_localize(
                self.place_now,
                "",
                self.city,
                self.country_id.name,
                self.country_id.name)

        if result:
            self.write({
                'latitude': result[0],
                'longitude': result[1],
            })
            if self.partner_locator_id:
                self.partner_locator_id.write({'partner_latitude': result[0],
                                               'partner_longitude': result[1],
                                               'city': self.city,
                                              'street': self.place_now,
                                              'country_id': self.country_id.id,
                                              'type': 'other',
                                              'partner_latitude': self.latitude,
                                              'partner_longitude': self.longitude
                                               })
            else:
                partner = self.env['res.partner'].create({'name': self.name,
                                                          'city': self.city,
                                                          'city': self.city,
                                                          'street': self.place_now,
                                                          'country_id': self.country_id.id,
                                                          'type': 'other',
                                                          'partner_latitude': self.latitude,
                                                          'partner_longitude': self.longitude,
                                                          'partner_latitude': result[0],
                                                          'partner_longitude': result[1]
                                                          })
                self.write({'partner_locator_id': partner.id})

        return True

    def separateur_millier(self, n, sep="."):
        s = str(n)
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

    last_purchase = fields.Many2one("purchase.order", string=_("Dernier Achat"))

    def get_last_purchase_product(self, product):
        purcharses = self.env['purchase.order'].search([('state', 'not in', ['draft', 'cancel'])], order="id desc")
        check_in = False
        for p in purcharses:
            if check_in:
                break
            for line in p.order_line:
                if line.product_id.id == product.id:
                    self.last_purchase = p.id
                    check_in = True
                    break
        return {}

    def print_entre_materiel(self):
        self.get_last_purchase_product(self.product_id)
        return self.env.ref('asset_managment.fiche_acquisition_asset_report').report_action(self.id)

class AssetPatrimoineDocumentsLoading(models.Model):
    """
    """

    _inherit = 'ir.attachment'

    @api.model
    def create(self, vals):
        res = super(AssetPatrimoineDocumentsLoading, self).create(vals)
        if res.res_model and res.res_model == "asset.managment":
            if res.res_model and res.res_id:
                obj = self.env[res.res_model].search([('id', '=', res.res_id)])
                if obj:
                    obj.write({'document_id':res.id})
        return res

class AssetManagmentFinancialSource(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.financial.source"
    _description = "Source de Financement"

    name = fields.Char(string=_("Nom"), index=True, help="")
    code = fields.Char(string=_("Code"), index=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)



class AssetManagmentCategory(models.Model):
    """
    Class Asset Managment
    """
    _name = "asset.managment.category"
    _description = "Gestion patrimoine Category"
    _rec_name = "complete_name"

    @api.model
    def create(self, vals_list):
        res = super(AssetManagmentCategory, self).create(vals_list)

        categ = self.env['product.category'].sudo().create({'name':res.name})
        if res.account_asset_id:
            categ.sudo().write({'x_code':res.account_asset_id.code[0:4] })
        res.categ_id = categ.id

        if res.categ_id:
            res.update_code_categ()
        return res


    name = fields.Char(string=_("Nom"), help="")
    complete_name = fields.Char(string=_("Nom Complet"), compute="_compute_complete_name")
    parent_id = fields.Many2one("asset.managment.category", string=_("Parent"))
    categ_id = fields.Many2one("product.category", string=_("Catégorie Article"))
    code = fields.Char(string=_("Code"), help="")
    code_account_asset = fields.Char(string=_("Code Compte"), compute="_compute_code_account_asset", store=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    child_count = fields.Integer(string=_("Nb Sous Activité"), default=0, compute="_compute_child_count", store=True)
    is_parent = fields.Boolean(default=False, string=_("Est un parent"), ) #compute="_compute_child_count", store=True

    @api.depends('name', 'parent_id.complete_name','parent_id.name')
    def _compute_complete_name(self):
        for rec in self:
            if rec.parent_id:
                rec.complete_name = '%s %s / %s' % ("["+(rec.code_account_asset or "")+"]",rec.parent_id.name, rec.name)
            else:
                rec.complete_name = "["+(rec.code_account_asset or "")+"]"+rec.name


    @api.depends('name','account_asset_id')
    def _compute_code_account_asset(self):
        for rec in self:
            if rec.account_asset_id:
                if rec.is_parent:
                    rec.code_account_asset = rec.account_asset_id.code[0:2]
                else:
                    rec.code_account_asset = rec.account_asset_id.code[0:6]


    def set_code_account_asset_all(self):
        categs = self.env['asset.managment.category'].search([])
        for ct in categs:
            ct._compute_code_account_asset()


    def action_get_child_count_tree_view(self):
        categ_action = self.env.ref('asset_managment.asset_managment_category_action')
        action = categ_action.read()[0]
        action['context'] = {'default_parent_id': self.id, }
        action['domain'] = str([('parent_id', 'in', self.ids)])
        return action

    @api.depends("parent_id", "name")
    def _compute_child_count(self):
        for rec in self:
            childs = self.env['asset.managment.category'].search([('parent_id', '=', rec.id)])
            rec.child_count = len(childs)
            if len(childs) != 0:
                rec.is_parent = True


    def set_compute_child_all(self):
        categ_all = self.env['asset.managment.category'].search([])
        for categ in categ_all:
            childs = self.env['asset.managment.category'].search([('parent_id', '=', categ.id)])
            categ.child_count = len(childs)
            if len(childs) != 0:
                categ.is_parent = True
            categ._compute_code_account_asset()

    #defautl account asset field

    method = fields.Selection(
        [('linear', 'Linéraire'),
         ('degressive', 'Dégressif'),
         ('degressive_then_linear', 'Accéléré dégressif')],
        string='Méthode',
        default='linear',
        help="Choose the method to use to compute the amount of depreciation lines.\n"
             "  * Linear: Calculated on basis of: Gross Value / Number of Depreciations\n"
             "  * Degressive: Calculated on basis of: Residual Value * Degressive Factor\n"
             "  * Accelerated Degressive: Like Degressive but with a minimum depreciation value equal to the linear value.")
    method_number = fields.Integer(string='Number of Depreciations',
                                    default=5,
                                   help="The number of depreciations needed to depreciate your asset")
    method_period = fields.Selection([('1', 'Mois'), ('12', 'Année')], string='Number of Months in a Period',
                                    default='12',

                                     help="The amount of time between two depreciations")
    method_progress_factor = fields.Float(string='Degressive Factor',  default=0.3,
                                          states={'draft': [('readonly', False)], 'model': [('readonly', False)]})
    prorata = fields.Boolean(string='Prorata Temporis',
                             help='Indicates that the first depreciation entry for this asset have to be done from the asset date (purchase date) instead of the first January / Start date of fiscal year')

    account_asset_id = fields.Many2one('account.account', string="Compte d'immobilisation",
                                       help="Account used to record the purchase of the asset at its original price.",
                                       domain="[('company_id', '=', company_id)]")
    account_depreciation_id = fields.Many2one('account.account', string='Compte de Dépreciation',
                                              domain="[('internal_type', '=', 'other'), ('deprecated', '=', False), ('company_id', '=', company_id)]",
                                              help="Account used in the depreciation entries, to decrease the asset value.")
    account_depreciation_expense_id = fields.Many2one('account.account', string='Compte de dotation',
                                                      domain="[('internal_type', '=', 'other'), ('deprecated', '=', False), ('company_id', '=', company_id)]",
                                                      help="Account used in the periodical entries, to record a part of the asset as expense.")

    journal_id = fields.Many2one('account.journal', string='Journal',
                                 domain="[('type', '=', 'general'), ('company_id', '=', company_id)]")


    @api.onchange("name","account_asset_id")
    def onchange_account_asset_id(self):
        for rec in self:
            if rec.account_asset_id:
                rec.categ_id.x_code = rec.account_asset_id.code[0:6]

    def update_code_categ(self):
        for rec in self:
            if rec.account_asset_id:
                rec.categ_id.x_code = rec.account_asset_id.code[0:6]


class AssetManagmentTag(models.Model):
    """ """
    _name = "asset.managment.tag"

    name = fields.Char(string=_("Libellé"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class AssetManagmentWizard(models.TransientModel):

    _name = "asset.managment.wizard"

    @api.model
    def _default_asset_ids(self):
        id_asset = self.env.context.get('id_asset',False)
        type = self.env.context.get('type','one')
        if id_asset and type == "one":
            return [(4, id_asset)]
        if type == 'all':
            assets = self.env['asset.managment'].search([])
            return [(6,0 , assets.ids)]
        return self.env.context.get('active_ids',[])


    asset_ids = fields.Many2many("asset.managment", string=_("Patrimoines"), default=_default_asset_ids, help="")

    def get_list_asset_data(self):
        list_all = []
        ligne = []
        cpt = 1
        for line in self.asset_ids:
            line.generate_qr_code()
            ligne.append({'asset':line,
                                 'id': line.id,
                                 'cpt':cpt})
            cpt = cpt + 1
            if cpt == 3:
                list_all.append({'ligne':ligne})
                ligne = []
                cpt = 1

        if len(self.asset_ids) < 3:
            list_all.append({'ligne': ligne})

        # _logger.info("XXXXXXXXXXXXXXX......................"+str(list_all))
        return list_all


    def print_list_qr_code_bare_code(self):
        for rec in self:
            for sv in rec.asset_ids:
                sv.generate_qr_code()
        return self.env.ref('asset_managment.report_asset_asset_qr_code_single').report_action(self.id)


class AssetPlaceDirection(models.Model):

    _name = "asset.place.direction"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Direction Patrimoine"

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), help="")
    city = fields.Char(string=_("Ville"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class AssetPlaceDelegation(models.Model):

    _name = "asset.place.delegation"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Delegation Place  Patrimoine"
    _rec_name = "code"

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), help="")
    direction_id = fields.Many2one("asset.place.direction", string=_("Direction"))
    city = fields.Char(string=_("Ville"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class AssetPlaceSector(models.Model):

    _name = "asset.place.sector"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Sector Place  Patrimoine"

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), help="")
    delegation_id = fields.Many2one("asset.place.delegation", string=_("Delegation"))
    direction_id = fields.Many2one("asset.place.direction", related="delegation_id.direction_id", store=True, string=_("Direction"))
    city = fields.Char(string=_("Ville"))
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class AssetAntenneSector(models.Model):
    _name = "asset.place.antenna"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = "Antenna Place  Patrimoine"

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), help="")
    sector_id = fields.Many2one("asset.place.sector",string=_("Secteur"))
    delegation_id = fields.Many2one("asset.place.delegation",related="sector_id.delegation_id", store=True, string=_("Delegation"))
    direction_id = fields.Many2one("asset.place.direction", related="sector_id.direction_id", store=True, string=_("Direction"))
    city = fields.Char(string=_("Ville"))
    analytic_account_id = fields.Many2one("account.analytic.account", string=_("Compte analytique"), index=True,
                                          help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


















