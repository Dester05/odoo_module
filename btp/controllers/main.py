import json
from odoo import http
from odoo.http import content_disposition, request
from odoo.http import serialize_exception as _serialize_exception
from odoo.tools import html_escape

from odoo.http import content_disposition, request
import io
import xlsxwriter

class XLSXReportController(http.Controller):
    """XlsxReport generating controller"""
    @http.route('/xlsx_reports', type='http', auth='user', methods=['POST'], csrf=False)
    def get_report_xlsx(self, model, options, output_format, **kw):
        """
        Generate an XLSX report based on the provided data and return it as a
        response.
        """
        uid = request.session.uid
        report_obj = request.env[model].with_user(uid)
        options = json.loads(options)
        token = 'dummy-because-api-expects-one'
        try:
            if output_format == 'xlsx':
                response = request.make_response(
                    None,
                    headers=[
                        ('Content-Type', 'application/vnd.ms-excel'),
                        ('Content-Disposition',
                         content_disposition('Sale Excel Report' + '.xlsx'))
                    ]
                )
                report_obj.get_xlsx_report(options, response)
                response.set_cookie('fileToken', token)
                return response
        except Exception as e:
            se = _serialize_exception(e)
            error = {
                'code': 200,
                'message': 'Odoo Server Error',
                'data': se
            }
            return request.make_response(html_escape(json.dumps(error)))


class SaleExcelReportController(http.Controller):


    @http.route([
        '/btp/sale/excel_report/<model("btp.export.excel.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_sale_excel_report(self, wizard=None, **args):
        # the wizard parameter is the primary key that odoo sent
        # with the get_excel_report method in the ng.sale.wizard model
        # contains salesperson, start date, and end date

        # create a response with a header in the form of an excel file
        # so the browser will immediately download it
        # The Content-Disposition header is the file name fill as needed

        project = request.env['project.project'].sudo().search([('id', '=', wizard.project_id.id)], limit=1)
        sale = request.env['sale.order'].browse(project.sale_id)
        file_name = "_cotation_" + sale.name + "_" + project.name + "_" + ".xlsx"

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



        len_line_sale = len(sale.order_line.ids) + 15


        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # worksheet = workbook.add_sheet('DATA LIGNE COTATION ' + self.name or "", cell_overwrite_ok=True)
        worksheet = workbook.add_worksheet('DATA LIGNE COTATION ' + project.name or "")
        deb = "A"+str(1)
        fin = "F"+str(len_line_sale)
        worksheet.autofilter(deb+":"+fin)


        # style_text_wrap_font_bold_black_color = xlwt.easyxf('align:wrap on; font: bold on, color-index black')
        style_text_wrap_font_bold_black_color = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color.set_border(6)
        style_text_wrap_font_bold_black_color.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_blue = workbook.add_format({'bold': True, 'font_color': 'black'})
        style_text_wrap_font_bold_black_color_background_blue.set_bg_color('#00FFFF')
        style_text_wrap_font_bold_black_color_background_blue.set_border(6)
        style_text_wrap_font_bold_black_color_background_blue.set_text_wrap()

        style_text_wrap_font_bold_black_color_background_gray = workbook.add_format({'bold': True, 'font_color': 'black'})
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
        worksheet.write_string(5, 1, "PROJET", style_text_wrap_font_bold_black_color_blue)  # ligne 1
        worksheet.write_string(5, 2, project.name, style_text_wrap_font_bold_black_color_background_blue)

        worksheet.write_string(5, 5, "DATE", style_text_wrap_font_bold_black_color)  # ligne 1
        worksheet.write_string(5, 6, sale.date_order.strftime('%d-%m-%Y'), style_text_wrap_font_bold_black_color)

        worksheet.write_string(7, 5, "Etude n°", style_text_wrap_font_bold_black_color)  # ligne 1
        worksheet.write_string(7, 6, project.btp_site_construction_number, style_text_wrap_font_bold_black_color)


        worksheet.write_string(8, 1, "OBJET", style_text_wrap_font_bold_black_color)  # ligne 2
        worksheet.write_string(8, 2, project.object, style_text_wrap_font_bold_black_color)

        worksheet.write_string(8, 5, "DEVIS N°", style_text_wrap_font_bold_black_color)  # ligne 3
        worksheet.write_string(8, 6, sale.name, style_text_wrap_font_bold_black_color_background_gray)


        worksheet.merge_range("B11:C11", "Interlocuteur: " + (project.user_id.partner_id.name or ""), style_text_wrap_font_bold_black_color)  # ligne 2

        worksheet.write_string(11, 1, "Contact", style_text_wrap_font_bold_black_color)  # ligne 2
        worksheet.write_string(11, 1, project.company_id.phone, style_text_wrap_font_bold_black_color)  # ligne 2



        worksheet.write_string(12, 1, "CLIENT", style_text_wrap_font_bold_black_color)  # ligne 4
        worksheet.write_string(12, 2, project.partner_id.name, style_text_wrap_font_bold_black_color)

        # Add Titre
        tilte = ['ref/Item', 'description', 'qty', 'unite', 'PV.Unit', 'Rem(%)', 'Sous Total Total']

        worksheet.write_string(14, 1, tilte[0], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 2, tilte[1], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 3, tilte[2], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 4, tilte[3], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 5, tilte[4], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 6, tilte[5], style_text_wrap_font_bold_black_color)
        worksheet.write_string(14, 7, tilte[6], style_text_wrap_font_bold_black_color)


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

        count_section_line = 0
        count_single_line = 0
        # merge_format = workbook.add_format({
        #     'bold': 1,
        #     'border': 1,
        #     'align': 'center',
        #     'valign': 'vcenter',
        #     'fg_color': 'yellow'})

        row = 15
        for line in sale.order_line:
            if line.display_type == "line_section" and len(line.activity_id) != 0:
                count_section_line = line.item
                count_single_line = count_section_line + 1
                worksheet.write(row, 0, line.item or "", style_text_wrap_font_bold_black_color_section)
                deb = "B" + str(row+1)
                end = "H" + str(row+1)
                worksheet.merge_range(deb + ":" + end, line.name or "", style_text_wrap_font_bold_black_color_section)

            else:
                if line.product_id.id not in [line.get_id_frais_supervisor_product(),
                                              line.get_id_coef_eloignement_product()]:
                    worksheet.write(row, 0, str(line.id) or "")
                    worksheet.write(row, 1, str(line.item_chn), style1)
                    worksheet.write(row, 2, line.name or "")
                    worksheet.write(row, 3, str('{0:,.2f}'.format(line.product_uom_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 4, line.product_id.uom_id.name or "")
                    worksheet.write(row, 5, line.price_unit, style2)
                    worksheet.write(row, 6, str(round(line.discount, 2)).replace('.', ',') or "", style3)
                    worksheet.write(row, 7, line.price_subtotal, style2)
                    count_single_line += 1

            row = row + 1

        row += 1
        worksheet.write(row, 0, "TOTAL HORS TAXES", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 7, project.get_amount_untaxed_without_coef_eloigment(), style2)

        for line in sale.order_line:
            if line.display_type == 'line_section' and len(line.task_id) == 0 and len(line.activity_id) == 0:
                row += 1
                worksheet.write(row, 0, line.item, style_text_wrap_font_bold_black_color_section)  # ligne 5
                deb = "B" + str(row+1)
                end = "H" + str(row+1)
                worksheet.merge_range(deb + ":" + end, line.name or "", style_text_wrap_font_bold_black_color_section)

            if not line.display_type and line.get_id_coef_eloignement_product() == line.product_id.id:
                row += 1
                worksheet.write(row, 0, line.product_id.name, style_text_wrap_font_bold_black_color)  # ligne 5
                worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
                worksheet.write(row, 3, str(project.coef_eloigment).replace('.', ',') or "" + "%", style3)
                worksheet.write(row, 7, line.price_subtotal, style2)

            if not line.display_type and line.get_id_frais_supervisor_product() == line.product_id.id:
                row += 1
                worksheet.write(row, 0, line.product_id.name, style_text_wrap_font_bold_black_color)  # ligne 5
                worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
                worksheet.write(row, 3, str(project.fee_supervisor_rate).replace('.', ',') or "" + "%", style3)
                worksheet.write(row, 7, line.price_subtotal, style2)

        row += 1
        worksheet.write(row, 0, "TOTAL HORS TAXES AVEC COEF ELOIG ET FRAIS SUPV",
                        style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.write(row, 1, "", style_text_wrap_font_bold_black_color)
        worksheet.write(row, 7, sale.amount_untaxed, style2)

        if sale.amount_untaxed != 0:
            row += 1
            worksheet.write(row, 0, "TVA 18% ", style_text_wrap_font_bold_black_color_section)  # ligne 5
            worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color_section)
            worksheet.write(row, 7, round(sale.amount_untaxed * 18 / 100), style2)

            row += 1
            worksheet.write(row, 0, "CSS 1% ", style_text_wrap_font_bold_black_color_section)  # ligne 5
            worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color_section)
            worksheet.write(row, 7, round(sale.amount_untaxed * 1 / 100), style2)

        row += 1
        worksheet.write(row, 0, "Total TTC", style_text_wrap_font_bold_black_color_section)  # ligne 5
        worksheet.write(row, 5, "", style_text_wrap_font_bold_black_color_section)
        worksheet.write(row, 7, sale.amount_total, style2)


        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response

    @http.route([
        '/btp/purchase/excel_report/<model("btp.export.excel.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_purchase_excel_report(self, wizard=None, **args):
        # the wizard parameter is the primary key that odoo sent
        # with the get_excel_report method in the ng.sale.wizard model
        # contains salesperson, start date, and end date

        # create a response with a header in the form of an excel file
        # so the browser will immediately download it
        # The Content-Disposition header is the file name fill as needed

        project = request.env['project.project'].sudo().search([('id', '=', wizard.project_id.id)], limit=1)
        purchase = request.env['purchase.order'].browse(wizard.purchase_id.id)
        file_name = "_achat_" + purchase.name + "_" + project.name + "_" + ".xlsx"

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

        len_line_purchase = len(purchase.order_line.ids) + 15

        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # worksheet = workbook.add_sheet('DATA LIGNE COTATION ' + self.name or "", cell_overwrite_ok=True)
        worksheet = workbook.add_worksheet('DATA LIGNE ACHAT ' + project.name or "")
        deb = "A" + str(1)
        fin = "G" + str(len_line_purchase)
        worksheet.autofilter(deb + ":" + fin)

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

        style_text_wrap_font_bold_black_color_red = workbook.add_format({'bold': True, 'font_color': 'white'})
        style_text_wrap_font_bold_black_color_red.set_bg_color('#C70039')

        style_text_wrap_font_bold_black_color_yellow = workbook.add_format({'bold': True, 'font_color': 'white'})
        style_text_wrap_font_bold_black_color_yellow.set_bg_color('#FFC300 ')

        row = 1
        # entete deocmpte

        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "PROJET",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), project.name,
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "DATE",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), purchase.date_order.strftime('%d-%m-%Y'),
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "Etude n°",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), project.btp_site_construction_number,
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "OBJET",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), project.object,
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "DEMANDE DE PRIX N°",
                              style_text_wrap_font_bold_black_color_red)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), str(purchase.id)+"#"+purchase.name,
                              style_text_wrap_font_bold_black_color_red)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "CONTACT",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), project.company_id.phone,
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        worksheet.merge_range("A" + str(row + 1) + ":" + "B" + str(row + 1), "FOURNISSEUR",
                              style_text_wrap_font_bold_black_color_background_blue)
        worksheet.merge_range("C" + str(row + 1) + ":" + "H" + str(row + 1), purchase.partner_id.name,
                              style_text_wrap_font_bold_black_color_background_blue)

        row += 2
        # Add Titre
        tilte = ['ID(No delete,No Update)','ref/Item', 'Description', 'Qty', 'Unite', 'PU.Unit','DelaiDispo','Observation','Ref Art Four']
        worksheet.write_string(row, 0, tilte[0], style_text_wrap_font_bold_black_color_red)
        worksheet.write_string(row, 1, tilte[1], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 2, tilte[2], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 3, tilte[3], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 4, tilte[4], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 5, tilte[5], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 6, tilte[6], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 7, tilte[7], style_text_wrap_font_bold_black_color_yellow)
        worksheet.write_string(row, 8, tilte[7], style_text_wrap_font_bold_black_color_yellow)
        # col = 0
        # for tl in tilte:
        #     worksheet.write(row, col, tl, style_text_wrap_font_bold_black_color)
        #     col += 1

        # Format Date
        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})

        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})

        # Format Integer
        style4 = workbook.add_format({'num_format': '###0'})
        # style3.num_format_str = '0.00'

        # Add Data body content

        count_section_line = 0
        count_single_line = 0

        row = row + 1
        for line in purchase.order_line:
            if line.display_type == "line_section":
                count_section_line = line.item
                count_single_line = count_section_line + 1
                worksheet.write_string(row, 0,  line.id or "", style_text_wrap_font_bold_black_color_red)

                worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), line.name or "",
                                      style_text_wrap_font_bold_black_color_section)

            else:
                    worksheet.write(row, 0, str(purchase.id)+"#"+str(line.id) or ""+"#"+str(line.product_id.id), style_text_wrap_font_bold_black_color_red)
                    worksheet.write(row, 1, str(line.product_id.product_tmpl_id.default_code or ""))
                    worksheet.write(row, 2, line.name or "")
                    worksheet.write(row, 3, str('{0:,.2f}'.format(line.product_qty)).replace('.', ',') or "",style3)
                    worksheet.write(row, 4, line.product_uom.name or "")
                    worksheet.write(row, 5, "", )
                    worksheet.write(row, 6, "", style1)
                    worksheet.write(row, 6, "",)
                    worksheet.write(row, 7, "",)
                    count_single_line += 1
            row = row + 1

        row += 1

        # worksheet.merge_range("A" + str(row + 1) + ":" + "E" + str(row + 1), "TOTAL HORS TAXES")
        # worksheet.merge_range("F" + str(row + 1) + ":" + "G" + str(row + 1), purchase.amount_untaxed,style2)
        #
        # row += 1
        # worksheet.merge_range("A" + str(row + 1) + ":" + "E" + str(row + 1), "TOTAL TTC")
        # worksheet.merge_range("F" + str(row + 1) + ":" + "G" + str(row + 1), purchase.amount_total, style2)

        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response


    @http.route([
        '/btp/sdpu/excel_report/<model("btp.export.excel.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_sdpu_excel_report(self, wizard=None, **args):
        # the wizard parameter is the primary key that odoo sent
        # with the get_excel_report method in the ng.sale.wizard model
        # contains salesperson, start date, and end date

        # create a response with a header in the form of an excel file
        # so the browser will immediately download it
        # The Content-Disposition header is the file name fill as needed

        project = request.env['project.project'].sudo().search([('id', '=', wizard.project_id.id)], limit=1)
        file_name = "_sous_detail_prix_unitaire_" + project.name + "_" + ".xlsx"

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
        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")


        worksheet = workbook.add_worksheet('DATA LIGNE SDPU ' + project.name or "")
        deb = "A" + str(1)
        fin = "F" + str(10)
        worksheet.autofilter(deb + ":" + fin)
        # Format Date
        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})

        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})
        # style3.num_format_str = '0.00'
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

        # Frais Generaux
        row = 4
        deb = "A" + str(3)
        end = "H" + str(3)
        worksheet.merge_range(deb + ":" + end, "DETERMINATION DU COEFFICIENT DE MAJORATION DE L'ENTREPRISE (COEFICIENT DE VENTE)" , style_text_wrap_font_bold_black_color_section)

        deb = "A" + str(4)
        end = "D" + str(4)
        worksheet.merge_range("A4" + ":" + "D4","PROJET",style_text_wrap_font_bold_black_color_section)
        worksheet.merge_range("E4" + ":" + "H4",project.name,style_text_wrap_font_bold_black_color_background_blue)

        worksheet.merge_range("A5" + ":" + "D5", "CONTACT", style_text_wrap_font_bold_black_color)
        worksheet.merge_range("E5" + ":" + "H5", project.name, style_text_wrap_font_bold_black_color)

        worksheet.merge_range("A6" + ":" + "F5", "LIBELLE", style_text_wrap_font_bold_black_color)
        worksheet.merge_range("G6" + ":" + "H5", "TAUX (%)", style_text_wrap_font_bold_black_color)
        #Bloc marge brute
        row = 8
        total_rate = 0
        for fee in project.btp_sale_sheet_ids:
            deb = "A" + str(row)
            end = "F" + str(row)
            worksheet.merge_range(deb + ":" + end, fee.resource_id.name or "")
            deb = "G" + str(row)
            end = "H" + str(row)
            worksheet.merge_range(deb + ":" + end, fee.rate or "",style3)
            row = row + 1
            total_rate += fee.rate
        deb = "A" + str(row)
        end = "F" + str(row)
        worksheet.merge_range(deb + ":" + end, "MARGE BRUTE", style_text_wrap_font_bold_black_color)
        deb = "G" + str(row)
        end = "H" + str(row)
        worksheet.merge_range(deb + ":" + end, total_rate, style_text_wrap_font_bold_black_color)
        row = row + 1
        #Bloc Coeficient
        deb = "A" + str(row)
        end = "D" + str(row)
        worksheet.merge_range(deb + ":" + end, "COEFICIENT K", style_text_wrap_font_bold_black_color)
        deb = "E" + str(row)
        end = "H" + str(row)
        worksheet.merge_range(deb + ":" + end, " 100 / (100 - "+str(total_rate)+" )", style_text_wrap_font_bold_black_color)
        row = row + 2



        for t in project.get_tasks_unique_for_sdpu():
            deb = "A" + str(row)
            end = "H" + str(row)
            worksheet.merge_range(deb + ":" + end, "SOUS DETAIL DES PRIX UNITAIRES", style_text_wrap_font_bold_black_color_section)
            row = row + 1
            list_task = project.get_data_sous_detail_prix(t.id)
            for task in list_task:
                deb = "A" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "NOM DE LA TACHE")
                deb = "E" + str(row)
                end = "G" + str(row)
                worksheet.merge_range(deb + ":" + end, task.get('name') or "")
                row = row + 1

                deb = "A" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Quantité")
                deb = "E" + str(row)
                end = "G" + str(row)
                worksheet.merge_range(deb + ":" + end, task.get('quantity') or "")
                row = row + 1

                deb = "A" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Udm")
                deb = "E" + str(row)
                end = "G" + str(row)
                worksheet.merge_range(deb + ":" + end, task.get('uom') or "")
                row = row + 1

                deb = "A" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Code")
                deb = "E" + str(row)
                end = "G" + str(row)
                worksheet.merge_range(deb + ":" + end, task.get('item_chn') or "")
                row = row + 1

                #Titre colonne
                worksheet.write(row, 0, "Ressource" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 1, "Quantité" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 2, "Qté/BQ unitaire" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 3, "Coef" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 4, "Tps Unit Prévu" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 5, "Udm" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 6, "PU Prévu" or "",style_text_wrap_font_bold_black_color)
                worksheet.write(row, 7, "Total Prévu" or "",style_text_wrap_font_bold_black_color)
                row = row + 1

                #Ressource Humain
                if 'bloc_human' in task and task['bloc_human'][0].get('total') != 0:
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "RESSOURCE HUMAIN",style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_human']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, res.get('quantity') or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL RESSOURCE HUMAIN")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_human'][0].get('total'),style3)
                    row = row + 1

                # Bloc FOURNITURES
                row = row + 1
                if 'bloc_mat_four' in task and task['bloc_mat_four'][0].get('total') != 0 :
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "FOURNITURES",
                                          style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_mat_four']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, round(res.get('quantity'),2) or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL FOURNITURES")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_mat_four'][0].get('total'), style3)
                    row = row + 1

                # Bloc MATERIELS
                row = row + 1
                if 'bloc_mat_mat' in task and task['bloc_mat_mat'][0].get('total') != 0:
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "MATERIELS",
                                          style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_mat_mat']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, round(res.get('quantity'), 2) or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL MATERIELS")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_mat_mat'][0].get('total'), style3)
                    row = row + 1

                # Bloc AUTRES MATERIELS
                row = row + 1
                if 'bloc_mat_other' in task and task['bloc_mat_other'][0].get('total') != 0:
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "AUTRES MATERIELS",
                                          style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_mat_other']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, round(res.get('quantity'), 2) or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL AUTRES MATERIELS")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_mat_other'][0].get('total'), style3)
                    row = row + 1

                # Bloc SOUS-TRAITANCE
                row = row + 1
                if 'bloc_financial' in task and task['bloc_financial'][0].get('total') != 0:
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "SOUS-TRAITANCE",
                                          style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_financial']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, round(res.get('quantity'), 2) or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL SOUS-TRAITANCE")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_financial'][0].get('total'), style3)
                    row = row + 1

                # Bloc CHARGES COMMUNES
                row = row + 1
                if 'bloc_charge_com' in task and task['bloc_charge_com'][0].get('total') != 0:
                    deb = "A" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, "CHARGES COMMUNES",
                                          style_text_wrap_font_bold_black_color_section)
                    row = row + 1
                    for bloc in task['bloc_charge_com']:
                        for res in bloc['ligne']:
                            worksheet.write(row, 0, res.get('ressource') or "")
                            worksheet.write(row, 1, round(res.get('quantity'), 2) or "")
                            worksheet.write(row, 2, res.get('quantity_unit') or "")
                            worksheet.write(row, 3, res.get('coefficient') or "")
                            worksheet.write(row, 4, res.get('resource_time_prev') or "")
                            worksheet.write(row, 5, res.get('uom') or "")
                            worksheet.write(row, 6, res.get('price_unit_prev') or "")
                            worksheet.write(row, 7, res.get('total_amount_prev') or "")
                            row = row + 1

                    deb = "A" + str(row)
                    end = "D" + str(row)
                    worksheet.merge_range(deb + ":" + end, "TOTAL CHARGES COMMUNES")
                    row = row + 1

                    deb = "E" + str(row)
                    end = "H" + str(row)  #
                    worksheet.merge_range(deb + ":" + end, task['bloc_charge_com'][0].get('total'), style3)
                    row = row + 1

                if project.config_project_id.enabled_description_sdp:
                    deb = "A" + str(row)
                    end = "C" + str(row)
                    worksheet.merge_range(deb + ":" + end, "DESCRIPTION DE LA TACHE:")
                    deb = "D" + str(row)
                    end = "H" + str(row)
                    worksheet.merge_range(deb + ":" + end, task.get('description'))
                    row = row + 1

                #ZONE DEBOURSE

                deb = "C" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Déboursés Sec HT:")
                deb = "E" + str(row)
                end = "H" + str(row)
                worksheet.merge_range(deb + ":" + end, round(task.get('debourser_sec')), style3 )
                row = row + 1

                deb = "C" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Coef de Marge (K):")
                deb = "E" + str(row)
                end = "H" + str(row)
                worksheet.merge_range(deb + ":" + end, '{0:,.4f}'.format(task.get('coef_margin')), style3)
                row = row + 1

                deb = "C" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Prix de vente HT:")
                deb = "E" + str(row)
                end = "H" + str(row)
                worksheet.merge_range(deb + ":" + end, round(task.get('sale_amount_unit')), style3)
                row = row + 1

                deb = "C" + str(row)
                end = "D" + str(row)
                worksheet.merge_range(deb + ":" + end, "Prix de vente HT:")
                deb = "E" + str(row)
                end = "H" + str(row)
                worksheet.merge_range(deb + ":" + end, round(task.get('sale_amount_unit')), style3)
                row = row + 1

            row = row + 2
            deb = "A" + str(row)
            end = "H" + str(row)
            worksheet.merge_range(deb + ":" + end,".",style_text_wrap_font_bold_black_color_background_gray)

        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response


    @http.route([
        '/btp/decompte/excel_report/<model("btp.export.excel.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_decompte_excel_report(self, wizard=None, **args):
        decompte = request.env['decompte.invoice'].sudo().search([('id', '=', wizard.decompte_id.id)], limit=1)
        # file_name = "_decompte_decompte_number_" + decompte.name + "_" + ".xlsx"
        file_name = "_decompte_" + decompte.project_id.name + "_" + decompte.name + ".xls"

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
        output = io.BytesIO()

        ir_attachment_model = request.env['ir.attachment'].sudo()
        # workbook = xlwt.Workbook(encoding="UTF-8")
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        worksheet = workbook.add_worksheet('DATA LIGNE DECOMPTE ' + decompte.name or "")
        style3 = workbook.add_format({'num_format': '#,##0.00'})
        # style3.num_format_str = '0.00'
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
        deb = "D" + str(2)
        end = "N" + str(2)
        worksheet.merge_range("B2:C2", "PROJET", style_text_wrap_font_bold_black_color)  # ligne 1
        worksheet.merge_range(deb + ":" + end, decompte.project_id.name, style_text_wrap_font_bold_black_color)

        deb = "D" + str(3)
        end = "N" + str(3)
        worksheet.merge_range("B3:C3", "OBJET", style_text_wrap_font_bold_black_color)  # ligne 2
        worksheet.merge_range(deb + ":" + end, decompte.project_id.object, style_text_wrap_font_bold_black_color)

        deb = "D" + str(4)
        end = "N" + str(4)
        worksheet.merge_range("B4:C4", "COMMANDE N°", style_text_wrap_font_bold_black_color)  # ligne 3
        worksheet.merge_range(deb + ":" + end, decompte.origin, style_text_wrap_font_bold_black_color)

        deb = "D" + str(5)
        end = "N" + str(5)
        worksheet.merge_range("B5:C5", "CLIENT", style_text_wrap_font_bold_black_color)  # ligne 4
        worksheet.merge_range(deb + ":" + end, decompte.partner_id.name, style_text_wrap_font_bold_black_color)

        deb = "D" + str(6)
        end = "N" + str(6)
        worksheet.merge_range("B6:C6", "DECOMPTE N", style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.merge_range(deb + ":" + end, decompte.decompte_manual_number, style_text_wrap_font_bold_black_color)

        # Add Titre
        tilte = ['id', 'ref', 'description', 'qty', 'unite', 'PV.Unit', 'Rem(%)', 'Total HT', 'Qty Prec', 'Qty actuel',
                 'Qty cumul', 'Prec HT', 'Actuel HT', 'Cumul HT']
        col_width = 128 * 30
        col = 0

        for tl in tilte:
            worksheet.write(7, col, tl, style_text_wrap_font_bold_black_color)
            # worksheet.col(col).width = col_width
            col += 1

        style1 = workbook.add_format({'num_format': 'd mmmm yyyy'})

        # style1.num_format_str = 'dd/mm/yyyy'

        # Format Currency
        style2 = workbook.add_format({'num_format': '### ### ##0.00'})
        # style2.num_format_str = '### ### ##0.00'

        # Format Float
        style3 = workbook.add_format({'num_format': '#,##0.00'})

        # Add Data body content
        row = 8
        count_section_line = 0
        count_single_line = 0
        # merge_format = workbook.add_format({
        #     'bold': 1,
        #     'border': 1,
        #     'align': 'center',
        #     'valign': 'vcenter',
        #     'fg_color': 'yellow'})

        for line in decompte.decompte_invoice_line_ids:
            if line.display_type == "line_section":
                count_section_line = line.item
                count_single_line = count_section_line + 1
                count_single_line = 1
                worksheet.write(row, 0, line.item or "", style_text_wrap_font_bold_black_color)
                deb = "B" + str(row + 1)
                end = "N" + str(row + 1)
                worksheet.merge_range(deb + ":" + end, line.name or "", style_text_wrap_font_bold_black_color)
                row = row + 1
            else:
                if line.advance_actual_amount >= 0:
                    worksheet.write(row, 0, str(line.id) or "")
                    worksheet.write(row, 1, str(count_section_line) + "." + str(count_single_line), style1)
                    worksheet.write(row, 2, line.name or "")
                    worksheet.write(row, 3,
                                    str('{0:,.2f}'.format(line.sale_line_id.product_uom_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 4, line.uom_id.name or "")
                    worksheet.write(row, 5, line.sale_line_id.price_unit)
                    worksheet.write(row, 6, str(round(line.sale_line_id.discount, 2)).replace('.', ',') or "", style3)
                    worksheet.write(row, 7, int(line.sale_line_id.product_uom_qty * line.sale_line_id.price_unit))
                    worksheet.write(row, 8, str('{0:,.2f}'.format(line.advance_prec_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 9, str('{0:,.2f}'.format(line.advance_actual_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 10, str('{0:,.2f}'.format(line.advance_cumul_qty)).replace('.', ',') or "",
                                    style3)
                    worksheet.write(row, 11, line.advance_prec_amount)
                    worksheet.write(row, 12, line.advance_actual_amount)
                    worksheet.write(row, 13, line.advance_cumul_amount)
                    row = row + 1
                    count_single_line += 1
        row += 1

        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Libelle",
                              style_text_wrap_font_bold_black_color)  # ligne 5
        worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), "Precedent",
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), "Actuel",
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), "Cumul",
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Total Hors Taxe",
                              style_text_wrap_font_bold_black_color)  # ligne 5
        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[0], style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), 0,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_advance_actual,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[0],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1),
                              "Remise(" + str('{0:,.2f}'.format(decompte.discount)).replace('.', ',') + " %)",
                              style_text_wrap_font_bold_black_color)  # ligne 5
        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), decompte.last_decompte_id.discount,
                                  style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), decompte.discount,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_discount,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[1],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Montant Total Remise Hors Taxes",
                              style_text_wrap_font_bold_black_color)  # ligne 5

        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[2], style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), 0,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_total_untaxed_discount,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[2],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Taxe (TVA 19.25%°)",
                              style_text_wrap_font_bold_black_color)  # ligne 5

        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[3], style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), 0,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_tax,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[3],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1),
                              "Retenue de Garanti (" + str('{0:,.2f}'.format(decompte.guarantee_deposit_rate)) + " %)",
                              style_text_wrap_font_bold_black_color)  # ligne 5

        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[4], style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), 0,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.guarantee_deposit,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[4],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Avance de demarage",
                              style_text_wrap_font_bold_black_color)  # ligne 5

        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.advance_demarage, style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), decompte.advance_demarage,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), 0, style_text_wrap_font_bold_black_color)
        if decompte.last_decompte_id:
            worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1),
                                  decompte.last_decompte_id.advance_demarage + decompte.advance_demarage,
                                  style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.advance_demarage,
                                  style_text_wrap_font_bold_black_color)

        for ret in decompte.decompte_retenus_ids:
            row += 1
            worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), ret['name'],
                                  style_text_wrap_font_bold_black_color)  # ligne 5

            if decompte.last_decompte_id:
                worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                      decompte.last_decompte_id.get_cumul_value()[5],
                                      style_text_wrap_font_bold_black_color)
            else:
                worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), 0,
                                      style_text_wrap_font_bold_black_color)

            worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), ret['amount'],
                                  style_text_wrap_font_bold_black_color)
            worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[5],
                                  style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Net à payer HT",
                              style_text_wrap_font_bold_black_color)  # ligne 5
        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[6], style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), decompte.advance_demarage,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_net_ht,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[6],
                              style_text_wrap_font_bold_black_color)

        row += 1
        worksheet.merge_range("B" + str(row + 1) + ":" + "H" + str(row + 1), "Total TTC",
                              style_text_wrap_font_bold_black_color)  # ligne 5
        if decompte.last_decompte_id:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1),
                                  decompte.last_decompte_id.get_cumul_value()[
                                      7] + decompte.last_decompte_id.advance_demarage,
                                  style_text_wrap_font_bold_black_color)
        else:
            worksheet.merge_range("I" + str(row + 1) + ":" + "J" + str(row + 1), decompte.amount_advance_actual_total,
                                  style_text_wrap_font_bold_black_color)

        worksheet.merge_range("K" + str(row + 1) + ":" + "L" + str(row + 1), decompte.amount_advance_actual_total,
                              style_text_wrap_font_bold_black_color)
        worksheet.merge_range("M" + str(row + 1) + ":" + "N" + str(row + 1), decompte.get_cumul_value()[7],
                              style_text_wrap_font_bold_black_color)

        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response


    @http.route([
        '/btp/task/resource/excel_report/<model("btp.export.excel.wizard"):wizard>',
    ], type='http', auth="user", csrf=False)
    def get_data_task_ressource_project_controler_excel(self, wizard=None, **args):

        file_name = "_btp_task_resource_data_" + wizard.project_id.name + ".xlsx"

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

        worksheet = workbook.add_worksheet('DATA RESOURCE')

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

        # entete
        # Add Titre
        tilte = ['RESOURCE','CATEGORI RESOURCE', 'ARTICLE', 'QTY', 'Udm']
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

        data = wizard.get_data_task_ressource_project()
        row = 2
        data_line_cat = data[0].get('ligne_categ')
        for cat in data_line_cat:

            worksheet.merge_range("A" + str(row + 1) + ":" + "C" + str(row + 1), cat.get('categ'),
                                  style_text_wrap_font_bold_black_color)
            worksheet.merge_range("D" + str(row + 1) + ":" + "D" + str(row + 1), cat.get('total_qty'),
                                  style_text_wrap_font_bold_black_color)
            worksheet.merge_range("E" + str(row + 1) + ":" + "E" + str(row + 1), "",
                                  style_text_wrap_font_bold_black_color)

            row += 1
            for line in cat.get('ligne_detail'):
                worksheet.write(row, 0, line['categ'] or "")
                worksheet.write(row, 1, line['resource'] or "")
                worksheet.write(row, 2, line['product'] or "")
                worksheet.write(row, 3, line['qty'] or "", style3)
                worksheet.write(row, 4, line['uom'] or "")

                row = row + 1
        # return the excel file as a response, so the browser can download it
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()

        return response