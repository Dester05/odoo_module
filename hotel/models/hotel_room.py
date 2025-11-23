# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression
from odoo.addons import decimal_precision as dp
from datetime import datetime, timedelta, date
from dateutil import parser
import uuid
import logging

import qrcode
import base64
from io import BytesIO

_logger = logging.getLogger(__name__)

class HotelBatiment(models.Model):

    _name = "hotel.batiment"
    _description = "Hotel Batiment"

    name = fields.Char(string=_("Nom"), help="")
    sequence = fields.Integer(string=_("Séquence"), default=1, help="")
    agence_id = fields.Many2one("res.branch", string=_("Agence"),default=lambda self: self.env.user.branch_id ) #
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


    def set_agency_batiment(self):
        for rec in self:
            rec.write({'agence_id': self.env.user.branch_id.id})
            floors = self.env['hotel.floor'].search([('batiment_id','=',rec.id)])
            for fl in floors:
                fl.write({'agence_id': self.env.user.branch_id.id})
                rooms = self.env['hotel.room'].search([('floor_id','=',fl.id)])
                for room in rooms:
                    room.write({'agence_id': self.env.user.branch_id.id})


class HotelFloor(models.Model):

    _name = "hotel.floor"
    _description = "Floor"

    name = fields.Char("Nom étage", required=True, index=True)
    sequence = fields.Integer(index=True)
    batiment_id = fields.Many2one("hotel.batiment", string=_(""))
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id ) #default=lambda self: self.env.user.branch_id
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)



class HotelRoom(models.Model):

    _name = "hotel.room"
    _description = "Hotel Room"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    _rec_name = "complete_name"

    _order = "name asc"

    complete_name = fields.Char(string=_("Nom Complet"), compute="_compute_complete_name", store=True)

    product_id = fields.Many2one(
        "product.product",
        "Product_id",
        required=True,
        delegate=True,
        tracking=True
    )
    is_surplus_product = fields.Boolean(default=False, string=_("Produit de surplus"))
    floor_id = fields.Many2one(
        "hotel.floor", "N° Etage", help="At which floor the room is located.", tracking=True
    )
    max_adult = fields.Integer()
    max_child = fields.Integer()
    room_categ_id = fields.Many2one(
        "hotel.room.type", "Catégorie Chambre", required=True,
    )
    room_amenities = fields.Many2many(
        "hotel.room.amenities",
        "temp_tab",
        "room_amenities",
        "rcateg_id",
        help="List of room amenities. ",
    )
    status = fields.Selection(
        [("available", "Disponible"),("reserved","Réservé"),  ("occupied", "Occupé"), ("hs", "Hors Service")],
        string=_("status"),
        default="available"
    )
    state = fields.Selection(
        [("libre_salle", "Libre Salle"),("recouche", "Recouche"),  ("libere", "Libéré"), ("libre_propre", "Libre Propre")],
        "Etat",
        default="libre_salle", tracking=True
    )
    capacity = fields.Integer("Capacity", required=True)
    room_line_ids = fields.One2many(
        "folio.room.line", "room_id", string="Ligne reservation de chambre", tracking=True
    )
    product_manager = fields.Many2one("res.users", "Gestionnaire")

    reason = fields.Text(string=_("Raison mise Hors service"), tracking=True, help="")
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    product_token_id = fields.Many2one("product.product",string=_("Product Token"), tracking=True)

    qr_code_token_product = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_token_product_url = fields.Binary("QR Code Url", attachment=True, store=True)
    is_reservation = fields.Boolean(default=False, string=_("Est reservé"))
    #Token Zone
    token_id = fields.Char(string=_("Token ID"), related="product_token_id.token_id")
    barcode = fields.Char(string=_("barcode"), related="product_token_id.barcode")
    room_id = fields.Integer(string=_("Room ID"), related="product_token_id.room_id")
    folio_id = fields.Integer(string=_("Folio ID"), related="product_token_id.folio_id")

    def update_agence_id_product(self):
        rooms = self.env['hotel.room'].search([])
        for r in rooms:
            if r.agence_id:
                r.product_id.write({'agence_id':r.agence_id.id})

    def get_folio(self):
        if self.product_token_id.folio_id != 0 or self.product_token_id.folio_id != False:
            folio = self.env['hotel.folio'].browse(self.product_token_id.folio_id)
            return folio
        return False

    def get_room_status_name(self):
        for rec in self:
            if rec.status == "available":
                return "Disponible"
            if rec.status == "reserved" or rec.is_reservation:
                return "Disponible"
            if rec.status == "occupied":
                return "Occupé"
            if rec.status == "hs":
                return "Hors Service"
            return ""

    def generate_qr_code(self):
        folio_chn = ""
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        if self.product_token_id.folio_id != 0 or self.product_token_id.folio_id != False:
            folio = self.env['hotel.folio'].browse(self.product_token_id.folio_id)
            folio_chn = folio.name+"-"+folio.partner_id.name+"- Solde: "+str(folio.solde_folio)+"- Solde Offert: "+str(folio.solde_folio_offert)

        qr.add_data((self.product_token_id.token_id or "")+"-\n"+(self.product_token_id.barcode or "")+"-\n"+(self.room_categ_id.name or "")+"/"+(self.name or "")+"-\n"+folio_chn)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code_token_product = qr_image
        self.qr_code_token_product_url = qr_image

    def set_product_token(self):
        rooms = self.env['hotel.room'].search([])
        ref = ""
        for r in rooms:
            if r.agence_id:
                ref = r.agence_id.branch_code.upper()
            else:
                ref = r.company_id.name[0:2].upper()
            if not r.product_token_id:


                product = self.env['product.product'].create({'name':'Token - '+r.name,
                                                              'type':'consu',
                                                              'sale_ok': True,
                                                              'available_in_pos':True,
                                                              'list_price':0,
                                                              'purchase_ok': False,
                                                              'istoken_product':True,
                                                              'default_code': ref +"-"+ r.name,
                                                              'categ_id': self.env.ref("hotel.product_category_token_product").id
                                                              })

                r.write({'product_token_id': product.id})
                r.generate_qr_code()
            else:
                r.product_token_id.write({'istoken_product':True,
                                          'default_code': ref,})
                r.generate_qr_code()


    def add_tax_sejour(self):
        rooms = self.env['hotel.room'].search([])
        for r in rooms:
            r.product_id.product_tmpl_id.write({'taxes_id':[(4, 6)]})


    def print_room_token(self):
        for rec in self:
            if rec.status in ['occupied','reserved']:
                rec.generate_qr_code()
                return self.env.ref('hotel.room_token_report').report_action(rec.id)


    @api.model
    def create(self, vals):
        if "room_categ_id" in vals:
            room_categ = self.env["hotel.room.type"].browse(
                vals.get("room_categ_id")
            )
            vals.update({"categ_id": room_categ.product_categ_id.id})
        return super(HotelRoom, self).create(vals)

    @api.constrains("capacity")
    def check_capacity(self):
        for room in self:
            if room.capacity <= 0:
                raise ValidationError(_("Room capacity must be more than 0"))

    @api.depends("name")
    def _compute_complete_name(self):
        for room in self:
            if room.room_categ_id:
                room.complete_name = '%s / %s' % (room.room_categ_id.name, room.name)
            else:
                room.complete_name = room.name

    @api.onchange("isroom")
    def isroom_change(self):
        """
        Based on isroom, status will be updated.
        ----------------------------------------
        @param self: object pointer
        """
        if self.isroom is False:
            self.status = "occupied"
        if self.isroom is True:
            self.status = "available"

    def write(self, vals):
        """
        Overrides orm write method.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        """
        if "room_categ_id" in vals:
            room_categ = self.env["hotel.room.type"].browse(
                vals.get("room_categ_id")
            )
            vals.update({"categ_id": room_categ.product_categ_id.id})
        # if "isroom" in vals and vals["isroom"] is False:
        #     vals.update({"color": 3, "status": "reserved"})
        # if "isroom" in vals and vals["isroom"] is True:
        #     vals.update({"color": 10, "status": "available"})
        if 'status' in vals and vals['status'] == 'hs':
            vals.update({'status':'hs'})
        return super(HotelRoom, self).write(vals)

    def set_room_status_occupied(self):
        """
        This method is used to change the state
        to occupied of the hotel room.
        ---------------------------------------
        @param self: object pointer
        """
        return self.write({"isroom": False, "color": 2})

    def set_room_status_available(self):
        """
        This method is used to change the state
        to available of the hotel room.
        ---------------------------------------
        @param self: object pointer
        """
        return self.write({"isroom": True, "color": 10})


    def set_room_hs(self):
        for rec in self:
            rec.write({'status':'hs','color':1})


    def set_room_available(self):
        for rec in self:
            if rec.status not in ['hs']:
                rec.write({'status':'available','color':10,'state':'libre_salle','is_reservation': False})
                if rec.product_token_id:
                    rec.product_token_id.write({'folio_id':False})

    def set_room_available_after_hs(self):
        for rec in self:
            rec.write({'status':'available','color':10,'state':'libre_salle'})
            if rec.product_token_id:
                rec.product_token_id.write({'folio_id':False})



    def set_room_available_from_folio(self):
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        j = datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d")
        j = j.strftime('%Y-%m-%d') + str(" 05:59:00")
        rooms = self.env['hotel.room'].sudo().search([])
        cpt=0
        for r in rooms:
            r.set_room_available()
            cpt +=1
        folios = self.env['hotel.folio'].search([('state','in',['sent','sale','draft',])], order="id desc") #'done',
        for fl in folios:
            if fl.state in ['draft']:
                for line in fl.room_line_ids:
                    room = self.env['hotel.room'].search(['|', ('product_id', '=', line.product_id.id), ('name', '=', line.product_id.name)])
                    for r in room:
                        if r.status not in ['hs']:
                            r.write({'color':3,'is_reservation':True})
                            if r.product_token_id:
                                r.product_token_id.write({'folio_id':fl.id,'room_id':r.id})
                fl.write({'color':3, 'is_reservation':True})
                # fl.update_compute()

            if fl.state in ['sent','sale']:
                for line in fl.room_line_ids:
                    # line.write({'checkout_date':line.checkout_date.strftime('%Y-%m-%d') + str(" 12:00:00")})
                    # line._onchange_checkout_dates()
                    # fl.update_compute()
                    room = self.env['hotel.room'].search(['|', ('product_id', '=', line.product_id.id), ('name', '=', line.product_id.name)])
                    for r in room:
                        if line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j and r.status not in ['hs'] and not line.room_changed:
                            r.write({'color':1, 'status': "occupied",'state':'recouche'})
                            if r.product_token_id:
                                r.product_token_id.write({'folio_id':fl.id, 'room_id':r.id})

                            line._onchange_checkout_dates()
                            fl.write({'color': 10})
                            # fl.update_compute()



    def set_folio_room_color(self):
        folios = self.env['hotel.folio'].search([('state', 'in', ['sent', 'sale', 'draft'])])  # 'done',
        for fl in folios:
            if fl.state in ['done']:
                fl.write({'color':1})



    def set_room_available_all(self):
        rooms = self.env['hotel.room'].search([])
        for r in rooms:
            if r.status == 'occupied':
                r.write({'status':'available', "color": 5,'state':'libre_salle'}) #"isroom": True,


    def get_list_mail_partner(self):
        res_users = self.env['res.users'].search([])
        partner_to_subscribe = set()
        list_mail = ""
        for rs in res_users:
            if self.env.ref("hotel.group_dex").id in rs.groups_id.ids or self.env.ref(
                    "hotel.group_dg").id in rs.groups_id.ids or self.env.ref("hotel.group_hotel_manager").id in rs.groups_id.ids:
                partner_to_subscribe.add(rs.partner_id.id)
                list_mail = list_mail + str(rs.partner_id.id) + ","
        return list_mail


    def _get_room_line_folio(self):
        value = []
        product = self.env['product.product'].search([('product_tmpl_id', '=', self.product_id.id)])
        value.append(
            (0, 0, {'product_id': product.id,
                    'name': product.name,
                    'display_type': False,
                    'product_uom': product.uom_id.id,
                    'price_unit': self.list_price,
                    'product_uom_qty': 1,
                    'checkin_date': date.today(),
                    'checkout_date': parser.parse(date.today().strftime('%Y-%m-%d')) + timedelta(days=1),
                    })
        )
        return value

    def add_room_to_partner(self):
        context = dict(self.env.context or {})
        context['default_room_line_ids'] = self._get_room_line_folio()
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



class HotelRoomType(models.Model):

    _name = "hotel.room.type"
    _description = "Room Type"

    categ_id = fields.Many2one("hotel.room.type", "Categorie")
    child_ids = fields.One2many(
        "hotel.room.type", "categ_id", "Sous Categories"
    )
    product_categ_id = fields.Many2one(
        "product.category", "Categorie Produit", delegate=True
    )

    agence_id = fields.Many2one("res.branch", string=_("Agence"), ) #default=lambda self: self.env.user.branch_id
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    def create(self, vals):
        if "categ_id" in vals:
            room_categ = self.env["hotel.room.type"].browse(
                vals.get("categ_id")
            )
            vals.update({"parent_id": room_categ.product_categ_id.id})
        return super(HotelRoomType, self).create(vals)

    def write(self, vals):
        if "categ_id" in vals:
            room_categ = self.env["hotel.room.type"].browse(
                vals.get("categ_id")
            )
            vals.update({"parent_id": room_categ.product_categ_id.id})
        return super(HotelRoomType, self).write(vals)

    def name_get(self):
        def get_names(cat):
            """ Return the list [cat.name, cat.categ_id.name, ...] """
            res = []
            while cat:
                res.append(cat.name)
                cat = cat.categ_id
            return res

        return [(cat.id, " / ".join(reversed(get_names(cat)))) for cat in self]

    @api.model
    def name_search(self, name, args=None, operator="ilike", limit=100):
        if not args:
            args = []
        if name:
            # Be sure name_search is symmetric to name_get
            category_names = name.split(" / ")
            parents = list(category_names)
            child = parents.pop()
            domain = [("name", operator, child)]
            if parents:
                names_ids = self.name_search(
                    " / ".join(parents),
                    args=args,
                    operator="ilike",
                    limit=limit,
                )
                category_ids = [name_id[0] for name_id in names_ids]
                if operator in expression.NEGATIVE_TERM_OPERATORS:
                    categories = self.search([("id", "not in", category_ids)])
                    domain = expression.OR(
                        [[("categ_id", "in", categories.ids)], domain]
                    )
                else:
                    domain = expression.AND(
                        [[("categ_id", "in", category_ids)], domain]
                    )
                for i in range(1, len(category_names)):
                    domain = [
                        [
                            (
                                "name",
                                operator,
                                " / ".join(category_names[-1 - i :]),
                            )
                        ],
                        domain,
                    ]
                    if operator in expression.NEGATIVE_TERM_OPERATORS:
                        domain = expression.AND(domain)
                    else:
                        domain = expression.OR(domain)
            categories = self.search(
                expression.AND([domain, args]), limit=limit
            )
        else:
            categories = self.search(args, limit=limit)
        return categories.name_get()


    def get_hotel_room_type(self):
        list_type = []
        room = self.env['hotel.room']
        room.sudo().set_room_available_from_folio()
        rooms = self.env['hotel.room'].sudo().search([('status','not in',['occupied'])])
        for r in rooms:
            if r.room_categ_id.id != 2:
                list_type.append(r.room_categ_id.id)
        return self.sudo().search([('id','in',list_type)])

class HotelRoomAmenitiesType(models.Model):

    _name = "hotel.room.amenities.type"
    _description = "amenities Type"

    amenity_id = fields.Many2one("hotel.room.amenities.type", "Categorie")
    child_ids = fields.One2many(
        "hotel.room.amenities.type", "amenity_id", "Categories Service de chambre"
    )
    product_categ_id = fields.Many2one(
        "product.category", "Categorie Produit", delegate=True
    )

    agence_id = fields.Many2one("res.branch", string=_("Agence"), )  # default=lambda self: self.env.user.branch_id
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    def create(self, vals):
        if "amenity_id" in vals:
            amenity_categ = self.env["hotel.room.amenities.type"].browse(
                vals.get("amenity_id")
            )
            vals.update({"parent_id": amenity_categ.product_categ_id.id})
        return super(HotelRoomAmenitiesType, self).create(vals)

    def write(self, vals):
        if "amenity_id" in vals:
            amenity_categ = self.env["hotel.room.amenities.type"].browse(
                vals.get("amenity_id")
            )
            vals.update({"parent_id": amenity_categ.product_categ_id.id})
        return super(HotelRoomAmenitiesType, self).write(vals)

    def name_get(self):
        def get_names(cat):
            """ Return the list [cat.name, cat.amenity_id.name, ...] """
            res = []
            while cat:
                res.append(cat.name)
                cat = cat.amenity_id
            return res

        return [(cat.id, " / ".join(reversed(get_names(cat)))) for cat in self]

    @api.model
    def name_search(self, name, args=None, operator="ilike", limit=100):
        if not args:
            args = []
        if name:
            # Be sure name_search is symetric to name_get
            category_names = name.split(" / ")
            parents = list(category_names)
            child = parents.pop()
            domain = [("name", operator, child)]
            if parents:
                names_ids = self.name_search(
                    " / ".join(parents),
                    args=args,
                    operator="ilike",
                    limit=limit,
                )
                category_ids = [name_id[0] for name_id in names_ids]
                if operator in expression.NEGATIVE_TERM_OPERATORS:
                    categories = self.search([("id", "not in", category_ids)])
                    domain = expression.OR(
                        [[("amenity_id", "in", categories.ids)], domain]
                    )
                else:
                    domain = expression.AND(
                        [[("amenity_id", "in", category_ids)], domain]
                    )
                for i in range(1, len(category_names)):
                    domain = [
                        [
                            (
                                "name",
                                operator,
                                " / ".join(category_names[-1 - i :]),
                            )
                        ],
                        domain,
                    ]
                    if operator in expression.NEGATIVE_TERM_OPERATORS:
                        domain = expression.AND(domain)
                    else:
                        domain = expression.OR(domain)
            categories = self.search(
                expression.AND([domain, args]), limit=limit
            )
        else:
            categories = self.search(args, limit=limit)
        return categories.name_get()


class HotelRoomAmenities(models.Model):

    _name = "hotel.room.amenities"
    _description = "Room amenities"

    product_id = fields.Many2one(
        "product.product",
        "Produit",
        required=True,
        delegate=True,
    )
    amenities_categ_id = fields.Many2one(
        "hotel.room.amenities.type",
        "Categorie Service de chambre",
        required=True,
    )
    product_manager = fields.Many2one("res.users", "Gestionnaire")

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.model
    def create(self, vals):
        if "amenities_categ_id" in vals:
            amenities_categ = self.env["hotel.room.amenities.type"].browse(
                vals.get("amenities_categ_id")
            )
            vals.update({"categ_id": amenities_categ.product_categ_id.id})
        return super(HotelRoomAmenities, self).create(vals)

    def write(self, vals):
        """
        Overrides orm write method.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        """
        if "amenities_categ_id" in vals:
            amenities_categ = self.env["hotel.room.amenities.type"].browse(
                vals.get("amenities_categ_id")
            )
            vals.update({"categ_id": amenities_categ.product_categ_id.id})
        return super(HotelRoomAmenities, self).write(vals)


