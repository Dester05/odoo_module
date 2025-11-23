# -*- coding: utf-8 -*-
{
    'name': "asset_managment",

    'summary': """
        Gestion du patrimoine  """,

    'description': """
        Gestion du patrimoine  
    """,

    'author': "Dester Rodrigue",
    'website': "https://www.softes.org",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/14.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'asset',
    'version': '17.0.0.1',
    'license': 'AGPL-3',#LGPL

    # any module necessary for this one to work correctly
    'depends': ['base','maintenance','stock','account','account_accountant','account_asset','purchase','sale_purchase'],

    # always loaded
    'data': [
        'security/res_group.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_views.xml',
        'data/asset_data_views.xml',
        'data/mail_data.xml',
        # 'views/asset_views.xml',
        'views/asset_menu_views.xml',

        'wizard/request_need_wizard_views.xml',
        'wizard/asset_running_payment_register_payment_view.xml',
        'wizard/asset_report_wizard.xml',


        'views/asset_managment_views.xml',
        'views/asset_managment_category_views.xml',
        'views/account_assert_views.xml',
        'views/request_need_views.xml',
        'views/asset_attribution_views.xml',
        'views/purchase_order_views.xml',
        'views/hr_views.xml',
        'views/asset_insurance_views.xml',
        'views/product_views.xml',
        # 'views/stock_location_view.xml',
        'views/asset_running_views.xml',
        'views/maintenance_views.xml',
        'views/asset_insurance_followup_views.xml',
        'views/asset_localisation_views.xml',
        'views/res_partner_view.xml',
        'views/asset__stage_historik_views.xml',


        'report/report_tableau_amortissement_template.xml',
        'report/report_qr_code_patrimoine_template.xml',
        'report/report_qr_code_patrimoine_single_template.xml',
        # 'report/report_stock_location_categ_template.xml',

        'report/report_stoct_location_empty_template.xml',
        'report/report_stoct_location_template.xml',
        'report/report_stock_picking_deliver_template.xml',
        # 'report/report_stock_move_line_template.xml',
        'report/report_purchase_mercurial_template.xml',
        'report/report_asset_report_list_template.xml',
        'report/report_asset_report_list_template_21.xml',
        'report/report_asset_report_list_template_22.xml',
        'report/report_asset_report_list_template_23.xml',
        'report/report_asset_report_list_template_24.xml',
        'report/report_asset_report_list_synthese_template.xml',
        'report/report_asset_report_list_synthese_template2.xml',
        'report/report_list_asset_insurance_template.xml',
        'report/report_asset_run_report_list_template.xml',
        'report/report_asset_run_list_synthese_template.xml',
        'report/report_asset_insurance_synthese_template.xml',
        'report/report_list_maintenance_request_template.xml',
        'report/report_fiche_maintenance_request_template.xml',
        'report/report_asset_acquisition_template.xml',
        'report/report_asset_run_acquisition_list_template.xml',
        'report/report_asset_ceder_template.xml',
        'report/report_asset_run_ceder_list_template.xml',
        'report/report_asset_deja_amortis_template.xml',
        'report/report_asset_non_amortis_template.xml',
        'report/report_asset_report_list_template_sector_21.xml',
        'report/report_asset_report_list_template_sector_22.xml',
        'report/report_asset_report_list_template_sector_23.xml',
        'report/report_asset_report_list_template_sector_24.xml',
        'report/report_asset_run_report_list_template_sector.xml',
        'report/report_fiche_detenteur_template.xml',
        'report/report_valorisation_stock_template.xml',
        'report/report_fiche_acquisition_asset_template.xml',
        'report/report_fiche_attribution_asset_template.xml',
        'report/report_fiche_re_attribution_asset_template.xml',


    ],
    'assets': {
        'web.report_assets_common': [
            '/asset_managment/static/css/style.css',
        ],
    },
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],

    'application': True,
    'installable': True,
}
