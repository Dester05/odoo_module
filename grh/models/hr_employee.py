# -*- coding: utf-8 -*-

'''
Created on 13 jan. 2017

@author: DESTER
'''

from odoo import fields, models, api, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *

import logging

_logger = logging.getLogger(__name__)


class hr_employee(models.Model):

    _inherit = "hr.employee"

    STATES = [('open','ouvert'),
              ('sent','attente validation'),
              ('validated','validé'),]

    @api.model
    def create(self, vals):
        res = super(hr_employee, self).create(vals)
        #creation automatique d'un partner identique à l'employée
        if len(res.address_id) == 0:
            partner = self.env['res.partner'].create({'name': res.name,
                                                      'country_id': res.country_id.id,
                                                      'city': res.x_city,
                                                      'street': (res.x_districk  or "")+ ' ' + (res.x_place_of_districk or ""),
                                                      'function': res.job_id.name,
                                                      'phone': res.x_phone_personnel,
                                                      'email': res.x_mail_personnel,
                                                      })
            res.write({'address_id':partner.id})
        return res

    x_attachment_number = fields.Integer(compute='_get_attachment_number', string=_("Number of Attachments"))
    x_attachment_ids = fields.One2many('ir.attachment', 'res_id', domain=[('res_model', '=', 'hr.employee')], string=_('Attachments'))
    x_child_ids = fields.One2many("hr.employee.child", "employee_id", string=_("Enfants"))
    x_conjoints_ids = fields.One2many("hr.employee.conjoints", "employee_id", string=_("Conjoints"))
    x_diplome_ids = fields.One2many("hr.employee.diplomes", "employee_id", string=_("Diplomes"))

    x_certifications = fields.One2many("hr.employee.certification", "employee_id", string=_("Certifications"))
    x_child_number = fields.Integer(string=_("Nb d'enfants"), readonly=True, help='')
    x_conjoints_number = fields.Integer(string=_("Nombre de conjoints"), help='')
    x_resident_permit = fields.Char(string=_("N° Carte de Séjour"), help="Numéro Carte de Séjour")
    x_date_of_issue = fields.Date(string=_("Date délivrance pièce"), help="")
    x_place_of_issue = fields.Char(string=_("Lieu délivrance pièce"), help="")
    x_bank_account_id = fields.Many2one(
        'res.partner.bank', string=_("Numéro de Compte Bancaire (2)"),
        domain="[('partner_id', '=', address_id), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        groups="hr.group_hr_user",
        tracking=True,
        help="Numéro compte bancaire")
    bank_account_select = fields.Selection([('account_bank_first','Compte Bancaire 1'),
                                            ('account_bank_second','Compte Bancaire 2')], default="account_bank_first", string=_("Banque à utiliser"), help="" )
    x_city = fields.Char(string=_("Ville "), help="Ville d'habité par l'employée")
    x_district = fields.Char(string=_("Quartier"), help="Quartier habité par l'employée")

    x_place_of_districk = fields.Char(string=_("Lieu dit "), help="le lieu du quartier habité par l'employée")
    x_employee_category = fields.Many2one("hr.employee.categorie", string=_("Catégorie Employée"), help="")
    x_employee_stage_ids = fields.One2many("hr.employee.stage","employee_id",string=_("Stages"))


    x_matricule = fields.Char(string=_("Numéro Matricule"), help="")
    x_region_birthday = fields.Char(string=_("Province Naissance"), help="")
    x_department_birthday = fields.Char(string=_("Département Naissance"), help="")
    x_arrondissement_birthday = fields.Char(string=_("Arrondissement Naissance"), help="")
    x_districk_birthday = fields.Char(string=_("District Naissance"), help="")

    x_districk = fields.Char(string=_("District"), help="District habité par l'employée")
    x_arrondissement = fields.Char(string=_("Arrondissement"), help="")
    x_departement = fields.Char(string=_("Département"), help="")
    x_region = fields.Char(string=_("Province/Région"), help="")

    x_nom_de_jeune_fille = fields.Char(string=_("Nom de Jeune fille"), help="")
    x_phone_personnel = fields.Char(string=_("Téléphone Personnel"), help="")
    x_mail_personnel = fields.Char(string=_("Adresse électronique Personnelle"), help="")
    x_address_personnel = fields.Char(string=_("Adresse : BP"), help="")

    x_personne_a_prevenir_name = fields.Char(string=_("Nom Personne à prévenir"), help="")
    x_personne_a_prevenir_phone = fields.Char(string=_("Téléphone Personne à prévenir"), help="")
    x_statut_employee = fields.Char(string=_("Statut employée"))


    #surcharge
    marital = fields.Selection(selection_add=[('union libre', 'Union libre')], string=_('Marital Status'))
    children = fields.Integer(string=_('Number of Children'))


    x_father_name = fields.Char(string=_("Nom du père"), help=u"")
    x_mother_name = fields.Char(string=_("Nom de la mére"), help=u"")
    country_code = fields.Char(string=_("Code Pays"), compute="_compute_code_country", store=True)

    state = fields.Selection(STATES, string=_("Etat"), default="open", help="Indique l'etat de modification des informations sur l'employé")
    work_location = fields.Char(string=_("Work Location"))
    identification = fields.Char(string=_("Identification"))

    def send_to_validated(self):
        self.write({'state':'sent'})

    def set_open(self):
        self.write({'state': 'open'})

    
    @api.depends("country_id")
    def _compute_code_country(self):
        for hr_emp in self:
            hr_emp.country_code = hr_emp.company_id.country_id.code


    @api.onchange('x_child_ids')
    def onchange_number_child(self):
        nb_child = len(self.env['hr.employee.child'].search([('employee_id','=',self.id)]))
        self.x_child_number = len(self.x_child_ids)
        self.children = len(self.x_child_ids)


    @api.onchange('x_conjoints_ids')
    def onchange_number_conjoint(self):
        self.x_conjoints_number = len(self.x_conjoints_ids)

    
    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', 'hr.employee'), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.x_attachment_number = attach_data.get(record.id, 0)


    
    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action




    #cette fonction retourne le titre d'un employée (M ou Mme) pour les differents raports
    def _compute_titre_employee(self):
        if self.gender == "male":
            return  "Monsieur"
        else:
            if self.gender == "female":
                return "Madame"
            else:
                return "M./Mme."

     # retourne la date en lettre en francais d'une date au format AAAA-MM-JJ
    def getNameDate(self,dat):
        mois = [_('Janvier'),_('Février'),_('Mars'),_('Avril'),_('Mai'),_('Juin'),_('Juillet'),_('Août'),_('Septembre'),_('Octobre'),_('Novembre'),_('Décembre')]
        m = mois[parser.parse(dat).month-1]
        d = parser.parse(dat).day
        y = parser.parse(dat).year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd+" "+m+" "+str(y)

    #cette fonction calcul la date de debut de 'lemployé dans l'entreprise
    def _compute_date_debut(self):
        # dat = date.today().strftime('%Y-%m-%d')
        dat = self.contract_id.date_start
        for ct in self.contract_ids:
            if ct.date_start <= dat:
                dat = ct.date_start
        return self.getNameDate(dat.strftime('%Y-%m-%d'))


    def _compute_date_fin(self):
        if self.contract_id.date_end == False or self.contract_id.date_end == "":
            return self.getNameDate(date.today().strftime('%Y-%m-%d'))
        else:
            return self.getNameDate(self.contract_id.date_end.strftime('%Y-%m-%d'))

    #retourne l'annee scolaire de la date du jour
    def _compute_annee_scolaire_encours(self):
        dat = date.today()
        if dat.month >= 9:
            annee_scolaire = str(dat.year)+"-"+str(dat.year+1)
        else:
            annee_scolaire = str(dat.year-1)+"-"+str(dat.year)
        return annee_scolaire


    def _compute_annee_scolaire_date_debut_contrat(self):
        dat = self.contract_id.date_start.strftime('%Y-%m-%d')
        for ct in self.contract_ids:
            if ct.date_start <= dat:
                dat = ct.date_start
        dat = parser.parse(dat)
        if dat.month >= 7:
            annee_scolaire = str(dat.year)+"-"+str(dat.year+1)
        else:
            annee_scolaire = str(dat.year-1)+"-"+str(dat.year)
        return annee_scolaire

    # retourne le pronom possessif d'une personne
    def _compute_pronom_perso(self):
        if self.gender == "male":
            return "Il"
        else:
            if self.gender == "female":
                return "Elle"
            else:
                return "Elle/Il."

    #test si une chaine de caractère commence par une voyelle
    def _test_debut_chaine_voyelle(self,chaine):
        voyelle = ['a','e','i','o','u','y','à','â','é','è','ê','î','ï','û','A','E','I','O','U','Y']
        if chaine[0] in voyelle:
            return True
        else:
            return False

    def _get_matricule_enseignant(self):
        sit_adm = self.x_employee_sit_administrative_ids
        chn = ""
        for st in sit_adm:
            chn = st.matricule
        return chn

    
    def _compute_is_date_file_remimded(self):
        return True

    
    def write(self, vals):
        res = super(hr_employee, self).write(vals)

        _logger.info("Check...self.env.user.groups_id.ids..."+str(self.env.user.groups_id.ids))
        _logger.info("Check...grh.group_responsible.id.."+str(self.env.ref("grh.group_responsible").id))

        # if 'number_loan' not in vals and 'state' not in vals and 'pin' not in vals and self.state == 'validated':
        #     if self.env.ref("grh.group_responsible").id not in self.env.user.groups_id.ids or self.env.ref(
        #             "base.group_system").id not in self.env.user.groups_id.ids or self.env.ref('base.public_user').id not in self.env.user.groups_id.ids:
        #         if  self.user_id and self.env.user.id != self.user_id.id:
        #             raise ValidationError("Désolé, vous ne pouvez pas modifier une fiche employé déjà validée, veuillez contacter le responsable RH")
        return res

    def action_get_sanctions_view(self):
        contract  = self.env['hr.contract'].search([('employee_id','=',self.id),('state','in',['open','draft'])], limit=1)
        sanct_action = self.env.ref('grh.hr_hr_employee_sanction_action')
        action = sanct_action.read()[0]
        action['context'] = {'default_employee_id': self.id,
                             'default_contract_id': contract.id or False,
                             }
        action['domain'] = str([('employee_id', '=', self.id)])
        return action


class hr_department(models.Model):
    """
    Department of employee
    """

    _inherit = "hr.department"
    _name = "hr.department"

    x_city = fields.Char(string=_("Ville ou Quartier"), help="Ville ou Quartier ou est situé le department")


class Employee_child(models.Model):

    _name = "hr.employee.child"
    _description = "Employee Child"

    SEXE = [
        (u"Masculin",u"Masculin"),
        (u"Feminin",u"Féminin"),
        (u"Inconnu",u"Inconnu"),
    ]
    employee_id = fields.Many2one("hr.employee" ,string="Parent", index=True, help="Le père ou la mère de l'enfant")
    name = fields.Char(string=_("Nom enfant"), required=True, help="nom de l'enfant")
    surname = fields.Char(string=_("Prénom"),help="prénom de l'enfant")
    rang = fields.Integer(string=_("Rang de l'enfant"), help="indique le rang d'accouchement de l'enfant")
    sexe = fields.Selection(SEXE,string=_("Sexe"),help='')
    birthday = fields.Date(string=_("Date Naissance"), help='')
    place_of_birth = fields.Char(string=_("Lieu de Naissance"), help='')
    school = fields.Char(string=_("Ecole fréquentée "), help="indique l'école fréquenté par l'enfant au moment actuel")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class Employee_categorie(models.Model):
    """
    Category of Employee
    """
    _name = "hr.employee.categorie"
    _description = "Employee Categorie"
    _order = "name"
    _rec_name = 'complete_name'

    #compute="_compute_name_cat_employee"
    name = fields.Char(string=_("Nom Catégorie"), help="Indique le nom de la catégorie d'un employée ", required=True)
    complete_name = fields.Char(string=_("Nom"),compute="_compute_name_cat_employee",recursive=True, store=True)
    parent_id = fields.Many2one("hr.employee.categorie",string=_("Catégorie Parent"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.depends('name', 'parent_id.complete_name')
    def _compute_name_cat_employee(self):
        for category in self:
            if category.parent_id:
                category.complete_name = '%s / %s' % (category.parent_id.complete_name, category.name)
            else:
                category.complete_name = category.name




class Employee_conjoints(models.Model):
    """
    Conjoint of employee
    """
    _name = "hr.employee.conjoints"
    _description = "Employee Conjoint"

    employee_id = fields.Many2one("hr.employee" ,string="Employé", index=True, help="")
    name = fields.Char(string=_("Nom du Conjoint"), required=True, help="indique le nom du conjoint ou de la conjointe")
    surname = fields.Char(string=_("Prénom"), help="prénom du conjoint ou de la conjointe")
    profession = fields.Char(string=_("Profession du conjoint"), help="")
    company = fields.Many2one("res.partner", string=_("Employeur du conjoint"), help="")
    reference_wedding = fields.Char(string=_("Acte de Mariage N°"), help="référence Acte de mariage si marié")
    telephone = fields.Char(string=_("Téléphone"), help="")
    rang = fields.Integer(string=_("Rang de la conjointe"), help="rang de la conjointes")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)



class Employee_certification(models.Model):
    """
    Certifications of employee
    """

    _name = "hr.employee.certification"
    _description = "Employee Certification"

    MENTION = [
        (u"passable", u"PASSABLE"),
        (u"assez bien", u"ASSEZ BIEN"),
        (u"bien", u"BIEN"),
        (u"très bien", u"TRES BIEN"),
        (u"excellent", u"EXCELLENT"),
        (u"parfait", u"PARFAIT"),
    ]

    employee_id = fields.Many2one("hr.employee" ,string="Employé", index=True, help='')
    name = fields.Char(string=_("Libellé certification"), help="", required=True)
    date_certification = fields.Date(string=_("Date certification"), help="")
    domaine_certification = fields.Char(string=_("Domaine Certification"), help="")
    certificateur = fields.Char(string=_("Personne/Structure Certificateur"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class Employee_diplome(models.Model):
    """
    Diplômes of employee
    """

    _name = "hr.employee.diplomes"
    _description = "Employee Diplomes"

    MENTION = [
        ("passable", u"PASSABLE"),
        ("assez bien", u"ASSEZ BIEN"),
        ("bien", u"BIEN"),
        ("très bien", u"TRES BIEN"),
        ("excellent", u"EXCELLENT"),
        ("parfait", u"PARFAIT"),
    ]
    current_year = time.localtime().tm_year
    LISTE_YEARS = [
        (str(current_year-1),str(current_year-1)),
        (str(current_year),str(current_year)),
        (str(current_year+1),str(current_year+1)),
        (str(current_year+2),str(current_year+2)),
        (str(current_year+3),str(current_year+3)),
        (str(current_year+4),str(current_year+4)),
        (str(current_year+5),str(current_year+5)),
    ]

    employee_id = fields.Many2one("hr.employee" ,string="Employé", index=True, help='')
    name = fields.Char(string=_("Libellé diplôme"), required=True, help="")
    date_obtention = fields.Date(string=_("Date d'obtention"), help="")
    mention = fields.Selection(MENTION,string=_("Mention"), help="")
    lieu_obtention = fields.Char(string=_("Lieu Obtention"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    # year = fields.Char(LISTE_YEARS, string=_("Année Obtention"), help=u"")

class Employee_formation(models.Model):

    """
    Formations of employee
    """

    _name = "hr.employee.formation"
    _description = "Employee Formation"


    employee_id = fields.Many2one("hr.employee" ,string="Employé", index=True, help='')
    name = fields.Char(string=_("Libellé formation"), required=True, help="")
    date_formation = fields.Date(string=_("Date formation"), help="Indique la date de fin de formation")
    domaine_formation = fields.Char(string=_("Domaine formation"), help="")
    formateur = fields.Char(string=_("Personne/Structure Formateur"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


class Employee_stage(models.Model):
    """
    Stage of Employee
    """

    _name = "hr.employee.stage"
    _description = "Employee Stage"

    name = fields.Char(string=_("Intitulé"), help="")
    date_stage = fields.Date(string=_("Date Stage"), help="")
    lieu_stage = fields.Char(string=_("Lieu stage"), help="")
    duree_stage = fields.Integer(string=_("Durée stage"), help="")
    employee_id = fields.Many2one("hr.employee" ,string="Employé", index=True, help='')
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)



