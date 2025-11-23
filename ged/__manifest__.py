# -*- coding: utf-8 -*-
{
    'name': "G.E.D",

    'summary': """
       Gestion des documents en entreprise (GED)
       """,

    'description': """
        Gestion electronique de documents
    """,

    'author': "MYRABILYS TECHNOLOGY sarl",
    'website': "http://www.myrabilys.com",
    'license': 'AGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/master/odoo/addons/base/module/module_data.xml
    # for the full list
    'category': 'Document Management',
    'version': '12.0',

    # any module necessary for this one to work correctly
    'depends': ['base','documents','group_visibly',], #'web_notify'

    # always loaded
    'data': [

        'security/res_groups_ged.xml',
        'security/ir.model.access.csv',
        'data/ged_data_views.xml',
        'views/ir_attachment_views.xml',
        # 'views/document_nature_views.xml',

    ],

    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}