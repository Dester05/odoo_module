# -*- coding: utf-8 -*-
# from odoo import http


# class BusinessFollowup(http.Controller):
#     @http.route('/business_followup/business_followup/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/business_followup/business_followup/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('business_followup.listing', {
#             'root': '/business_followup/business_followup',
#             'objects': http.request.env['business_followup.business_followup'].search([]),
#         })

#     @http.route('/business_followup/business_followup/objects/<model("business_followup.business_followup"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('business_followup.object', {
#             'object': obj
#         })
