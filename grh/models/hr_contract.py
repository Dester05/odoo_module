# -*- coding: utf-8 -*-

'''
Created on 16 jan. 2017

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
from odoo.exceptions import *
import uuid
import json
import logging
_logger = logging.getLogger(__name__)

class hr_contract(models.Model):

    """
    creating news fields to extend module contract
    """

    _inherit = "hr.contract"

    x_nature_id = fields.Many2one("hr.contract.nature", string=_("Nature Contrat"), help="")
    x_is_prolonged = fields.Boolean(string=_("Prolongé ce contrat ?"), help="")
    x_motif_prolongation = fields.Char(string=_("Motif Prolongation Essaie"))
    x_new_trial_date_start = fields.Date(string=_(""), help="Nouvelle date début de prolongation contrat")
    x_new_trial_date_end = fields.Date(string=_(""), help="Nouvelle date fin de prolongation contrat")
    x_trial_appreciation = fields.Text(string=_("Appréciation Essaie"), help="")
    x_name_user_decided = fields.Many2one("hr.employee", string=_("Nom du décideur"), help="")
    x_sanction_ids = fields.One2many("hr.employee.sanction", "contract_id",copy=True, string=_("Sanctions"))
    x_contract_line_ids = fields.One2many("hr.contract.line", "contract_id", copy=True, string=_("Avantages/Primes"))
    x_is_salaried = fields.Boolean(string=_("Est salarié de la structure"), default=True, help="")


    #Depart ou licencement
    x_motif_depart = fields.Text(string=_("Motif Depart"))
    x_date_depart = fields.Date(string=_("Date Depart"), help="")
    x_date_debut_preavis = fields.Date(string=_("Date début préavis"), help="")
    x_date_fin_preavis = fields.Date(string=_("Date fin préavis"), help="")
    x_solde_tout_compte = fields.Float(string=_("Montant solde de tout compte"),default=0.0, help="")
    x_avance_solde_tout_compte = fields.Float(string=_("Avance solde tout compte"),default=0.0, help="")
    x_reste_solde_tout_compte = fields.Float(string=_("Reste solde tout compte"),default=0.0, help="")
    x_indemnite = fields.Float(string=_("Indemnité"),default=0.0, help="")



    #x_duree_travail = fields.Float(string=_("Durée de Travail (en heure)"),default=0.0, help="")

    x_indemnite_percue = fields.Float(string=_("Indemnité perçue"),default=0.0, help="Indique la renumération d'une fonction de l'etat")
    #ajout ressent
    x_numero_autorisation_ind_work = fields.Char(string=_("Numéro"))
    x_date_autorisation_ind_work = fields.Date(string=_("Date Autorisation"))
    x_duree_autorisation_ind_work = fields.Float(string=_("Durée de validité (en année)"))
    x_signataire_autorisation_ind = fields.Char(string=_("Signataire Autorisation"))


    #surchage

    wage = fields.Float(string=_('Wage'), digits=(16, 2), required=True, help="Basic Salary of the employee")
    state = fields.Selection(selection_add=[('complement', 'Complement')], string='Status', group_expand='_expand_states', copy=False,
        tracking=True, help='Status of the contract', default='draft')



class hr_contract_nature(models.Model):
    """
    nature contract
    """
    _name = "hr.contract.nature"
    _description = "Employee Nature"

    name = fields.Char(string=_("Nature Contrat"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)



class hr_sanction(models.Model):
    """
    Sanction of Employee
    """

    _name = "hr.employee.sanction"
    _description = "Employee Sanction"
    _rec_name = "nom_faute"

    CSQCES_SANCTION = [
        (u"mise a pied",u"Mise à pied"),
        (u"Licencement",u"Licencement"),
        (u"autres",u"Autre")
    ]


    nom_faute = fields.Char(string=_("Nom Sanction"), help="")
    employee_id = fields.Many2one("hr.employee",string=_("Employé"))
    description_faute = fields.Text(string=_("Description "), help="")
    type_sanction = fields.Many2one("hr.sanction.category", string=_("Type Sanction"))
    date_faute = fields.Date( string=_("Date Faute"))
    degre_gravite = fields.Char(string=_("Degré Gravité"), help="")
    cout_sanction = fields.Char(string=_("Coût Sanction"))
    date_sanction = fields.Date(string=_("Date Sanction"))
    date_validation = fields.Date(string=_("Date Validation Sanction"))
    commenditaire = fields.Many2one("hr.employee",string=_("Sanction demandé par"))
    personne_validee = fields.Many2one("hr.employee",string=_("Sanction validé par "))
    contract_id = fields.Many2one("hr.contract",string=_("Contrat"))
    consequence_sanction = fields.Selection(CSQCES_SANCTION,string=_("Conséquence Sanction"))
    test_compute = fields.Boolean(string=_("Déja Considéré dans la paie"), default=False,readonly=True)
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


    @api.onchange("contract_id")
    def onchange_employee_id(self):
        for rec in self:
            rec.employee_id = rec.contract_id.employee_id.id


class hr_sanction_category(models.Model):
    """
    Category of Sanction
    """

    _name = "hr.sanction.category"
    _description = "Employee Sanction Category"

    name = fields.Char(string=_("Type Sanction"), help="")




class hr_contract_line(models.Model):
    """
    Class for advantage, bonus, and orther benefit
    """
    _name="hr.contract.line"
    _description = "Employee COntract"

    TYPE_ADVANTAGE = [
        ('materiel','MATERIEL'),
        ('financier','FINANCIER'),
    ]

    STATE = [
        ('enabled',u'Activé'),
        ('desabled',u'Desactivé'),
    ]

    name = fields.Char(string=_("Nom Avantage"), help=u"")
    type = fields.Selection(TYPE_ADVANTAGE, default='financier', string=_("Type"), help=u"")
    amount = fields.Float(string=_("Montant (% au salaire de base)"),  default=0, help=u"")
    amount_rate = fields.Float(string=_("Pourcentage"),  default=0, help=u"")
    state = fields.Selection(STATE, string=_("Etat"), default='enabled', help=u"")
    date_attrib = fields.Date(string=_("Date Attribution"), compute="_compute_date_attribution", store=True, readonly=False, help=u"")
    signatory = fields.Many2one("hr.employee", string=_("Personne Signataire"), help=u"")
    contract_id = fields.Many2one("hr.contract",string=_("Contrat"))
    hr_salary_id = fields.Many2one("hr.salary.rule", string=_("Règle Salariale"), help=u"")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)



    @api.depends("name","contract_id") #self.env.context.get('payslip_c_id',None
    def _compute_date_attribution(self):
        for ct_line in self:
            ct_line.date_attrib = ct_line.contract_id.date_start


