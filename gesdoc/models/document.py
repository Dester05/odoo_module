# -*- coding: utf-8 -*-

'''
Created on 01 févr. 2017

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



class Ir_Attachment(models.Model):
    """
    Piece Attachable
    """
    _inherit = "ir.attachment"

    # @api.model
    # def create(self, vals):
    #     res = super(Ir_Attachment, self).create(vals)
    #     # if len(res.document_nature) == 0:
    #     #     self.env.user.notify_info(message="Attention vous n'avez attaché aucun groupe d'accès sur ce document",
    #     #                               title="ATTENTION", sticky="red")
    #     return res

    @api.model
    def _default_document_nature(self):
        gdoc = self.env['group.category.visibly'].search([('name', 'ilike', 'Publi')], limit=1)
        if len(gdoc) != 0:
            return gdoc.id
        return False

    def _compute_default_res_model(self):
        return "res.users"

    def _compute_default_id(self):
        return self.env.user.id

    def _compute_default_name_(self):
           return ""

    document_nature = fields.Many2one("group.category.visibly", string=_("Groupe d'accès "),
                                      default=_default_document_nature, help="")  # default=_default_document_nature,
    name = fields.Char(string=_("Nom de la pièce"),  help="") #,readonly=False, store=True
    is_expired = fields.Boolean(string=_("Est périssable"))
    expired_date = fields.Date(string=_("Date expiration"), help="indique la date d'échéance du document" ) #deadline date
    reminder_date = fields.Date(string=_("Date Rappel"), help="indique la date de rappel avant la date d'expiration") #Recall date
    res_model =  fields.Char(string=_('Resource Model'), default=_compute_default_res_model, readonly=True, help="The database object this attachment will be attached to")
    res_field = fields.Char(string='Resource Field', readonly=True)
    res_id = fields.Integer(string='Resource ID',default=_compute_default_id, readonly=True, help="The record id this is attached to")
    company_id = fields.Many2one("res.company",string=_("Société"), default=lambda self: self.env.user.company_id)
    rappel_warning = fields.Boolean(string=_("Rappel Expiration Actif"), default=True)
    alt_checksum = fields.Char("Alt Checksum/SHA1", size=40, index=True)
    emplacement = fields.Char(string=_("Emplacement physique du document"), help="")
    group_doc_ids = fields.Many2many("res.groups", string=_("Groupe document"),
                                     domain=['|', '|', '|', ('category_id', 'ilike', 'Document'),
                                             ('name', 'ilike', 'Document'), ('category_id', 'ilike', 'Transit'),
                                             ('name', 'ilike', 'Transit')])
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    res_partner_id = fields.Many2one("res.partner", string=_("Contact"), help="")


    @api.model#fonction pour rappel popup des doc expirés
    def get_cron_task_file_expired(self):
        files = self.env['ir.attachment'].search([('is_expired','=',True)])
        message = "Les documents suivant seront bientôt expirés, bien vouloir faire des mises à jour: \n <br/>"
        title = "ATTENTION -FICHIER BIENTOT EXPIRÉ"
        test_file = False
        for f in files:
            date_rapel = parser.parse(f.reminder_date.strftime('%Y-%m-%d'))
            today = parser.parse(date.today().strftime('%Y-%m-%d'))
            if (date_rapel <= today and f.rappel_warning):
                message = message+"- "+f.name+" Date expiration: "+f.expired_date.strftime('%d-%m-%Y')+"\n<br/>"
                test_file = True

        if test_file:
            self.env.user.notify_warning(message=message, title=title, sticky="red")#Envoie notification popup
            # user_ids = self.env['res.users']#envoir message tchat
            # res_users = self.env['res.users'].search([('id','>',5)])
            # for rs in res_users:
            #     user_ids |= rs #personne qui suit le document
            # self.message_subscribe_users(user_ids=user_ids.ids)
            # self.message_post(subject="Document", type="notification", subtype="mt_comment",body=message)

        return True


    @api.depends("document_nature","name")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            if len(rec.document_nature.group_doc_ids) != 0:
                for d in rec.document_nature.group_doc_ids:
                    liste.append(d.id)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False



