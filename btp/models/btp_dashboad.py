# -*- coding: utf-8 -*-

'''
Created on 27 Juillet. 2019
@author: DESTER
'''


from odoo import models, fields, api, exceptions,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
import json
import logging
_logger = logging.getLogger(__name__)

class BTPDashboad(models.TransientModel):
    """

    """

    _inherit = "account.report"
    _name = "btp.project.dashboad"
    _description = "BTP Project Dashboad"

    filter_date = {'date_from': '', 'date_to': '', 'filter': 'this_month'}

    name = fields.Char(string=_("Tableau de bord"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), index=True)
    previsional_margin = fields.Float(string=_("Marge provisoire (%)"), help="")
    reel_margin = fields.Float(string=_("Marge réel (%)"), help="")

    btp_dashboad_report_data = fields.Char(string=_("BTP Dashboad Data"))
    company_id = fields.Many2one('res.company', string='Company',
                                 default=lambda self: self.env['res.company']._company_default_get())



    # Fonction transformant les données json (chaine de caractère) en list ou dictionnaire
    
    def btp_dashboad_report_data_json_to_list(self):
        self.ensure_one()
        list = []
        return json.loads(self.btp_dashboad_report_data)

    # Fonction transformant les données de type list ou dictionnaire en données json (chaine de caractère)
    
    def list_to_data_json(self, list_value):
        return json.dumps(list_value)


    def _get_columns_name(self, options):

        return [{'name':_('Catégorie Ressource'),'zone':'all'},
                {'name':_('Ressource'),'zone':'all'},
                {'name':_('Quantité prévu'),'zone':'prev'},#quantité ici represente le temps totoal d'une ressource ou sa quantité si ressource materiel
                {'name':_('Prix unitaire'),'zone':'prev'},
                {'name':_('Total prévu'),'zone':'prev'},
                #{'name':_('Quantité réel'),'zone':'réel'},
                {'name':_('Prix unitaire'),'zone':'réel'},
                {'name':_('Total réel'),'zone':'réel'},
                #{'name': _('Quantité vente'), 'zone': 'vente'},
                #{'name':_('PU vente'),'zone':'vente'},
                {'name':_('Total vente'),'zone':'vente'},
                {'name':_('Ecart')},
                {'name':_('TM prévu'),'zone':'marge'},
                {'name':_('Marge prévu'),'zone':'marge'},
                {'name':_('TM réel'),'zone':'marge'},
                {'name':_('TM réel'),'zone':'marge'},
                ]
    

    def _get_templates(self):
        templates = super(BTPDashboad, self)._get_templates()
        templates['main_table_header_template'] = 'btp.template_dashboad_table_header'
        #templates['line_template'] = 'btp.line_template_dashboad_report'
        self = self.with_context(project_id=2)
        self = self.with_context(project_name = self.env['project.project'].browse(self.env.context.get('project_id',False)).name )
        _logger.info("TEST  CONTEXT   " + str(self.env.context))

        return templates
    
    @api.model
    def _get_report_name(self):
        return _("BTP Dashboad")


    def _get_dashboad_data(self):

        data = []
        ligne = []
        line_data = []
        ligne_total = []
        ligne_total_all = []
        bloc_cat_ressource = []
        cat_ressources = self.env['resource.category'].search([])
        ressources = self.env['btp.task.resource'].search(
            [('project_id', '=', 2 ), ('company_id', '=', self.env.user.company_id.id)])
        total_sale_amount = 0
        global_total_sale_amount = 0
        total_total_amount_prev = 0
        global_total_total_amount_prev = 0
        total_total_amount_reel = 0
        global_total_total_amount_reel = 0
        total_marge_prev = 0
        global_total_marge_prev = 0
        total_marge_reel = 0
        global_total_marge_reel = 0
        total_ecart = 0
        global_total_ecart = 0
        for c_cat in cat_ressources:
            for res in ressources:
                if c_cat.id == res.category_id.id:
                    if res.uom_id.category_id.id == self.env.ref("uom.uom_categ_wtime").id:
                        qte = res.total_resource_time_prev
                    else:
                        qte = res.quantity
                    marge_prev = res.sale_amount - res.total_amount_prev
                    taux_marge_prev = 0
                    taux_marge_reel = 0
                    if res.sale_amount != 0:
                        taux_marge_prev = ((res.sale_amount - res.total_amount_prev)/res.sale_amount)*100
                        taux_marge_reel = ((res.sale_amount - res.total_amount_reel)/res.sale_amount)*100
                    marge_reel = res.sale_amount - res.total_amount_reel
                    ecart = res.total_amount_reel - res.total_amount_prev
                    ligne.append({'id':c_cat.id, 'categorie':c_cat.name,'ressource':res.resource_id.name,
                                  'qty_prev':qte,'pu_prev':res.price_unit_prev,
                                  'total_prev':res.total_amount_prev,'total_vente':res.sale_amount,
                                  'pu_reel':res.price_unit_reel,'total_reel':res.total_amount_reel,
                                  'ecart':ecart,
                                  'taux_marge_prev':taux_marge_prev,'marge_prev':marge_prev,
                                  'taux_marge_reel':taux_marge_reel,'marge_reel':marge_reel})
                    line_data.append({'id':c_cat.id,'name':c_cat.name,
                                      'columns':[{'name':res.resource_id.name},
                                                 {'name':qte},  #qte_prevu
                                                 {'name':res.price_unit_prev},  #prix_unit_prev
                                                 {'name':res.total_amount_prev},  #total_prev
                                                 {'name':res.price_unit_reel},
                                                 {'name':res.total_amount_reel},
                                                 {'name': res.sale_amount},  # cout_vente
                                                 {'name':ecart},
                                                 {'name':taux_marge_prev},
                                                 {'name':marge_prev},
                                                 {'name':taux_marge_reel},
                                                 {'name':marge_reel}]})
                    total_marge_prev += marge_prev
                    total_marge_reel += marge_reel
                    total_sale_amount += res.sale_amount
                    total_total_amount_prev += res.total_amount_prev
                    total_total_amount_reel += res.total_amount_reel
                    total_ecart += ecart
            ligne_total.append({'total_total_amount_prev':total_total_amount_prev,
                                'total_sale_amount':total_sale_amount,'total_total_amount_reel':total_total_amount_reel,
                                'total_ecart':total_ecart,
                                'total_marge_prev':total_marge_prev,'total_marge_reel':total_marge_reel})
            bloc_cat_ressource.append({'ligne':ligne,'ligne_total':ligne_total})
            global_total_marge_prev += total_marge_prev
            global_total_marge_reel += total_marge_reel
            global_total_sale_amount += total_sale_amount
            global_total_total_amount_prev += total_total_amount_prev
            global_total_total_amount_reel += total_total_amount_reel
            global_total_ecart += total_ecart

            ligne = []
            ligne_total = []
            total_sale_amount = 0
            total_total_amount_prev = 0
            total_total_amount_reel = 0
            total_marge_prev = 0
            total_marge_reel = 0
            total_ecart = 0
        ligne_total_all.append({'global_total_total_amount_prev':global_total_total_amount_prev,
                                'global_total_sale_amount':global_total_sale_amount,
                                'global_total_total_amount_reel':global_total_total_amount_reel,
                                'global_total_ecart':global_total_ecart,
                                'global_total_marge_prev':global_total_marge_prev,
                                'global_total_marge_reel':global_total_marge_reel})
        data.append({'bloc_cat_ressource':bloc_cat_ressource,'ligne_total_all':ligne_total_all,'line_data':line_data})
        return data


    @api.model
    def _get_lines(self, options, line_id=None):
        # _logger.info("TEST  CONTEXT IN GET_LINES...  " + str(self.env.context))
        lines = []
        lines = self._get_dashboad_data()[0].get('line_data')
        # _logger.info("BTP......LINE DATA......."+str(lines))
        return lines


# class GeneralLedgeTest(models.AbstractModel):
#
#     _inherit = "account.general.ledger"
#
#     @api.model
#     def _get_lines(self, options, line_id=None):
#         res = super(GeneralLedgeTest, self)._get_lines(options, line_id)
#         _logger.info("REPORT LINE DATA......................  "+str(res))
#         return res