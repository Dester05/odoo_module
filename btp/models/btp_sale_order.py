# -*- coding: utf-8 -*-

'''
Created on 26 Juin. 2019

@author: DESTER
'''

from odoo import models, fields, api, SUPERUSER_ID, _
from datetime import time, date, timedelta
import time
from dateutil import parser
from odoo.exceptions import *
from . import integerToWord
import logging
import qrcode
import base64
from io import BytesIO

import io
import json
import xlsxwriter
from odoo.tools import date_utils

_logger = logging.getLogger(__name__)


class BTPSaleOrder(models.Model):
    """

    """
    _inherit = "sale.order"

    project_id = fields.Many2one("project.project", string=_("BTP Chantier"), index=True, help="")
    # btp_task_ressource_id = fields.Many2one("btp.task.ressource", string=_("Tâches Chantier"), index=True, help="")

    amount_ttc_letter = fields.Text(string=_("Montant en lettre"), compute="_compute_amount_ttc_letter",
                                    translate=True, store=True, help="")  # readonly=False,
    sale_number = fields.Char(string=("Commande N°"), store=True, readonly=True,
                              help="Indique le numero d'un bon d'achat fournisseur")
    date_validate_sale = fields.Date(string=_("Date validation"), store=True,
                                     readonly=False, help="Indique la date a laquelle on a valider la commande")

    validate_user_id = fields.Many2one("res.users", string=_(u"Validé par"),
                                       help=u"Personne ayant validé le devis")
    group_transit = fields.Many2one("ged.documents.category", string=_("Departement / Groupe"))
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)

    is_avenant = fields.Boolean(default=False, string=_("Decompte Avenant"), help="")
    avenant_number = fields.Char(string=_("N° Avenant"), help="")

    sale_invoice_number = fields.Char(string=("Facture N°"), store=True, readonly=True,
                                      help="Indique le numero de la facture simulé de ce projet")

    qr_code = fields.Binary("QR Code", attachment=True, store=True)
    qr_code_url = fields.Binary("QR Code Url", attachment=True, store=True)
    current_lot_section_to_print_id = fields.Many2one("btp.project.lot.section", string=_("Current Lot/Section"))
    signature_auto = fields.Boolean(default=True, )
    paraphe_auto = fields.Boolean(default=True, )

    # group de visibilité
    sale_group_id = fields.Many2one("group.category.visibly", copy=True,
                                    string=_("Groupe d'accès"))  # default=_default_project_group_id,
    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_doc", store=True)


    def get_amount_letter(self, nb):
        if nb != False:
                chn = ""
                chn = integerToWord.printer(int(nb))
                chn = chn + " FRANCS " + (self.currency_id.symbol or " ") + " "
                c = chn[0].upper()
                chn = c + chn[1:len(chn)]
                return chn
        return ""

    @api.depends("project_group_id")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            list_id = rec.sale_group_id.group_doc_ids.ids
            list_id.sort()
            if len(list_id) != 0:
                for d in list_id:
                    liste.append(d)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    def generate_qr_code(self):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(
            "Société: " + self.company_id.name + " \n - Cotation: " + self.name + " \n - Client: " + self.partner_id.name + " \n - Montant Cotation: " + str(
                self.amount_total))
        qr.make(fit=True)
        img = qr.make_image(fill_color="#00a67e", back_color="white")
        temp = BytesIO()
        img.save(temp, format="PNG")
        qr_image = base64.b64encode(temp.getvalue())
        self.qr_code = qr_image
        self.qr_code_url = qr_image

    @api.onchange("date_order", "amount_total")
    def onchange_date_order(self):
        self.note = self.env.user.company_id.default_note_saleorder

    @api.onchange("name", "project_id", "amount_total")
    def get_avenant_number(self):
        sale_avenant = self.env['sale.order'].search([('is_avenant', '=', True)])
        self.avenant_number = len(sale_avenant)

    @api.depends("group_transit", "write_date")
    def compute_group_doc(self):
        for rec in self:
            chn = ""
            liste = []
            if len(rec.group_transit.group_doc_ids) != 0:
                for d in rec.group_transit.group_doc_ids:
                    liste.append(d.id)
                liste.sort()
                for l in liste:
                    chn = chn + str(l)
                rec.groups_list = chn
            else:
                rec.groups_list = False

    @api.onchange("project_id")
    def onchange_project_id(self):
        self.analytic_account_id = self.project_id.analytic_account_id.id
        self.budget_id = self.project_id.budget_id.id

    def separateur_millier(self, n, sep="."):
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def separateur_millier_with_vide(self, n, sep="."):
        if n == 0:
            return ""
        s = str(int(n))
        l = len(s)
        d = int(l / 3)
        for i in range(1, d + 1):
            s = s[:l - 3 * i] + sep + s[l - 3 * i:]
        return s

    def button_print_quotation(self):
        if self.project_id and len(self.project_id.get_lot_section_project()) != 0:
            return self.env.ref('btp.btp_sale_report5').report_action(self.id)
        return self.env.ref('btp.btp_sale_report3').report_action(self.id)

    def button_print_quotation_chn(self):
        if self.project_id and len(self.project_id.get_lot_section_project()) != 0:
            return self.env.ref('btp.btp_sale_report5').report_action(self.id)
        return self.env.ref('btp.btp_sale_report3').report_action(self.id)

    def button_print_sale_order_invoice(self):
        return self.env.ref('btp.btp_sale_invoice_report').report_action(self.id)

    def get_lot_section_project(self):
        list = []
        if self.current_lot_section_to_print_id:
            return [self.current_lot_section_to_print_id]

        lot_ids = self.env['btp.project.lot.section'].search([('project_id', '=', self.project_id.id)],
                                                             order="sequence asc")
        for lt in lot_ids:
            tasks = self.env['project.task'].search([('lot_id','=',lt.id)])
            if len(tasks) != 0:
                list.append(lt)
        return list

    def set_current_lot_section(self, lot_id):
        self.current_lot_section_to_print_id = lot_id

    @api.depends("amount_total")
    def _compute_amount_ttc_letter(self):
        for rec in self:
            if rec.amount_total and rec.amount_total != False and rec.amount_total >= 0:
                chn = ""
                chn = integerToWord.printer(int(rec.amount_total))
                chn = chn + " FRANCS " + (rec.currency_id.symbol or " ") + " TOUTES TAXES COMPRISES"
                rec.amount_ttc_letter = chn
            else:
                rec.amount_ttc_letter = ""

    def get_sale_invoice_number(self):
        if self.sale_invoice_number:
            return self.sale_invoice_number
        else:
            sequence_so_number = self.env['ir.sequence'].next_by_code('sale.order.invoice')
            self.write({'sale_invoice_number': sequence_so_number})
            return self.sale_invoice_number

    def action_confirm(self):
        self.date_validate_sale = date.today()
        self.validate_user_id = self.env.user.id
        sequence_so_number = self.env['ir.sequence'].next_by_code('btp.sale.order')
        self.sale_number = sequence_so_number
        self.generate_qr_code()
        return super(BTPSaleOrder, self).action_confirm()

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id', '=', id_product_template)], limit=1)
        return product

    def get_amount_ttc_letter(self, nb):
        chn = ""
        symbol = ""
        if self.currency_id.symbol:
            symbol = self.currency_id.symbol
        chn = integerToWord.printer(int(abs(nb)))
        chn = chn + " " + symbol + " TOUTES TAXES COMPRISES"
        return chn

    # Convertir un entier en chaine
    def intToString(self, nb):
        return integerToWord.printer(int(abs(nb)))

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id

    def get_id_frais_supervisor_product(self):
        return self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id

    def get_remise(self):
        total = 0
        for order in self.order_line:
            total += order.price_unit * order.product_uom_qty * order.discount / 100
        return total

    def get_remise_value(self):
        if self.amount_untaxed != 0:
            return round((self.discount_amount / self.amount_untaxed) * 100)
        return 0

    def get_total_hors_taxe_remise(self):
        return self.get_total_vente() - self.get_remise()

    def get_total_vente(self):
        return self.amount_untaxed + self.get_remise()

    def insert_taxes(self):
        list_tax = []
        if self.project_id and self.project_id.taxes_ids:
            # list_tax.append(8)  # =  product.taxes_id.ids
            # list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
            for line in self.order_line:
                line.write({'tax_id': [(6, 0, self.project_id.taxes_ids.ids)]})
        else:
            raise ValidationError("Attention, vous devriez indiquer la taxe sur le projet (Onglet devis du projet)")

    def remove_taxes(self):
        list_tax = []
        list_tax.append(8)  # =  product.taxes_id.ids
        list_tax.append(self.env.ref("btp.tax_css_vente_1").id)
        for line in self.order_line:
            line.write({'tax_id': [(5, 0)]})

    def sale_report_excel(self):
        products = self.mapped('order_line.product_id.name')
        data = {
            'model_id': self.id,
            'date': self.date_order,
            'customer': self.partner_id.name,
            'products': products
        }
        return {
            'type': 'ir.actions.report',
            'data': {'model': 'sale.order',
                     'options': json.dumps(data,
                                           default=date_utils.json_default),
                     'output_format': 'xlsx',
                     'report_name': 'Sales Excel Report',
                     },
            'report_type': 'xlsx',
        }

    def get_xlsx_report(self, data, response):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet()
        cell_format = workbook.add_format(
            {'font_size': '12px', 'align': 'center'})
        head = workbook.add_format(
            {'align': 'center', 'bold': True, 'font_size': '20px'})
        txt = workbook.add_format({'font_size': '10px', 'align': 'center'})
        sheet.merge_range('B2:I3', 'EXCEL REPORT', head)
        sheet.merge_range('A4:B4', 'Customer:', cell_format)
        sheet.merge_range('C4:D4', data['customer'], txt)
        sheet.merge_range('A5:B5', 'Products', cell_format)
        for i, product in enumerate(data['products'],
                                    start=5):  # Start at row 6 for products
            sheet.merge_range(f'C{i}:D{i}', product, txt)
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()


class BTPSaleOrderLine(models.Model):
    """

    """
    _inherit = "sale.order.line"

    budget_post_id = fields.Many2one(string="Budget post", comodel_name="account.budget.post", default=False,
                                     domain=[('budget_position_type', '=', 'income')])
    budget_line_id = fields.Many2one(string="Budget line", comodel_name="crossovered.budget.lines", default=False,
                                     domain=[('budget_line_type', '=', 'income')])



    item = fields.Integer(string=_("Item"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    item_chn = fields.Char(string=_("Item_chn"), default=1, help="Indique l'ordre d'affichage dans les rapports")
    activity_id = fields.Many2one("project.activity", string=_("Activité"), help="")
    project_id = fields.Many2one("project.project", string=_("Projet"), help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"), help="")
    lot_section_id = fields.Many2one("btp.project.lot.section", string=_("Lot/Section"), help="")

    def get_product_product(self, id_product_template):
        product = self.env['product.product'].search([('product_tmpl_id', '=', id_product_template)], limit=1)
        return product

    def get_id_coef_eloignement_product(self):
        return self.get_product_product(self.env.ref("btp.prod_c_e").id).id

    def get_id_frais_supervisor_product(self):
        return self.get_product_product(self.env.ref("btp.prod_f_supervisor").id).id
