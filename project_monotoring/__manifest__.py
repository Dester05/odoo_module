# -*- coding: utf-8 -*-
{
    'name': "Project monitoring",

    'summary': """
        Module pour suivi BTP coté MOA""",

    'description': """
        Ce module permet au maître d'ouvrage ou au propriétaire du projet de suivre l'évolution des travaux 
        sur le site du projet.
    """,

    'author': "Myrabilys Technology",
    'website': "https://web.myrabilys.com",
    'license': 'AGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Project',
    'version': '13.0.1',

    # any module necessary for this one to work correctly
    'depends': ['base','ged','project','web_map'],

    # always loaded
    'data': [
        'security/res_group.xml',
        'security/ir.model.access.csv',
        'views/menu_view.xml',
        'views/project_monotoring_view.xml',
        'views/project_activity_monotoring_view.xml',
        'views/project_monotoring_historized_view.xml',
        'views/project_activity_monotoring_historized_views.xml',
        'views/project_nature_view.xml',
        'views/project_programme_view.xml',
        'views/project_periodic_monotoring_view.xml',
        'views/activity_periodic_monotoring_view.xml',

    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    'application': True,
	'installable': True,
}