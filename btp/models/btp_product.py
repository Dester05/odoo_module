# -*- coding: utf-8 -*-

'''
Created on 02 Juiellet. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, modules,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)
def get_default_img(directory,file_path_name):
    with open(modules.get_module_resource('btp', directory, file_path_name),'rb') as f:
        return base64.b64encode(f.read())

def get_open_file_module(directory,file_path_name):
    return open(modules.get_module_resource('btp', directory, file_path_name),'r',encoding="utf8")


class productTemplate(models.Model):
    """
    Product Product
    """
    _inherit = "product.template"

    @api.model
    def create(self, vals):
        res = super(productTemplate,self).create(vals)
        nb = res.id
        cod = str(nb)
        if len(str(nb)) == 1:
            cod = "0000" + str(nb)
        if len(str(nb)) == 2:
            cod = "000" + str(nb)
        if len(str(nb)) == 3:
            cod = "00" + str(nb)
        if len(str(nb)) == 4:
            cod = "0" + str(nb)
        res.write({'default_code': cod})
        return res

    x_mark = fields.Char(string=_("Marque Article"), help="Indique la marque d'article")
    is_synchronized = fields.Boolean(string=_("Peut être envoyé sur un smartphone"), default=True , help="Indique si le produit peut être synchroniser sur un téléphone/Tablette pour travail à distance")
    marque = fields.Char(string=_("Marque"))

    @api.depends("categ_id.x_code", "name", "categ_id")
    def _compute_reference(self):
        # for record in self:
        prod = self.env['product.template'].search([])
        nb = 1
        cpt = 1
        for p in prod:
            nb = max(cpt, p.id)
            cpt = p.id
        nb = nb + 1
        cod = ""
        if len(str(nb)) == 1:
            if self.categ_id.x_code == False:
                cod = "" + "00" + str(nb)
            else:
                cod = self.categ_id.x_code + "00" + str(nb)
        else:
            if len(str(nb)) == 2:
                if self.categ_id.x_code == False:
                    cod = "" + "0" + str(nb)
                else:
                    cod = self.categ_id.x_code + "0" + str(nb)
            else:
                if self.categ_id.x_code == False:
                    cod = "" + str(nb)
                else:
                    cod = self.categ_id.x_code + str(nb)
        self.default_code = cod

    def update_default_code_product(self):
        obpd = self.env['product.template'].search([])
        for p in obpd:
            nb = p.id
            cod = str(nb)
            if len(str(nb)) == 1:
                cod = "0000" + str(nb)
            if len(str(nb)) == 2:
                cod = "000" + str(nb)
            if len(str(nb)) == 3:
                cod = "00" + str(nb)
            if len(str(nb)) == 4:
                cod = "0" + str(nb)
            p.write({'default_code': cod})

    def set_product_tax_null(self):
        prods = self.env['product.template'].search([])
        for p in prods:
            p.write({'taxes_id':[(5, 0)],'supplier_taxes_id':[(5, 0)]})





class BTPProduct(models.Model):
    """

    """
    _inherit = "product.product"

    is_not_school_fees_2 = fields.Boolean(string=_("Non Frais scolaire"), default=True)

    def get_project_tag(self, name):
        tags = self.env['project.tags'].search(['|',('name','=',name),
                                                              ('name','=',name.upper())])
        for tg in tags:
            return tg.id
        tag = self.env['project.tags'].create({'name':name})
        return tag.id

    def get_activity(self,section_name, task_name,sequence,nb_activity,is_macro_activity):
        tag = self.get_project_tag(section_name)
        activity_macro = self.env['btp.project.task'].search(['|','|',('name','=',task_name),
                                                              ('name','=',task_name.upper()),
                                                              ('sequence_chn', '=', sequence),
                                                              ('task_activity','=',True),
                                                              ])
        if activity_macro:
            for act in activity_macro:
                act.write({'sequence_chn':sequence})
                return act.id
        else:
            activity_macro = self.env['btp.project.task'].create({'name': task_name,
                                                                  'task_activity':True,
                                                                  'sequence_chn': sequence,
                                                                  'sequence': nb_activity,
                                                                  'is_macro_activity':is_macro_activity,
                                                                   'nature':'activity',
                                                                  'tag_ids': [(4, tag)],
                                                                  })
            return activity_macro.id
        return False


    def get_uom(self, name):
        if name == "U" or name == "u":
            return self.env.ref("uom.product_uom_unit").id
        uom = self.env['uom.uom'].search([('name','=',name)], limit=1)
        if uom:
            return uom.id
        else:
            return self.env.ref("uom.product_uom_unit").id

    def get_task(self,section_name, name,uom_name,quantity,pu,tps_unit,sequence):
        tag = self.get_project_tag(section_name)
        task = self.env['btp.project.task'].search(['|','|', ('name', '=', name),
                                                              ('name', '=', name.upper()),
                                                               ('sequence_chn', '=', sequence),
                                                              ('task_activity', '=', False)])
        if task:
            for ts in task:
                ts.write({'sequence_chn': sequence,
                          'quantity':quantity,
                          })
                return ts.id

        else:
            task = self.env['btp.project.task'].create({'name': name,
                                                        'task_activity': False,
                                                        'nature': 'task',
                                                        'uom_id':self.get_uom(uom_name),
                                                        'description': name,
                                                        'quantity':quantity,
                                                        'price_unit':pu,
                                                        'tag_ids':[(4,tag)],
                                                        'sequence_chn':sequence,
                                                        'state':'open',
                                                        'time_unit':tps_unit,
                                                        })
            return task.id
        return False


    def get_task_update(self,name,uom_name,quantity,pu,tps_unit,sequence):
        tag = self.get_project_tag("BAD")
        name_search = '%'+name+'%'
        task = self.env['btp.project.task'].search([('name', 'like', name_search),
                                                               ('sequence_chn', '=', sequence),
                                                              ('task_activity', '=', False)])
        if task:
            for ts in task:
                return ts.id
        else:
            task = self.env['btp.project.task'].create({'name': name ,
                                                        'task_activity': False,
                                                        'nature': 'task',
                                                        'uom_id':self.get_uom(uom_name),
                                                        'description': name,
                                                        'quantity':1,
                                                        'price_unit':pu,
                                                        'tag_ids':[(4,tag)],
                                                        'sequence_chn':sequence,
                                                        'state':'open',
                                                        'time_unit':tps_unit,
                                                        'is_import':True,
                                                        })
            return task.id
        return False

    # retourne la durée en heure d'une durée et son unité
    def get_time_uom_hours(self, uom_id, duration):
        t_times = duration
        if self.env.ref("uom.product_uom_day").id == uom_id:
            t_times = self.env.ref("uom.product_uom_hour").factor * duration
        if self.env.ref("uom.product_uom_hour").id == uom_id:
            t_times = duration
        if self.env.ref("btp.product_uom_minute").id == uom_id:
            t_times = duration / 60
        return t_times


    def get_task_project(self,id_project,id_activity,name,uom_name,quantity,pu,tps_unit,sequence,id_btp_task):
        project = self.env['project.project'].browse(id_project)
        btp_task = self.env['btp.project.task'].browse(id_btp_task)
        if quantity == 0:
            quantity = 1
        # task = self.env['project.task'].search([('name', '=', name),
        #                                                        ('activity_id', '=', id_activity),
        #                                                       ('item_chn', '=', sequence)])
        # if task:
        #     for ts in task:
        #         return ts.id
        # else:
        task = self.env["project.task"].create({'name': name,
                                                'project_id': id_project,
                                                'uom_id': self.get_uom(uom_name),
                                                'quantity': quantity,
                                                'tag_ids': btp_task.tag_ids.ids,
                                                'task_time_unit': btp_task.time_unit,
                                                'activity_id': id_activity,
                                                'partner_id': project.partner_id.id,
                                                'user_id': project.user_id.id,
                                                'btp_task_id': btp_task.id,
                                                'date_deadline': project.date_previsional_close,
                                                'description': btp_task.description,
                                                'item': btp_task.sequence,
                                                'item_chn': btp_task.sequence_chn,})
        total_time = 0
        for res in btp_task.resource_ids:
            total_time += self.get_time_uom_hours(res.uom_time_resource_id.id, res.time_unit)
            price_unit = res.price_unit
            resource_time = res.time_unit
            task.write({'btp_resource_ids': [(0, 0, {'task_id': task.id,
                                                     'resource_id': res.resource_id.id,
                                                     'btp_task_id': btp_task.id,
                                                     'project_id': project.id,
                                                     'coefficient': res.resource_id.coefficient,
                                                     'quantity_unit': 1,
                                                     'quantity': task.quantity,
                                                     'uom_id': res.uom_time_resource_id.id,
                                                     'price_unit_prev': price_unit,
                                                     'price_unit_reel': price_unit,
                                                     'sale_amount': price_unit * (1 + (project.margin_rate / 100)),
                                                     'resource_time_prev': resource_time,
                                                     'resource_time_reel': resource_time})]})

        return task.id
        # return False

    def loading_project_task(self,file_name, id_project):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt_task = 1
        cpt_task_create = 1
        list_template_activity = []
        lot = False
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            # print("TAB_LINE.......")
            # print(tab_ligne)
            id_lot = tab_ligne[0].strip()
            sequence = tab_ligne[1].strip()
            task_name = tab_ligne[2].strip()
            qty = tab_ligne[3].strip()
            uom = tab_ligne[4].strip()
            pu = tab_ligne[5].strip()
            sous_traitant = tab_ligne[6].strip()
            fourniture = tab_ligne[12].strip()

            tps_unit = tab_ligne[16].strip()

            tps_man = tab_ligne[17].strip()
            tps_ouv = tab_ligne[18].strip()
            tps_tech = tab_ligne[19].strip()

            if len(id_lot) != 0:
                lot = self.env['btp.project.lot.section'].browse(int(id_lot))

            start_section = False
            if sequence in ['1000', '2000', '3000', '4000'] and len(task_name) != 0 and task_name != '':
                # activity_macro = self.get_activity(section_name, task_name, sequence, nb_activity,
                #                                    is_macro_activity=True)
                # start_section = True
                # nb_activity = nb_activity + 1
                print("Task bank exit...activity macro....."+str(task_name))
            else:
                if len(qty) == 0 and len(task_name) != 0 and task_name != '':
                    # activity = self.get_activity(section_name, task_name, sequence, nb_activity,
                    #                              is_macro_activity=False)
                    # tag = self.get_project_tag(section_name)
                    # nb_activity = nb_activity + 1
                    print("Task bank exit...activity single....." + str(task_name))

                else:
                    if len(task_name) != 0 and task_name != '':
                        id_activity = False
                        _logger.info("LOT..ENCOURS........."+str(lot.name))
                        if len(sequence) != 0:
                            test_in1 = False
                            test_in2 = False
                            sufix_sequence_activity = sequence[0:2]
                            sufix_sequence_activity2 = sequence[0:3]

                            task_activity = self.env['project.activity'].search([('item_chn','=like',sufix_sequence_activity+"%"),
                                                                                 ])
                            task_activity2 = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity2 + "%"),
                                 ])

                        for act in lot.activity_ids:
                            for at in task_activity2:
                                if act.id == at.id:
                                    id_activity = act.id
                                    break
                            for at in task_activity:
                                if act.id == at.id:
                                    id_activity = act.id
                                    break

                        cpt_task += 1

                        if len(qty) != 0:
                            qty = float(qty.replace(',', '.').replace(' ', ''))
                        else:
                            qty = 1
                        if len(pu) != 0:
                            pu = float(pu.replace(',', '.').replace(' ', ''))
                        else:
                            pu = 0
                        if len(tps_unit) != 0:
                            tps_unit = float(tps_unit.replace(',', '.').replace(' ', ''))
                        else:
                            tps_unit = 0
                        tag = self.get_project_tag('BAD')
                        btp_task_id = self.get_task_update(task_name, uom, qty, pu, tps_unit, sequence)
                        # btp_task = self.env['btp.project.task'].browse(btp_task_id)
                        if btp_task_id:
                            project_task_ob = self.get_task_project(id_project,id_activity, task_name, uom, qty, pu, tps_unit, sequence,btp_task_id)
                            task_ob = self.env['project.task'].browse(project_task_ob)
                            task_ob._compute_provisional_total_amount()
                            print("TASK PROJECT CREATE..............." )
                            print("T..............."+str(task_ob.name) )
                            cpt_task_create += 1
                            print("T..........CPT......TASK....CREATE....." + str(cpt_task_create))
                            self.env.cr.commit()




            cpt += 1
            print("CPT..............."+str(cpt))

        print("CPT...TASK............"+str(cpt_task))
        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def update_project_activity_task(self,file_name, id_project):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt_task = 1
        cpt_task_create = 1
        list_template_activity = []
        lot = False
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            # print("TAB_LINE.......")
            # print(tab_ligne)
            id_lot = tab_ligne[0].strip()
            sequence = tab_ligne[1].strip()
            task_name = tab_ligne[2].strip()
            qty = tab_ligne[3].strip()
            uom = tab_ligne[4].strip()
            pu = tab_ligne[5].strip()
            sous_traitant = tab_ligne[6].strip()
            fourniture = tab_ligne[12].strip()

            tps_unit = tab_ligne[16].strip()

            tps_man = tab_ligne[17].strip()
            tps_ouv = tab_ligne[18].strip()
            tps_tech = tab_ligne[19].strip()

            if len(id_lot) != 0:
                lot = self.env['btp.project.lot.section'].browse(int(id_lot))

            start_section = False
            if sequence in ['1000', '2000', '3000', '4000'] and len(task_name) != 0 and task_name != '':
                # activity_macro = self.get_activity(section_name, task_name, sequence, nb_activity,
                #                                    is_macro_activity=True)
                # start_section = True
                # nb_activity = nb_activity + 1
                print("Task bank exit...activity macro....."+str(task_name))
            else:
                if len(qty) == 0 and len(task_name) != 0 and task_name != '':
                    # activity = self.get_activity(section_name, task_name, sequence, nb_activity,
                    #                              is_macro_activity=False)
                    # tag = self.get_project_tag(section_name)
                    # nb_activity = nb_activity + 1
                    print("Task bank exit...activity single....." + str(task_name))

                else:
                    if len(task_name) != 0 and task_name != '':
                        id_activity = False
                        _logger.info("LOT..ENCOURS........."+str(lot.name))
                        if len(sequence) != 0:
                            test_in1 = False
                            test_in2 = False
                            sufix_sequence_activity = sequence[0:2]+"00"
                            sufix_sequence_activity2 = sequence[0:3]+"0"

                            task_activity = self.env['project.activity'].search([('item_chn','=like',sufix_sequence_activity+"%"),
                                                                                 ])
                            task_activity2 = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity2 + "%"),
                                 ])

                        for act in lot.activity_ids:
                            for at in task_activity2:
                                if act.id == at.id:
                                    id_activity = act.id
                                    break
                            for at in task_activity:
                                if act.id == at.id:
                                    id_activity = act.id
                                    break

                        cpt_task += 1

                        if len(qty) != 0:
                            qty = float(qty.replace(',', '.').replace(' ', ''))
                        else:
                            qty = 1
                        if len(pu) != 0:
                            pu = float(pu.replace(',', '.').replace(' ', ''))
                        else:
                            pu = 0
                        if len(tps_unit) != 0:
                            tps_unit = float(tps_unit.replace(',', '.').replace(' ', ''))
                        else:
                            tps_unit = 0
                        tag = self.get_project_tag('BAD')

                        task = self.env['project.task'].search([('name', '=', task_name),
                                                                ('project_id','=',id_project),
                                                                ('item_chn', '=', sequence)])
                        if task:
                            for ts in task:
                                for act in lot.activity_ids:
                                    if act.id == ts.activity_id.id:
                                        ts.write({'activity_id':id_activity})
                                        print("TASK ACTIVITY UPDATE...............")
                                        cpt_task_create += 1

                                        self.env.cr.commit()




            cpt += 1
            print("CPT..............."+str(cpt))

        print("CPT...TASK............"+str(cpt))
        print("CPT...TASK....UPDATE........"+str(cpt_task_create))
        file_data_csv.close()
        self.env.cr.commit()
        return {}

    def update_project_activity_task2(self, file_name, id_project):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt_task = 1
        cpt_task_create = 1
        cpt_task_new = 1
        list_template_activity = []
        lot = False
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            # print("TAB_LINE.......")
            # print(tab_ligne)
            id_lot = tab_ligne[0].strip()
            sequence = tab_ligne[1].strip()
            task_name = tab_ligne[2].strip()
            qty = tab_ligne[3].strip()
            uom = tab_ligne[4].strip()
            pu = tab_ligne[5].strip()
            sous_traitant = tab_ligne[6].strip()
            fourniture = tab_ligne[12].strip()

            tps_unit = tab_ligne[16].strip()

            tps_man = tab_ligne[17].strip()
            tps_ouv = tab_ligne[18].strip()
            tps_tech = tab_ligne[19].strip()

            if len(id_lot) != 0:
                lot = self.env['btp.project.lot.section'].browse(int(id_lot))

            start_section = False
            if sequence in ['1000', '2000', '3000', '4000'] and len(task_name) != 0 and task_name != '':
                # activity_macro = self.get_activity(section_name, task_name, sequence, nb_activity,
                #                                    is_macro_activity=True)
                # start_section = True
                # nb_activity = nb_activity + 1
                print("Task bank exit...activity macro....." + str(task_name))
            else:
                if len(qty) == 0 and len(task_name) != 0 and task_name != '':
                    # activity = self.get_activity(section_name, task_name, sequence, nb_activity,
                    #                              is_macro_activity=False)
                    # tag = self.get_project_tag(section_name)
                    # nb_activity = nb_activity + 1
                    print("Task bank exit...activity single....." + str(task_name))

                else:
                    if len(task_name) != 0 and task_name != '':
                        id_activity = False
                        _logger.info("LOT..ENCOURS........." + str(lot.name))
                        if len(sequence) != 0:
                            test_in1 = False
                            test_in2 = False
                            sufix_sequence_activity = sequence[0:2] + "00"
                            sufix_sequence_activity2 = sequence[0:3] + "0"
                            sufix_sequence_activity3 = sequence[0:4] + ""
                            sufix_sequence_activity4 = sequence[0:1]

                            _logger.info("Seq......1....."+str(sufix_sequence_activity))
                            _logger.info("Seq......2....."+str(sufix_sequence_activity2))
                            _logger.info("Seq......3....."+str(sufix_sequence_activity3))
                            _logger.info("Seq......4....."+str(sufix_sequence_activity4))


                            task_activity = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity + "%"),
                                 ])
                            task_activity2 = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity2 + "%"),
                                 ])
                            task_activity3 = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity3 + "%"),
                                 ])
                            task_activity4 = self.env['project.activity'].search(
                                [('item_chn', '=like', sufix_sequence_activity4 + "%"),
                                 ])

                        act_new = False
                        for act in lot.activity_ids:
                            act.write({'lot':str(lot.sequence)+"-"+lot.name or "",
                                       'lot_id':lot.id})
                            for at in task_activity2:
                                if act.id == at.id:
                                    id_activity = act.id
                                    act_new = act
                                    break
                            for at in task_activity:
                                if act.id == at.id:
                                    id_activity = act.id
                                    act_new = act
                                    break
                            for at in task_activity3:
                                if act.id == at.id:
                                    id_activity = act.id
                                    act_new = act
                                    break
                            for at in task_activity4:
                                if act.id == at.id:
                                    id_activity = act.id
                                    act_new = act
                                    break

                        cpt_task += 1

                        if len(qty) != 0:
                            qty = float(qty.replace(',', '.').replace(' ', ''))
                        else:
                            qty = 1
                        if len(pu) != 0:
                            pu = float(pu.replace(',', '.').replace(' ', ''))
                        else:
                            pu = 0
                        if len(tps_unit) != 0:
                            tps_unit = float(tps_unit.replace(',', '.').replace(' ', ''))
                        else:
                            tps_unit = 0
                        tag = self.get_project_tag('BAD')

                        task = self.env['project.task'].search([('name', '=', task_name),
                                                                ('project_id', '=', id_project),
                                                                ('item_chn', '=', sequence)])

                        if task:
                            for ts in task:
                                for act in lot.activity_ids:
                                    if not ts.activity_id and act_new and act_new.id == act.id:
                                        ts.write({'activity_id': act_new.id})
                                        ts.write({'lot': str(lot.sequence) + "-" + lot.name or "",
                                                  'lot_id':lot.id})
                                        print("TASK ACTIVITY UPDATE..............."+str(act_new.name))
                                        cpt_task_new += 1
                                        self.env.cr.commit()
                                    else:
                                        ts.write({'lot': str(lot.sequence) + "-" + lot.name or "",
                                                  'lot_id':lot.id})
                                        print("TASK LOT UPDATE...............")
                                        cpt_task_create += 1
                                        self.env.cr.commit()

            cpt += 1
            print("CPT..............." + str(cpt))

        print("CPT...TASK............" + str(cpt))
        print("CPT...TASK....UPDATE........" + str(cpt_task_create))
        print("CPT...TASK....UPDATE........" + str(cpt_task_new))
        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def loading_update_task_bank(self,file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt_task = 1
        list_template_activity = []
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            # print("TAB_LINE.......")
            # print(tab_ligne)

            sequence = tab_ligne[0].strip()
            task_name = tab_ligne[1].strip()
            qty = tab_ligne[2].strip()
            uom = tab_ligne[3].strip()
            pu = tab_ligne[4].strip()
            sous_traitant = tab_ligne[7].strip()
            fourniture = tab_ligne[11].strip()

            tps_unit = tab_ligne[15].strip()

            tps_man = tab_ligne[16].strip()
            tps_ouv = tab_ligne[17].strip()
            tps_tech = tab_ligne[18].strip()
            start_section = False
            if sequence in ['1000', '2000', '3000', '4000'] and len(task_name) != 0 and task_name != '':
                # activity_macro = self.get_activity(section_name, task_name, sequence, nb_activity,
                #                                    is_macro_activity=True)
                # start_section = True
                # nb_activity = nb_activity + 1
                print("Task bank exit...activity macro....."+str(task_name))
            else:
                if len(qty) == 0 and len(task_name) != 0 and task_name != '':
                    # activity = self.get_activity(section_name, task_name, sequence, nb_activity,
                    #                              is_macro_activity=False)
                    # tag = self.get_project_tag(section_name)
                    # nb_activity = nb_activity + 1
                    print("Task bank exit...activity single....." + str(task_name))

                else:
                    if len(task_name) != 0 and task_name != '':
                        cpt_task += 1

                        if len(qty) != 0:
                            qty = float(qty.replace(',', '.').replace(' ', ''))
                        else:
                            qty = 1
                        if len(pu) != 0:
                            pu = float(pu.replace(',', '.').replace(' ', ''))
                        else:
                            pu = 0
                        if len(tps_unit) != 0:
                            tps_unit = float(tps_unit.replace(',', '.').replace(' ', ''))
                        else:
                            tps_unit = 0
                        tag = self.get_project_tag('BAD')

                        task = self.get_task_update( task_name, uom, qty, pu, tps_unit, sequence)


                        list_ressource = []
                        task_ob = self.env['btp.project.task'].browse(task)

                        if task_ob.is_import:
                            _logger.info("New Task........bank.........."+str(task_ob.name))
                            for res in task_ob.resource_ids:
                                list_ressource.append(res.resource_id.id)

                            if len(tps_man) != 0 and self.env.ref('btp.resource_manoeuvre').id not in list_ressource:
                                tps_man = float(tps_man.replace(',', '.').replace(' ', ''))
                                line_man = self.env['task.resource.line'].create({'btp_task_id': task,
                                                                                  'resource_id': self.env.ref('btp.resource_manoeuvre').id,
                                                                                  'price_unit': self.env.ref('btp.resource_manoeuvre').price_unit,
                                                                                  'uom_coast_id': 58,
                                                                                  'uom_time_resource_id': 58,
                                                                                  'quantity': 1,
                                                                                  'resource_type': 'user',
                                                                                  'resource_time_prev': tps_man,
                                                                                  })

                            if len(tps_ouv) != 0 and self.env.ref('btp.resource_ouvrier').id not in list_ressource:
                                tps_ouv = float(tps_ouv.replace(',', '.').replace(' ', ''))
                                line_ouv = self.env['task.resource.line'].create({'btp_task_id': task,
                                                                                  'resource_id': self.env.ref('btp.resource_ouvrier').id,
                                                                                  'price_unit': self.env.ref('btp.resource_ouvrier').price_unit,
                                                                                  'uom_coast_id':58,
                                                                                  'uom_time_resource_id': 58,
                                                                                  'quantity': 1,
                                                                                  'resource_type': 'user',
                                                                                  'resource_time_prev': tps_ouv,
                                                                                  })

                            if len(tps_tech) != 0 and self.env.ref('btp.resource_technicien').id not in list_ressource:
                                tps_tech = float(tps_tech.replace(',', '.').replace(' ', ''))
                                line_tech = self.env['task.resource.line'].create({'btp_task_id': task,
                                                                                   'resource_id': self.env.ref('btp.resource_technicien').id,
                                                                                   'price_unit': self.env.ref('btp.resource_technicien').price_unit,
                                                                                   'uom_coast_id': 58,
                                                                                   'uom_time_resource_id': 58,
                                                                                   'quantity': 1,
                                                                                   'resource_type': 'user',
                                                                                   'resource_time_prev': tps_tech,
                                                                                   })

                            if len(fourniture) != 0 and self.env.ref(
                                    'btp.resource_fourniture').id not in list_ressource:
                                fourniture = float(fourniture.replace(',', '.').replace(' ', ''))
                                line_four = self.env['task.resource.line'].create({'btp_task_id': task,
                                                                                   'resource_id': self.env.ref(
                                                                                       'btp.resource_fourniture').id,
                                                                                   'uom_coast_id': 24,
                                                                                   'uom_time_resource_id': 24,
                                                                                   'quantity': 1,
                                                                                   'resource_type': 'material',
                                                                                   'price_unit': fourniture,
                                                                                   'time_unit':1,
                                                                                   })

                            if len(sous_traitant) != 0 and self.env.ref(
                                    'btp.resource_sous_traitance').id not in list_ressource:
                                sous_traitant = float(sous_traitant.replace(',', '.').replace(' ', ''))
                                line_s_trai = self.env['task.resource.line'].create({'btp_task_id': task,
                                                                                     'resource_id': self.env.ref(
                                                                                         'btp.resource_sous_traitance').id,
                                                                                     'uom_coast_id': 40,
                                                                                     'uom_time_resource_id': 40,
                                                                                     'quantity': 1,
                                                                                     'resource_type': 'material',
                                                                                     'price_unit': sous_traitant,
                                                                                     'time_unit':1,
                                                                                     })

                            task_ob._compute_provisional_total_amount()


            cpt += 1
            print("CPT..............."+str(cpt))

        print("CPT...TASK............"+str(cpt_task))
        file_data_csv.close()
        self.env.cr.commit()
        return {}



    def update_quantity_task_project(self, file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        cpt_task = 1
        list_template_activity = []
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            sequence = tab_ligne[0].strip()
            task_name = tab_ligne[1].strip()
            qty = tab_ligne[2].strip()
            uom = tab_ligne[3].strip()
            pu = tab_ligne[4].strip()
            sous_traitant = tab_ligne[7].strip()
            fourniture = tab_ligne[11].strip()

            tps_unit = tab_ligne[15].strip()

            id_lot = tab_ligne[16].strip()
            id_activity = tab_ligne[17].strip()

            qty_f = 0
            if len(qty) != 0 and qty != "-":
                qty_f = float(qty.replace(',', '.').replace(' ', ''))

            tps_unit_f = 0
            if len(tps_unit) != 0 and tps_unit != "-":
                tps_unit_f = float(tps_unit.replace(',', '.').replace(' ', ''))

            print("task......."+str(task_name)+"........item......"+str(sequence)+"........."+str(qty))
            if len(id_lot) != 0 and len(id_activity) != 0 and len(tab_ligne[5]) != 0:
                tasks = self.env['project.task'].search([('lot_id','=',int(id_lot)),
                                                        ('activity_id','=',int(id_activity)),
                                                        ('item_chn','=',sequence),
                                                        ])
                for tsk in tasks:
                    tsk.write({'quantity': qty_f,'task_time_unit': tps_unit_f})
                    tsk._compute_provisional_total_amount()

            cpt_task += 1
            print("CPT...TASK............" + str(cpt_task))
        file_data_csv.close()
        self.env.cr.commit()
        return {}



    def set_description(self, id_project):
        proj = self.env['project.project'].browse(id_project)
        tasks = self.env['project.task'].search([('project_id', '=', id_project)])
        for tsk in tasks:
            tsk.description = ""
            self.env.cr.commit()
            print("TASK............."+str(tsk.name))
        return {}

    def update_task_description(self,id_project,file_name):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        list_template_activity = []
        proj = self.env['project.project'].browse(id_project)
        code = ""
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            print("VAL....................."+str(tab_ligne))
            if len(tab_ligne) > 1 and len(tab_ligne[0]) <= 7:
                code = tab_ligne[0]
                desp = tab_ligne[1]
            else:
                code = ""
                desp = tab_ligne[0]
            test_line_desc = False
            if len(code) != 0 and len(code):
                code_back = code
                print("CODE......"+str(code))
                print("CODE...BACK..."+str(code_back))

            if len(code) == 0 or code == "":
                tasks = self.env['project.task'].search([('item_chn','=',code_back),('project_id','=',id_project)])
                for tsk in tasks:
                    if len(desp) != 0:
                        description = tsk.description
                        description = description + "\n"
                        description = description + desp + "\n"
                        tsk.write({'description': description})
                        print("CODE....BACK.." + str(code_back))
                        print("TASK.............."+str(tsk.name))
                        self.env.cr.commit()

        file_data_csv.close()
        self.env.cr.commit()
        return {}


    def get_udm(self, name):
        uom = self.env['uom.uom'].browse(26)
        if len(str(name)) != 0:
            uom_s = self.env['uom.uom'].search([('name', '=',name)])
            for u in uom_s:
                return u
        return uom

    def loanding_purchase_data(self, file_name, id_purchase):
        file_data_csv = get_open_file_module("data", file_name)
        cpt = 1
        list_template_activity = []
        purchase = self.env['purchase.order'].browse(id_purchase)
        purchase.write({'order_line': [(5, 0)]})
        for line in file_data_csv:
            tab_ligne = str(line).split(";")
            nom_prod = tab_ligne[0].strip()
            qty_prod = tab_ligne[3].strip()
            uom_prod = tab_ligne[4].strip()
            print("............."+str(nom_prod))
            qty_p = 0
            pu_p = 0
            if len(qty_prod) != 0 and qty_prod != "-":
                qty_p = float(qty_prod.replace(',', '.').replace(' ', ''))

            uom = self.get_udm(uom_prod)

            prod_template = self.env['product.template'].search([('name', '=', nom_prod),('type','=','product')], limit=1)
            if not prod_template:
                prod_template = self.env['product.template'].create({'name': nom_prod,
                                                                     'sale_ok': False,
                                                                     'purchase_ok': True,
                                                                     'type': 'product',
                                                                     'barcode': "",
                                                                     'uom_id': uom.id,
                                                                     'uom_po_id': uom.id,
                                                                     'categ_id': 1,
                                                                     'default_code': tab_ligne[0].strip(),
                                                                     })

            if prod_template:
                prod_template.write({'uom_id': uom.id,
                                                                     'uom_po_id': uom.id,})
                self.env.cr.commit()
                product_product = self.env['product.product'].search([('product_tmpl_id', '=', prod_template.id)])
                for p_prop in product_product:
                    purchase.write({'order_line':[(0,0,{'product_id': p_prop.id,
                                                        'product_qty': qty_p,
                                                        'product_uom': p_prop.uom_po_id.id,
                                                        'price_unit': 0})]})
                    print("............cpt......."+str(cpt))

            cpt = cpt + 1
        file_data_csv.close()
        self.env.cr.commit()
        return {}