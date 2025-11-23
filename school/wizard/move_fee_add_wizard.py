# See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _


class MoveFeeAddWizard(models.TransientModel):

    _name = "move.fee.add.wizard"
    _description = "Ajout Facture par Model de Frais"

    def _default_acedemic_year(self):
        academic_year = self.env['academic.year'].search([('current', '=', True)])
        if academic_year:
            return academic_year.id
        return False

    student_student_id = fields.Many2one("student.student", string=_("Elève"), required=True, help="")
    academic_year_id = fields.Many2one("academic.year", string=_("Année Académique"), default=_default_acedemic_year,help="")
    school_fee_ids = fields.Many2many("school.fee", string=_("Frais Scolaire"), required=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)

    def craete_invoice_add(self):
        for rec in self:
            if rec.student_student_id and len(rec.school_fee_ids) != 0:
                journal_domain = [
                    ('type', '=', 'sale'),
                    ('company_id', '=', self.company_id.id),
                ]

                default_journal_id = self.env['account.journal'].search(journal_domain, limit=1)
                for fee in rec.school_fee_ids:
                    check_discount = False
                    discount = 0
                    invoice = False
                    # if rec.student_student_id.school_fee_id and fee.id == rec.school_fee_id.id:
                    #     if rec.student_student_id.discount_rate != 0:
                    #         discount = rec.student_student_id.discount_rate
                    #     else:
                    #         if rec.student_student_id.discount != 0:
                    #             discount = (rec.student_student_id.discount * 100) / fee.total_fee_amount
                    #             discount = min(discount, 100)

                    for detail in fee.fee_details_ids:
                        invoice = self.env['account.move'].create({'ref': detail.name or '',
                                                                   'type': 'out_invoice',
                                                                   'narration': detail.name,
                                                                   'currency_id': rec.company_id.currency_id.id,
                                                                   'invoice_user_id': self.env.user.id,
                                                                   'partner_id': rec.student_student_id.get_partner(),
                                                                   'partner_shipping_id': rec.student_student_id.get_partner(),
                                                                   'student_student_id': rec.student_student_id.id,
                                                                   'invoice_partner_bank_id': rec.company_id.partner_id.bank_ids[
                                                                                              :1].id,
                                                                   'journal_id': default_journal_id.id,
                                                                   # company comes from the journal
                                                                   'invoice_origin': (
                                                                               rec.student_student_id.pid or rec.student_student_id.reg_code or rec.student_student_id.student_code),
                                                                   'invoice_payment_ref': detail.name,
                                                                   'invoice_date': detail.begin_date.strftime('%Y-%m-%d'),
                                                                   'invoice_date_due': detail.end_date.strftime('%Y-%m-%d'),
                                                                   'company_id': rec.company_id.id,
                                                                   'priority_order_payment': detail.priority_order_payment,
                                                                   })

                        invoice.write({'invoice_line_ids': [(0, 0, {'product_id': detail.product_id.id,
                                                                    'name': detail.name,
                                                                    'quantity': 1,
                                                                    'price_unit': detail.fee_detail_value,
                                                                    'discount': discount,
                                                                    'product_uom_id': detail.product_id.uom_id.id,
                                                                    'tax_ids': [],
                                                                    'account_id': detail.product_id.categ_id.property_account_income_categ_id.id,
                                                                    'move_id': invoice.id})]
                                       })

                        # invoice.action_post()
                    action_vals = {
                        'name': _('Facture'),
                        'domain': [('id', 'in', invoice.ids)],
                        'context': {'default_student_student_id': self.id,
                                    'default_partner_id': rec.student_student_id.get_partner(),
                                    'default_type': 'out_invoice'},
                        'res_model': 'account.move',
                        'view_id': False,
                        'type': 'ir.actions.act_window',
                    }
                    if len(invoice) == 1:
                        action_vals.update({'res_id': invoice[0].id, 'view_mode': 'form'})
                    else:
                        action_vals['view_mode'] = 'tree,form'
                    return action_vals
        return True
