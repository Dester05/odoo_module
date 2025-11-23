# -*- coding: utf-8 -*-
{
    'name': "gestivi",

    'summary': """
        Gestion des tickets d'invitation,
        """,

    'description': """
        Gestion des tickets d'invitation
    """,

    'author': "Dester",
    'website': "https://www.myrabilys.org",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/13.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base','mail','contacts'],

    # always loaded
    'data': [
        'security/res_groups.xml',
        'security/ir.model.access.csv',
        'data/gestivi_data.xml',
        'views/gestivi_menu.xml',
        'views/invitation_views.xml',
        'report/gestivi_report_template.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}
