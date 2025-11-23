# -*- coding: utf-8 -*-

'''
Created on 22 Oct. 2018

@author: DESTER
'''

# Part of Odoo. See LICENSE file for full copyright and licensing details.
import base64
import hashlib
import itertools
import logging
import mimetypes
import os
import re
from collections import defaultdict
import uuid

from odoo import api, fields, models, tools, _
from odoo.exceptions import AccessError, ValidationError, MissingError
from odoo.tools import config, human_size, ustr, html_escape
from odoo.tools.mimetypes import guess_mimetype

_logger = logging.getLogger(__name__)


from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
import logging
_logger = logging.getLogger(__name__)

class Documents(models.Model):
    """
    class DOcuments
    """

    _name = 'ir.attachment'
    _inherit = 'ir.attachment'

    # @api.model
    # def create(self, vals):
    #     res = super(Documents, self).create(vals)
    #     if len(res.document_nature) == 0:
    #         self.env.user.notify_info(message="Attention vous n'avez attaché aucun groupe d'accès sur ce document", title="ATTENTION", sticky="red")
    #     return res

    @api.model
    def _default_document_nature(self):
        gdoc = self.env['group.category.visibly'].search([('name','ilike','Public')], limit=1)
        if len(gdoc) != 0:
            return gdoc.id
        return False

    document_nature = fields.Many2one("group.category.visibly", string=_("Groupe d'accès "), default=_default_document_nature, help="") #default=_default_document_nature,
    is_expired = fields.Boolean(string=_("Est périssable"))
    expired_date = fields.Date(string=_("Date expiration"),
                               help="indique la date d'échéance du document")  # deadline date
    reminder_date = fields.Date(string=_("Date de Rappel"),
                                help="indique la date de rappel avant la date d'expiration")  # Recall date
    rappel_warning = fields.Boolean(string=_("Rappel Expiration Actif"), default=True)
    alt_checksum = fields.Char("Alt Checksum/SHA1", size=40, index=True)
    group_doc_ids = fields.Many2many("res.groups", string=_("Groupe document"), domain=['|','|','|',('category_id', 'ilike', 'Document'),('name','ilike','Document'),('category_id','ilike','Transit'),('name','ilike','Transit')])
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)
    emplacement = fields.Char(string=_("Emplacement physique du document"), help="")

    @api.model
    def _get_path_(self, bin_data, sha):
        # retro compatibility
        fname = sha[:3] + '/' + sha
        full_path = self._full_path(fname)
        if os.path.isfile(full_path):
            return fname, full_path  # keep existing path

        # scatter files across 256 dirs
        # we use '/' in the db (even on windows)
        fname = sha[:2] + '/' + sha
        full_path = self._full_path(fname)
        dirname = os.path.dirname(full_path)
        if not os.path.isdir(dirname):
            os.makedirs(dirname)
        return fname, full_path

    #
    # @api.onchange("name")
    # def onchange_name(self):
    #     self.document_nature = self.env.ref('ged.group_visibly_public').id


    @api.depends("document_nature")
    def compute_group_doc(self):
        chn = ""
        liste = []
        if len(self.document_nature.group_doc_ids) != 0:
            for d in self.document_nature.group_doc_ids:
                liste.append(d.id)
            liste.sort()
            for l in liste:
                chn = chn + str(l)
            self.groups_list = chn
        else:
            self.groups_list = False


    @api.model  # fonction pour rappel popup des doc expirés notify_info
    def cron_task_file_expired(self):
        files = self.env['ir.attachment'].search([('is_expired', '=', True)])
        message = "Les documents suivants seront bientôt expirés, bien vouloir faire des mises à jour: \n <br/>"
        title = "ATTENTION -FICHIERS BIENTOT PÉRIMÉS"
        test_file = False
        for f in files:
            date_rapel = parser.parse(f.reminder_date.strftime('%Y-%m-%d'))
            today = parser.parse(date.today().strftime('%Y-%m-%d'))
            if (date_rapel <= today and f.rappel_warning):
                message = message + "- " + f.res_name + " Date expiration: " + parser.parse(f.expired_date.strftime('%Y-%m-%d')).strftime(
                    '%d-%m-%Y') + "\n<br/>"
                test_file = True

        if test_file:
            # _logger.warning(message=message)  # Envoie notification popup
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _("ATTENTION -FICHIERS BIENTOT PÉRIMÉS"),
                    'type': 'warning',
                    'message': _(message),
                    'sticky': True,
                },
            }
            user_ids = self.env['res.users']  # envoir message tchat
            res_users = self.env['res.users'].search([('id', '>', 5)])
            for rs in res_users:
                user_ids |= rs  # personne qui suit le document
            # self.message_subscribe_users(user_ids=user_ids.ids)
            self.message_post(subject="Document", subtype="mt_comment", body=message) #type="notification",
        return True


    def _compute_posting_user(self):
        test = False
        if self.is_public == False:
            list_grp_user = self.env.user.groups_id  # groupe user
            list_grp_doc = self.group_doc_ids
            t_list_gp_user = []
            t_list_gp_doc = []

            for i in list_grp_user:  # recuperation des ids des groupes de l'user courant
                t_list_gp_user.append(i.id)
            for j in list_grp_doc:
                t_list_gp_doc.append(j.id)  # recuperation des ids des groupes documents
            for k in t_list_gp_user:  # test si group user est identique a au moins un groupe document
                if k in t_list_gp_doc:
                    test = True
            if t_list_gp_doc == []:
                test = True
            if test == True:
                self.is_posting = True
            else:
                self.is_posting = False
                # self.env.user.notify_warning(message="Accès interdit, vous ne disposez pas assez de droits pour ce document !!!",title="Attention", sticky=1)
                # raise Warning(_("Accès interdit, vous ne disposez pas assez de droits pour ce document !!!"))

        else:
            self.is_posting = True

    def update_grouplist_doc(self):
        doc = self.env['ged.documents'].search([])

        for d in doc:
            liste = []
            chn = ""
            for doc_line in d:
                liste.append(doc_line.group_doc_ids.id)
            liste.sort()
            for l in liste:
                chn = chn + str(l)
            d.write({'groups_list': chn})


    def get_documents_action(self):
        document_action = self.env.ref('documents.document_action')
        action = document_action.read()[0]
        action['context'] = {'search_default_name': self.name}
        action['domain'] = str([ ('name', '=', self.name)])
        return action


class DocumentType(models.Model):
    """
    Documents Category
    """



    _name = "ged.documents.category"
    _description = "Ged Document type"

    name = fields.Char(string=_("Nom Group"),required=True, help="")
    complete_name = fields.Char(string=_("Nom"),compute="_compute_name_cat_doc") #store=True
    parent_id = fields.Many2one("ged.documents.category",string=_("Catégorie Parent"), help="")
    group_doc_ids = fields.Many2many("res.groups",string=_("Groupe document"))
    company_id = fields.Many2one("res.company",string=_("Société"), default=lambda self: self.env.user.company_id)





    @api.depends("name","parent_id")
    def _compute_name_cat_doc(self):
        for docs in self:
            if docs.parent_id:
                docs.complete_name = '%s / %s' % (docs.parent_id.complete_name, docs.name)
            else:
                docs.complete_name = docs.name



# class ResUsers(models.Model):
#     """
#     Res user inherit for check right
#     """
#
#     _inherit = "res.users"
#     _name = "res.users"
#
#
#     groups_list = fields.Char(string=_("GroupList"), compute="compute_group_users" ) #
#
#
#     def compute_group_users(self):
#         liste_of_grp = []
#         resultat = []
#         gpe = self.env['res.groups'].search(['|','|','|','|','|','|','|',('category_id', 'ilike', 'Document'),
#                                              ('name','ilike','Document'),('category_id', 'ilike', 'Transit'),
#                                              ('name','ilike','Transit'),('category_id', 'ilike', 'PAIE'),
#                                              ('category_id', 'ilike', 'G.R.H'),('category_id', 'ilike', 'GRH'),
#                                              ('category_id','ilike','BTP'),
#                                              ('id','in',self.groups_id.ids)], order='id asc') #'|',('category_id', 'ilike', 'Document'),('name','ilike','Document'),
#         # gpe = self.groups_id
#         if len(gpe) != 0:
#             for d in gpe:
#                 liste_of_grp.append(d.id)
#             liste_of_grp.sort()
#             longueur = len(liste_of_grp)
#             cpt=1
#             while cpt <= longueur:
#                 res = self.combinaison_chaine_all(liste_of_grp, cpt)
#                 for r in res:
#                     if r not in resultat:
#                         resultat.append(r)
#                 cpt = cpt+1
#         return resultat
#
#     #fonction qui prend une liste d'element (chiffre ou caractere) et une longueur de sous chaine,
#     # retourne une liste de sous chaine formé a partir de ses elements
#     def combinaison_chaine(self,liste, lgueur):
#         nb=len(liste)
#         result = []
#         if nb >= lgueur:
#             i=0
#             while i <= nb:
#                 chn =  ""
#                 s_list = liste[i:(i+lgueur)]
#                 for l in s_list:
#                     chn = chn+str(l)
#                 if (len(chn) != 0):
#                     result.append(chn)
#                 i = i + 1
#         return result
#
#     def copie_list(self, liste_of_elmt):
#         res = []
#         for l in liste_of_elmt:
#             res.append(l)
#         return res
#
#
#     #fonction qui prend une liste d'element (chiffre ou caractere) et une longueur de sous chaine
#     #  et se sert de la fonction plus haut pour retourner un univers plus grand de sous chaine
#     def combinaison_chaine_all(self,liste, lgueur):
#         nb=len(liste)
#         result = []
#         i=1
#         while i < nb:
#             l_work = self.copie_list(liste)
#             while len(l_work) != 1 :
#                 res = self.combinaison_chaine(l_work, lgueur)
#                 for r in res:
#                     if r not in result:
#                         result.append(r)
#                 if len(l_work) == i:
#                     break
#                 l_work.remove(l_work[i])
#             i = i+1
#         return result
#
#
# class ResGroups(models.Model):
#     """
#     Res group inherit for check right
#     """
#
#     _inherit = "res.groups"
#
#     users_liststring = fields.Char(compute="_compute_users_listestring")
#
#     @api.depends("users")
#     def _compute_users_listestring(self):
#         chn = ""
#         for u in self.users:
#             chn = chn + str(u.id)
#         self.users_liststring = chn