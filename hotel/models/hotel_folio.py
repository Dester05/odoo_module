# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

import time
from datetime import datetime, timedelta, date
from dateutil import parser
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.addons import decimal_precision as dp


from . import config_fr
from . import integerToWord
from . import function

import qrcode
import base64
from io import BytesIO
import logging
_logger = logging.getLogger(__name__)




class FolioRoomLine(models.Model):

    _name = "folio.room.line"
    _description = "Hotel Room Reservation"
    _rec_name = "room_id"

    room_id = fields.Many2one("hotel.room", string=_("Id Chambre"))
    check_in = fields.Datetime(string=_("Date d'enregistrement"), required=True)
    check_out = fields.Datetime(string=_("Date sortie"), required=True)
    folio_id = fields.Many2one("hotel.folio", string=_("N° Folio"))
    status = fields.Selection(string=_("Etat"), related="folio_id.state")


class HotelFolio(models.Model):

    _name = "hotel.folio"
    _description = "hotel folio new"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _rec_name = "order_id"
    _order = "checkin_date desc"

    def name_get(self):
        res = []
        fname = ""
        for rec in self:
            if rec.order_id:
                fname = str(rec.name)+str("["+rec.rooms_name+"]")
                res.append((rec.id, fname))
        return res

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=100):
        if args is None:
            args = []
        args += [("name", operator, name)]
        folio = self.search(args, limit=100)
        return folio.name_get()

    @api.model
    def _get_checkin_date(self):
        # if self._context.get("tz"):
        #     to_zone = self._context.get("tz")
        # else:
        #     to_zone = "UTC"
        # return _offset_format_timestamp1(
        #     time.strftime("%Y-%m-%d 12:00:00"),
        #     DEFAULT_SERVER_DATETIME_FORMAT,
        #     DEFAULT_SERVER_DATETIME_FORMAT,
        #     ignore_unparsable_time=True,
        #     context={"tz": to_zone},
        # )
        return date.today().strftime("%Y-%m-%d 12:00:00")

    @api.model
    def _get_checkout_date(self):
        # if self._context.get("tz"):
        #     to_zone = self._context.get("tz")
        # else:
        #     to_zone = "UTC"
        # tm_delta = timedelta(days=1)
        # return (
        #     datetime.strptime(
        #         _offset_format_timestamp1(
        #             time.strftime("%Y-%m-%d 12:00:00"),
        #             DEFAULT_SERVER_DATETIME_FORMAT,
        #             DEFAULT_SERVER_DATETIME_FORMAT,
        #             ignore_unparsable_time=True,
        #             context={"tz": to_zone},
        #         ),
        #         "%Y-%m-%d %H:%M:%S",
        #     )
        #     + tm_delta
        # )
        tm_delta = date.today() + timedelta(days=1)
        return tm_delta.strftime("%Y-%m-%d 12:00:00")

    date_from = fields.Date(string=_("Date arrivé"), default=date.today(), tracking=True, help="")
    color = fields.Integer(default=3, string=_("Couleur"))
    partner_company_id = fields.Many2one("res.partner", string=_("Société client"),
                                         domain=[('company_type', '=', 'company')], tracking=True, help="")
    is_partner_company = fields.Boolean(String=_("Facturé sur Société client"), default=False)
    is_invoice_extra_customer = fields.Boolean(String=_("Facturé surplus au client"), default=False)
    doc_number = fields.Integer(string=_("Nombre Documents"), compute="_get_attachment_number")
    invoice_number = fields.Integer(string=_("Facture(s)"), compute="_compute_invoice_number", help="")

    payment_amount = fields.Float(string=_("Total"), compute="_compute_amount", store=True, tracking=True,  help="")
    amount_total_folio = fields.Float(string=_("Total Global à payé"), compute="_compute_amount", store=True, tracking=True,  help="")
    solde_folio = fields.Float(string=_("Total à payé"), compute="_compute_amount", store=True, tracking=True,  help="")
    amount_purchase_order = fields.Float(string=_("Total Ordre Achat"), compute="_compute_amount", store=True, tracking=True,  help="")
    old_solde_folio = fields.Float(string=_("Ancien Solde"), compute="_compute_old_solde_folio", store=True,
                                   tracking=True, help="")
    solde_folio_offert = fields.Float(string=_("Solde Offert"), compute="_compute_solde_folio_offert", store=True,
                                      tracking=True, help="")
    code_promo = fields.Char(string="Code Promo")

    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('sent', 'En cours'),
        ('discount', 'Attente remise'),
        ('to_treat', 'A traiter'),
        ('sale', 'Bon Commande'),
        ('done', 'Terminé'),
        ('cancel', 'Annulé'),
    ], string='Status', readonly=True, copy=False, index=True, tracking=True,
        default='draft')

    partner_origin = fields.Char(string=_("Venant de"), tracking=True)
    partner_dest = fields.Char(string=_("Se rendant à"), default=lambda self: self.env.user.branch_id.city, tracking=True)
    nb_person_male = fields.Integer(string=_("Nombre Homme"), default=0)
    nb_person_female = fields.Integer(string=_("Nombre Femme"), default=0)
    nb_person_child = fields.Integer(string=_("Nombre Enfant"), default=0)

    pos_order_folio = fields.Many2many("pos.order", string=_("Depense en Point vente"), tracking=True)
    is_pos_order_compute = fields.Boolean(default=True, string=_("Considéré les commandes POS"), help="" )

    name = fields.Char(
        string=_("Main Courant N°"), readonly=True, index=True, default="New"
    )
    observation = fields.Text(string=_("Observation"), tracking=True)
    order_id = fields.Many2one(
        "sale.order", string=_("Devis"), delegate=True, tracking=True, required=True, ondelete="cascade"
    )

    checkin_date = fields.Datetime(
        string=_("Date engistrement"),
        required=True,
        default=_get_checkin_date,
        tracking=True
    )

    checkin_date_day = fields.Date(string=_("Date Dbut Hébergement"), compute="compute_checkin_date_day", store=True, help="")
    checkout_date = fields.Datetime(
        string=_("Date Sortie"),
        required=True,
        default=_get_checkout_date,
        tracking=True
    )
    checkout_date_probable = fields.Datetime(
        string=_("Date Sortie Probable"),
        required=True,
        default=_get_checkout_date,
        tracking=True
    )
    room_line_ids = fields.One2many(
        "hotel.folio.line",
        "folio_id",
        help="Hotel room reservation detail.",
        tracking=True,
    )
    service_line_ids = fields.One2many(
        "hotel.service.line",
        "folio_id",
        help="Hotel services details provided to"
             "Customer and it will included in "
             "the main Invoice.",
        tracking=True,
    )
    hotel_policy = fields.Selection(
        [
            ("prepaid", "Sur réservation"),
            ("manual", "Lors de l'enregistrement"),
            ("picking", "À la caisse"),
        ],
        string=_("Politique de l'Hotel"),
        default="manual",
        help="Hotel policy for payment that "
             "either the guest has to payment at "
             "booking time or check-in "
             "check-out time.",
    )
    duration = fields.Float(
        "Duration in Days",
        help="Number of days which will automatically "
             "count from the check-in and check-out date. ",
        tracking=True
    )
    hotel_invoice_id = fields.Many2one("account.move", "Invoice", copy=False)
    # invoice_ids = fields.One2many("account.move", "folio_id", "Factures", copy=False)
    duration_dummy = fields.Float("Duration Dummy")
    partner_country_id = fields.Many2one("res.country", string=_("Nationalité client"), compute="_compute_partner_country_id", store=True)

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    work_place_id = fields.Many2one("res.branch.work.place", string='Lieu',
                                    default=lambda self: self.env.user.work_place_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    pdj_offer = fields.Boolean(default=False, string=_("PDJ offert"), tracking=True)
    rooms_name = fields.Char(string=_("Chambres"),compute="_compute_rooms_name", store=True ) #

    nb_sejour_partner = fields.Integer(string=_("Nbre Séjour"), compute="_compute_nb_sejour_partner", store=True)
    cumul_day_partner = fields.Integer(string=_("Nbre Séjour"), compute="_compute_cumul_day_partner", store=True)
    is_reservation = fields.Boolean(default=True, string=_("Est une reservation"))

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)
    is_sieste = fields.Boolean(default=False, string=("Est une sieste"))

    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action

    # def _get_attachment_number(self):
    #     read_group_res = self.env['ir.attachment'].read_group(
    #         [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
    #         ['res_id'], ['res_id'])
    #     attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
    #     for record in self:
    #         record.doc_number = attach_data.get(record.id, 0)

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(self.name+"-"+self.partner_id.name)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image


    def loading_synchroniser_server(self):
        syncs = self.env['hotel.synchronized'].search([], order="id desc")
        for sync in syncs:
            sync.synchronized_data()
            break



    def loading_synchroniser_update(self):
        syncs = self.env['hotel.synchronized'].search([], order="id desc")
        for sync in syncs:

            context = self.env.context.copy()
            context.update({'folio': self.id})
            self.env.context = context

            sync.get_hotel_folio_check_update()
            sync.get_hotel_folio_reservation()
            break

    def loading_synchroniser_this(self):
        syncs = self.env['hotel.synchronized'].search([], order="id desc")
        for sync in syncs:
            context = self.env.context.copy()
            context.update({'folio': self.id})
            self.env.context = context

            sync.hotel_folio_synchronizer_this()
            sync.hotel_folio_line_synchronizer_this()
            break



    @api.depends("partner_id","state")
    def _compute_partner_country_id(self):
        for rec in self:
            if rec.partner_id.country_id:
                rec.partner_country_id = rec.partner_id.country_id.id



    @api.depends("room_line_ids","room_line_ids.room_id")
    def _compute_rooms_name(self):
        chn = ""
        for rec in self:
            for room in rec.room_line_ids:
                if room.room_id:
                    chn = chn + room.room_id.name+"/"
            rec.rooms_name = chn



    @api.constrains("room_line_ids")
    def folio_room_lines(self):
        """
        This method is used to validate the room_lines.
        ------------------------------------------------
        @param self: object pointer
        @return: raise warning depending on the validation
        """
        for rec in self:
            for room_no in rec.room_line_ids.mapped("product_id"):
                for line in rec.room_line_ids:
                    record = line.search(
                        [
                            ("product_id", "=", room_no.id),
                            ("folio_id", "=", rec.id),
                            ("id", "!=", line.id),
                            ("checkin_date", ">=", line.checkin_date),
                            ("checkout_date", "<=", line.checkout_date),
                            ("product_id", "=", room_no.id),
                        ]
                    )

                if record:
                    raise ValidationError(
                        _(
                            """Room Duplicate Exceeded!, """
                            """You Cannot Take Same %s Room Twice!"""
                        )
                        % (room_no.name)
                    )

    @api.depends("checkin_date")
    def compute_checkin_date_day(self):
        for rec in self:
            rec.checkin_date_day = rec.checkin_date.strftime('%Y-%m-%d')

    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_number = attach_data.get(record.id, 0)

    def _compute_solde_folio_offert(self):
        for rec in self:
            som = 0
            pos_list = self.env['pos.order'].search(
                [('partner_id', '=', rec.partner_id.id), ('date_order', '>=', rec.checkin_date),
                 ('date_order', '<=', rec.checkout_date), ('state', 'in', ['paid', 'done', 'invoiced'])])
            for pos in pos_list:
                for payment in pos.payment_ids:
                    if payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_bar').id or payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_recept').id :
                        som += payment.amount
            rec.write({'solde_folio_offert':som})

    def folio_pos_offert_action(self):
        pos_offert_action = self.env.ref('point_of_sale.action_pos_pos_form')
        action = pos_offert_action.read()[0]
        pos_list = self.env['pos.order'].search(
            [('partner_id', '=', self.partner_id.id), ('date_order', '>=', self.checkin_date),
             ('date_order', '<=', self.checkout_date), ('state', 'in', ['paid', 'done', 'invoiced'])])
        pos_list2 = self.env['pos.order'].search(
            [('folio_id', '=', self.id)])
        list_id_pos = []
        for pos in pos_list:
            for payment in pos.payment_ids:
                if payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_bar').id or payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_recept').id :
                    list_id_pos.append(pos.id)
        for pos in pos_list2:
            for payment in pos.payment_ids:
                if payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_bar').id or payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_offert_recept').id :
                    list_id_pos.append(pos.id)
        action['context'] = {'default_partner_id': self.partner_company_id.id}
        action['domain'] = str([('id', '=', list_id_pos)])
        return action

    def folio_invoice_action(self):
        invoice_action = self.env.ref('account.action_move_out_invoice_type')
        action = invoice_action.read()[0]
        action['context'] = {'default_folio_id': self.id,
                             'default_type': 'out_invoice',
                             'default_journal_id': self._get_default_journal(),
                             'default_invoice_origin': self.order_id.name}
        action['domain'] = str(['|',('invoice_origin', '=', self.order_id.name),('invoice_origin', '=', self.order_id.name+"/"+self.name)])
        action['view_id'] = self.env.ref('hotel.view_hotel_purchase_order_form').id,
        return action


    def folio_payment_action(self):
        invoice_action = self.env.ref('account.action_account_payments')
        action = invoice_action.read()[0]
        action['context'] = {'default_folio_id': self.id,
                             'default_amount': self.solde_folio,
                             'default_communication': "Paiement  "+(self.name or " ")+" du "+ date.today().strftime('%d-%m-%Y'),
                             'default_partner_id': self.partner_id.id}
        action['domain'] = str([('folio_id','=',self.id)])
        return action


    def folio_hotel_purchase_order_action(self):
        purchase_order = self.env.ref('hotel.open_hotel_purchase_order_action')
        action = purchase_order.read()[0]
        action['context'] = {'default_folio_id': self.id,
                             'default_partner_id': self.partner_id.id,
                             'default_partner_company_id': self.partner_company_id.id,
                             'default_checkin_date':self.checkin_date,
                             'default_checkout_date':self.checkout_date,
                             }
        action['domain'] = str(['|',('partner_id', '=', self.partner_id.id),('folio_id','=',self.id)])
        return action



    def _compute_invoice_number(self):
        for rec in self:
            invoices = self.env['account.move'].search(['|',('invoice_origin', '=', rec.order_id.name),('invoice_origin', '=', rec.order_id.name+"/"+rec.name)])
            rec.invoice_number = len(invoices)

    def button_print_invoice(self):
        invoices = self.env['account.move'].search(
            [('folio_id', '=', self.id), ('move_type', 'in', ['out_invoice', 'out_refund'])])
        for invoice in invoices:
            return self.env.ref('sale_hotel.sale_maj_invoice2_report').report_action(invoice.id)



    @api.depends("write_date","order_id","room_line_ids","service_line_ids")
    def _compute_amount(self):

        total_depot = 0
        total_payment_loge = 0
        for rec in self:
            total_depot = 0
            total_payment_loge = 0
            partner = rec.partner_id
            if rec.is_partner_company:
                partner = rec.partner_company_id
            payment = self.env['account.payment'].search([('folio_id','=',rec.id),('state','in',['posted','reconciled'])]) #,('date','>=',rec.checkin_date),('date','<=',rec.checkout_date)
            for p in payment:
                if p.payment_type == "inbound":
                    total_depot += p.amount
                else:
                    total_depot -= p.amount
            rec.payment_amount = total_depot
            pos_order = self.env['pos.order'].search([('partner_id','=',partner.id),('date_order','>=',rec.checkin_date),('date_order','<=',rec.checkout_date),('state','in',['paid','done','invoiced'])])

            #Get Paiment POS Partner
            for pos in self.pos_order_folio:
                if rec.is_pos_order_compute:
                    for payment in pos.payment_ids:
                        if payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id or payment.payment_method_id.id == self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id or payment.payment_method_id.id == 3:
                            total_payment_loge += payment.amount

            if rec.amount_tax < 0 and rec.amount_untaxed == 0:
                rec.amount_total_folio = (-1) * rec.amount_total + total_payment_loge
            else:
                rec.amount_total_folio = rec.amount_total + total_payment_loge

            rec.solde_folio = rec.amount_total_folio - total_depot

            invoices = self.env['account.move'].search([('folio_id','=',rec.id),('state','in',['posted'])])
            test_in = False
            for inv in invoices:
                if inv.state != "posted":
                    test_in = True
            # if test_in == False:
            #     rec.solde_folio = rec.solde_folio

            purchase_order = self.env['hotel.purchase.order'].search([('folio_id','=',rec.id)])
            total = 0
            for p in purchase_order:
                total += p.amount_total
            rec.amount_purchase_order = total


    def _compute_old_solde_folio(self):
        for rec in self:
            folio = self.env['hotel.folio'].search([('partner_id','=',rec.partner_id.id),('state','in',['done','sale','sent','to_treat'])])
            som = 0
            for f in folio:
                if rec and rec.state not in ['draft'] and f.id < rec.id:
                    som += f.solde_folio
            rec.old_solde_folio = som


    @api.onchange("checkout_date", "checkin_date")
    def onchange_dates(self):
        """
        This method gives the duration between check in and checkout
        if customer will leave only for some hour it would be considers
        as a whole day.If customer will check in checkout for more or equal
        hours, which configured in company as additional hours than it would
        be consider as full days
        --------------------------------------------------------------------
        @param self: object pointer
        @return: Duration and checkout_date
        """
        configured_addition_hours = (
            self.warehouse_id.company_id.additional_hours
        )
        myduration = 0
        if self.checkout_date and self.checkin_date:
            dur = self.checkin_date - self.checkin_date
            sec_dur = dur.seconds
            if (not dur.days and not sec_dur) or (dur.days and not sec_dur):
                myduration = dur.days
            else:
                myduration = dur.days + 1
            # To calculate additional hours in hotel room as per minutes
            if configured_addition_hours > 0:
                additional_hours = abs((dur.seconds / 60) / 60)
                if additional_hours >= configured_addition_hours:
                    myduration += 1
        self.duration = myduration
        self.duration_dummy = self.duration

    @api.model
    def create(self, vals):
        """
        Overrides orm create method.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        @return: new record set for hotel folio.
        """
        if not "service_line_ids" and "folio_id" in vals:
            tmp_room_lines = vals.get("room_line_ids", [])
            vals["order_policy"] = vals.get("hotel_policy", "manual")
            vals.update({"room_line_ids": []})
            folio_id = super(HotelFolio, self).create(vals)
            for line in tmp_room_lines:
                line[2].update({"folio_id": folio_id.id})
            vals.update({"room_line_ids": tmp_room_lines})
            folio_id.write(vals)
        else:
            if not vals:
                vals = {}
            vals["duration"] = vals.get("duration", 0.0) or vals.get(
                "duration_dummy", 0.0
            )
            folio_id = super(HotelFolio, self).create(vals)
            folio_room_line_obj = self.env["folio.room.line"]
            h_room_obj = self.env["hotel.room"]
            try:
                for rec in folio_id:
                    if not rec.reservation_id:
                        for room_rec in rec.room_line_ids:
                            room = h_room_obj.search(
                                [("product_id", "=", room_rec.product_id.id)]
                            )
                            room.write({'color':3,'status':'reserved'})
                            vals = {
                                "room_id": room.id,
                                "check_in": rec.checkin_date,
                                "check_out": rec.checkout_date,
                                "folio_id": rec.id,
                            }
                            folio_room_line_obj.create(vals)
            except Exception:
                for rec in folio_id:
                    for room_rec in rec.room_line_ids:
                        room = h_room_obj.search(
                            [("product_id", "=", room_rec.product_id.id)]
                        )
                        room.write({'color':3,'status':'reserved'})
                        vals = {
                            "room_id": room.id,
                            "check_in": rec.checkin_date,
                            "check_out": rec.checkout_date,
                            "folio_id": rec.id,
                        }
                        folio_room_line_obj.create(vals)

        if "is_invoice_extra_customer" in vals and vals.get("is_invoice_extra_customer") == True:
            service = self.env.ref("hotel.hotel_service_surplus")

            folio_line_service = {
                'folio_id': folio_id,
                'product_id': service.id,
                'name': service.product_id.name,
                'product_uom_qty': 0,
                'price_unit': service.product_id.list_price,
            }

            self.env['hotel.service.line'].create(folio_line_service)

        return folio_id

    def write(self, vals):
        """
        Overrides orm write method.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        """
        product_obj = self.env["product.product"]
        h_room_obj = self.env["hotel.room"]
        folio_room_line_obj = self.env["folio.room.line"]
        for rec in self:
            rooms_list = [res.product_id.id for res in rec.room_line_ids]
            if vals and vals.get("duration_dummy", False):
                vals["duration"] = vals.get("duration_dummy", 0.0)
            else:
                vals["duration"] = rec.duration
            room_lst = [
                folio_rec.product_id.id for folio_rec in rec.room_line_ids
            ]
            new_rooms = set(room_lst).difference(set(rooms_list))
            if len(list(new_rooms)) != 0:
                room_list = product_obj.browse(list(new_rooms))
                for rm in room_list:
                    room_obj = h_room_obj.search([("name", "=", rm.name)])
                    room_obj.write({"isroom": False})
                    vals = {
                        "room_id": room_obj.id,
                        "check_in": rec.checkin_date,
                        "check_out": rec.checkout_date,
                        "folio_id": rec.id,
                    }
                    folio_room_line_obj.create(vals)
            if not len(list(new_rooms)):
                room_list_obj = product_obj.browse(rooms_list)
                for room in room_list_obj:
                    room_obj = h_room_obj.search(
                        [("product_id", "=", room.id)]
                    )
                    room_obj.write({"isroom": False})
                    room_vals = {
                        "room_id": room_obj.id,
                        "check_in": rec.checkin_date,
                        "check_out": rec.checkout_date,
                        "folio_id": rec.id,
                    }
                    folio_romline_rec = folio_room_line_obj.search(
                        [("folio_id", "=", rec.id)]
                    )
                    folio_romline_rec.write(room_vals)

        if "is_invoice_extra_customer" in vals and vals.get("is_invoice_extra_customer") == True:

            service = self.env.ref("hotel.hotel_service_surplus")



            folio_line_service = {
                'folio_id': self.id,
                'product_id': service.product_id.id,
                'name': service.name,
                'product_uom_qty': 0,
                'price_unit': service.product_id.list_price,
            }

            obj_surplus_service = self.env['hotel.service.line'].search([('folio_id', '=', self.id), ('product_id', '=', service.product_id.id)])


            if not obj_surplus_service:
                self.env['hotel.service.line'].create(folio_line_service)


        if "is_invoice_extra_customer" in vals and vals.get("is_invoice_extra_customer") == False:
            service = self.env.ref("hotel.hotel_service_surplus")
            obj_surplus_service = self.env['hotel.service.line'].search([('folio_id','=',self.id),('product_id','=',service.product_id.id)])
            for ob in obj_surplus_service:
                vals.update({'service_line_ids':[(2,ob.id)]})

        if "room_line_ids" in vals:
            for value in vals.get('room_line_ids'):
                if len(value) >= 3 and value[2] and "checkout_date" in value[2]:
                    vals.update({'color': 10,'checkout_date':value[2].get('checkout_date')})

                if len(value) >= 3 and value[2] and "product_uom_qty" in value[2] and "price_unit" not in value[2]:
                    fline = self.env['hotel.folio.line'].search([('id','=',value[1])], limit = 1)
                    if fline:
                        pu_back = fline.price_unit
                        value[2].update({'price_unit': pu_back})

        # if "amount_total_folio" in vals:
        #     if vals.get('amount_total_folio') > self.amount_purchase_order and self.is_partner_company:
        #         self.env.user.notify_warning(
        #             message="ATTENTION, LE TOTAL DE L'HEBERGEMENT EST DEJA SUPERIEUR AU MONTANT ORDRE D'ACHAT INDIQUE",
        #             title="ATTENTION", sticky="red")  # Envoie notification popup

        return super(HotelFolio, self).write(vals)


    def add_pos_order_folio(self):
        self.env['pos.order'].set_partner_folio_pos_session_open()
        lis_id = []
        for pos in self.pos_order_folio:
            self.write({'pos_order_folio': [(3, pos.id)]})
        pos_list = self.env['pos.order'].search(
            [('partner_id', '=', self.partner_id.id), ('date_order', '>=', self.checkin_date),
             ('date_order', '<=', self.checkout_date), ('state', 'in', ['paid', 'done', 'invoiced'])])
        for pos in pos_list:
            for payment in pos.payment_ids:
                if payment.payment_method_id.id in [self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id,3]:
                    for p in pos:
                        if self.is_pos_order_compute:
                            lis_id.append(p.id)
                    # self.write({'pos_order_folio':[(6, 0, lis_id)]})

        pos_list_2 = self.env['pos.order'].search([('folio_id', '=', self.id), ('state', 'in', ['paid', 'done', 'invoiced'])])
        for pos in pos_list_2:
            for payment in pos.payment_ids:
                if payment.payment_method_id.id in [self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id, 3]:
                    for p in pos:
                        if self.is_pos_order_compute:
                            lis_id.append(p.id)

        self.write({'pos_order_folio':[(6, 0, lis_id)]})


    def get_amount_add_pos(self):
        total = 0
        for rec in self:
            for line in rec.pos_order_folio:
                total += line.amount_total
        return total

    def get_amount_add_pos_surplus_partner(self):
        total = 0
        for rec in self:
            for line in rec.pos_order_folio:
                if not line.is_surplus_folio:
                    total += line.amount_total
        return total

    def get_amount_services(self):
        total = 0
        for rec in self:
            for line in rec.service_line_ids:
                total += line.price_unit * line.product_uom_qty * (1-line.discount/100)
        return total


    @api.model
    def add_pos_order_folio_(self):
        lis_id = []
        for pos in self.pos_order_folio:
            self.write({'pos_order_folio': [(3, pos.id)]})
        for rec in self:
            pos = self.env['pos.order'].search(
                [('partner_id', '=', rec.partner_id.id), ('date_order', '>=', rec.checkin_date),
                 ('date_order', '<=', rec.checkout_date),('state','in',['paid','done','invoiced'])])
            for p in pos:
                for payment in pos.payment_ids:
                    if payment.payment_method_id.id in [self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id, 3]:
                        if rec.is_pos_order_compute:
                            lis_id.append(p.id)
            rec.write({'pos_order_folio':[(6, 0, lis_id)]})


    def check_folio_date_out_today(self):
        j = date.today().strftime('%Y-%m-%d')
        j_v_in = j + str(" 00:00:00")
        j_v_out = j + str(" 23:59:00")
        folio_list = self.env['hotel.folio'].search([('state', 'not in', ['done'])])
        for folio in folio_list:
            for folio_line in folio.room_line_ids:
                if folio_line.checkout_date.strftime('%Y-%m-%d') == j:
                    folio.write({'color':11})
        # self.env.user.notify_info(message="actualisation folio", title="LOADING FOLIO END", sticky="red")  # Envoie notification popup

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        """
        When you change partner_id it will update the partner_invoice_id,
        partner_shipping_id and pricelist_id of the hotel folio as well
        ---------------------------------------------------------------
        @param self: object pointer
        """
        if self.partner_id:

            partner_rec = self.env["res.partner"].browse(self.partner_id.id)
            if self.is_partner_company:
                partner_rec = self.env["res.partner"].browse(self.partner_company_id.id)
            order_ids = [folio.order_id.id for folio in self]
            self.update(
                {
                    "partner_invoice_id": partner_rec.id,
                    "partner_shipping_id": partner_rec.id,
                    "pricelist_id": partner_rec.property_product_pricelist.id,
                }
            )


            if not order_ids:
                raise ValidationError(
                    _("No Order found for  %s !") % (self.partner_id.name)
                )
        if not self.pricelist_id:
            self.pricelist_id = self.env['product.pricelist'].search([], order="id asc", limit=1).id


    def action_done(self):
        for rec in self:
            rec.partner_id.write({'folio':False,'room':False})
            rec.write({"state": "done","color":1})


    def action_open(self):
        for rec in self:
            rec.partner_id.write({'folio': rec.name, 'room': rec.rooms_name})
            rec.write({"state": "sent","color":10})
            invoices = self.env['account.move'].search([('folio_id','=',rec.id)])
            for inv in invoices:
                if inv.state in ['draft']:
                    inv.button_cancel()
                if inv.state in ['posted']:
                    inv.button_draft()
                    inv.button_cancel()

    def action_sale(self):
        for rec in self:
            rec.write({"state": "sale", "color": 10})

    def action_to_treat(self):
        for rec in self:
            rec.write({"state": "to_treat", "color": 8})


    def action_cancel(self):
        """
        @param self: object pointer
        """
        if not self.order_id:
            raise UserError(_("Order id is not available"))
        self.invoice_ids.write({"state": "cancel"})
        self.write({'state':'cancel','color':1})

        for order in self:
            order.write({'checkout_date':datetime.now(),'checkout_date_probable':datetime.now()})
            for line in order.room_line_ids:
                line.set_room_available()
        self.partner_id.write({'folio':False,'room':False})
        return self.order_id.action_cancel()


    def action_confirm(self):
        self.update_compute()
        for rec in self:
            if not rec.partner_id.phone or not rec.partner_id.birthday or not rec.partner_id.identification or not rec.partner_id.place_birthday:
                raise UserError(_("Veuillez renseigner la fiche police du client"))

        for order in self.order_id:
            order.state = "sale"
            if not order.analytic_account_id:
                for line in order.order_line:
                    if line.product_id.invoice_policy == "cost":
                        order._create_analytic_account()
                        break
        config_parameter_obj = self.env["ir.config_parameter"]
        if config_parameter_obj.sudo().get_param("sale.auto_done_setting"):
            self.order_id.action_done()
        self.write({'color':1,'state':'sale'})
        self.partner_id.write({'folio':False,'room':False})
        for order in self:
            order.write({'checkout_date':datetime.now(),'checkout_date_probable':datetime.now()})
            for line in order.room_line_ids:
                # if line.checkout_date.strftime('%Y-%m-%d') >= date.today().strftime('%Y-%m-%d'):
                #     line.write({'checkout_date':datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
                line.set_room_available()
        self.delete_calendar_event()


    def delete_calendar_event(self):
        for rec in self:
            for line in rec.room_line_ids:
                event_exist = self.env["calendar.event"].search([('folio_line_id', '=', line.id)])
                for event in event_exist:
                    event.sudo().unlink()


    def create_calendar_event(self):
        for rec in self:
            list_partner = []
            res_users = self.env['res.users'].search([])
            # for rs in res_users:
            #     if self.env.ref("hotel.group_hotel_user").id in rs.groups_id.ids or self.env.ref("hotel.group_dex").id in rs.groups_id.ids:
            #         list_partner.append(rs.partner_id.id)
            list_partner.append(rec.user_id.partner_id.id)
            for line in rec.room_line_ids:
                event_exist = self.env["calendar.event"].search([('folio_line_id', '=', line.id)])
                if event_exist:
                    if line.folio_id.state in ['draft']:# and line.checkin_date >= datetime.now():
                        list_partner.append(line.folio_id.partner_id.id)
                        event_exist.sudo().write({'description':line.folio_id.observation,
                                           'user_id': line.folio_id.user_id.id,
                                           'location': line.folio_id.agence_id.name,
                                           'start':line.checkin_date,
                                           'stop':line.checkout_date,
                                           'privacy': 'public',
                                           'show_as': 'free',
                                           'folio_id': line.folio_id.id,
                                           'folio_line_id': line.id,
                                           'partner_ids':[(6,0, list_partner)],
                                           'name':  "Hebergement CH-"+ (line.room_id.name or "") +" - "+ line.folio_id.partner_id.name or "" })

                    if line.folio_id.state in ['sent']:# and line.checkin_date >= datetime.now():
                        list_partner.append(line.folio_id.partner_id.id)
                        event_exist.sudo().write({'description':line.folio_id.observation,
                                           'user_id': line.folio_id.user_id.id,
                                           'location': line.folio_id.agence_id.name,
                                           'start':line.checkin_date,
                                           'stop':line.checkout_date,
                                           'privacy': 'public',
                                           'show_as': 'free',
                                           'folio_id': line.folio_id.id,
                                           'folio_line_id': line.id,
                                           'partner_ids':[(6,0, list_partner)],
                                           'name':  "Hebergement CH-"+ (line.room_id.name or "") +" - "+ line.folio_id.partner_id.name or "" })
                else:
                    if line.folio_id.state in ['sent']:# and line.checkin_date >= datetime.now():
                        list_partner.append(line.folio_id.partner_id.id)
                        calendar_event = self.env["calendar.event"].sudo().create({'description':line.folio_id.observation,
                                                       'user_id': line.folio_id.user_id.id,
                                                       'location': line.folio_id.agence_id.name,
                                                       'start':line.checkin_date,
                                                       'stop':line.checkout_date,
                                                       'privacy': 'public',
                                                       'show_as': 'free',
                                                        'folio_id': line.folio_id.id,
                                                        'folio_line_id': line.id,
                                                       'partner_ids':[(6,0, list_partner)],
                                                                            'name': "Hebergement CH-"+ (line.room_id.name or "") +" - "+ line.folio_id.partner_id.name or ""})
                    if line.folio_id.state in ['draft']: # and line.checkin_date >= datetime.now():
                        list_partner.append(line.folio_id.partner_id.id)
                        calendar_event = self.env["calendar.event"].sudo().create({'description':line.folio_id.observation,
                                                       'user_id': line.folio_id.user_id.id,
                                                       'location': line.folio_id.agence_id.name,
                                                       'start':line.checkin_date,
                                                       'stop':line.checkout_date,
                                                       'privacy': 'public',
                                                       'show_as': 'free',
                                                        'folio_id': line.folio_id.id,
                                                        'folio_line_id': line.id,
                                                       'partner_ids':[(6,0, list_partner)],
                                                                            'name':  "Hebergement CH-"+ (line.room_id.name or "") +" - "+ line.folio_id.partner_id.name or "" })



    def set_rooms_line_available(self):
        for order in self:
            for line in order.room_line_ids:
                line.set_room_available()
            order.write({'color': 1})

    def set_room_available_from_folio(self):
        # j = parser.parse(date.today().strftime('%Y-%m-%d'))
        j = datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d")
        j = j.strftime('%Y-%m-%d') + str(" 05:59:00")
        rooms = self.env['hotel.room'].search([('agence_id', '=', self.agence_id.id)])
        for r in rooms:
            if r.status not in ['hs']:
                r.set_room_available()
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

    # def set_room_available_from_folio(self):
    #     j = datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d")
    #     j = j.strftime('%Y-%m-%d') + str(" 05:59:00")
    #     rooms = self.env['hotel.room'].search([('agence_id','=',self.agence_id.id)])
    #     for r in rooms:
    #         if r.status not in ['hs']:
    #             r.set_room_available()
    #
    #     folios = self.env['hotel.folio'].search([('state','in',['sent','sale'])])
    #     for fl in folios:
    #         for line in fl.room_line_ids:
    #             room = self.env['hotel.room'].search(['|', ('product_id', '=', line.product_id.id), ('name', '=', line.product_id.name)])
    #             for r in room:
    #                 if line.checkout_date.strftime("%Y-%m-%d %H:%M:%S") >= j  and r.status not in ['hs']:
    #                     r.write({'color':1, 'status': 'occupied'})
    #                     if r.product_token_id:
    #                         r.product_token_id.write({'folio_id':fl.id})



    def set_color_red(self):
        for rec in self:
            rec.write({'color': 1})


    def confirm_folio(self):
        # SET ROOM OCCUPIED
        h_room_obj = self.env["hotel.room"]
        for rec in self:
            if not rec.partner_id.phone or not rec.partner_id.birthday or not rec.partner_id.identification or not rec.partner_id.place_birthday:
                raise UserError(_("Veuillez renseigner la fiche police du client"))

            if len(rec.room_line_ids) == 0:
                raise UserError(_("Attention, vous ne pouvez pas confirmer une folio sans ligne de chambre !!"))

            for room_rec in rec.room_line_ids:
                if room_rec.room_id.status in ['occupied']:
                    raise UserError(_("Attention, vous ne pouvez pas confirmer une folio sur une ligne de chambre déjà occupée !!"))

                prod = room_rec.product_id.name
                room_obj = h_room_obj.search([("name", "=", prod)])
                room_obj.write({"status": 'occupied', 'color': 10, })
                if room_obj.product_token_id:
                    room_obj.product_token_id.write({'folio_id':self.id})
                break
        self.write({'color': 10, 'state': 'sent','is_reservation':False})
        self.partner_id.write({'folio':self.name,'room':self.rooms_name})
        seq_chn = self.env["ir.sequence"].next_by_code("hotel.folio")

        if self.partner_id and self.partner_id.name:
            self.partner_id.name.upper()
        self.name = seq_chn[0:5]+"/"+self.env.user.branch_id.code+"/"+seq_chn[6:len(seq_chn)]
        self.generate_qr_code()
        self.create_calendar_event()


    def action_cancel_draft(self):
        """
        @param self: object pointer
        """
        if not len(self._ids):
            return False
        query = "select id from sale_order_line \
        where order_id IN %s and state=%s"
        self._cr.execute(query, (tuple(self._ids), "cancel"))
        cr1 = self._cr
        line_ids = map(lambda x: x[0], cr1.fetchall())
        self.write({"state": "draft", "invoice_ids": []})
        sale_line_obj = self.env["sale.order.line"].browse(line_ids)
        sale_line_obj.write(
            {
                "invoiced": False,
                "state": "draft",
                "invoice_lines": [(6, 0, [])],
            }
        )
        self.partner_id.write({'folio':False,'room':False})
        return True

    def print_room_token(self):
        for room in self.room_line_ids:
            if room.room_id.status in ['occupied']:
                return self.env.ref('hotel.room_token_report').report_action(room.room_id.id)


    def _get_default_journal(self):
        journal_domain = [
            ('type', '=', 'sale'),
            ('company_id', '=', self.company_id.id),
        ]
        default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
        return default_journal_id.id


    def action_create_invoice_pos_regular(self):
        if self.get_amount_add_pos_surplus_partner() != 0:
            # Facture pos regular
            partner = self.partner_id
            if self.is_partner_company:
                partner = self.partner_company_id
            invoice_date = self.checkout_date.strftime('%Y-%m-%d')
            for line in self.room_line_ids:
                invoice_date = line.checkout_date.strftime('%Y-%m-%d')

            invoice = self.env['account.move'].create({'partner_id': partner.id,
                                                       'invoice_date': invoice_date,
                                                       'invoice_date_due': invoice_date,
                                                       'move_type': 'out_invoice',
                                                       'currency_id': partner.currency_id.id,
                                                       'invoice_origin': self.order_id.name+"/"+self.name,
                                                       'folio_id': self.id,
                                                       'ref': "Facture régulateur paiement " + (
                                                               self.name or " ") + " du " + self.checkout_date.today().strftime(
                                                           '%d-%m-%Y'),
                                                       'invoice_payment_term_id': self.order_id.payment_term_id.id,
                                                       'journal_id': self._get_default_journal(),
                                                       'company_id': self.company_id.id,
                                                       })
            cpt = 1
            invoice.write({'invoice_line_ids': [(0, 0, {'product_id': self.env.ref("hotel.product_product_pos_regular").id,
                                                        'name': self.env.ref("hotel.product_product_pos_regular").name,
                                                        'quantity': 1,
                                                        'product_uom_id': self.env.ref("hotel.product_product_pos_regular").uom_id.id,
                                                        'price_unit': self.get_amount_add_pos_surplus_partner(),
                                                        'discount': 0,
                                                        'account_id': self.env.ref("hotel.product_product_pos_regular").categ_id.property_account_income_categ_id.id,
                                                        'move_id': invoice.id,
                                                        'item': cpt,
                                                        'display_type': 'product',
                                                        })]})
            invoice._compute_amount()




    def action_create_invoice(self):
        list_invoice_ids = []
        self.add_pos_order_folio()
        partner = self.partner_id
        if self.is_partner_company:
            partner = self.partner_company_id

        invoice_date = self.checkout_date.strftime('%Y-%m-%d')
        for line in self.room_line_ids:
            invoice_date = line.checkout_date.strftime('%Y-%m-%d')

        #Facture normal pour client payeur principal
        invoice = self.env['account.move'].create({'partner_id':  partner.id,
                                                   'invoice_date': invoice_date,
                                                   'invoice_date_due': invoice_date,
                                                   'move_type': 'out_invoice',
                                                   'currency_id': partner.currency_id.id,
                                                   'invoice_origin': self.order_id.name,
                                                   'folio_id': self.id,
                                                   'ref': "Facture  "+(self.name or " ")+" du "+ date.today().strftime('%d-%m-%Y'),
                                                   'invoice_payment_term_id': self.order_id.payment_term_id.id,
                                                   'journal_id': self._get_default_journal(),
                                                   'company_id': self.company_id.id,
                                                   })

        list_invoice_ids.append(invoice.id)

        invoice.write({'invoice_line_ids': [(0, 0, {'name': "ROOM SECTION",
                                                    'display_type': 'line_section',
                                                    'move_id': invoice.id,
                                                    'item': 1,
                                                    'product_id':False,
                                                    'price_unit':False,
                                                    'account_id': False
                                                    }
                                             )]})
        cpt=1
        for line in self.room_line_ids:
            room = self.env['hotel.room'].search([('product_id', '=', line.product_id.id)])
            if not room.is_surplus_product:
                invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                            'name': line.name,
                                                            'quantity': line.product_uom_qty,
                                                            'product_uom_id': line.product_uom.id,
                                                            'price_unit': line.price_unit,
                                                            'discount': line.discount,
                                                            'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                            'move_id': invoice.id,
                                                            'tax_ids': [(6,0,line.tax_id.ids)],
                                                            'item': cpt,
                                                            'display_type': 'product',
                                                            })]})

            cpt +=1
            invoice._compute_amount()

        invoice.write({'invoice_line_ids': [(0, 0, {'name': "SERVICES SECTION",
                                                    'display_type': 'line_section',
                                                    'move_id': invoice.id,
                                                    'item': 2,
                                                    'product_id':False,
                                                    'price_unit':False,
                                                    'account_id': False
                                                    }
                                             )]})
        cpt = 1
        for line in self.service_line_ids:
            service = self.env['hotel.services'].search([('product_id', '=', line.product_id.id)])
            if not service.is_surplus_product:
                invoice.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                            'name': line.name,
                                                            'quantity': line.product_uom_qty,
                                                            'product_uom_id': line.product_uom.id,
                                                            'price_unit': line.price_unit,
                                                            'discount': line.discount,
                                                            'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                            'move_id': invoice.id,
                                                            'tax_ids': [(6,0,line.tax_id.ids)],
                                                            'item': cpt,
                                                            'display_type': 'product',
                                                            })]})
                cpt +=1
            invoice._compute_amount()

            invoice.write({'narration': "Les modes de paiement sont :\n"
                                        "- les chèques de banque certifiés,  - Orange Money, \n "
                                        "- les virements bancaires, - MTN Mobile Money, \n "
                                        "- les espèces à la réception de l'hôtel.\n"})
        # Add Paiment POS Partner In Invoice
        for pos in self.pos_order_folio:
            if not pos.is_surplus_folio:
                for payment in pos.payment_ids:
                    if payment.payment_method_id.id in [self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id,3]:
                        pos_order_folio = self.env['hotel.folio.pos.order'].search([('pos_order_id','=',pos.id),('move_id','=',invoice.id)])
                        if pos_order_folio:
                            pos_order_folio.write({'amount':payment.amount})
                        else:
                            invoice.write({'hotel_folio_pos_ids': [(0, 0, {'pos_order_id': pos.id,
                                                                           'partner_id': pos.partner_id.id,
                                                                           'amount': payment.amount,
                                                                           'folio_id': self.id,
                                                                           'date':pos.date_order,
                                                                           'move_id': invoice.id
                                                                           })]})
        invoice.update_amount_total_folio()

        #  =================================================================
        # Facture surplus normal pour client payeur secondaire
        if self.is_invoice_extra_customer:
            invoice_surplus = self.env['account.move'].create({'partner_id': self.partner_id.id,
                                                               'invoice_date': self.checkout_date.strftime('%Y-%m-%d'),
                                                               'invoice_date_due': self.checkout_date.strftime('%Y-%m-%d'),
                                                               'move_type': 'out_invoice',
                                                               'currency_id': partner.currency_id.id,
                                                               'invoice_origin': self.order_id.name,
                                                               'folio_id': self.id,
                                                               'ref': "Facture  " + (self.name or " ") + " du " + date.today().strftime(
                                                                   '%d-%m-%Y'),
                                                               'invoice_payment_term_id': self.order_id.payment_term_id.id,
                                                               'journal_id': self._get_default_journal(),
                                                               'company_id': self.company_id.id,
                                                               })

            list_invoice_ids.append(invoice_surplus.id)
            cpt = 1
            for line in self.room_line_ids:
                room = self.env['hotel.room'].search([('product_id', '=', line.product_id.id)])
                if room.is_surplus_product:
                    invoice_surplus.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                        'name': line.name,
                                                                        'quantity': line.product_uom_qty,
                                                                        'product_uom_id': line.product_uom.id,
                                                                        'price_unit': line.price_unit,
                                                                        'discount': line.discount,
                                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                        'move_id': invoice_surplus.id,
                                                                        'tax_ids': [(6, 0, line.tax_id.ids)],
                                                                        'item': cpt,
                                                                        'display_type': 'product',
                                                                        })]})
                cpt += 1
                invoice_surplus._compute_amount()

            invoice_surplus.write({'invoice_line_ids': [(0, 0, {'name': "SERVICES SECTION - SURPLUS",
                                                                'display_type': 'line_section',
                                                                'move_id': invoice.id,
                                                                'item': 2,
                                                                'product_id':False,
                                                                'price_unit':False,
                                                                'account_id': False
                                                                }
                                                         )]})
            cpt = 1
            for line in self.service_line_ids:
                service = self.env['hotel.services'].search([('product_id', '=', line.product_id.id)])
                if service.is_surplus_product:
                    invoice_surplus.write({'invoice_line_ids': [(0, 0, {'product_id': line.product_id.id,
                                                                        'name': line.name,
                                                                        'quantity': line.product_uom_qty,
                                                                        'product_uom_id': line.product_uom.id,
                                                                        'price_unit': line.price_unit,
                                                                        'discount': line.discount,
                                                                        'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                                                                        'move_id': invoice_surplus.id,
                                                                        'tax_ids': [(6, 0, line.tax_id.ids)],
                                                                        'item': cpt,
                                                                        'display_type': 'product',
                                                                        })]})
                    cpt += 1
                invoice_surplus._compute_amount()

            invoice_surplus.write({'narration': "Les modes de paiement sont :\n"
                                                "- les chèques de banque certifiés,  - Orange Money, \n "
                                                "- les virements bancaires, - MTN Mobile Money, \n "
                                                "- les espèces à la réception de l'hôtel.\n"})
            # Add Paiment POS Partner In Invoice
            for pos in self.pos_order_folio:
                if pos.is_surplus_folio:
                    for payment in pos.payment_ids:
                        if payment.payment_method_id.id in [self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge').id,self.env.ref('hotel.hotel_pos_payment_method_to_partner_loge_recp').id,3]:
                            pos_order_folio = self.env['hotel.folio.pos.order'].search(
                                [('pos_order_id', '=', pos.id), ('move_id', '=', invoice.id)])
                            if pos_order_folio:
                                pos_order_folio.write({'amount': payment.amount})
                            else:
                                invoice_surplus.write({'hotel_folio_pos_ids': [(0, 0, {'pos_order_id': pos.id,
                                                                                       'partner_id': pos.partner_id.id,
                                                                                       'amount': payment.amount,
                                                                                       'folio_id': self.id,
                                                                                       'date': pos.date_order,
                                                                                       'move_id': invoice.id
                                                                                       })]})
            invoice_surplus.update_amount_total_folio()


        invoice.update_amount_total_folio()


        # self.action_create_invoice_pos_regular()#Facture d'équilibre paiement
        self.write({'invoice_status': 'invoiced','state':'done'})
        self.set_name_invoice()
        self.set_rooms_line_available()
        action_vals = {
            'name': _('Facture'),
            'domain': [('id', 'in', invoice.ids), ('folio_id', '=', self.id)],
            'res_model': 'account.move',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(invoice) == 1:
            action_vals.update({'res_id': invoice[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


    def set_name_invoice(self):
        for line in self.room_line_ids:
            invoices = self.env['account.move'].search([('folio_id', '=', self.id)])
            for move in invoices:
                move_line = self.env['account.move.line'].search([('product_id', '=', line.product_id.id),('move_id','=',move.id)])
                move_line.write({'name':line.name})


    def get_list_mail_partner_dex(self):
        res_users = self.env['res.users'].search([])
        partner_to_subscribe = set()
        list_mail = ""
        for rs in res_users:
            if self.env.ref("hotel.group_dex").id in rs.groups_id.ids or self.env.ref(
                    "hotel.group_dg").id in rs.groups_id.ids:
                partner_to_subscribe.add(rs.partner_id.id)
                list_mail = list_mail + str(rs.partner_id.id) + ","
        return list_mail


    def action_sent_desk(self):
        res_users = self.env['res.users'].search([])
        try:
            # SEND  MAIL
            template = self.env.ref('hotel.email_template_hotel_folio_discount')
            mail_template = self.env['mail.template'].sudo().browse(template.id)
            mail_template.send_mail(self.id, force_send=True)

            partner_to_subscribe = set()
            for rs in res_users:
                if self.env.ref("hotel.group_dex").id in rs.groups_id.ids:
                    partner_to_subscribe.add(rs.partner_id.id)

            self.message_subscribe(partner_ids=list(partner_to_subscribe))

            self.message_post_with_view('hotel.hotel_discount_discount_template',
                                        values={'partner': self.partner_id.name,  'date': self.date_from.strftime('%d-%m-%Y')})

        except:
            # self.env.user.notify_warning(_("Impossible d'envoyer la notification aus responsables DEX !"))
            _logger.warning(_("Impossible d'envoyer la notification aus responsables DEX !"))

        self.message_post(subject="Document", subtype="mt_comment", body="la reservation "+str(self.partner_id.name))  # type="notification",
        # self.write({'state':'discount'})
        return {}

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

    def getNameDate(self, dat):
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[parser.parse(dat).month - 1]
        d = parser.parse(dat).day
        y = parser.parse(dat).year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

    def get_amount_ttc_letter(self, nb):
        chn = ""
        if nb < 0:
            chn = "-"
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol
        return chn

    def _compute_nb_sejour_partner(self):
        for rec in self:
            folios = self.env['hotel.folio'].search([('partner_id', '=', rec.partner_id.id), ('state', 'not in', ['cancel'])])
            if folios:
                rec.nb_sejour_partner = len(folios)
                if len(folios) >= 5:
                    rec.partner_id.loyal = '1'

    @api.depends("partner_id","state")
    def _compute_cumul_day_partner(self):
        for rec in self:
            som = 0
            folios = self.env['hotel.folio'].search([('partner_id', '=', rec.partner_id.id), ('state', 'not in', ['cancel'])])
            if folios:
                for fl in folios:
                    for line in fl.room_line_ids:
                        som += line.product_uom_qty
            rec.cumul_day_partner = som

    def update_compute(self):
        for rec in self:
            rec.add_pos_order_folio()
            rec._compute_amount()
            rec._compute_invoice_number()
            rec._get_attachment_number()
            rec._compute_rooms_name()
            rec._compute_old_solde_folio()
            rec.generate_qr_code()
            rec.partner_id.write({'folio':rec.name,'room':rec.rooms_name})
            rec.create_calendar_event()
            if rec.state == 'done':
                rec.set_color_red()



    def set_name_rooms_name_all(self):
        folio = self.env['hotel.folio'].search([])
        for f in folio:
            f._compute_rooms_name()


    def room_views_check(self):
        return {
            'name': 'hotel room Status',
            'res_model': 'hotel.room',
            'view_type': 'list',
            'view_mode': 'tree,list',
            'context':"{'default_isroom':1,'default_rental':1,'default_available_in_pos':0,'search_default_category':1,'search_default_grp_status':1}",
            'type': 'ir.actions.act_window',
            'target': 'new'  # will open a popup with mail.message list
        }

    def partner_views_check_in_folio_active(self):
        j = date.today().strftime('%Y-%m-%d')
        j_v_in = j + str(" 00:00:00")
        j_v_out = j + str(" 23:59:00")
        list_partner = []
        folio_list = self.env['hotel.folio'].search(['|',('state','in',['sent','sale']),('checkout_date', '>=', j_v_out)])
        for folio in folio_list:
            list_partner.append(folio.partner_id.id)

        return {
            'name': 'CLIENT EN COURS HOTEL',
            'res_model': 'res.partner',
            'view_type': 'list',
            'view_mode': 'tree,list',
            'context': "{}",
            'domain': "[('id', 'in', " + str(list_partner) + ")]",
            'type': 'ir.actions.act_window',
            'target': 'new'  # will open a popup with mail.message list
        }

    def print_folio_proforma(self):
        self.update_compute()
        self.order_id.write({'note': "Les modes de paiement sont :\n"
                                     "- les chèques de banque certifiés,  - Orange Money, \n "
                                     "- les virements bancaires, - MTN Mobile Money, \n "
                                     "- les espèces à la réception de l'hôtel.\n"})
        return self.env.ref('hotel.folio_proforma_report').report_action(self.id)

    #     BLOCK CALCUL REMISE
    total_amount = fields.Float(string=_("Total"), help="")
    sale_discount = fields.Float(string=_("Remise"), digits=dp.get_precision('Hotel'), default=0, help="")
    discount = fields.Float(string=_("T.Remise"), digits=dp.get_precision('Hotel'), default=0, help="")
    amount_to_get = fields.Float(string=_("Montant visé"), default=0, help="")

    @api.onchange("amount_total")
    def onchange_price_unit(self):
        self.total_amount = self.amount_total
        self.amount_to_get = self.amount_total

    @api.onchange("sale_discount", "total_amount")
    def onchange_sale_discount(self):
        self.amount_to_get = self.total_amount - round(self.total_amount * self.sale_discount / 100, 2)

    @api.onchange("amount_to_get", "total_amount")
    def onchange_amount_to_get(self):
        if self.total_amount != 0:
            self.sale_discount = ((self.total_amount - self.amount_to_get) * 100) / self.total_amount
            self.discount = self.sale_discount

    def update_sale_discount(self):
        for folio_line in self.room_line_ids:
            folio_line.write({'discount': self.sale_discount})



    def button_print_fiche_identification(self):
        return self.env.ref('hotel.folio_identification_report').report_action(self.id)

    def button_apercu_fiche_identification(self):
        return self.env.ref('hotel.folio_identification_report_html').report_action(self.id)

    @api.model
    def cron_get_partner_folio_come_out_today(self):
        j = date.today().strftime('%Y-%m-%d')
        j_v_in = j + str(" 00:00:00")
        j_v_out = j + str(" 23:59:00")

        message = "CE CLIENT EST EN FIN DE SEJOUR,  VEUILLEZ VERIFIER \n <br/> \n <br/>"
        batiments = self.env['hotel.batiment'].search([('agence_id', '=', self.env.user.branch_id.id)])
        for bat in batiments:
            floors = self.env['hotel.floor'].search(
                [('batiment_id', '=', bat.id), ('agence_id', '=', self.env.user.branch_id.id)])
            for fl in floors:
                rooms = self.env['hotel.room'].search(
                    [('floor_id', '=', fl.id), ('agence_id', '=', self.env.user.branch_id.id)])
                for room in rooms:
                    if room.status == "occupied":
                        folio_lines = self.env['hotel.folio.line'].search([('product_id', '=', room.product_id.id)])
                        for folio_line in folio_lines:
                            if folio_line.folio_id.checkout_date.strftime('%Y-%m-%d') <= j and folio_line.folio_id.state not in ['done']:
                                message = message+" CHAMBRE "+room.name+" , CLIENT: "+folio_line.folio_id.partner_id.name+" \n <br/> \n <br/>"
                                # self.env.user.notify_warning(message=message, title="ATTENTION !!!", sticky="red")
                                message = "CE CLIENT EST EN FIN DE SEJOUR,  VEUILLEZ VERIFIER \n <br/> \n <br/>"
                                _logger.warning("CE CLIENT EST EN FIN DE SEJOUR,  VEUILLEZ VERIFIER \n <br/> \n <br/>")

                    if room.status == "reserved" or room.is_reservation:
                        folio_lines = self.env['hotel.folio.line'].search([('product_id', '=', room.product_id.id)])
                        for folio_line in folio_lines:
                            if folio_line.folio_id.checkout_date.strftime('%Y-%m-%d') <= j and folio_line.folio_id.state not in ['done']:
                                message = message + " CHAMBRE " + room.name + " , CLIENT: " + folio_line.folio_id.partner_id.name + " \n <br/> \n <br/>"
                                # self.env.user.notify_warning(message=message, title="ATTENTION !!!", sticky="red")
                                message = "CE CLIENT EST EN FIN DE SEJOUR,  VEUILLEZ VERIFIER \n <br/> \n <br/>"
                                _logger.warning("CE CLIENT EST EN FIN DE SEJOUR,  VEUILLEZ VERIFIER \n <br/> \n <br/>")



    def cron_set_folio_day_next(self):
        current_tme = datetime.now()
        j = datetime.strptime(date.today().strftime('%Y-%m-%d'), "%Y-%m-%d")
        j = j.strftime('%Y-%m-%d')# + str(" 13:00:00")

        next_j = date.today() + timedelta(days=1)
        next_j_1 = date.today() + timedelta(days=2)

        next_j = datetime.strptime(next_j.strftime("%Y-%m-%d"), "%Y-%m-%d")
        next_j_1 = datetime.strptime(next_j_1.strftime("%Y-%m-%d"), "%Y-%m-%d")

        next_set = next_j.strftime('%Y-%m-%d')
        j_next = next_j.strftime('%Y-%m-%d') + str(" 12:00:00")
        next_j_1 = next_j_1.strftime('%Y-%m-%d') + str(" 12:00:00")

        folios = self.env['hotel.folio'].search([('state', 'in', ['sent', 'sale'])],order="id desc")  # 'done',
        for fl in folios:
            for line in fl.room_line_ids:
                room = self.env['hotel.room'].search(['|', ('product_id', '=', line.product_id.id), ('name', '=', line.product_id.name)])
                for r in room:
                    pu_back = line.price_unit
                    if line.checkout_date.strftime("%Y-%m-%d") == j and current_tme.hour >= 12 and not line.room_changed:# and current_tme.minute >= 00:
                        line.write({'checkout_date':j_next,'price_unit': pu_back})
                        fl.write({'color':10, 'checkout_date':next_j_1})
                        line._onchange_checkout_dates()
                        line.write({'price_unit': pu_back})
                        line.order_line_id._compute_amount()
            fl.update_compute()



class HotelFolioLine(models.Model):

    _name = "hotel.folio.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Hotel Folio Room Line"

    @api.model
    def _get_checkin_date(self):
        return date.today().strftime("%Y-%m-%d 12:00:00")

    @api.model
    def _get_checkout_date(self):
        tm_delta = date.today() + timedelta(days=1)
        return tm_delta.strftime("%Y-%m-%d 12:00:00")

    order_line_id = fields.Many2one(
        "sale.order.line",
        string=_("Ligne Devis"),
        required=True,
        delegate=True,
        ondelete="cascade",
        tracking=True
    )

    room_id = fields.Many2one("hotel.room", string=_("N° Chambre"), tracking=True)

    # discount = fields.Float(string=_("Remise"), digits=dp.get_precision('Hotel'), default=0)

    folio_id = fields.Many2one("hotel.folio", "Folio", ondelete="cascade")
    checkin_date = fields.Datetime(
        string=_("Date entrée"), required=True, default=_get_checkin_date, tracking=True,
    )
    checkout_date = fields.Datetime(
        string=_("Date Sortie"), required=True, default=_get_checkout_date, tracking=True,
    )
    is_reserved = fields.Boolean(
        "Is Reserved", help="True when folio line created from Reservation"
    )
    room_changed = fields.Boolean(default=False, string=_("Chambre mutée"))

    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.model
    def create(self, vals):
        """
        Overrides orm create method.
        @param self: The object pointer
        @param vals: dictionary of fields value.
        @return: new record set for hotel folio line.
        """
        if "folio_id" in vals:
            folio = self.env["hotel.folio"].browse(vals["folio_id"])
            vals.update({"order_id": folio.order_id.id})
        return super(HotelFolioLine, self).create(vals)


    @api.onchange("room_id")
    def onchange_room(self):
        for rec in self:
            rec.product_id = rec.room_id.product_id.id
            rec.name = rec.room_id.name
            if rec.order_id.state == 'draft':
                rec.price_unit = rec.room_id.list_price # product_id.product_tmpl_id.price_unit



    def set_room_available(self):
        for rec in self:
            room = self.env['hotel.room'].search(['|',('product_id', '=', rec.product_id.id),
                                                  ('name', '=', rec.product_id.name),
                                                  ('agence_id','=',self.agence_id.id)])
            if room:
                if room.status not in ['hs']:
                    room.set_room_available()
            # rec.write({'color': 1})


    def set_room_hs(self):
        for rec in self:
            room = self.env['hotel.room'].search([('product_id', '=', rec.product_id.id)])
            if room:
                room.set_room_hs()

    @api.constrains("checkin_date", "checkout_date")
    def check_dates(self):
        """
        This method is used to validate the checkin_date and checkout_date.
        -------------------------------------------------------------------
        @param self: object pointer
        @return: raise warning depending on the validation
        """
        if self.checkin_date >= self.checkout_date:
            raise ValidationError(
                _(
                    "La date d'arrivée dans la chambre doit être \
                 moins que la date de départ!"
                )
            )
        # if self.folio_id.date_order and self.checkin_date:
        #     if self.checkin_date.date() < self.folio_id.date_order.date():
        #         raise ValidationError(
        #             _(
        #                 "La date d'enregistrement de la ligne de chambre doit être \
        # #          supérieur à la date actuelle."
        #             )
        #         )

    # @api.onchange("product_id")
    # def onchange_product(self):
    #     for rec in self:
    #         rec.product_uom = rec.product_id.uom_id.name

    def unlink(self):
        """
        Overrides orm unlink method.
        @param self: The object pointer
        @return: True/False.
        """
        for line in self:
            if line.order_line_id:
                rooms = self.env["hotel.room"].search(
                    [("product_id", "=", line.order_line_id.product_id.id)]
                )
                folio_room_lines = self.env["folio.room.line"].search(
                    [
                        ("folio_id", "=", line.folio_id.id),
                        ("room_id", "in", rooms.ids),
                    ]
                )
                folio_room_lines.unlink()
                rooms.write({"isroom": True, "status": "available"})
                line.order_line_id.unlink()
        return super(HotelFolioLine, self).unlink()

    def _get_real_price_currency(self, product, rule_id, qty, uom, pricelist_id):
        """Retrieve the price before applying the pricelist
            :param obj product: object of current product record
            :parem float qty: total quentity of product
            :param tuple price_and_rule: tuple(price, suitable_rule) coming
            from pricelist computation
            :param obj uom: unit of measure of current order line
            :param integer pricelist_id: pricelist id of sale order"""
        PricelistItem = self.env["product.pricelist.item"]
        field_name = "lst_price"
        currency_id = None
        product_currency = None
        if rule_id:
            pricelist_item = PricelistItem.browse(rule_id)
            if (
                    pricelist_item.pricelist_id.discount_policy
                    == "without_discount"
            ):
                while (
                        pricelist_item.base == "pricelist"
                        and pricelist_item.base_pricelist_id
                        and pricelist_item.base_pricelist_id.discount_policy
                        == "without_discount"
                ):
                    price, rule_id = pricelist_item.base_pricelist_id.with_context(
                        uom=uom.id
                    ).get_product_price_rule(
                        product, qty, self.folio_id.partner_id
                    )
                    pricelist_item = PricelistItem.browse(rule_id)

            if pricelist_item.base == "standard_price":
                field_name = "standard_price"
            if (
                    pricelist_item.base == "pricelist"
                    and pricelist_item.base_pricelist_id
            ):
                field_name = "price"
                product = product.with_context(
                    pricelist=pricelist_item.base_pricelist_id.id
                )
                product_currency = pricelist_item.base_pricelist_id.currency_id
            currency_id = pricelist_item.pricelist_id.currency_id

        product_currency = (
                product_currency
                or (product.company_id and product.company_id.currency_id)
                or self.env.user.company_id.currency_id
        )
        if not currency_id:
            currency_id = product_currency
            cur_factor = 1.0
        else:
            if currency_id.id == product_currency.id:
                cur_factor = 1.0
            else:
                cur_factor = currency_id._get_conversion_rate(
                    product_currency, currency_id
                )

        product_uom = self.env.context.get("uom") or product.uom_id.id
        if uom and uom.id != product_uom:
            # the unit price is in a different uom
            uom_factor = uom._compute_price(1.0, product.uom_id)
        else:
            uom_factor = 1.0
        return product[field_name] * uom_factor * cur_factor, currency_id.id

    def _get_display_price(self, product):
        for rec in self:
            # TO DO: move me in master/saas-16 on sale.order
            if rec.folio_id.pricelist_id.discount_policy == "with_discount":
                return product.with_context(
                    pricelist=rec.folio_id.pricelist_id.id
                ).list_price #.price
            product_context = dict(
                self.env.context,
                partner_id=rec.folio_id.partner_id.id,
                date=rec.folio_id.date_order,
                uom=rec.product_uom.id,
            )
            final_price, rule_id = rec.folio_id.pricelist_id.with_context(
                product_context
            ).get_product_price_rule(
                rec.product_id,
                rec.product_uom_qty or 1.0,
                rec.folio_id.partner_id,
                )
            base_price, currency_id = rec.with_context(
                product_context
            )._get_real_price_currency(
                product,
                rule_id,
                rec.product_uom_qty,
                rec.product_uom,
                rec.folio_id.pricelist_id.id,
            )
            if currency_id != rec.folio_id.pricelist_id.currency_id.id:
                base_price = (
                    self.env["res.currency"]
                        .browse(currency_id)
                        .with_context(product_context)
                        .compute(base_price, rec.folio_id.pricelist_id.currency_id)
                )
            # negative discounts (= surcharge) are included in the display price
            return max(base_price, final_price)

    def _compute_tax_id(self):
        for line in self:
            fpos = (
                    line.folio_id.fiscal_position_id
                    or line.folio_id.partner_id.property_account_position_id
            )
            # If company_id is set, always filter taxes by the company
            taxes = line.product_id.taxes_id.filtered(
                lambda r: not line.company_id
                          or r.company_id == line.company_id
            )
            line.tax_id = (
                fpos.map_tax(
                    taxes, line.product_id, line.folio_id.partner_shipping_id
                )
                if fpos
                else taxes
            )

    @api.onchange("product_id")
    def product_id_change(self):
        for rec in self:
            """
     -        @param self: object pointer
     -        """
            if not rec.product_id:
                return {"domain": {"product_uom": []}}
            vals = {}
            domain = {
                "product_uom": [
                    ("category_id", "=", rec.product_id.uom_id.category_id.id)
                ]
            }
            if not rec.product_uom or (
                    rec.product_id.uom_id.id != rec.product_uom.id
            ):
                vals["product_uom"] = rec.product_id.uom_id
            product = rec.product_id.with_context(
                lang=rec.folio_id.partner_id.lang,
                partner=rec.folio_id.partner_id.id,
                quantity=vals.get("product_uom_qty") or rec.product_uom_qty,
                date=rec.folio_id.date_order,
                pricelist=rec.folio_id.pricelist_id.id,
                uom=rec.product_uom.id,
            )

            result = {"domain": domain}

            title = False
            message = False
            warning = {}
            if product.sale_line_warn != "no-message":
                title = _("Warning for %s") % product.name
                message = product.sale_line_warn_msg
                warning["title"] = title
                warning["message"] = message
                result = {"warning": warning}
                if product.sale_line_warn == "block":
                    rec.product_id = False
                    return result

            name = product.name_get()[0][1]
            if product.description_sale:
                name += "\n" + product.description_sale
            vals["name"] = name

            # rec._compute_tax_id()

            if rec.folio_id.pricelist_id and rec.folio_id.partner_id:
                vals["price_unit"] = rec.env[
                    "account.tax"
                ]._fix_tax_included_price_company(
                    rec._get_display_price(product),
                    product.taxes_id,
                    rec.tax_id,
                    rec.company_id,
                )
            rec.update(vals)

            # rec.price_unit = rec.room_id.list_price
            # rec.name = rec.product_id.name
            # rec.product_uom = rec.product_id.uom_id.id
            # rec.total_amount = rec.room_id.list_price
            # rec.amount_to_get = rec.room_id.list_price

            return result
        return {}

    @api.onchange("checkin_date", "checkout_date")
    def _onchange_checkout_dates(self):
        """
        When you change checkin_date or checkout_date it will checked it
        and update the qty of hotel folio line
        -----------------------------------------------------------------
        @param self: object pointer
        """
        pu_back = self.price_unit
        configured_addition_hours = (
            self.folio_id.warehouse_id.company_id.additional_hours
        )
        myduration = 0
        # _logger.info("pu_back......1....." + str(pu_back))
        # _logger.info("self.price_unit......1....." + str(self.price_unit))
        if self.checkin_date and self.checkout_date:
            dur = self.checkout_date - self.checkin_date
            sec_dur = dur.seconds
            if (not dur.days and not sec_dur) or (dur.days and not sec_dur):
                myduration = dur.days
            else:
                myduration = dur.days + 1
            #            To calculate additional hours in hotel room as per minutes
            if configured_addition_hours > 0:
                additional_hours = abs((dur.seconds / 60) / 60)
                if additional_hours >= configured_addition_hours:
                    myduration += 1

        self.product_uom_qty = myduration
        self.price_unit = pu_back
        # _logger.info("pu_back....2......." + str(pu_back))
        # _logger.info("self.price_unit.......2...."+str(self.price_unit))
        hotel_room_obj = self.env["hotel.room"]
        avail_prod_ids = []
        for room in hotel_room_obj.search([]):
            assigned = False
            for rm_line in room.room_line_ids:
                if rm_line.status != "cancel":
                    if (
                            self.checkin_date
                            <= rm_line.check_in
                            <= self.checkout_date
                    ) or (
                            self.checkin_date
                            <= rm_line.check_out
                            <= self.checkout_date
                    ):
                        assigned = True
                    elif (
                            rm_line.check_in
                            <= self.checkin_date
                            <= rm_line.check_out
                    ) or (
                            rm_line.check_in
                            <= self.checkout_date
                            <= rm_line.check_out
                    ):
                        assigned = True
            if not assigned:
                avail_prod_ids.append(room.product_id.id)
        domain = {"product_id": [("id", "in", avail_prod_ids)]}
        return {"domain": domain}

    def button_confirm(self):
        """
        @param self: object pointer
        """
        for folio in self:
            line = folio.order_line_id
            line.button_confirm()
        return True

    def button_done(self):
        """
        @param self: object pointer
        """
        for rec in self:
            lines = [folio_line.order_line_id for folio_line in rec]
            lines.button_done()
            rec.write({"state": "done"})
        return True

    def copy_data(self, default=None):
        """
        @param self: object pointer
        @param default: dict of default values to be set
        """

        sale_line_obj = self.order_line_id
        return sale_line_obj.copy_data(default=default)

    #     BLOCK CALCUL REMISE
    total_amount = fields.Float(string=_("Total"), help="")
    sale_discount = fields.Float(string=_("Remise"), digits=dp.get_precision('Hotel'), default=0, help="")
    amount_to_get = fields.Float(string=_("Montant visé"), default=0, help="")

    @api.onchange("price_unit", "product_id")
    def onchange_price_unit(self):
        for rec in self:
            rec.total_amount = rec.room_id.list_price
            rec.amount_to_get = rec.room_id.list_price

    @api.onchange("sale_discount", "total_amount", "price_unit")
    def onchange_sale_discount(self):
        for rec in self:
            rec.amount_to_get = rec.total_amount - round(rec.total_amount * rec.sale_discount / 100, 2)

    @api.onchange("amount_to_get", "total_amount")
    def onchange_amount_to_get(self):
        for rec in self:
            if rec.total_amount != 0:
                rec.sale_discount = ((rec.total_amount - rec.amount_to_get) * 100) / rec.total_amount
                rec.discount = rec.sale_discount

    def update_sale_discount(self):
        for rec in self:
            rec.discount = rec.sale_discount

    def write(self, vals):
        # res_users = self.env['res.users'].search([])
        if "product_id" in vals or "room_id" in vals and self.folio_id.state in ['sent','sale']:
            if (self.env.ref("hotel.group_hotel_manager").id not in self.env.user.groups_id.ids) and (self.env.user.id != self.env.ref('base.user_root').id) and (self.env.user.id != self.env.ref('base.public_user').id):
                raise UserError(_("Désolé, vous n'avez pas le droit de modifier une ligne de chambre d'une folio encours, veuillez contacter votre hierachie !"))
        res = super(HotelFolioLine, self).write(vals)
        return res


class SaleOrder(models.Model):

    _inherit = "sale.order"
    _order = "id desc"

    is_folio = fields.Boolean(default=False, compute="_compute_is_folio", store=True)
    agence_id = fields.Many2one("res.branch", string=_("Agence"), default=lambda self: self.env.user.branch_id)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    so_aggregat_number = fields.Char(string=_("N° Facture Aggregat"))


    @api.depends("order_line","write_date")
    def _compute_is_folio(self):
        for rec in self:
            folio = self.env['hotel.folio'].search([('order_id','=',rec.id)])
            if folio:
                rec.is_folio = True
            else:
                rec.is_folio = False

    def button_print_sale_order_aggregat(self):
        if not self.so_aggregat_number or len(self.so_aggregat_number) == 0:
            self.so_aggregat_number = self.env['ir.sequence'].next_by_code('hotel.sale.order.aggregat')
        return self.env.ref('hotel.sale_order_aggregat_report').report_action(self.id)


class SaleOrderLine(models.Model):
    """"""

    _inherit = "sale.order.line"

    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Catégorie Statistique"),
                                    compute="compute_categ_stat", store=True, help="")

    @api.depends("product_id")
    def compute_categ_stat(self):
        for rec in self:
            if rec.product_id.categ_stat_id:
                rec.categ_stat_id = rec.product_id.categ_stat_id.id


class PosOrder(models.Model):

    _inherit = "pos.order"
    _order = "id desc"

    is_surplus_folio = fields.Boolean(string=_("Surplus client"), default=False,)




class PosOrder(models.Model):
    """ """

    _inherit = "pos.order"

    def create(self, vals):
        res = super(PosOrder, self).create(vals)
        self.env['hotel.folio'].add_pos_order_folio_()
        return res


class PosOrderLine(models.Model):
    """"""

    _inherit = "pos.order.line"

    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Catégorie Statistique"),
                                    compute="compute_categ_stat", store=True, help="")

    @api.depends("product_id")
    def compute_categ_stat(self):
        for rec in self:
            if rec.product_id.categ_stat_id:
                rec.categ_stat_id = rec.product_id.categ_stat_id.id

