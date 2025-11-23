# -*- coding: utf-8 -*-
from odoo import http

# class Companyfieldsadd(http.Controller):
#     @http.route('/companyfieldsadd/companyfieldsadd/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/companyfieldsadd/companyfieldsadd/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('companyfieldsadd.listing', {
#             'root': '/companyfieldsadd/companyfieldsadd',
#             'objects': http.request.env['companyfieldsadd.companyfieldsadd'].search([]),
#         })

#     @http.route('/companyfieldsadd/companyfieldsadd/objects/<model("companyfieldsadd.companyfieldsadd"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('companyfieldsadd.object', {
#             'object': obj
#         })