# -*- coding: utf-8 -*-
{
    'name': "gesdoc",

    'summary': """
        Gestion des documents en entreprise (GED) """,

    'description': """
        Ce module s'appuie sur la gestion de document existant pour mieux l'adapter à la gestion des documents
        en entreprise
    """,

    'author': "Dester",
    'website': "https://web.myrabilys.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Document Management',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base','group_visibly','web_notify'],

    # always loaded
    'data': [
        'security/res_groups_ged.xml',
        'security/ir.model.access.csv',
        'views/menu.xml',
        'views/ir_attachment.xml',
        'views/files_views.xml',
        'data/ged_data_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}