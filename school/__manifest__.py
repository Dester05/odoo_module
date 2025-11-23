# See LICENSE file for full copyright and licensing details.

{
    'name': 'School',
    'version': '12.0.1.0.0',
    'author': 'Serpent Consulting Services Pvt. Ltd.',
    'website': 'http://www.serpentcs.com',
    'category': 'School Management',
    'license': "AGPL-3",
    'complexity': 'easy',
    'Summary': 'A Module For School Management',
    'images': ['static/description/EMS.jpg'],
    'depends': ['hr', 'crm', 'account','product','sale','purchase','contacts','l10n_syscohada','web_notify'],
    'data': ['security/school_security.xml',
             'security/ir.model.access.csv',
             'data/school_data.xml',
             'wizard/terminate_reason_view.xml',
             'wizard/wiz_send_email_view.xml',
             'views/student_student_view.xml',
             'views/school_view.xml',
             'views/teacher_view.xml',
             'views/parent_view.xml',
             'views/student_view.xml',
             'data/student_sequence.xml',
             'wizard/assign_roll_no_wizard.xml',
             'wizard/move_standards_view.xml',
             'views/report_view.xml',
             'views/identity_card.xml',
             'views/template_view.xml',
             'views/school_fee_view.xml',
             'views/school_sale_order_view.xml',
             'views/school_account_payment.xml',
             'views/school_account_invoice_view.xml',
             'views/school_year_program_views.xml',

             'report/school_account_payment_invoice.xml',
             'report/school_account_payment_single.xml',
             'report/report_student_school_standard_template.xml',
             'report/report_student_school_standard_all_template.xml',


             ],

    'demo': ['demo/school_demo.xml'],
    'installable': True,
    'application': True
}
