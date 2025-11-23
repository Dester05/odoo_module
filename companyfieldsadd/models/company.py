# -*- coding: utf-8 -*-

'''
Created on 29 August. 2017

@author: DESTER
'''


from odoo import models, api, fields, exceptions, _

class CompanyAdd(models.Model):

    """
    Class Company add fields
    """

    _inherit = "res.company"

    x_company_dg = fields.Many2one("hr.employee", string=_("Dirigeant Entreprise"), help=u"")
    x_company_dg_substitute = fields.Many2one("hr.employee", string=_("Substitut Dirigeant Entreprise"), help=u"")
    x_company_substitute_other = fields.Many2one("hr.employee", string=_("Autre Responsable Entreprise"), help=u"")
    x_footer_commercial_informations_l1 = fields.Char(string=_("Information pied de page (line 1)"),  help=u"")
    x_footer_commercial_informations_l2 = fields.Char(string=_("Information pied de page (line 2)"),  help=u"")
    x_footer_commercial_informations_l3 = fields.Char(string=_("Information pied de page (line 3)"),  help=u"")
    x_vat = fields.Char(string=_("Numéro fiscal"), help="")
    x_role = fields.Char(string=_("Fonction"), help="")
    x_district = fields.Char(string=_("Quartier"), help="Quartier localité société")
    x_districk = fields.Char(string=_("District"), help="District localité société")
    x_place_of_districk = fields.Char(string=_("Lieu dit "), help="le lieu du quartier habité par l'employée")
    x_arrondissement = fields.Char(string=_("Arrondissement"), help="")
    x_departement = fields.Char(string=_("Département"), help="")
    x_region = fields.Char(string=_("Province/Région"), help="")
    x_telex = fields.Char(string=_("Telex"), help="")
    x_fax = fields.Char(string=_("Fax"), help="")
    x_creation_date = fields.Date(string=_("Date Creation Société"), help="Indique la date de creation de la société")
    x_juridical_nature = fields.Char(string=_("Nature Jurique"))
    x_tutelle = fields.Char(string=_("Tutelle"))
    x_date_debut_service = fields.Date(string=_("Date début service"), help="")
    x_date_effet = fields.Date(string=_("Date d'effet"), help="")
    x_matricule_siege = fields.Char(string=_("Matricule Siège"))
    x_bank_account_id = fields.Many2one(
        'res.partner.bank', string=_("Numéro de Compte Bancaire"),
        help="Numéro compte bancaire")
    x_bank_account2_id = fields.Many2one(
        'res.partner.bank', string=_("Numéro de Compte Bancaire (2)"),
        help="Numéro compte bancaire")

    default_note_saleorder = fields.Text(string=_("Note par défaut devis"))
    company_small_code = fields.Char(string="Code d'abréviation", size=5 ,default="")
    is_company_dg_substitute_apply = fields.Boolean(string=_("Appliquer P.O dans les rapports"), default=False)


