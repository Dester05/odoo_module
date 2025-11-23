# -*- coding: utf-8 -*-
{
    'name': "companyfieldsadd",

    'summary': """
            add fields to describe your company
        """,

    'description': """
        add fields to describe your company
    """,

    'author': "MYRABILYS TECHNOLOGY sarl",
    'website': "http://web.myrabilys.com",
    'license': 'AGPL-3',#LGPL

    'category': 'Uncategorized',
    'version': '12.0',
    'sequence': 80,
    # any module necessary for this one to work correctly
    'depends': ['base'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'views/company_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}
