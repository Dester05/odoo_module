# -*- coding: utf-8 -*-
from odoo import http

# class GroupVisibly(http.Controller):
#     @http.route('/group_visibly/group_visibly/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/group_visibly/group_visibly/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('group_visibly.listing', {
#             'root': '/group_visibly/group_visibly',
#             'objects': http.request.env['group_visibly.group_visibly'].search([]),
#         })

#     @http.route('/group_visibly/group_visibly/objects/<model("group_visibly.group_visibly"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('group_visibly.object', {
#             'object': obj
#         })