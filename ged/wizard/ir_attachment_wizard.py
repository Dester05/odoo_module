# -*- coding: utf-8 -*-

'''
Created on 27 Fev. 2019

@author: DESTER
'''

from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
import logging
_logger = logging.getLogger(__name__)

class IrAttachmentWizard(models.TransientModel):
    """

    """
    _name = "ir.attachment.wizard"

    res_model = fields.Char(string=_("Modèle"), compute="_compute_res_model", store=True)
    res_id = fields.Integer(string=_("Ressource "), compute="_compute_res_id", store=True)
    res_model_name = fields.Char(string=_("Nom de la Ressource "),compute='_compute_res_model_name', store=True, index=True)
    attachment_ids = fields.Many2many("ir.attachment", domain = [ ('res_id','!=',0),('res_model', 'not in', ['ir.ui.view', 'Country', 'ir.ui.menu', 'Contact','ir.module.module']),('folder_id', '!=', False)] )


    @api.one
    @api.depends('res_model')
    def _compute_res_model_name(self):
        for record in self:
            if record.res_model:
                model = self.env['ir.model'].search([('model', '=', record.res_model)], limit=1)
                if model:
                    record.res_model_name = model[0].name

    @api.one
    @api.depends('attachment_ids')
    def _compute_res_model(self):
        self.res_model =self.env.context.get('active_model',None)

    @api.one
    @api.depends('attachment_ids')
    def _compute_res_id(self):
        self.res_id = self.env.context.get('active_id', None)


    def attache_files(self):
        for file in self.attachment_ids:
            file.write({'res_model':self.res_model,'res_id':int(self.res_id)})
