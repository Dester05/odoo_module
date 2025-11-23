# -*- coding: utf-8 -*-

'''
Created on 17 Mai. 2020
@author: DESTER
'''

from odoo import models, api, fields, tools, exceptions, _
import odoo.addons.decimal_precision as dp
from datetime import time, date, timedelta
import time, datetime
from dateutil import parser
from fpdf import FPDF
import os
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter
from . import integerToWord
import logging
_logger = logging.getLogger(__name__)


class BTPpricedetail(models.Model):
    """ """
    _name = "project.price.detail"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Simulation Detail des prix unitaire"
    _order = "item asc"

    def _default_uom_task(self):
        return self.env.ref("uom.product_uom_unit").id


    name = fields.Char(string=_("Nom"), compute="_compute_name", store=True, help="")
    product_id = fields.Many2one("product.template", string=_("Article"),  help=u"") #states={'done': [('readonly', True)]},
    project_id = fields.Many2one("project.project", string=_("Projet"),help="")
    activity_id = fields.Many2one("project.activity", string=_("Activité"),help="")
    task_id = fields.Many2one("project.task", string=_("Tâche"),help="")
    partner_id = fields.Many2one("res.partner", string=_("Fournisseur"), help="")
    daily_yield = fields.Float(string=_("Rendement journalier"), compute="_compute_daily_yield", store=True, default=0, help="")
    total_quantity = fields.Float(string=_("Quantité Total"), tracking=True, default=0, help="")
    total_duration = fields.Float(string=_("Durée d'activité (j)"), tracking=True, default=0, help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), default=_default_uom_task, help="")
    hand_line_ids = fields.One2many("project.price.detail.line","project_price_detail_id", domain=[('type','=','main_o')], string=_("Main d'oeuvre"), copy=True)
    mat_engin_line_ids = fields.One2many("project.price.detail.line","project_price_detail_id", domain=[('type','=','mat_eng')], string=_("Matériels et Engins"), copy=True)
    divers_mat_line_ids = fields.One2many("project.price.detail.line","project_price_detail_id", domain=[('type','=','divers_mat')], string=_("Divers Matériaux"), copy=True)

    company_currency_id = fields.Many2one('res.currency',default=lambda self: self.env.user.company_id.currency_id,
                                          string='Devise Société', help="Main currency of the company.")

    general_fee_ids = fields.One2many("btp.sale.sheet.margin","project_price_detail_id", domain=[('type','=','general_fee')], string=_("Frais Généraux"), copy=True)
    margin_fee_ids = fields.One2many("btp.sale.sheet.margin","project_price_detail_id",  domain=[('type','=','profit')], string=_("Marges"), copy=True)

    item = fields.Char(string=_("Item/N°"))
    other_item = fields.Char(string=_("Autre item concerné"), tracking=True,)
    item_child = fields.Integer(string=_("item child"), compute="_compute_item_child", store=True)
    sequence = fields.Integer(string=_("Séquence"), default=1, help="")

    total_cost_line = fields.Float(string=_("Total Coûts Directs"), tracking=True, compute="_compute_total_cost", store=True)
    cost_price = fields.Float(string=_("Coûts de revient"), tracking=True, compute="_compute_cost_price", store=True)
    amount_sale_tax_exclude = fields.Float(string=_("Prix de vente hors taxe"), tracking=True, compute="_compute_amount_sale_tax_exclude", store=True)
    amount_sale_tax_exclude_discount = fields.Float(string=_("Prix de vente hors taxe remisé"), tracking=True, compute="_compute_amount_sale_tax_exclude", store=True)
    amount_sale_unit_tax_exclude = fields.Float(string=_("Prix de vente unitaire hors taxe"), tracking=True, compute="_compute_amount_sale_tax_exclude", store=True)
    discount = fields.Float(string=_("Remise"), default=0, help="")
    amount_sale_tax_exclude_letter = fields.Char(string=_("Prix de vente HT en lettre"), tracking=True, compute="_compute_letter", store=True, help="")
    amount_sale_unit_tax_exclude_letter = fields.Char(string=_(" Prix de vente unitaire HT en lettre"), tracking=True, compute="_compute_letter", store=True, help="")

    item_total_cost_line = fields.Char(string=_("Item Total Coûts Directs"))
    item_cost_price = fields.Char(string=_("Item Coûts de revient"))
    item_amount_sale_tax_exclude = fields.Char(string=_("Item Prix de vente hors taxe"))
    item_amount_sale_unit_tax_exclude = fields.Char(string=_("Item Prix de vente unitaire hors taxe"))
    description = fields.Text(string=_("Description"), help="")

    image_medium = fields.Binary(string=("Medium-sized image"), compute="_compute_image",
                                 help="Medium-sized image of the product. It is automatically "
                                      "resized as a 128x128px image, with aspect ratio preserved, "
                                      "only when the image exceeds one of those sizes. Use this field in form views or some kanban views.")
    state = fields.Selection([
        ('draft', 'broullon'),
        ('run', 'encours'),
        ('done', u'validé'),
    ], string='Status', index=True, readonly=True, copy=False, default='run',
        help="""* When the simulation is created the status is \'Draft\'
                    \n* If the simulation is under verification, the status is \'runing\'.
                    \n* If the simulation is confirmed then status is set to \'Done\'.""")
    is_detail_list_generated = fields.Boolean(default=False)
    doc_attachment = fields.Many2one(comodel_name="ir.attachment", string=_("list detail prix"))

    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)


    def button_confirm(self):
        for rec in self:
            rec.write({'state':'run'})
            rec._compute_total_cost()
            rec._compute_cost_price()
            rec._compute_amount_sale_tax_exclude()
            if rec.task_id:
                rec.task_id.write({'sale_amount':rec.amount_sale_unit_tax_exclude})
                rec.uom_id = rec.task_id.uom_id.id
                tasks = self.env['project.task'].search(['|', ('name', '=', rec.task_id.name), ('btp_task_id', '=', rec.task_id.btp_task_id.id)])
                chn_other_item = ""
                for tsk in tasks:
                    if tsk.project_id.id == rec.task_id.project_id.id:
                        tsk.write({'sale_amount': rec.amount_sale_unit_tax_exclude})
                        chn_other_item = chn_other_item + str((tsk.activity_id.sequence or ""))+str(".")+ str((tsk.sequence or ""))+str(";")
                rec.other_item = chn_other_item

    def button_close(self):
        for rec in self:
            rec.write({'state':'done'})
            if rec.task_id:
                rec.task_id.write({'sale_amount':rec.amount_sale_unit_tax_exclude})
                rec.uom_id = rec.task_id.uom_id.id

    def button_cancel(self):
        for rec in self:
            rec.write({'state':'draft'})


    @api.onchange("project_id")
    def onchange_project_id(self):
        activity_res_lines = None
        activity_res_lines = self.env['project.activity'].search([('project_id', '=', self.project_id.id),('child_count','=',0)])
        return {'domain': {'activity_id': [('id', 'in', activity_res_lines.ids)]}}


    @api.onchange("activity_id")
    def onchange_activity_id(self):
        task_res_lines = None
        task_res_lines = self.env['project.task'].search([('activity_id', '=', self.activity_id.id)])
        return {'domain': {'task_id': [('id', 'in', task_res_lines.ids)]}}


    @api.onchange("task_id")
    def onchange_task_id(self):
        prod_res_lines = None
        self.item = str((self.activity_id.sequence or ""))+str(".")+ str((self.task_id.sequence or ""))
        self.sequence = self.task_id.sequence
        self.uom_id = self.task_id.uom_id.id
        prod_res_lines = self.env['product.template'].search( [('id', '=', self.task_id.btp_task_id.product_id.product_tmpl_id.id)])
        return {'domain': {'product_id': [('id', 'in', prod_res_lines.ids)]}}

    
    @api.depends("item","task_id","project_id")
    def _compute_item_child(self):
        for rec in self:
            if rec.item and len(rec.item) != 0:
                ch = rec.item.split(".")
                if len(ch) == 2:
                    if len(ch[1]) != 0:
                        rec.item_child = int(ch[1])
                else:
                    if len(ch[0]) != 0:
                        rec.item_child = int(ch[0])

    
    @api.depends("product_id")
    def _compute_image(self):
        for rec in self:
            rec.image_medium = rec.product_id.image_1920

    
    @api.depends("product_id")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.product_id.name

    
    @api.depends("total_duration","total_quantity")
    def _compute_daily_yield(self):
        for rec in self:
            if rec.total_duration != 0:
                rec.daily_yield = rec.total_quantity / rec.total_duration

    
    @api.depends("total_quantity","total_duration", "hand_line_ids.amount_total","mat_engin_line_ids.amount_total","divers_mat_line_ids.amount_total")
    def _compute_total_cost(self):
        for rec in self:
            total = 0
            for line in rec.hand_line_ids:
                total += line.amount_total
            for line in rec.mat_engin_line_ids:
                total += line.amount_total
            for line in rec.divers_mat_line_ids:
                total += line.amount_total
            rec.total_cost_line = int(total)

    
    @api.depends("discount","total_quantity","total_duration","total_cost_line","hand_line_ids.amount_total", "mat_engin_line_ids.amount_total", "divers_mat_line_ids.amount_total")
    def _compute_cost_price(self):
        for rec in self:
            total = 0
            for line in rec.general_fee_ids:
                line.amount = line.rate * rec.total_cost_line / 100
                total += line.rate * rec.total_cost_line / 100
            rec.cost_price = int(total) + rec.total_cost_line


    
    @api.depends("discount","total_quantity","total_duration","cost_price","total_cost_line", "hand_line_ids.amount_total", "mat_engin_line_ids.amount_total","divers_mat_line_ids.amount_total")
    def _compute_amount_sale_tax_exclude(self):
        for rec in self:
            total = 0
            for line in rec.margin_fee_ids:
                line.amount = line.rate * rec.cost_price / 100
                total += line.rate * rec.cost_price / 100
            rec.amount_sale_tax_exclude = int(total) + rec.cost_price
            rec.amount_sale_tax_exclude_discount = int(rec.amount_sale_tax_exclude - (rec.discount * rec.total_quantity))
            rec.amount_sale_tax_exclude = int(rec.amount_sale_tax_exclude - (rec.discount * rec.total_quantity))
            if rec.total_quantity != 0:
                rec.amount_sale_unit_tax_exclude = int((rec.amount_sale_tax_exclude / rec.total_quantity)) # - rec.discount


    
    @api.depends("amount_sale_tax_exclude","amount_sale_unit_tax_exclude","total_quantity","discount")
    def _compute_letter(self):
        for rec in self:
            if rec.amount_sale_tax_exclude != False:
                chn = ""
                chn = integerToWord.printer(int(rec.amount_sale_tax_exclude))
                chn = chn + " " + (rec.company_id.currency_id.symbol or " ")
                rec.amount_sale_tax_exclude_letter = chn
            if rec.amount_sale_unit_tax_exclude != False:
                chn = ""
                chn = integerToWord.printer(int(rec.amount_sale_unit_tax_exclude))
                chn = chn + " " + (rec.company_id.currency_id.symbol or " ")
                rec.amount_sale_unit_tax_exclude_letter = chn




    def loading_default_fee(self):
        for rec in self:
            rec.write({'margin_fee_ids': [(5, 0)]})
            rec.write({'general_fee_ids': [(5, 0)]})
            for line in rec.project_id.config_project_id.fee_ids:
                if line.type == "profit":
                    rec.write({'margin_fee_ids':[(0, 0, {'name': line.name, 'rate': line.rate, 'type': line.type,'item':line.item})]})

                if line.type == "general_fee":
                    rec.write({'general_fee_ids': [(0, 0, {'name': line.name, 'rate': line.rate, 'type': line.type,'item':line.item})]})


    def update_actual_all(self):
        details = self.env[self._name].search([('project_id','=',self.project_id.id)])
        for det in details:
            det.loading_default_fee()
            det.button_confirm()
            det._compute_item_child()
            det.button_close()


    def get_list_discount(self):
        details = self.env['project.price.detail'].search([('project_id','=',self.project_id.id)])
        list_all = []
        ligne = []
        ligne_total = []
        total = 0
        for d in details:
            nb_task = d.total_quantity
            ligne.append({'tache': d.task_id.name,
                          'pu_ht': d.amount_sale_unit_tax_exclude,
                          'remise': d.discount,
                          'nombre': nb_task,
                          'total': d.discount * nb_task
                          })
            total +=  d.discount * nb_task
        ligne_total.append({'total':total})
        list_all.append({'ligne':ligne,'total':ligne_total })
        return list_all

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

    def button_print_detail(self):
        return self.env.ref('btp.dao_simulation_sous_prix_detail').report_action(self.id)

    def button_print_bordero_unitaire(self):
        return self.env.ref('btp.btp_bordereau_prix_unitaire').report_action(self.id)


    def print_list_detail(self):
        detail = self.env['project.price.detail'].browse(self.id)
        return self.generate_pdfRecord_ListDetailPrice(detail=detail)

    def button_print_remise_detail(self):
        return self.env.ref('btp.project_discount_price_detail_report').report_action(self.id)



    @api.model
    def generate_pdfRecord_Detail(self, detail):
        content, file_type = self.env.ref('btp.dao_simulation_sous_prix_detail').render_qweb_pdf([detail.id])
        return content

    # generer la couverture d'un employee
    @api.model
    def generate_cover_Detail(self, detail=None, date_deb=""):
        self = self.with_context(landscape=False)
        content, file_type = self.env.ref('btp.project_covers_report').render_qweb_pdf([detail.id])
        return content

    @api.model
    def generate_pdfRecord_ListDetailPrice(self, detail=None):

        import threading
        lock_prim = threading.RLock()  # instanciate a lock
        lock_prim.acquire()  # get the lock
        settings = None
        full_doc_merger = PdfFileMerger()
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        doc_error = False

        value = str(time.time()) + "ps" + self.env.user.name
        bin_data = value.encode('ascii')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)
        if detail.is_detail_list_generated == True:
            full_path_checksum = detail.doc_attachment.alt_checksum
            if full_path_checksum == False:
                value = str(time.time()) + "ps" + self.env.user.name
                bin_data = value.encode('ascii')
                full_path_checksum = ir_attachment_model._compute_checksum(bin_data)
                detail.is_detail_list_generated = False

        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)

        full_doc = open(full_doc_path, "wb")
        # self.write({'date_cover_payslip':dat_deb})
        detail_single = None
        detail_cover = None
        file_name = None
        file_full_path = None
        attach_data = {}
        doc_mention = None
        detail_single_content = None
        detail_get = None

        if detail:
            for det_price in self.project_id.detail_price_ids:
                detail_get = det_price
                break
            detail_cover_content = self.generate_cover_Detail(detail=detail_get)
            value = str(time.time()) + "co" + self.env.user.name
            bin_data = value.encode('ascii')
            detail_cover_checksum = ir_attachment_model._compute_checksum(bin_data)
            detail_cover_filename, detail_cover_fullpath = ir_attachment_model._get_path(None,
                                                                                           detail_cover_checksum)
            detail_cover = open(detail_cover_fullpath, "wb")
            detail_cover.write(detail_cover_content)
            detail_cover.close()
            detail_cover = open(detail_cover_fullpath, "rb")

            full_doc_merger.append(detail_cover, import_bookmarks=False)  # Ajout page couverture

            tim = 10
            cpt=1
            nb_activity = self.project_id.activity_count
            while cpt <= nb_activity:
                initial = str(cpt)+"."+"%"
                list_detail_price = self.env[self._name].search([('project_id','=',self.project_id.id), ('item','=like',initial)], order="item_child asc")
                for det_price in list_detail_price:
                    detail_single_content = self.generate_pdfRecord_Detail(det_price)
                    value = str(time.time()) + "psemp" + self.env.user.name
                    bin_data = value.encode('ascii')
                    detail_single_checksum = ir_attachment_model._compute_checksum(bin_data)
                    detail_single_filename, detail_single_fullpath = ir_attachment_model._get_path(None,
                                                                                               detail_single_checksum)
                    detail_single = open(detail_single_fullpath, "wb")
                    detail_single.write(detail_single_content)
                    detail_single.close()
                    detail_single = open(detail_single_fullpath, "rb")
                    tim = tim + 10
                    full_doc_merger.append(detail_single, import_bookmarks=False)  # ajouter du bulletin au fichier final.
                    detail_single = None
                cpt = cpt + 1

            full_doc_merger.write(full_doc)  # écriture sur disque du fichier final
            full_doc_merger.close()
            full_doc = open(full_doc_path, "rb")

            attach_data['name'] = "Liste sous detail des prix unitaire" + (self.project_id.name or "") # strftime('%Y-%m-%d')
            attach_data['datas_fname'] = "Liste_sous_detail_des_prix_unitaire" + (self.project_id.name or "") + ".pdf"
            attach_data['store_fname'] = full_doc_fname
            attach_data['res_model'] = self._name
            attach_data['res_id'] = detail.id
            attach_data['alt_checksum'] = full_path_checksum
            attach_data['type'] = 'binary'
            attach_data['db_datas'] = full_doc.read()  # .encode(encoding="base64")

            # create an attachment and link it to the current dao
            if detail.is_detail_list_generated == False:

                attachment = ir_attachment_model.create(attach_data)
                detail.is_detail_list_generated = True  # indique que le  document a été généré
                detail.doc_attachment = attachment.id
            elif detail.is_detail_list_generated == True:
                attach_data.clear()
                attach_data['store_fname'] = full_doc_fname
                attach_data['db_datas'] = full_doc.read()  # .encode(encoding="base64")
                detail.doc_attachment.write(attach_data)
                attachment = detail.doc_attachment

            full_doc.close()

        else:
            pass

        lock_prim.release()
        return {
            'type': 'ir.actions.act_url',
            'name': 'List Sous Detail des prix unitaire',
            'report_type': 'controller',
            'url': '/web/content/ir.attachment/%s/datas/list_sous_detail_prix_unitaire%s.pdf?download=true' % (
                attachment.id, (self.project_id.name or "")),
        }


class ProjectPriceDetailLine(models.Model):
    """ """

    _name = "project.price.detail.line"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Ligne detail price"


    def _default_uom_task(self):
        return self.env.ref("uom.product_uom_unit").id

    project_price_detail_id = fields.Many2one("project.price.detail", string=_("Détail prix"),  help="")
    name = fields.Many2one("project.price.detail.line.template", string=_("Libellé"),)
    type = fields.Selection([('main_o',"Main d'oeuvre"),
                             ('mat_eng',"Materiels et Engins"),
                             ('divers_mat',"Divers Matériaux")], string=_("Type"), help="")
    price_unit = fields.Float(string=_("Prix Unitaire"), default=0, help="")
    quantity = fields.Float(string=_("Quantité"), tracking=True, default=0, help="")
    uom_id = fields.Many2one("uom.uom", string=_("Unité de mésure"), default=_default_uom_task, help="")
    amount_total = fields.Float(string=_("Montant"), tracking=True, compute="_compute_amount_total", store=True, help="")
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)

    @api.onchange("project_price_detail_id")
    def onchange_project_price_detail_id(self):
        for rec in self:
            rec.quantity = rec.project_price_detail_id.total_duration

    @api.onchange("name")
    def onchange_name(self):
        for rec in self:
            rec.type = rec.name.type
            rec.price_unit = rec.name.price_unit

    
    @api.depends("price_unit","quantity")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = rec.quantity * rec.price_unit




class ProductTemplate(models.Model):
    """ """
    _inherit = "product.template"

    customs_position = fields.Many2one("dao.custums.position", string=_("Position Douanière"), help=u"")


class PriceDetailLineTemplate(models.Model):
    """ """

    _name = "project.price.detail.line.template"
    _description = "Ligne detail price template"

    name = fields.Char(string=_("Nom"), help="")
    type = fields.Selection([('main_o', "Main d'oeuvre"),
                             ('mat_eng', "Materiels et Engins"),
                             ('divers_mat', "Divers Matériaux")], string=_("Type"), help="")
    price_unit = fields.Float(string=_("Prix Unitaire"))