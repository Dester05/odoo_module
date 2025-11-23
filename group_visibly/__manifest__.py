# -*- coding: utf-8 -*-
{
    'name': "group_visibly",

    'summary': """
        Definir les groupes de visibilité sur les données """,

    'description': """
        Definir les groupes de visibilité sur les données
    """,

    'author': "Myrabilys Technologie",
    'website': "http://web.myrabilys.com",
    'license': 'AGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'views/group_category_visibly_view.xml',
        'views/res_users_views.xml',

    ],
    # only loaded in demonstration mode
    # 'demo': [
    #     'demo/demo.xml',
    # ],
}