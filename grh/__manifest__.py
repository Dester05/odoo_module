# -*- coding: utf-8 -*-
{
    'name': "G.R.H",

    'summary': """
         permert d'adapter les modules recrutement, employée, contrat, gestion congé,paie et évaluation des employées
        pour la gestion des ressources humains""",

    'description': """
       Ce module étend les champs des modules recrutement, employée, contrat, gestion congé, évaluation des employées
        pour mieux adapter la gestion des ressources humains à nos besoins
    """,

    'author': "MYRABILYS TECHNOLOGY s.a.r.l",
    'website': "http://web.myrabilys.com",
    'license': 'AGPL-3',#LGPL

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/master/odoo/addons/base/module/module_data.xml
    # for the full list
    'category': 'Human Resources',
    'version': '1.0',

    # any module necessary for this one to work correctly
    'depends': ['base','hr','documents','hr_recruitment','hr_contract','ged','hr_expense','companyfieldsadd'],

    # always loaded
    'data': [
        'security/res_groups.xml',
        'security/ir.model.access.csv',
        'data/grh_data.xml',
        'report/report_hr_working_certificate.xml',
        'wizard/hr_state_update_wizard_view.xml',
        # 'report/report_hr_indebtedness_certificate.xml',
        # 'report/report_hr_employment_certificate.xml',
        # 'report/report_hr_housing_certificate.xml',
        # 'report/report_hr_Income_financial_certificate.xml',
        # 'report/report_hr_payment_cessation_certificate.xml',

        'views/hr_employee.xml',
        'views/hr_contract.xml',
        'views/hr_employee_categorie.xml',
        'views/hr_employee_child.xml',
        'views/hr_employee_certification.xml',
        # 'views/hr_employee_competence.xml',

        'views/hr_employee_conjoints.xml',
        'views/hr_employee_diplome.xml',
        'views/hr_employee_formation.xml',
        'views/hr_employee_stage.xml',
        # 'views/hr_employee_experiencepro.xml',
        # 'views/hr_employee_sitadministrative.xml',
        # 'views/hr_employee_situationactuelle.xml',
        # 'views/hr_employee_inspection.xml',

        'views/hr_contract_sanction.xml',
        'views/hr_department.xml',
        #'views/hr_expense_views.xml',
        'views/hr_contract_line_views.xml',
        'views/res_company_views.xml',
        'views/hr_report_views.xml',
        'views/res_bank_view.xml',



    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],

    'application': True,
	'installable': True,
}