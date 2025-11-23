# -*- coding: utf-8 -*-
{
    'name': "CRM business follow up",

    'summary': """
        Suivi d'affaire """,

    'description': """
        Permettre de suivre une afffaire après que l'opportunité ait été gagné.
    """,

    'author': "Myrabilys Technology sarl",
    'website': "https://www.myrabilys.org",
    'license': 'AGPL-3',#LGPL
    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/14.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Project',
    'version': '14.0.1',

    # any module necessary for this one to work correctly
    'depends': ['base',
                'crm',
                'sale_management',
                'purchase',
                'resource',
                'project',
                'hr_expense',
                'account_budget',
                'ged',
                'calendar'],#'btp'

    # always loaded
    'data': [
        'security/res_group.xml',
        'security/ir.model.access.csv',
        'data/ir_sequance_data.xml',
        'views/business_followup_menu.xml',
        'views/business_followup_views.xml',
        'views/crm_lead_views.xml',
        'views/project_finance_repartition_views.xml',
        'views/calendar_event_views.xml',
        'views/res_partner_views.xml',
        'views/sale_order_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    'application': True,
	'installable': True,
}
