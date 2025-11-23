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
from . import integerToWord

class ProjectSettings(models.Model):

    """
    Paramètre de configuration
    """

    _name = "project.config.settings"
    _description = "Paramètre de configuration"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']


    @api.model
    def _default_fee_ids(self):
        value = []
        value.append(
            (0,0, {'resource_id':self.env.ref('btp.resource_fg').id,'rate':5.21,'type':'general_fee','item':'E'},)
        )
        value.append(
            (0, 0, {'resource_id': self.env.ref('btp.resource_ff').id, 'rate': 7, 'type':'general_fee','item':'F'},)
        )
        value.append(
            (0, 0,
             {'resource_id': self.env.ref('btp.resource_mge_net').id, 'rate': 25, 'type':'profit','item':'I'},)
        )
        return value



    name = fields.Char(string=_("Nom Configuration"), compute="_compute_name", store=True, index=True)
    project_id = fields.Many2one("project.project", string=_("Projet"))

    fee_ids = fields.One2many("btp.sale.sheet.margin", "config_setting_id",  string=_("Frais Généraux"),default=_default_fee_ids, help="") #

    profit_margin = fields.Float(string=_("Marge sur Projet"), default=5,  help=u"")

    exoneration_tva = fields.Boolean(string=_("Exonération TVA"), default=False, help="")
    exoneration_customs = fields.Boolean(string=_("Exonération Droit de Douane"), default=False, help="")


    tva_enable = fields.Boolean(string=_("Appliquer TVA"), help=u"")
    taxe_tva_id = fields.Many2one("account.tax", string=_("TVA"), help=u"")
    ais_enable = fields.Boolean(string=_("Appliquer AIS"), help=u"")
    taxe_ais_id = fields.Many2one("account.tax", string=_("AIS"), help=u"")
    css_enable = fields.Boolean(string=_("Appliquer CSS"), help=u"")
    taxe_css_id = fields.Many2one("account.tax", string=_("CSS"), help=u"")

    customs_position_enable = fields.Boolean(string=_("Afficher Position Douanière"), help=u"")
    bank_account_id = fields.Many2one("account.journal", string=_("Banque"), domain="[('type','in',['bank']),('company_id','=',company_id)]", help=u"")
    # Caution soumission
    soumission_deposit = fields.Float(string=_("Caution de soumission"), help="")
    soumission_deposit_rate = fields.Float(string=_("Taux Caution de soumission"), help="")
    soumission_deposit_start_date = fields.Date(string=_("Date début caution soumission"))
    soumission_deposit_end_date = fields.Date(string=_("Date fin caution soumission"))
    soumission_deposit_duration = fields.Date(string=_("Durée caution soumission"))

    # Caution avance demarrage
    advance_deposit = fields.Float(string=_("Avance Caution démarrage"), help="")
    advance_deposit_rate = fields.Float(string=_("Taux Avance Caution démarrage"), help="")
    advance_deposit_start_date = fields.Date(string=_("Date début avance caution"))
    advance_deposit_end_date = fields.Date(string=_("Date fin avance caution"))
    advance_deposit_duration = fields.Date(string=_("Durée avance caution"))

    # Caution de garanti
    guarantee_deposit = fields.Float(string=_("Caution de garantie"), help=u"Represente 5 à 10% du montant de marché")
    guarantee_deposit_rate = fields.Float(string=_("Taux Caution de garantie"),
                                          help=u"Represente 5 à 10% du montant de marché")
    guarantee_deposit_start_date = fields.Date(string=_("Date début caution garantie"), help="")
    guarantee_deposit_end_date = fields.Date(string=_("Date fin caution garantie"), help="")
    guarantee_deposit_duration = fields.Date(string=_("Durée caution garantie"), help="")

    control_quantity_enabled = fields.Boolean(string=_("Activé le control de quantité des matériaux"))

    enabled_description_sdp = fields.Boolean(string=_("Afficher Description dans SDP"), defautl=False)


    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    
    @api.depends("project_id")
    def _compute_name(self):
        if self.project_id:
            self.name = "Configuration " + (self.project_id.name or "")

class ProjectGeneralFee(models.Model):
    """ """

    _name = "project.fee"
    _description = "Frais divers"

    name = fields.Char(string=_("Libellé"), help="")
    amount = fields.Float(string=_("Montant"),  help="")
    rate = fields.Float(string=_("Taux"),  help="")
    project_id = fields.Many2one("project.project", string=_("Projet"))
    project_setting_id = fields.Many2one("project.config.settings",string=_("Configuration"), help="")
    project_price_detail_id = fields.Many2one("project.price.detail",string=_("Détail prix"), help="")
    type = fields.Selection([('general_fee',"Frais généraux"),
                             ('profit',"Bénéfice"),
                             ('other',"Autre")], string=_("Type"), )
    item = fields.Char(string=_("Item"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


