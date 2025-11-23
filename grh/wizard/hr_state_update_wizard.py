# -*- coding: utf-8 -*-

'''
Created on 30 Oct. 2019
@author: DESTER
'''


from odoo import models, fields, api, SUPERUSER_ID,  _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo import exceptions
import logging
_logger = logging.getLogger(__name__)

class HrUpdateState(models.TransientModel):
    """

    """
    _name = "hr.state.update.wizard"
    _description = "Hr State Update Wizard"

    STATES = [('open', 'ouvert'),
              ('validated', 'validé')]

    @api.model
    def _default_employee_id(self):
        return self.env.context.get('active_id',None)

    @api.model
    def _default_employee_ids(self):
        return self.env.context.get('active_ids',[])

    @api.model
    def _default_type_update(self):
        if len(self.env.context.get('type_update',"")) != 0:
            return self.env.context.get('type_update',False)


    employee_id = fields.Many2one("hr.employee", string=_("Employé"), default=_default_employee_id, help="")
    employee_ids = fields.Many2many("hr.employee", string=_("Employés"), default=_default_employee_ids, help="")
    type_update = fields.Selection([('update_one','Un employé'),
                                    ('update_list','liste employé')], string=_("Type"), default=_default_type_update)
    state = fields.Selection(STATES, string=_("Etat"), default="open",
                             help="Indique l'etat de modification des informations sur l'employé")



    def update_state_employee(self):
        if self.type_update == "update_one":
            if self.employee_id:
                self.employee_id.write({'state':self.state})
        else:
            if len(self.employee_ids) != 0:
                for emp in self.employee_ids:
                    emp.write({'state':self.state})

