# -*- coding: utf-8 -*-
from odoo import http

# class Gesdoc(http.Controller):
#     @http.route('/gesdoc/gesdoc/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/gesdoc/gesdoc/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('gesdoc.listing', {
#             'root': '/gesdoc/gesdoc',
#             'objects': http.request.env['gesdoc.gesdoc'].search([]),
#         })

#     @http.route('/gesdoc/gesdoc/objects/<model("gesdoc.gesdoc"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('gesdoc.object', {
#             'object': obj
#         })