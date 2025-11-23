# -*- coding: utf-8 -*-

'''
Created on 28 févr. 2021

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import logging
import qrcode
import base64
from io import BytesIO
from odoo import models, fields, api
_logger = logging.getLogger(__name__)



class Invitation(models.Model):

    _name = "ticket.invitation"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Class Ticket Invitation"


    @api.model
    def create(self, vals):
        res = super(Invitation, self).create(vals)
        res.code = self.env['ir.sequence'].next_by_code('gestivi.code.number')
        return res

    name = fields.Char(string=_("Nom"), help="")
    code = fields.Char(string=_("Code"), default="New")
    partner_id = fields.Many2one("res.partner", string=_("Invité"), help="")
    country_id = fields.Many2one("res.country", string=_("Pays"), help="")
    date = fields.Date(string=_("Date Invitation"))
    city = fields.Char(string=_("Ville"), help="")
    street = fields.Char(string=_("Adresse"), help="")
    table = fields.Char(string=_("Table"))
    chaise = fields.Char(string=_("Chaise"))
    salle = fields.Char(string=_("Salle"))
    latitude = fields.Float(string=_("Latitude"))
    longitude = fields.Float(string=_("Longitude"))
    lien_localisation = fields.Char(string=_("Lien Localisation"))
    type = fields.Selection([('single','Simple'),('couple','Couple')], string=_("Type"))

    resume = fields.Text(string=_("Résumé d'information"), help="")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code", attachment=True, store=True)


    def set_resume(self):
        # if not self.code or len(self.code) == 0:
        #     self.code = self.env['ir.sequence'].next_by_code('gestivi.code.number')
        for rec in self:
            chn = "Invitation N° "+(self.code or "")+"\n" +(self.name or "")+" \n"+\
                  "Invité: "+(self.partner_id.name or "")+"\n"+"Date: "+(self.date.strftime('%d-%m-%Y') or "") +"\n"+"Pays: "+(self.country_id.name or "")+"\n"+\
                  "Ville: "+(self.city or "")+"\n"+"Adresse: "+(self.street or "")+"\n"+\
                  "Table:" +(self.table or "")+"\n"+"Chaise: "+(self.chaise or "")+"\n"+\
                  "Lien Map: "+(self.lien_localisation or "")
            rec.resume = chn

    def generate_qr_code(self):
        self.set_resume()
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(self.resume)
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image


    def button_print_invitation(self):
        return self.env.ref('gestivi.gestivi_invitation_report').report_action(self.id)