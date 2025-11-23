# -*- coding: utf-8 -*-
{
    'name': "sale hotel",

    'summary': """
        Ajouter les champs  sur les modèles partenaire, devis, bon de commande, bon d'achat, produits et facture
        """,

    'description': """
        Ce module permet d'etendre les modèles partenaire, devis, bon de commande, bon d'achat, produits et facture
		avec les methodes de calculs adaptées
    """,

    'author': "Dester Rodrigue",
    'website': "https://www.myrabilys.org",
    'license': 'AGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Sale Management',
    'version': '1.0',

    # any module necessary for this one to work correctly
    'depends': ['base','sale','account','account_accountant','stock','purchase','product','multi_branch_base',
                'sale_management','hr_expense','sale_expense','point_of_sale','pos_discount','pos_restaurant','pos_sale','contacts'],

    # always loaded
    'data': [
        'security/res_group_views.xml',
        'security/ir.model.access.csv',
        'data/ir_data_sequence.xml',
        'data/mail_data.xml',

        'views/menu_views.xml',
        'views/point_of_sale_assets.xml',

        'wizard/product_price_limit_update_views.xml',
        'wizard/sale_report_wizard_views.xml',
        'wizard/sale_invoice_picking_name_update_wizard_views.xml',

        'report/sale_maj_order_template.xml',
        'report/sale_maj_order_template_2.xml',
        'report/sale_maj_invoice_template.xml',
        'report/sale_maj_invoice_template_2.xml',
        'report/sale_maj_purchase_order_template.xml',
        'report/sale_etat_caisse_template.xml',
        'report/sale_liste_template.xml',
        'report/sale_liste_details_template.xml',
        'report/sale_stat_report_template.xml',
        'report/sale_maj_account_payment_single.xml',
        'report/btp_report_expense_sheet_template.xml',
        'report/product_stat_benef_template.xml',
        'report/product_stoct_all_template.xml',
        'report/invoice_liste_detail_template.xml',
        'report/list_paiement_in_circulation_template.xml',
        'report/invoice_supplier_liste_detail_template.xml',
        'wizard/stock_wizard_view.xml',
        'wizard/stock_wizard_single_views.xml',
        'wizard/account_payment_reconciled_wizard_views.xml',
        'wizard/stock_wizard_move_line_views.xml',
        'wizard/report_account_accountant_wizard_views.xml',
        'wizard/pos_payment_methode_update_wizard_views.xml',

        'views/res_partner_view.xml',
        'views/statistic_sale_products_views.xml',
        'views/project_email_template_views.xml',

        'views/sale_hotel_views.xml',
        'views/product_views.xml',
        'views/sale_order_views.xml',
        'views/purchase_order_views.xml',
        'views/account_invoice_views.xml',
        'views/account_payment_views.xml',
        'views/hr_expense_views.xml',
        'views/purchase_line_views.xml',
        'views/sale_order_line_views.xml',
        'views/stock_location_view.xml',
        'views/pos_views.xml',
        # 'views/stock_supply_order_views.xml',
        'views/hr_employee_views.xml',
        'views/stock_inventory_set_view.xml',
        # 'views/account_assert_views.xml',
        'views/product_price_list_views.xml',
        "views/caisse_solde_init_backup_views.xml",
        "views/caisse_approv_template.xml",

        'views/product_statistique_views.xml',
        'report/product_list_reference_template.xml',
        'report/report_expense_sheet_template.xml',
        'report/account_payment_single.xml',
        'report/account_payment_single_ticket.xml',
        'report/pos_order_report_ticket_template.xml',
        'report/report_stoct_location_template.xml',
        'report/report_stock_location_categ_template.xml',
        'report/report_stoct_location_empty_template.xml',
        'report/report_stock_move_line_template.xml',
        'report/report_livre_tiers_template.xml',
        'report/report_brouillard_caisse_template.xml',
        'report/report_grand_livre_tiers_template.xml',
        'report/report_brouillard_caisse_all_template.xml',

    ],

    'assets': {
        'web.report_assets_common': [
            '/sale_hotel/static/css/style.css',
        ],

        'point_of_sale._assets_pos': [
            '/sale_hotel/static/src/js/models.js',
            '/sale_hotel/static/src/js/db_models.js',
            '/sale_hotel/static/src/xml/pos.xml'
        ],

    },

    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}