# -*- coding: utf-8 -*-

'''
Created on 17 Mai. 2020
@author: DESTER
'''

from odoo import models, api, fields, tools, exceptions, _
import odoo.addons.decimal_precision as dp
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter
from . import integerToWord

class MaterialTracking(models.Model):
    """ class Material tracking """

    _name = "material.tracking"
    _description = "Tracking product material"
    _rec_name = "product_id"


    product_id = fields.Many2one("product.product", string=_("Matériel"))
    project_id = fields.Many2one("project.project", string=_("Projet"))
    mouvement = fields.Selection([('in','Entrée'),('out','Sortie'),('inplace','Sur lieu')], string=_("Mouvement"), help="")
    place_now = fields.Char(string=_("Lieu Actuel"), help="")
    quantity = fields.Float(string=_("Quantité"), default=0)
    origin = fields.Char(string=_("Origine"), help="")
    destination = fields.Char(string=_("Destination"), help="")
    date_mouvement = fields.Date(string=_("Date mouvement"))
    status = fields.Selection([('good','En marche'),('bad','En panne')], string=_("Status"), help="")
    latitude = fields.Float(string=_("Latitude"))
    longitude = fields.Float(string=_("Longitude"))
    material_token = fields.Char(string=_("Material token"))
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)






class MaterialTrackingCategory(models.Model):
    """ class Material tracking """

    _name = "material.tracking.category"
    _description = "Tracking product material"

    name = fields.Char(string=_("Nom"), index=True, help="")
    complete_name = fields.Char(string=_("Nom"),  help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
