# -*- coding: utf-8 -*-
{
    'name': "drycleaning",

    'summary': """
        Gestion d'un pressing / Management of a pressing""",

    'description': """
=============================================================
        Gestion (Achat, Vente, Facturation, listing, depense , etc...) d'un pressing
        
        --------------------------------------
        Management (Purchase, Sale, Billing, listing, expense,  etc ...) of a pressing
    """,

    'author': "Dester Rodrigue rodrigue.tchuenche@myrabilys.com",
    'website': "http://web.myrabilys.com",
    'license':  'OPL-1', #'AGPL-3',#LGPL
    'currency': 'EUR',
    'license': 'OPL-1',
    'price': 150.00,


    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Sales',
    'version': '1.0',

    # any module necessary for this one to work correctly
    'depends': ['base',
                'sale','sale_management',
                'contacts','purchase',
                'account','web_notify',
                'hr_expense','stock',
                'website'],

    # always loaded
    'data': [
        'security/drycleaning_res_group.xml',
        'security/ir.model.access.csv',
        'views/drycleaning_views.xml',
        'views/drycleaning_menu_views.xml',
        'views/drycleaning_sale_order_views.xml',
        'views/drycleaning_res_partner_views.xml',
        'views/drycleaning_account_payment_views.xml',
        'views/drycleaning_account_invoice_views.xml',
        'views/drycleaning_statistic_sale_products_views.xml',
        'views/drycleaning_product_views.xml',
        'wizard/drycleaning_wizard_views.xml',
        'report/drycleaning_etat_caisse_template.xml',
        'report/drycleaning_list_sale_template.xml',
        'report/drycleaning_list_sale_detail_template.xml',
        'report/drycleaning_report_ticket_temple.xml',
        'report/drycleaning_report_ticket_template2.xml',
        'data/drycleaning_data_views.xml',
        'data/drycleaning_sequence.xml',
    ],
    # only loaded in demonstration mode
    # 'demo': [
    #     #     'demo/demo.xml',
    #     # ],

    'application': True,
	'installable': True,
}