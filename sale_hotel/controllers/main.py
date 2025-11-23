import json
from odoo import http
from odoo.http import content_disposition, request
from odoo.http import serialize_exception as _serialize_exception
from odoo.tools import html_escape

from odoo.http import content_disposition, request
import io
import xlsxwriter

class StockReportWizardExcelReportController(http.Controller):

    @http.route([
        '/stock/emplacement/excel_report/<model("stock.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_stock_emplacement_product_export(self, wizard=None, **args):
        # the wizard parameter is the primary key that odoo sent
        # with the get_excel_report method in the ng.sale.wizard model
        # contains salesperson, start date, and end date

        # create a response with a header in the form of an excel file
        # so the browser will immediately download it
        # The Content-Disposition header is the file name fill as needed

        file_name = 'stock_emplacement_'+(wizard.stock_location_id.name or "")+ ".xlsx"

        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition(file_name))
            ]
        )

        # create workbook object from xlsxwriter library
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # create some style to set up the font type, the font size, the border, and the aligment
        title_style = workbook.add_format({'font_name': 'Times', 'font_size': 14, 'bold': True, 'align': 'center'})
        header_style = workbook.add_format(
            {'font_name': 'Times', 'bold': True, 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'center'})
        text_style = workbook.add_format(
            {'font_name': 'Times', 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'left'})
        number_style = workbook.add_format(
            {'font_name': 'Times', 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'right'})

        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # worksheet = workbook.add_sheet('DATA LIGNE COTATION ' + self.name or "", cell_overwrite_ok=True)
        worksheet = workbook.add_worksheet(wizard.name or "")
        # style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        style_text_wrap_font_bold_black_color = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color.set_border(6)
        style_text_wrap_font_bold_black_color.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_blue = workbook.add_format(
            {'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_background_blue.set_bg_color('#00FFFF')
        style_text_wrap_font_bold_black_color_background_blue.set_border(6)
        style_text_wrap_font_bold_black_color_background_blue.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_gray = workbook.add_format(
            {'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_background_gray.set_bg_color('#808080')
        style_text_wrap_font_bold_black_color_background_gray.set_border(6)
        style_text_wrap_font_bold_black_color_background_gray.set_text_wrap()

        style_text_wrap_font_bold_black_color_blue = workbook.add_format({'bold': True, 'font_color': 'bleu'})
        style_text_wrap_font_bold_black_color_blue.set_border(6)
        style_text_wrap_font_bold_black_color_blue.set_text_wrap()

        style_text_wrap_font_bold_black_color_section = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_section.set_border(2)
        style_text_wrap_font_bold_black_color_section.set_text_wrap()

        # entete deocmpte
        # Add Titre
        tilte = ['Code', 'Désignation', 'S.I', 'Entrée', 'Sortie', 'S.F','PA','PV', 'Total PV','Total PA','Marge','Observation']
        col = 0
        for tl in tilte:
            worksheet.write_string(1, col, tl, style_text_wrap_font_bold_black_color)
            col = col+1

        # Format Date
        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})

        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})
        # style3.num_format_str = '0.00'

        # Add Data body content
        data = wizard.get_stock_location()
        row = 2
        data_line_value = data[0].get('ligne')
        for line in data_line_value:
            worksheet.write(row, 0, line['code'] or "")
            worksheet.write(row, 1, line['product'] or "")
            worksheet.write(row, 2, line['old_qty'] or "", style3)
            worksheet.write(row, 3, line['qty_moved_in'] or "", style3)
            worksheet.write(row, 4, line['qty_moved_out'] or "", style3)
            worksheet.write(row, 5, line['actual_qty'] or "", style3)
            worksheet.write(row, 6, line['pa'] or "", style2)
            worksheet.write(row, 7, line['pv'] or "", style2)
            worksheet.write(row, 8, line['pv'] * line['actual_qty'] , style3)
            worksheet.write(row, 9, line['pa'] * line['actual_qty'] , style3)
            worksheet.write(row, 10, line['marge'], style3)
            worksheet.write(row, 11, "")

            row = row + 1
        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response



    @http.route([
        '/stock/emplacement/all/excel_report/<model("stock.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_stock_emplacement_all_product_export(self, wizard=None, **args):
        # the wizard parameter is the primary key that odoo sent
        # with the get_excel_report method in the ng.sale.wizard model
        # contains salesperson, start date, and end date

        # create a response with a header in the form of an excel file
        # so the browser will immediately download it
        # The Content-Disposition header is the file name fill as needed

        file_name = "stock_location_all" + ".xlsx"

        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition(file_name))
            ]
        )

        # create workbook object from xlsxwriter library
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # create some style to set up the font type, the font size, the border, and the aligment
        title_style = workbook.add_format({'font_name': 'Times', 'font_size': 14, 'bold': True, 'align': 'center'})
        header_style = workbook.add_format(
            {'font_name': 'Times', 'bold': True, 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'center'})
        text_style = workbook.add_format(
            {'font_name': 'Times', 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'left'})
        number_style = workbook.add_format(
            {'font_name': 'Times', 'left': 1, 'bottom': 1, 'right': 1, 'top': 1, 'align': 'right'})

        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        worksheet = workbook.add_worksheet('STOCK ALL')

        # style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        style_text_wrap_font_bold_black_color = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color.set_border(6)
        style_text_wrap_font_bold_black_color.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_blue = workbook.add_format(
            {'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_background_blue.set_bg_color('#00FFFF')
        style_text_wrap_font_bold_black_color_background_blue.set_border(6)
        style_text_wrap_font_bold_black_color_background_blue.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_gray = workbook.add_format(
            {'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_background_gray.set_bg_color('#808080')
        style_text_wrap_font_bold_black_color_background_gray.set_border(6)
        style_text_wrap_font_bold_black_color_background_gray.set_text_wrap()

        style_text_wrap_font_bold_black_color_blue = workbook.add_format({'bold': True, 'font_color': 'bleu'})
        style_text_wrap_font_bold_black_color_blue.set_border(6)
        style_text_wrap_font_bold_black_color_blue.set_text_wrap()

        style_text_wrap_font_bold_black_color_section = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_section.set_border(2)
        style_text_wrap_font_bold_black_color_section.set_text_wrap()

        # entete deocmpte
        # Add Titre
        tilte = ['Magasin','Code' ,'Designation', 'Categorie', 'Quantite', 'pu','Total']
        row = 1
        col = 0
        for tt in tilte:
            worksheet.write_string(row, col, tt, style_text_wrap_font_bold_black_color)
            col = col + 1

        # Format Date
        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})

        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})
        # style3.num_format_str = '0.00'

        # Add Data body content

        data = wizard.get_stock_location_by_all_new()
        row = 2
        data_line_value = data[0].get('ligne')
        for line in data_line_value:
            worksheet.write(row, 0, line['location'] or "")
            worksheet.write(row, 1, line['ref_prod'] or "")
            worksheet.write(row, 2, line['product'] or "")
            worksheet.write(row, 3, line['categ'] or "")
            worksheet.write(row, 4, line['quantity'] or "", style3)
            worksheet.write(row, 5, line['pu'] or "", style2)
            worksheet.write(row, 6, line['pu'] * line['quantity'], style3)

            row = row + 1
        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response

