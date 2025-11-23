# See LICENSE file for full copyright and licensing details.

# import time
import re
import calendar
from datetime import datetime, date, timedelta
from odoo import models, fields, api
from odoo.tools.translate import _
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
from odoo.exceptions import except_orm
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import time
from dateutil import parser
import json
import logging
from fpdf import FPDF
import os
import qrcode
import base64
from io import BytesIO
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter


_logger = logging.getLogger(__name__)


class ExamResultCard(models.Model):
    """ """

    _name = "exam.result.card"
    _description = "Bulletin Elève/Etudiant"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    name = fields.Char(string=_("Nom Bulletin"), help="")
    exam_id = fields.Many2one("exam.exam", string=_("Examens"), help="")
    exam_result_id = fields.Many2one("exam.result", string=_("Résultat Examen"), help="")

    result_ids = fields.Many2many("exam.subject",'exam_subject_card_rel','exam_result_card_id','exam_subject_id', string=_("matières d'examen"))
    result_trimestre_ids = fields.Many2many("exam.subject",'exam_subject_card_trimestre_rel','exam_result_card_id','exam_subject_id', string=_("matières Trimestre"))

    school_id = fields.Many2one('school.school', 'Ecole', required=True)

    student_id = fields.Many2one("student.student", "Nom Elève",
                                 required=True,
                                 help="Select Student")
    standard_id = fields.Many2one("school.standard", "Classe Année",
                                  help="Select Standard")
    academic_year_id = fields.Many2one('academic.year', 'Année académique', help="Select Academic Year")
    trimestre_section = fields.Selection([('trimestre_1', "Trimestre 1"),
                                          ('trimestre_2', "Trimestre 2"),
                                          ('trimestre_3', "Trimestre 3"),
                                          ], string=_("Trimestre"), help="")
    semestre_section = fields.Selection([('semestre_1', "Semestre 1"),
                                         ('semestre_2', "Semestre 2"),
                                         ], string=_("Semestre"), help="")
    type_sequence = fields.Selection([('sequence_1', 'Sequence 1'),
                             ('sequence_2', 'Sequence 2'),
                             ('sequence_3', 'Sequence 3'),
                             ('sequence_4', 'Sequence 4'),
                             ('sequence_5', 'Sequence 5'),
                             ('sequence_6', 'Sequence 6'),
                             ], string=_("Sequence"), help="")

    state = fields.Selection([('draft','Brouillon'),
                              ('open','Ouvert'),
                              ('done','Terminé')], default="draft", string=_("Status"))

    student_quarterly_average = fields.Float(string=_("Moyenne Trimestriel Elève"),help="")
    student_sequencial_average = fields.Float(string=_("Moyenne Séquenciel Elève"),help="")
    student_annual_average = fields.Float(string=_("Moyenne Annuelle Elève"),help="")

    student_quarterly_rank = fields.Float(string=_("Rang Trimestriel Elève"), help="")
    student_sequencial_rank = fields.Float(string=_("Rang Séquenciel Elève"), help="")
    student_annual_rank = fields.Float(string=_("Rang Annuelle Elève"), help="")

    standard_quarterly_average = fields.Float(string=_("Moyenne Trimestriel Classe"), help="")
    standard_sequencial_average = fields.Float(string=_("Moyenne Séquenciel Classe"), help="")
    standard_annual_average = fields.Float(string=_("Moyenne Annuelle Classe"), help="")

    min_average = fields.Float(string=_("Moyenne minimale"))
    max_average = fields.Float(string=_("Moyenne maximale"))

    standard_quarterly_rank = fields.Float(string=_("Rang Trimestriel Classe"), help="")
    standard_sequencial_rank = fields.Float(string=_("Rang Séquenciel Classe"), help="")
    standard_annual_rank = fields.Float(string=_("Rang Annuelle"), help="")

    total_absence = fields.Integer(string=_("Total Absence"), help="")
    total_absence_justify = fields.Integer(string=_("Total Absence Justifié"), help="")
    total_retard = fields.Integer(string=_("Total Retard"), help="")
    total_retard_justify = fields.Integer(string=_("Total Retard Justifié"), help="")
    total_warning = fields.Integer(string=_("Total Avertissement"))
    total_blame = fields.Integer(string=_("Total Blame"))
    total_retain = fields.Integer(string=_("Total Retenus"))
    total_exclusion = fields.Integer(string=_("Total Exclusion"))

    roll_of_honor = fields.Boolean(string=_("Tableau d'honneur"), default=False)
    encouragement = fields.Boolean(string=_("Encouragement"), default=False)
    congratulations = fields.Boolean(string=_("Félicitation"), default=False)
    warning = fields.Boolean(string=_("Avertissement"), default=False)
    blame = fields.Boolean(string=_("Blame"), default=False)
    grade_system = fields.Many2one('grade.master', "Système de classement", help="Select Grade System")
    grade_line_id = fields.Many2one('grade.line', "Grade")
    decision = fields.Selection([('admis','Admis'),
                                 ('echec','Echec')], string=_("Décision de passage"))

    discipline_decision = fields.Selection([('continue',''),
                                            ('exclusion','Exclus')], default='continue', string=_("Décision de discipline"))

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data("Ecole: "+(self.school_id.name or "")+ " Année Academique: "+(self.academic_year_id.name or "")+"Classe: "+(self.standard_id.name or "") +"Nom Eleve: "+(self.student_id.name or "") +"Sequence : "+(self.type_sequence or "")+"Trimestre : "+(self.trimestre_section or "")+ "- Moyenne Sequence:"+str(self.student_sequencial_average or "")+"- Moyenne trimmestre:"+str(self.student_quarterly_average or "")+"- Moyenne Annuel:"+str(self.student_annual_average or "")+"- Rang Sequence "+str(self.student_sequencial_rank or "")+"- Rang trimestre:"+str(self.student_quarterly_rank or "")+"- Rang Annuel "+str(self.standard_annual_rank or ""))
        qr.make(fit=True)
        img = qr.make_image()
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    def get_grade_trimestre(self,grade_system,obtain_note):
        grade_lines = grade_system.grade_ids
        for grade_id in grade_lines:
            if obtain_note >= grade_id.from_mark and obtain_note <= grade_id.to_mark:
                return grade_id.grade
        return ""

    def get_rank_letter(self, rank):
        rnk = int(rank)
        if rnk == 1:
            return "1er"
        else:
            return str(rnk)+"ème"

    def get_trimestre(self):
        if self.trimestre_section == "trimestre_1":
            return "1er Trimestre"
        if self.trimestre_section == "trimestre_2":
            return "2ème Trimestre"
        if self.trimestre_section == "trimestre_3":
            return "3ème Trimestre"

    def set_done(self):
        exam_result_card = self.env['exam.result.card'].search([('exam_id', '=', self.exam_id.id),
                                                                ('standard_id', '=', self.standard_id.id),
                                                                ('state', 'in', ['draft', 'open']),
                                                                ('exam_result_id', '=', self.exam_result_id.id)])
        for line in exam_result_card:
            line.write({'state':'done'})


    def set_open(self):
        exam_result_card = self.env['exam.result.card'].search([('exam_id', '=', self.exam_id.id),
                                                                ('standard_id', '=', self.standard_id.id),
                                                                ('state', 'in', ['done']),
                                                                ('exam_result_id', '=', self.exam_result_id.id)])
        for line in exam_result_card:
            line.write({'state':'open'})

    # reçois une date de type date
    def getNameDate(self, dat):
        dat = parser.parse(dat)
        mois = [_('Janvier'), _('Février'), _('Mars'), _('Avril'), _('Mai'), _('Juin'), _('Juillet'), _('Août'),
                _('Septembre'), _('Octobre'), _('Novembre'), _('Décembre')]
        m = mois[dat.month - 1]
        d = dat.day
        y = dat.year
        if d == 1:
            dd = '1er'
        else:
            dd = str(d)
        return dd + " " + m + " " + str(y)

    def get_data_subject_trimestre(self):
        list_subject = []
        if self.trimestre_section == "trimestre_1":
            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_1'),
                                                                      ('academic_year_id', '=',self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']), ])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_2'),
                                                                      ('academic_year_id', '=',self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])

            list_subject = []
            for subject in self.standard_id.subject_standard_ids:
                list_subject.append({'subject':subject.name,
                                     'teacher':subject.teacher_id.name or "",
                                     'section':subject.section,
                                     'note_1':"",
                                     'note_2':"",
                                     'note_trim':0,
                                     'weightage': subject.weightage,
                                     'total': 0,
                                     'grade':"",
                                     'observation':"",
                                     'id':subject.id,
                                     })

            for val in list_subject:
                for line in exam_result_card_1.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_1': round(line.obtain_marks,2)})
                for line in exam_result_card_2.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_2': round(line.obtain_marks,2)})
                for line in self.result_trimestre_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'total': round(line.obtain_marks * line.weightage,),
                                    'note_trim':round(line.obtain_marks,2),
                                    'grade':line.grade_line_id.grade,
                                    'observation':line.observation})

        if self.trimestre_section == "trimestre_2":
            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_3'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']), ])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_4'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])

            list_subject = []
            for subject in self.standard_id.subject_standard_ids:
                list_subject.append({'subject': subject.name,
                                     'section': subject.section,
                                     'teacher': subject.teacher_id.name or "",
                                     'note_1': "",
                                     'note_2': "",
                                     'note_trim': 0,
                                     'weightage': subject.weightage,
                                     'total': 0,
                                     'grade': "",
                                     'observation': "",
                                     'id': subject.id,
                                     })

            for val in list_subject:
                for line in exam_result_card_1.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_1': round(line.obtain_marks,2)})
                for line in exam_result_card_2.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_2': round(line.obtain_marks,2)})
                for line in self.result_trimestre_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'total': round(line.obtain_marks * line.weightage,2),
                                    'grade': line.grade_line_id.grade,
                                    'note_trim': round(line.obtain_marks,2),
                                    'observation': line.observation
                                    })


        if self.trimestre_section == "trimestre_3":
            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_5'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']), ])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', self.student_id.id),
                                                                      ('type_sequence', '=', 'sequence_6'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])

            list_subject = []
            for subject in self.standard_id.subject_standard_ids:
                list_subject.append({'subject': subject.name,
                                     'section': subject.section,
                                     'teacher': subject.teacher_id.name or "",
                                     'note_1': "",
                                     'note_2': "",
                                     'note_trim': 0,
                                     'weightage': subject.weightage,
                                     'total': 0,
                                     'grade': "",
                                     'observation': "",
                                     'id': subject.id,
                                     })

            for val in list_subject:
                for line in exam_result_card_1.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_1': round(line.obtain_marks,2)})
                for line in exam_result_card_2.result_ids:
                    if val.get('id') == line.subject_id.id:
                        val.update({'note_2': round(line.obtain_marks,2)})
                for line in self.result_trimestre_ids:

                    if val.get('id') == line.subject_id.id:
                        val.update({'total': round(line.obtain_marks * line.weightage,2),
                                    'grade': line.grade_line_id.grade,
                                    'note_trim': round(line.obtain_marks,2),
                                    'observation': line.observation
                                    })

        return list_subject



    def button_print_bulletin_note_sequence(self):
        self.generate_qr_code()
        return self.env.ref('exam.examen_result_card_report').report_action(self.id)


    def button_print_bulletin_note_sequence_primary(self):
        self.generate_qr_code()
        return self.env.ref('exam.examen_result_card_primaire_report').report_action(self.id)



    def button_print_bulletin_note_trimestre(self):
        self.generate_qr_code()
        return self.env.ref('exam.examen_result_card_trim_report').report_action(self.id)

