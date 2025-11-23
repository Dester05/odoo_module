# See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from odoo.exceptions import *
import logging
_logger = logging.getLogger(__name__)

class ExamResultCardWizard(models.TransientModel):


    _name = "exam.result.card.wizard"
    _description = "Bulletin de note"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current','=',True)])
        if academic_year:
            return academic_year.id
        return False

    @api.model
    def _default_student_id(self):
        context = dict(self._context or {})
        obj = context.get('student', False)
        return obj

    @api.model
    def _default_standard_id(self):
        context = dict(self._context or {})
        obj = context.get('standard', False)
        return obj

    @api.model
    def _default_exam_id(self):
        context = dict(self._context or {})
        obj = context.get('exam', False)
        return obj

    @api.model
    def _default_exam_result_id(self):
        context = dict(self._context or {})
        obj = context.get('exam_result', False)
        return obj

    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,
                                       help="")
    standard_id = fields.Many2one('school.standard', default=_default_standard_id, string=_('Classe'))
    student_id = fields.Many2one('student.student', default=_default_student_id, string=_('Elève'))
    exam_id = fields.Many2one('exam.exam', string=_('Examen'), default=_default_exam_id)
    exam_result_id = fields.Many2one('exam.result', string=_('Resultat Examen'),default=_default_exam_result_id)
    subject_id = fields.Many2one("subject.standard", "Nom Matière")
    type_sequence = fields.Selection([('sequence_1', 'Sequence 1'),
                                      ('sequence_2', 'Sequence 2'),
                                      ('sequence_3', 'Sequence 3'),
                                      ('sequence_4', 'Sequence 4'),
                                      ('sequence_5', 'Sequence 5'),
                                      ('sequence_6', 'Sequence 6'),
                                      ], string=_("Sequence"),  help="")#default="sequence_1",

    semestre_section = fields.Selection([('semestre_1', "Semestre 1"),
                                         ('semestre_2', "Semestre 2"),
                                         ], string=_("Semestre"), default="semestre_1", help="")

    trimestre_section = fields.Selection([('trimestre_1', "Trimestre 1"),
                                          ('trimestre_2', "Trimestre 2"),
                                          ('trimestre_3', "Trimestre 3"),
                                          ], string=_("Trimestre"),  help="") #default="trimestre_1",


    def launch_views_tree_edit_exam_result(self):
        exam_subject_action = self.env.ref('exam.action_exam_subject_form')
        action = exam_subject_action.read()[0]
        action['context'] = {'default_standard_id': self.standard_id.id,
                             'default_subject_id':self.subject_id.id}
        list_exam_result = self.env['exam.result'].search([('s_exam_ids','=',self.exam_id.id)])
        action['domain'] = str([('standard_id', '=', self.standard_id.id),
                                ('exam_id','in',list_exam_result.ids),
                                ('subject_id','=',self.subject_id.id),
                                ('academic_year_id','=',self.standard_id.academic_year_id.id)])
        return action


    
    def generate_bulletin_sequence_one_student(self, sequence, trimestre, id_student):
        student = self.env['student.student'].browse(id_student)
        exam_result_card = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                ('type_sequence', '=', sequence),
                                                                ('trimestre_section', '=', trimestre),
                                                                ('exam_id', '=', self.exam_id.id),
                                                                ('standard_id', '=', self.standard_id.id),
                                                                ('state','in',['draft','open']),
                                                                ])

        total_coef = 0
        student_sequencial_average = 0
        exam_result_student = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                           ('s_exam_ids', '=', self.exam_id.id),
                                                            ('student_id','=',student.id)])


        if self.standard_id.school_id.school_type == "secondary":
            for line in exam_result_student.result_ids:
                total_coef += line.weightage

        if self.standard_id.school_id.school_type == "primary":
            total_coef = 0
            for line in exam_result_student.result_ids:
                total_coef += line.maximum_marks
            total_coef = total_coef/20


        if total_coef != 0:
            student_sequencial_average = round(exam_result_student.total / total_coef, 2)
        decision = ""
        if student_sequencial_average >= 10:
            decision = "admis"
        else:
            decision = "echec"

        roll_of_honor = False
        encouragement = False
        congratulations = False
        if student_sequencial_average >= 12:
            roll_of_honor = True
        if student_sequencial_average >= 13:
            roll_of_honor = True
            encouragement = True
        if student_sequencial_average >= 13:
            roll_of_honor = True
            encouragement = True
            congratulations = True

        exam_result_card_value = {
            'name': "Bulletin de note " + str(student.name or "") + " " + str(self.exam_id.name or ""),
            'exam_id': self.exam_id.id,
            'exam_result_id': exam_result_student.id,
            'result_ids': [(6, 0, exam_result_student.result_ids.ids)],
            'school_id': self.standard_id.school_id.id,
            'student_id': id_student,
            'standard_id': self.standard_id.id,
            'academic_year_id': self.standard_id.academic_year_id.id,
            'trimestre_section': trimestre,
            'type_sequence': sequence,
            'decision':decision,
            'roll_of_honor':roll_of_honor,
            'encouragement':encouragement,
            'congratulations':congratulations,
            'student_sequencial_average': student_sequencial_average,
            'grade_system':self.exam_id.grade_system.id,
            'state':'open',
        }
        if exam_result_card:
            exam_result_card.write(exam_result_card_value)
        else:
            exam_result_card = self.env['exam.result.card'].create(exam_result_card_value)

        action_vals = {
            'name': _('Bulletin'),
            'domain': [('id', 'in', exam_result_card.ids)],
            'res_model': 'exam.result.card',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(exam_result_card) == 1:
            action_vals.update({'res_id': exam_result_card[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


    @api.multi
    def generate_bulletin_sequence_all_student(self, sequence, trimestre):

        for student in self.standard_id.student_ids:
            self.generate_bulletin_sequence_one_student(sequence, trimestre, student.id)

        exam_result_card_list = self.env['exam.result.card'].search([('exam_id', '=', self.exam_id.id),
                                                                     ('standard_id', '=', self.standard_id.id),
                                                                     ('type_sequence', '=', sequence),
                                                                     ('trimestre_section', '=', trimestre),
                                                                     ('state', 'in', ['draft', 'open']),
                                                                     ])

        total_average = 0
        general_standard_sequencial_average = 0
        min_average = 20
        max_average = 0
        list_average = []
        list_average_min_max = []
        count_student = 0


        for line in exam_result_card_list:
            count_student += 1
            total_average += line.student_sequencial_average
            # Get Max and Min Moyenne
            list_average_min_max.append(line.student_sequencial_average)
            list_average.append({'student': line.student_id.id, 'average': line.student_sequencial_average})

        list_average.sort(key=lambda x: x.get('average'), reverse=True)

        if count_student != 0:
            general_standard_sequencial_average = round(total_average / count_student, 2)

        student_sequencial_rank = -1
        for line in exam_result_card_list:
            for i in list_average:
                if i.get('student') == line.student_id.id:
                    student_sequencial_rank = list_average.index(i) + 1
                    break
            line.write({'student_sequencial_rank': student_sequencial_rank,
                        'standard_sequencial_average': general_standard_sequencial_average,
                        'standard_quarterly_average': 0,
                        'student_quarterly_rank': 0,
                        'min_average': min(list_average_min_max),
                        'max_average': max(list_average_min_max),
                        })

        action_vals = {
            'name': _('Bulletin'),
            'domain': [('id', 'in', exam_result_card_list.ids)],
            'res_model': 'exam.result.card',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(exam_result_card_list) == 1:
            action_vals.update({'res_id': exam_result_card_list[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals

    
    def generate_bulletin_sequence_one_sequence_1(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_1", "trimestre_1", self.student_id.id)

    
    def generate_bulletin_sequence_all_sequence_1(self):
        return self.generate_bulletin_sequence_all_student("sequence_1", "trimestre_1")

    
    def generate_bulletin_sequence_one_sequence_2(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_2", "trimestre_1", self.student_id.id)

    
    def generate_bulletin_sequence_all_sequence_2(self):
        return self.generate_bulletin_sequence_all_student("sequence_2", "trimestre_1")

    
    def generate_bulletin_sequence_one_sequence_3(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_3", "trimestre_2", self.student_id.id)


    
    def generate_bulletin_sequence_all_sequence_3(self):
        return self.generate_bulletin_sequence_all_student("sequence_3", "trimestre_2")

    
    def generate_bulletin_sequence_one_sequence_4(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_4", "trimestre_2", self.student_id.id)

    
    def generate_bulletin_sequence_all_sequence_4(self):
        return self.generate_bulletin_sequence_all_student("sequence_4", "trimestre_2")


    
    def generate_bulletin_sequence_one_sequence_5(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_5", "trimestre_3", self.student_id.id)

    
    def generate_bulletin_sequence_all_sequence_5(self):
        return self.generate_bulletin_sequence_all_student("sequence_5", "trimestre_3")

    
    def generate_bulletin_sequence_one_sequence_6(self):
        if not self.student_id:
            raise Warning(_("attention vous devriez renseigné le champ élève !!!"))
        return self.generate_bulletin_sequence_one_student("sequence_6", "trimestre_3", self.student_id.id)

    
    def generate_bulletin_sequence_all_sequence_6(self):
        return self.generate_bulletin_sequence_all_student("sequence_6", "trimestre_3")


    
    def generate_bulletin_trimestre_one_student(self, trimestre, id_student):
        student = self.env['student.student'].browse(id_student)
        exam_result_1 = False
        exam_result_2 = False
        exam_result_card_1 = False
        exam_result_card_2 = False
        if trimestre == "trimestre_1":
            exam_result_1 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                  ('academic_year', '=',self.standard_id.academic_year_id.id),
                                                                  ('student_id', '=', id_student),
                                                                  ('type_sequence', '=', 'sequence_1'),
                                                                        ])
            exam_result_2 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                        ('academic_year', '=',self.standard_id.academic_year_id.id),
                                                                        ('student_id', '=', id_student),
                                                                        ('type_sequence', '=', 'sequence_2'),
                                                                        ])

            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                    ('type_sequence', '=', 'sequence_1'),
                                                                    ('academic_year_id', '=',self.standard_id.academic_year_id.id),
                                                                    ('standard_id', '=', self.standard_id.id),
                                                                    ('state', 'in', ['draft', 'open']),])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                      ('type_sequence', '=', 'sequence_2'),
                                                                      ('academic_year_id', '=',self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])

        if trimestre == "trimestre_2":
            exam_result_1 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                  ('academic_year', '=',self.standard_id.academic_year_id.id),
                                                                  ('student_id', '=', id_student),
                                                                  ('type_sequence', '=', 'sequence_3'),
                                                                        ])
            exam_result_2 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                        ('s_exam_ids', '=', self.exam_id.id),
                                                                        ('student_id', '=', student.id),
                                                                        ('type_sequence', '=', 'sequence_4'),
                                                                        ])
            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                      ('type_sequence', '=', 'sequence_1'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']), ])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                      ('type_sequence', '=', 'sequence_2'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])

        if trimestre == "trimestre_3":
            exam_result_1 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                  ('academic_year', '=',self.standard_id.academic_year_id.id),
                                                                  ('student_id', '=', id_student),
                                                                  ('type_sequence', '=', 'sequence_5'),
                                                                        ])
            exam_result_2 = self.env['exam.result'].search([('standard_id', '=', self.standard_id.id),
                                                                        ('academic_year', '=',self.standard_id.academic_year_id.id),
                                                                        ('student_id', '=', id_student),
                                                                        ('type_sequence', '=', 'sequence_6'),
                                                                        ])
            exam_result_card_1 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                      ('type_sequence', '=', 'sequence_1'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']), ])

            exam_result_card_2 = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                      ('type_sequence', '=', 'sequence_2'),
                                                                      ('academic_year_id', '=',
                                                                       self.standard_id.academic_year_id.id),
                                                                      ('standard_id', '=', self.standard_id.id),
                                                                      ('state', 'in', ['draft', 'open']),
                                                                      ])


        exam_result_card = self.env['exam.result.card'].search([('student_id', '=', id_student),
                                                                ('trimestre_section', '=', trimestre),
                                                                ('standard_id', '=', self.standard_id.id),
                                                                ('state','in',['draft','open']),
                                                                ('type_sequence','not in',['sequence_1','sequence_2','sequence_3','sequence_4','sequence_5','sequence_6']),
                                                                ('academic_year_id', '=', self.standard_id.academic_year_id.id),
                                                                ])

        student_quarterly_average = 0
        total_student_quarterly_average = 0
        cpt_div = 0

        for line in exam_result_card_1:
            total_student_quarterly_average += line.student_sequencial_average
            cpt_div += 1

        for line in exam_result_card_2:
            total_student_quarterly_average += line.student_sequencial_average
            cpt_div += 1

        if cpt_div != 0:
            student_quarterly_average = total_student_quarterly_average/cpt_div

        decision = ""
        if student_quarterly_average >= 10:
            decision = "admis"
        else:
            decision = "echec"
        roll_of_honor = False
        encouragement = False
        congratulations = False
        if student_quarterly_average >= 12:
            roll_of_honor = True
        if student_quarterly_average >= 13:
            roll_of_honor = True
            encouragement = True
        if student_quarterly_average >= 13:
            roll_of_honor = True
            encouragement = True
            congratulations = True


        exam_result_card_value = {
            'name': "Bulletin de note " + str(student.name or "") + " "+trimestre,
            'exam_id': False,
            'exam_result_id': False,
            'school_id': self.standard_id.school_id.id,
            'student_id': id_student,
            'standard_id': self.standard_id.id,
            'academic_year_id': self.standard_id.academic_year_id.id,
            'trimestre_section': trimestre,
            'decision':decision,
            'roll_of_honor':roll_of_honor,
            'encouragement':encouragement,
            'congratulations':congratulations,
            'student_quarterly_average': student_quarterly_average,
            'state':'open',
        }
        if exam_result_card:
            exam_result_card.write(exam_result_card_value)
        else:
            exam_result_card = self.env['exam.result.card'].create(exam_result_card_value)

        cpt_div = 0
        total_note = 0
        val_subject_all = []
        grade_system = False
        grade_system_object = False
        for subject in self.standard_id.subject_standard_ids:
            for line in exam_result_1.result_ids:
                if subject.id == line.subject_id.id:
                    total_note += line.obtain_marks
                    cpt_div += 1
                    grade_system = line.exam_id.grade_system.id

            for line in exam_result_2.result_ids:
                if subject.id == line.subject_id.id:
                    total_note += line.obtain_marks
                    cpt_div += 1
                    grade_system = line.exam_id.grade_system.id

            if cpt_div != 0:

                min_mrks = subject.minimum_marks
                max_mrks = subject.maximum_marks
                subject_vals = {'subject_id': subject.id,
                            'minimum_marks': min_mrks,
                            'maximum_marks': max_mrks,
                            'student_id': id_student,
                            'obtain_marks': total_note/cpt_div,
                            'standard_id': student.standard_id.id,
                            'academic_year_id': self.academic_year_id.id,
                            'state':'confirm',
                            'marks_reeval':0,
                            }
                exam_sub = self.env['exam.subject'].create(subject_vals)
                val_subject_all.append(exam_sub.id)

            total_note = 0
            cpt_div = 0
        exam_result_card.write({'result_trimestre_ids':[(6, 0, val_subject_all)],
                                'grade_system':grade_system})

        action_vals = {
            'name': _('Bulletin'),
            'domain': [('id', 'in', exam_result_card.ids)],
            'res_model': 'exam.result.card',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(exam_result_card) == 1:
            action_vals.update({'res_id': exam_result_card[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        return action_vals


    @api.multi
    def generate_bulletin_trimestre_all_student(self,trimestre):
        for student in self.standard_id.student_ids:
            self.generate_bulletin_trimestre_one_student(trimestre, student.id)

        exam_result_card_list = self.env['exam.result.card'].search([
                                                                ('trimestre_section', '=', trimestre),
                                                                ('standard_id', '=', self.standard_id.id),
                                                                ('state','in',['draft','open']),
                                                                ('type_sequence','=',False),
                                                                ('academic_year_id', '=', self.standard_id.academic_year_id.id),
                                                                ])

        total_average = 0
        general_standard_quarterly_average = 0
        list_average = []
        list_average_min_max = []

        count_student = 0

        _logger.info("Taaille......."+str(exam_result_card_list))

        for line in exam_result_card_list:
            count_student += 1
            total_average += line.student_quarterly_average
            # Get Max and Min Moyenne
            list_average_min_max.append(line.student_quarterly_average)
            list_average.append({'student': line.student_id.id, 'average': line.student_quarterly_average})

        list_average.sort(key=lambda x: x.get('average'), reverse=True)

        if count_student != 0:
            general_standard_quarterly_average = round(total_average / count_student, 2)

        student_quarterly_rank = -1
        for line in exam_result_card_list:
            for i in list_average:
                if i.get('student') == line.student_id.id:
                    student_quarterly_rank = list_average.index(i) + 1
                    break
            line.write({'student_quarterly_rank': student_quarterly_rank,
                        'standard_quarterly_average': general_standard_quarterly_average,
                        'min_average': min(list_average_min_max),
                        'max_average': max(list_average_min_max),
                        })

        _logger.info("Return........."+str(exam_result_card_list))
        action_vals = {
            'name': _('Bulletin'),
            'domain': [('id', 'in', exam_result_card_list.ids)],
            'res_model': 'exam.result.card',
            'view_id': False,
            'type': 'ir.actions.act_window',
        }
        if len(exam_result_card_list) == 1:
            action_vals.update({'res_id': exam_result_card_list[0].id, 'view_mode': 'form'})
        else:
            action_vals['view_mode'] = 'tree,form'
        _logger.info("actiion........."+str(action_vals))
        return action_vals

    
    def generate_bulletin_student_one_trimestre_1(self):
        return self.generate_bulletin_trimestre_one_student( "trimestre_1", self.student_id.id)

    
    def generate_bulletin_student_all_trimestre_1(self):
        return self.generate_bulletin_trimestre_all_student( "trimestre_1")

    
    def generate_bulletin_student_one_trimestre_2(self):
        return self.generate_bulletin_trimestre_one_student( "trimestre_2", self.student_id.id)

    
    def generate_bulletin_student_all_trimestre_2(self):
        return self.generate_bulletin_trimestre_all_student( "trimestre_2")

    
    def generate_bulletin_student_one_trimestre_3(self):
        return self.generate_bulletin_trimestre_one_student( "trimestre_3", self.student_id.id)

    
    def generate_bulletin_student_all_trimestre_3(self):
        return self.generate_bulletin_trimestre_all_student( "trimestre_3")


