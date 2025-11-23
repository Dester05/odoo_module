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
    'license': 'LGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/12.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Document Management',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base','group_visibly','hr'],

    # always loaded
    'data': [
        'security/res_groups_ged.xml',
        'security/ir.model.access.csv',
        'views/menu.xml',
        'views/ir_attachment.xml',
        'views/files_views.xml',
        'views/mass_mailing_views.xml',
        'data/ged_data_views.xml',
        'report/report_hr_request_explication_template.xml',
        'report/report_meeting_template.xml',
        'report/report_service_note_template.xml',
        'report/report_hr_working_certificate.xml',
        'report/report_working_attestation_template.xml',
        'report/report_stage_attestation_template.xml',
        'report/report_hr_payment_cessation_certificate.xml',
        'report/report_letter_recommandation_template.xml',
        'report/report_hr_put_on_leave_template.xml',
        'report/report_attestation_resumption_of_service.xml',
        'report/report_attestation_no_resumption_of_service.xml',
        'report/report_reclassement_template.xml',
        'report/report_hr_recrutement_template.xml',
        'report/report_hr_classic_note_template.xml',
        'report/report_hr_mission_order.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}