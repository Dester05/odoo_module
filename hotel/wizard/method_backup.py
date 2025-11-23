# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import *
from werkzeug import url_encode
from datetime import datetime, timedelta, date
import logging
_logger = logging.getLogger(__name__)


class HotelRoomStockWizard(models.TransientModel):
    """ """
    _name = "stock.wizard"
    _description = "Stock Wizard"

    name = fields.Char(string=_("Nom"), help="")
    product_categ_id = fields.Many2one("product.category", string=_("Catégorie"), help="")
    stock_location_id = fields.Many2one("stock.location", string=_("Dépot/Magasin"), help="")

    # GENERATE AND ADD FILE IN GED
    def action_get_attachment_billan_caisse_dayly_by_payment_detail(self):
        # this method called from button action in view xml
        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard report name', 'company_id': self.env.user.company_id.id, 'user_id': self.env.user.id})
        pdf = self.env.ref('hotel.bilan_caisse_dayly_by_payment_detail_detail_report').render_qweb_pdf(wizard.ids)
        b64_pdf = base64.b64encode(pdf[0])
        # save pdf as attachment
        name = "bilan_caisse_par_paiement_du_" + str(date.today().strftime('%d-%m-%Y'))
        return self.env['ir.attachment'].create({
            'name': name + '.pdf',
            'type': 'binary',
            'datas': b64_pdf,
            # 'datas_fname': name + '.pdf',
            'store_fname': name + '.pdf',
            'res_model': 'res.users',
            'res_id': self.env.user.id,
            'mimetype': 'application/x-pdf',
            'document_nature': self.env.ref('gesdoc.group_visibly_prive').id,
        })

    # GENERATE AND ADD FILE IN GED
    def action_get_attachment_ca_planning_rooms(self):
        # this method called from button action in view xml
        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard report name', 'company_id': self.env.user.company_id.id, 'user_id': self.env.user.id})
        pdf = self.env.ref('hotel.room_planing_report').render_qweb_pdf(wizard.ids)
        b64_pdf = base64.b64encode(pdf[0])
        # save pdf as attachment
        name = "ntph_room_planning_and_ca_day_" + str(date.today().strftime('%d-%m-%Y'))
        return self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': b64_pdf,
            # 'datas_fname': name + '.pdf',
            'store_fname': name,
            'res_model': 'res.users',
            'res_id': self.env.user.id,
            'mimetype': 'application/x-pdf',
            'document_nature': self.env.ref('gesdoc.group_visibly_prive').id,
        })



    @api.model
    def generate_billan_caisse_dayly_by_payment_detail_in_ged(self):
        import threading
        lock_prim = threading.RLock()  # instanciate a lock
        lock_prim.acquire()  # get the lock
        settings = None
        full_doc_merger = PdfFileMerger()
        ir_attachment_model = self.env['ir.attachment'].sudo()
        full_path_checksum = None
        doc_error = False
        attachment = None

        value = str(time.time()) + "ps" + self.env.user.name
        bin_data = value.encode('ascii')
        full_path_checksum = ir_attachment_model._compute_checksum(bin_data)

        full_doc_fname, full_doc_path = ir_attachment_model._get_path(None, full_path_checksum)

        full_doc = open(full_doc_path, "wb")

        bilan = None
        file_name = None
        file_full_path = None
        attach_data = {}
        doc_mention = None
        bilan_content = None

        wizard = self.env['folio.report.wizard'].create(
            {'name': 'wizard report name', 'company_id': self.env.user.company_id.id, 'user_id': self.env.user.id})

        bilan_content = self.generate_file_by_xml_report(id_objet=wizard.id)
        value = str(time.time()) + "bl" + self.env.user.name
        bin_data = value.encode('ascii')
        bilan_checksum = ir_attachment_model._compute_checksum(bin_data)
        bilan_filename, bilan_fullpath = ir_attachment_model._get_path(None, bilan_checksum)
        bilan = open(bilan_fullpath, "wb")
        bilan.write(bilan_content)
        bilan.close()
        bilan = open(bilan_fullpath, "rb")

        full_doc_merger.append(bilan, import_bookmarks=False)  # Ajout fichier venant du xml report
        full_doc_merger.write(full_doc)  # écriture sur disque du fichier final
        full_doc_merger.close()
        full_doc = open(full_doc_path, "rb")

        name = "bilan_caisse_par_paiement_du_" + str(date.today().strftime('%d-%m-%Y'))
        attach_data['name'] = name,
        attach_data['store_fname'] = full_doc_fname
        attach_data['res_model'] = "res.users"
        attach_data['res_id'] = self.env.user.id,
        attach_data['alt_checksum'] = full_path_checksum
        attach_data['type'] = 'binary'
        attach_data['mimetype'] = 'application/x-pdf',
        attach_data['document_nature'] = self.env.ref('gesdoc.group_visibly_prive').id,
        attach_data['db_datas'] = full_doc.read()
        attachment = ir_attachment_model.create(attach_data)
        full_doc.close()
        return {}

    @api.model
    def generate_file_by_xml_report(self, id_objet=None):
        self = self.with_context(landscape=True)
        content, file_type = self.env.ref('hotel.bilan_caisse_dayly_by_payment_detail_detail_report').render_qweb_pdf(
            [id_objet])
        return content