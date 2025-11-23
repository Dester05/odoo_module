# -*- coding: utf-8 -*-
from odoo import http

# class Ged(http.Controller):
#     @http.route('/ged/ged/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/ged/ged/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('ged.listing', {
#             'root': '/ged/ged',
#             'objects': http.request.env['ged.ged'].search([]),
#         })

#     @http.route('/ged/ged/objects/<model("ged.ged"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('ged.object', {
#             'object': obj
#         })