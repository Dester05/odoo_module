# -*- coding: utf-8 -*-

'''
Created on 24 Oct. 2021

@author: DESTER
'''
import werkzeug.urls
from odoo import models, fields, api,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import SUPERUSER_ID
from odoo.exceptions import *
import logging
_logger = logging.getLogger(__name__)



class MassMailing(models.Model):

    _name = "myra.mass.mailling"

    _inherit = ['mail.thread', 'mail.activity.mixin']

    _description = "Mass Mailing Infos"


    name = fields.Char(string=_("Objet"), track_visibility="onchange", help="")
    note_service_type = fields.Selection([('note_of_service','Note de Service/Rapport réunion'),
                                          ('request_exlication',"Demande d'Explication"),
                                          ('mission_order',"Ordre de Mission"),
                                          ('work_certificate',"Certificat de Travail"),
                                          ('work_attestation',"Attestation de Travail"),
                                          ('training_certificate',"Attestation de Stage"),
                                          ('salary_termination',"Cessation Paiement Salaire"),
                                          ('letter_recommendation',"Lettre de Recommandation"),
                                          ('put_on_leave',"Mise en Congé"),
                                          ('resumption_of_service',"Reprise de Service"),
                                          ('no_resumption_of_service',"Non Reprise de Service"),
                                          ('reclassification',"Reclassement"),
                                          ('recruitment',"Recrutemment"),
                                          ('classic_note',"Courier classique"),
                                          ], string=_("Type"), default="note_of_service", track_visibility="onchange", help="")
    note_meeting_type = fields.Selection([('dayly','Quotidien'),('weekly','Hebdo'),
                                          ('monthly','Mensuel'),
                                          ('speciality','Spécial')],default='dayly', string=_('Type Réunion'))
    date = fields.Date(string=_("Date"), default=date.today(), track_visibility="onchange", help="indique la date du document" )
    employee_id = fields.Many2one("hr.employee", string=_("Employee"), track_visibility="onchange",)
    letter_recommendation_partner_id = fields.Text(string=_("Destinataire Lettre de recommandation"), track_visibility="onchange",)
    number_of_note = fields.Char(string=_("Note Numéro"), help="")
    employee_ids = fields.Many2many("hr.employee", string=_("Employee Présent"), track_visibility="onchange",)
    state = fields.Selection([('draft','Brouillon'), ('done','Terminé')], default='draft', copy=False,  readonly=True, string=_("Etat"), track_visibility="onchange",)
    body_content = fields.Html(string=_("Corps du Message"))
    day_order_meeting = fields.Text(string=_("Ordre de Jour"))
    report_user_id = fields.Many2one("res.users",string=_("Secretaire du Jour"), default=lambda self: self.env.user)
    is_report_meeting = fields.Boolean(string=_("Est un Rapport Réunion"), default=False)
    project_report_ids = fields.One2many("project.meeting.report", "mass_mailing_id", string=_("Rapport des projetss"))
    # group de visibilité
    payslip_group_id = fields.Many2one("group.category.visibly",   copy=True, string=_("Groupe d'accès")) # default=_default_payslip_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    company_id = fields.Many2one("res.company",string=_("Société"), default=lambda self: self.env.user.company_id)

    doc_count = fields.Integer(string=_("Nombre Document"), compute="_get_attachment_number")
    doc_attachment = fields.Many2one("ir.attachment", string=_("document"))
    is_doc_generated = fields.Boolean(string=_("Test doc existe"), default=False, help=u"")

    @api.onchange("note_service_type","is_report_meeting")
    def onchnange_note_service_type(self):
        for rec in self:
            if rec.note_service_type == "note_of_service":
                rec.name = "Note de Service"
                if rec.is_report_meeting:
                    rec.name = "COMPTE RENDU DE REUNION MENSUELLE"
            if rec.note_service_type == "request_exlication":
                rec.name = "Demande d’explications"

            if rec.note_service_type == "mission_order":
                rec.name = "ORDRE DE MISSION"

            if rec.note_service_type == "work_certificate":
                rec.name = "CERTIFICAT DE TRAVAIL"

            if rec.note_service_type == "work_attestation":
                rec.name = "ATTESTATION DE TRAVAIL"

            if rec.note_service_type == "training_certificate":
                rec.name = "ATTESTATION DE STAGE"

            if rec.note_service_type == "salary_termination":
                rec.name = "CESSATION DE PAIEMENT DE SALAIRE"

            if rec.note_service_type == "letter_recommendation":
                rec.name = "Lettre de recommandation"

            if rec.note_service_type == "put_on_leave":
                rec.name = "MISE EN CONGE"

            if rec.note_service_type == "resumption_of_service":
                rec.name = "ATTESTATION DE REPRISE DE SERVICE"

            if rec.note_service_type == "no_resumption_of_service":
                rec.name = "ATTESTATION DE NON REPRISE DE SERVICE"

            if rec.note_service_type == "reclassification":
                rec.name = "reclassification"

            if rec.note_service_type == "recruitment":
                rec.name = "recruitment"




    
    def _get_attachment_number(self):
        read_group_res = self.env['ir.attachment'].read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['res_id'])
        attach_data = dict((res['res_id'], res['res_id_count']) for res in read_group_res)
        for record in self:
            record.doc_count = attach_data.get(record.id, 0)

    
    def action_get_attachment_tree_view(self):
        attachment_action = self.env.ref('base.action_attachment')
        action = attachment_action.read()[0]
        action['context'] = {'default_res_model': self._name, 'default_res_id': self.ids[0],
                             'default_name': self.name,'default_partner_id':self.member_id.id}
        action['domain'] = str(['&', ('res_model', '=', self._name), ('res_id', 'in', self.ids)])
        return action


    
    @api.depends("payslip_group_id")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.payslip_group_id.group_doc_ids.ids
            list_id.sort()
            if len(rec.payslip_group_id.group_doc_ids) != 0:
                for d in list_id:
                    liste.append(d)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    def send_by_email(self):
        mail_template = self.env.ref('gesdoc.email_template_mass_mailling')
        mail_template = self.env['mail.template'].sudo().browse(mail_template.id)
        mail_template.sudo().write({'report_template':self.get_report_name_template()})
        mail_template.send_mail(self.id, force_send=True)
        return {}

    def validate(self):
        for rec in self:
            rec.write({'state':'done'})

    def set_draft(self):
        for rec in self:
            rec.write({'state':'draft'})

    def set_done(self):
        for rec in self:
            rec.write({'state':'done'})

    def get_report_name_template(self):
        for rec in self:
            if rec.note_service_type == "note_of_service" and rec.is_report_meeting:
                return self.env.ref('gesdoc.report_meeting_project').id

            if rec.note_service_type == "note_of_service" and not rec.is_report_meeting:
                return self.env.ref('gesdoc.report_service_note').id

            if rec.note_service_type == "request_exlication":
                return self.env.ref('gesdoc.hr_request_explication').id

            if rec.note_service_type == "work_certificate":
                return self.env.ref('gesdoc.hr_working_certificate').id

            if rec.note_service_type == "work_attestation":
                return self.env.ref('gesdoc.hr_working_attestation').id

            if rec.note_service_type == "training_certificate":
                return self.env.ref('gesdoc.hr_stage_attestation').id

            if rec.note_service_type == "salary_termination":
                return self.env.ref('gesdoc.report_cessation_payment').id

            if rec.note_service_type == "letter_recommendation":
                return self.env.ref('gesdoc.report_hr_letter_recommandation').id

            if rec.note_service_type == "put_on_leave":
                return self.env.ref('gesdoc.report_put_on_leave').id

            if rec.note_service_type == "resumption_of_service":
                return self.env.ref('gesdoc.hr_resumption_of_service').id

            if rec.note_service_type == "no_resumption_of_service":
                return self.env.ref('gesdoc.hr_no_resumption_of_service').id

            if rec.note_service_type == "reclassification":
                return self.env.ref('gesdoc.report_hr_reclassement').id

            if rec.note_service_type == "recruitment":
                return self.env.ref('gesdoc.report_hr_recrutement').id

            if rec.note_service_type == "classic_note":
                return self.env.ref('gesdoc.report_classic_note').id

            if rec.note_service_type == "mission_order":
                return self.env.ref('gesdoc.report_mission_order').id
        return False

    def button_print_doc(self):
        for rec in self:
            _logger.info("type........"+str(rec.note_service_type))
            if rec.note_service_type == "note_of_service" and rec.is_report_meeting:
                return self.env.ref('gesdoc.report_meeting_project').report_action(rec.id)

            if rec.note_service_type == "note_of_service" and not rec.is_report_meeting:
                return self.env.ref('gesdoc.report_service_note').report_action(rec.id)


            if rec.note_service_type == "request_exlication":
                return self.env.ref('gesdoc.hr_request_explication').report_action(rec.id)

            if rec.note_service_type == "work_certificate":
                return self.env.ref('gesdoc.hr_working_certificate').report_action(rec.id)

            if rec.note_service_type == "work_attestation":
                return self.env.ref('gesdoc.hr_working_attestation').report_action(rec.id)

            if rec.note_service_type == "training_certificate":
                return self.env.ref('gesdoc.hr_stage_attestation').report_action(rec.id)

            if rec.note_service_type == "salary_termination":
                return self.env.ref('gesdoc.report_cessation_payment').report_action(rec.id)

            if rec.note_service_type == "letter_recommendation":
                return self.env.ref('gesdoc.report_hr_letter_recommandation').report_action(rec.id)

            if rec.note_service_type == "put_on_leave":
                return self.env.ref('gesdoc.report_put_on_leave').report_action(rec.id)

            if rec.note_service_type == "resumption_of_service":
                return self.env.ref('gesdoc.hr_resumption_of_service').report_action(rec.id)

            if rec.note_service_type == "no_resumption_of_service":
                return self.env.ref('gesdoc.hr_no_resumption_of_service').report_action(rec.id)

            if rec.note_service_type == "reclassification":
                return self.env.ref('gesdoc.report_hr_reclassement').report_action(rec.id)

            if rec.note_service_type == "recruitment":
                return self.env.ref('gesdoc.report_hr_recrutement').report_action(rec.id)

            if rec.note_service_type == "classic_note":
                return self.env.ref('gesdoc.report_classic_note').report_action(rec.id)

            if rec.note_service_type == "mission_order":
                return self.env.ref('gesdoc.report_mission_order').report_action(rec.id)

        return Warning("Etat document en construction !!!!!!!")

    def get_list_mail_member(self):
        list_mail = ""
        for rec in self:
            if rec.note_service_type == "note_of_service" and rec.is_report_meeting:
                for emp in rec.employee_ids:
                    if emp.user_id:
                        list_mail = list_mail + str(emp.user_id.partner_id.id)+","

            if rec.note_service_type == "note_of_service" and not rec.is_report_meeting:
                employees = self.env['hr.employee']
                for emp in employees:
                    if emp.user_id:
                        list_mail = list_mail + str(emp.user_id.partner_id.id)+","

            if rec.note_service_type not in ["note_of_service"]:
                if self.employee_id.user_id:
                    list_mail = list_mail + str(emp.user_id.partner_id.id)+","
        return list_mail

    def get_url_for_email_template(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        url = werkzeug.urls.url_join(base_url, "/web#id=%s&action=%s&model=mass.mailling&view_type=form&menu_id=" % (self.id,self.env.ref('gesdoc.mass_mailling_action').id) )
        return url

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





class ProjectMeetingReport(models.Model):
    
    _name = "project.meeting.report"
    _description = "Report project meeting"

    name = fields.Char(string=_("Projet"), help="")
    mass_mailing_id = fields.Many2one("myra.mass.mailling", string=_("Note"), help="")
    work_evolution = fields.Text(string=_("Evolution des travaux"), help="")
    mensual_objective = fields.Text(string=_("Objectif Hebdo"), help="")
    encountered_problem = fields.Text(string=_("Problème Rencontré"), help="")



    