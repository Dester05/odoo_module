# -*- coding: utf-8 -*-

'''
Created on 02 Juiellet. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)

class productTemplate(models.Model):
    """
    Product Product
    """
    _inherit = "product.template"

    @api.model
    def create(self, vals):
        res = super(productTemplate,self).create(vals)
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

    x_mark = fields.Char(string=_("Marque Article"), help="Indique la marque d'article")
    is_synchronized = fields.Boolean(string=_("Peut être envoyé sur un smartphone"), default=True , help="Indique si le produit peut être synchroniser sur un téléphone/Tablette pour travail à distance")



    @api.depends("categ_id.x_code", "name", "categ_id")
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
                cod = "" + "00" + str(nb)
            else:
                cod = self.categ_id.x_code + "00" + str(nb)
        else:
            if len(str(nb)) == 2:
                if self.categ_id.x_code == False:
                    cod = "" + "0" + str(nb)
                else:
                    cod = self.categ_id.x_code + "0" + str(nb)
            else:
                if self.categ_id.x_code == False:
                    cod = "" + str(nb)
                else:
                    cod = self.categ_id.x_code + str(nb)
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

    def set_product_tax_null(self):
        prods = self.env['product.template'].search([])
        for p in prods:
            p.write({'taxes_id':[(5, 0)],'supplier_taxes_id':[(5, 0)]})





class BTPProduct(models.Model):
    """

    """
    _inherit = "product.product"

    is_not_school_fees_2 = fields.Boolean(string=_("Non Frais scolaire"), default=True)