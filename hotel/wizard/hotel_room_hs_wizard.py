# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from datetime import datetime, timedelta, date
import logging
_logger = logging.getLogger(__name__)


class HotelRoomHSWizard(models.TransientModel):
    """"""

    _name = "hotel.room.hs.wizard"
    _description = "Room HS"

    @api.model
    def _default_folio_line_id(self):
        context = dict(self._context or {})
        folio_line_id = context.get('folio_line_id', False)
        if folio_line_id:
            folio_line = self.env['hotel.folio.line'].browse(folio_line_id)
            for f in folio_line:
                return f.id
        return False

    room_id = fields.Many2one("hotel.room", string=_("Chambre"), help="")
    reason = fields.Text(string=_("Raison mise Hors service"), help="")
    folio_line_id = fields.Many2one("hotel.folio.line", string=_("Ligne Chambre"), default=_default_folio_line_id, help="")

    def validated(self):
        if self.folio_line_id:
            room = self.env['hotel.room'].search([('product_id', '=', self.folio_line_id.product_id.id)])
            if room:
                room.set_room_hs()
                room.write({'reason': self.reason})
                res_users = self.env['res.users'].search([])

                # SEND  MAIL
                template = self.env.ref('hotel.email_template_hotel_room_hs')
                mail_template = self.env['mail.template'].sudo().browse(template.id)
                mail_template.send_mail(room.id, force_send=True)

                try:

                    partner_to_subscribe = set()
                    for rs in res_users:
                        if self.env.ref("hotel.group_dex").id in rs.groups_id.ids or self.env.ref(
                                "hotel.group_dg").id in rs.groups_id.ids:
                            partner_to_subscribe.add(rs.partner_id.id)
                    room.message_subscribe(partner_ids=list(partner_to_subscribe))

                    room.message_post_with_view('hotel.hotel_folio_room_hs_template',
                                                        values={'room': room.name,
                                                                'type': room.room_categ_id.name,
                                                                'reason': self.reason,
                                                                'date': date.today().strftime('%d-%m-%Y')})


                except:
                    _logger.warning(_("Impossible d'envoyer la notification aus responsables DEX !"))

        else:
            if self.room_id and len(self.reason) != 0:

                self.room_id.set_room_hs()
                self.room_id.write({'reason':self.reason})
                res_users = self.env['res.users'].search([])

                # SEND  MAIL
                template = self.env.ref('hotel.email_template_hotel_room_hs')
                mail_template = self.env['mail.template'].sudo().browse(template.id)
                mail_template.send_mail(self.room_id.id, force_send=True)

                try:

                    partner_to_subscribe = set()
                    for rs in res_users:
                        if self.env.ref("hotel.group_dex").id in rs.groups_id.ids or self.env.ref("hotel.group_dg").id in rs.groups_id.ids:
                            partner_to_subscribe.add(rs.partner_id.id)
                    self.room_id.message_subscribe(partner_ids=list(partner_to_subscribe))

                    self.room_id.message_post_with_view('hotel.hotel_folio_room_hs_template',
                                                values={'room': self.room_id.name,
                                                        'type': self.room_id.room_categ_id.name,
                                                        'reason': self.reason,
                                                        'date': date.today().strftime('%d-%m-%Y')})


                except:
                    _logger.warning(_("Impossible d'envoyer la notification aus responsables DEX !"))

        return {}