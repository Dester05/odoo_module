# -*- coding: utf-8 -*-
# from odoo import http


# class Gestivi(http.Controller):
#     @http.route('/gestivi/gestivi/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/gestivi/gestivi/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('gestivi.listing', {
#             'root': '/gestivi/gestivi',
#             'objects': http.request.env['gestivi.gestivi'].search([]),
#         })

#     @http.route('/gestivi/gestivi/objects/<model("gestivi.gestivi"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('gestivi.object', {
#             'object': obj
#         })
