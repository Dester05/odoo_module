# -*- coding: utf-8 -*-
{
    'name': "Business management",

    'summary': """
        Module pour gestion BTP""",

    'description': """
        Ce module permet la gestion et le suivi des activités du BTP
    """,

    'author': "Dester, Myrabilys Technology sarl",
    'website': "http://web.myrabilys.com",
    'license': 'OPL-1',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Project',
    'version': '17.0.0.1',

    # any module necessary for this one to work correctly 'enhanced_budget',
    'depends': ['base','sale_management',
                'purchase','resource',
                'mail','account_budget','myrapayroll',
                'project','account','uom',
                'account_payment','payment',
                'hr_expense','account_accountant','enhanced_budget','sale_purchase',
                'ged','hr_timesheet','appeldoffre','project_forecast','business_followup',
                'stock'],#'web_notify',

    # always loaded  enhanced_budget
    'data': [
        'security/btp_res_groups.xml',
        'security/ir.model.access.csv',
        'data/ir_sequance_data.xml',
        'data/btp_data_views.xml',
        'data/btp_project_task_type_views.xml',
        'data/btp_account_tax_views.xml',
        'data/btp_group_visible_views.xml',
        'data/ir_cron_task.xml',

        'views/btp_menu.xml',
        'wizard/btp_task_link_task_views.xml',
        'wizard/btp_decompte_invoice_wizard_views.xml',
        'wizard/btp_caution_register_payment_view.xml',
        'wizard/init_sale_order_project_wizard_views.xml',
        'wizard/btp_resource_record_wizard_views.xml',
        'wizard/btp_report_wizard_views.xml',
        'wizard/btp_report_excel_wizard_views.xml',
        'wizard/btp_fusion_project_wizard.xml',


        # 'views/btp_views.xml',
        'views/btp_project_activity_views.xml',
        'views/btp_task_views.xml',
        'views/btp_resource_views.xml',
        'views/btp_task_resource_views.xml',
        'views/btp_sale_order_views.xml',
        'views/btp_purchase_order_views.xml',
        'views/btp_category_resource_views.xml',
        'views/btp_config_views.xml',
        'views/btp_project_task_template.xml',
        'views/btp_expense_views.xml',
        'views/btp_email_template_views.xml',
        'views/btp_project_task_views.xml',
        'views/btp_site_contruction_views.xml',
        'views/project_config_views.xml',
        'views/btp_project_lot_section_views.xml',
        'views/btp_methodology_views.xml',

        'wizard/report_btp_project_task_wizard_views.xml',

        'views/btp_timesheet_views.xml',
        'views/account_budget_post_views.xml',
        'views/btp_dao_views.xml',
        'views/btp_account_invoice_views.xml',
        'views/btp_hr_payroll_views.xml',
        'views/btp_hack_paiement_views.xml',
        'views/btp_resource_stock_consumed_view.xml',
        'views/btp_product_views.xml',
        'views/btp_project_control_alert_views.xml',

        'report/btp_report_expense_sheet_template.xml',
        'report/btp_report_sale_template.xml',
        'report/btp_report_purchase_template.xml',
        'report/btp_budget_monitoring_template.xml',
        'report/btp_sales_sheet_template.xml',
        'report/btp_report_account_invoice_template.xml',
        'report/btp_decompte_invoice_template.xml',
        'report/btp_decompte_template.xml',
        'report/btp_decompte_template2.xml',
        'report/btp_report_sale_template2.xml',
        'report/btp_report_sale_template3.xml',
        'report/btp_report_sale_template4.xml',
        'report/btp_report_sale_template5.xml',
        'report/btp_report_sale_template_by_lot.xml',
        'report/btp_list_product_consumed_template.xml',
        'report/report_dao_soumission_da.xml',
        # 'report/btp_decompte_invoice_template2.xml',
        # 'report/report_invoice_decompte_template.xml',
        'report/report_decompte_avance_demarrage_template.xml',
        'report/report_bordero_prix_unitaire.xml',
        'report/report_bordero_prix_unitaire2.xml',
        'report/report_btp_sous_detail_prix.xml',
        'report/report_devis_quantitatif_estimatif.xml',
        'report/report_devis_quantitatif_estimatif_pysge.xml',
        'report/report_btp_sous_detail_prix2.xml',
        'report/btp_list_task_detail_template.xml',
        'report/btp_report_budget_monitoring_template.xml',
        'report/btp_list_banque_task_template.xml',
        'report/btp_report_sale_invoice_template.xml',
        'report/btp_list_methodologie_template.xml',
        'report/btp_report_det_coef_template.xml',
        'report/btp_stock_suivi_project_template.xml',
        'report/btp_decompte_template3.xml',
        'report/btp_decompte_rate_template.xml',


        'views/btp_settings_synchronized_view.xml',
        'views/btp_projet_nature_view.xml',
        'views/btp_project_programme_view.xml',
        'views/btp_res_partner_views.xml',
        'views/config_device_synchronized_view.xml',
        'views/btp_material_tracking_views.xml',
        'views/hr_employee_views.xml',
        'views/btp_decompte_invoice_views.xml',
        'views/btp_caution_view.xml',
        'views/btp_account_payment.xml',
        'views/btp_stock_picking_view.xml',
        'views/btp_hr_payslip_views.xml',
        'views/btp_decompte_advance_views.xml',
        'views/btp_detail_price_views.xml',
        'views/btp_finance_repartition_views.xml',
        'views/business_followup_views.xml',


    ],

    'assets': {
        'web.report_assets_common': [
            '/btp/static/src/css/style.css',
        ],

    },

    'demo': [
        'demo/demo.xml',
    ],
    'application': True,
	'installable': True,
    "price": 1050,
    "currency": "EUR",
}