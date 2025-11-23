#  -*- coding: utf-8 -*-

'''
Created on 4 Sep. 2019

@author: DESTER
'''


from odoo import fields, models, api, _
from dateutil import parser
from datetime import time, date, timedelta, datetime
from odoo.exceptions import *
from . function import *
import logging
import json
from . import integerToWord
_logger = logging.getLogger(__name__)


class CaisseApprov(models.Model):
    """
        Class solde
    """

    _name = "caisse.approv"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Caisse Approvisionnement"
    _order = "date desc"

    def _default_journal_dest(self):
        journal = self.env['account.journal'].search([('id','=',36)], limit=1)
        if journal:
            return journal.id
        return False

    def _default_journal_origin(self):
        journal = self.env['account.journal'].search([('id','=',15)], limit=1)
        if journal:
            return journal.id
        return False



    name = fields.Char(string=_("Nom"), default="New Appro", compute="_compute_name", store=True, tracking=True, help="")
    date = fields.Date(string=_("Date"), tracking=True, default=date.today())
    amount = fields.Float(string=_("Montant"),tracking=True, help="")
    user_id = fields.Many2one("res.users", string=_("Utilisateur"), default=lambda self: self.env.user)
    journal_id = fields.Many2one("account.journal", string=_("Banque/Caisse d'origine"), default=_default_journal_origin, tracking=True, help="")
    journal_dest_id = fields.Many2one("account.journal", string=_("Caisse Destination"), default=_default_journal_dest, tracking=True, help="")
    state = fields.Selection([('draft', 'Brouillon'),
                              ('to_approv', 'A Approuvé'),
                              ('done', 'Fait'),
                              ('cancel', 'Annulé'),
                              ], default='draft', string=_("Etat"))
    payment_id = fields.Many2one("account.payment", string=_("Paiement lié 1"), readonly=True, help="")
    paired_internal_transfer_payment_id = fields.Many2one("account.payment", string=_("Paiement lié 2"),compute="_compute_payment_paired_internal", store=True, readonly=True, help="")
    responsible_id = fields.Many2one("res.users", tracking=True, string=_("Responsable Caisse destination"))
    description = fields.Text(string=_('Description'), help="")
    line_ids = fields.One2many("caisse.approv.line", "approv_id", string=_("Ligne Approvisionnemet"))
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    @api.onchange("user_id","amount","name")
    def onchange_user_id(self):
        res_users = self.env['res.users'].search([])
        responsible = False
        list_id = []
        for rs in res_users:
            if self.env.ref("sale_hotel.group_financial").id in rs.groups_id.ids or self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids:
                responsible = rs.id
                list_id.append(rs.id)

        if not self.responsible_id:
            self.responsible_id = responsible
        user_lines = None
        user_lines = self.env['res.users'].search([('id', 'in', list_id)])
        return {'domain': {'responsible_id': [('id', 'in', user_lines.ids)]}}


    @api.depends("payment_id","state")
    def _compute_payment_paired_internal(self):
        for rec in self:
            if rec.payment_id:
                rec.paired_internal_transfer_payment_id = rec.payment_id.paired_internal_transfer_payment_id


    @api.depends("journal_dest_id", "date","journal_id","amount")
    def _compute_name(self):
        for rec in self:
            rec.name = "New Approv"
            if rec.journal_id and rec.date:
                rec.name = "Approv caisse "+ (rec.journal_dest_id.name or "") +" du "+rec.date.strftime('%d-%m-%Y')

    def set_draft(self):
        for rec in self:
            rec.state = 'draft'

    def set_done(self):
        for rec in self:
            rec.state = 'done'

    def set_cancel(self):
        for rec in self:
            if rec.payment_id:
                if rec.payment_id.state in ['posted','draft']:
                    rec.payment_id.action_draft()
                    rec.payment_id.action_cancel()
                if rec.payment_id.paired_internal_transfer_payment_id and rec.payment_id.paired_internal_transfer_payment_id.state in ['posted','draft']:
                    rec.payment_id.paired_internal_transfer_payment_id.action_draft()
                    rec.payment_id.paired_internal_transfer_payment_id.action_cancel()
            rec.state = 'cancel'

    @api.onchange("journal_dest_id")
    def onchange_journal_dest_id(self):
        for rec in self:
            responsible = False
            if rec.journal_dest_id:
                for user in rec.journal_dest_id.responsible_ids:
                    responsible = user.id
                    break
            rec.responsible_id = responsible


    @api.onchange("line_ids.amount")
    def onchange_line_ids(self):
        for rec in self:
            som = 0
            for line in rec.line_ids:
                som += line.amount
            rec.amount = som


    def sent_to_approve(self):
        for rec in self:
            som = 0

            for line in rec.line_ids:
                som += line.amount

            rec.amount = som
            if rec.amount == 0:
                raise ValidationError("Attention, le montant ne doit pas être inférieur ou égale à zero !!!")

            if rec.journal_dest_id and len(rec.journal_dest_id.responsible_ids) != 0:
                if rec.responsible_id.id not in rec.journal_dest_id.responsible_ids.ids:
                    raise ValidationError("Attention, le responsable de caisse indiqué n'est pas le bon, veuillez modifier ")

            if rec.journal_id.id == rec.journal_dest_id.id:
                raise ValidationError("Attention, la caisse d'origine ne peut pas être identique à la caisse destination")
            rec.state = "to_approv"
            res_users = self.env['res.users'].search([])
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref("sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.caisse_to_approve_template',
                #                             values={'caisse_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'journal_dest': (rec.journal_dest_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  Pour approbation !"))
            return {}

    def approved(self):
        for rec in self:
            if rec.journal_id.id == rec.journal_dest_id.id:
                raise ValidationError("Attention, la caisse d'origine ne peut pas être identique à la caisse destination")


            # if rec.responsible_id.id != self.env.user.id:
            #     raise ValidationError(_("Attention, sauf le responsable de la caisse destination peut approuver l'approvisionnement !!! "))
            #

            if rec.journal_dest_id and len(rec.journal_dest_id.responsible_ids) != 0:
                if rec.responsible_id.id not in rec.journal_dest_id.responsible_ids.ids:
                    raise ValidationError(_("Attention, sauf le responsable de la caisse destination peut approuver l'approvisionnement !!! "))

            rec.state = "done"
            payment_method_line_id = False
            for met in rec.journal_id.inbound_payment_method_line_ids:
                payment_method_line_id = met.id
            payment = self.env['account.payment'].create({'payment_type': 'outbound',
                                                          'partner_type': 'supplier',
                                                          'amount': rec.amount,
                                                          'journal_id': rec.journal_id.id,
                                                          'destination_journal_id': rec.journal_dest_id.id,
                                                          'payment_method_line_id': payment_method_line_id,
                                                          'date': rec.date,
                                                          'is_internal_transfer': True,
                                                          'payment_method_id': self.env.ref(
                                                              'account.account_payment_method_manual_in').id,
                                                          'ref': rec.name,
                                                          })
            payment.action_post()
            rec.payment_id = payment.id
            res_users = self.env['res.users'].search([])
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref(
                            "sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.caisse_approved_template',
                #                             values={'caisse_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'journal_dest': (rec.journal_dest_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  !"))
            return {}

class CaisseApprovLine(models.Model):
    """
        Class solde
    """
    _name = "caisse.approv.line"
    _rec_name = "categ_stat_id"

    categ_stat_id = fields.Many2one("product.category.statistique", string=_("Article"))
    description = fields.Char(string=_("Description"))
    amount = fields.Float(string=_("Montant"))
    approv_id = fields.Many2one("caisse.approv",string=_("Approv"), help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)
    date = fields.Date(string=_("Date"), tracking=True, related="approv_id.date", store=True)
    state = fields.Selection([('draft', 'Brouillon'),
                              ('to_approv', 'A Approuvé'),
                              ('done', 'Fait'),
                              ('cancel', 'Annulé'),
                              ], default='draft',  related="approv_id.state", store=True , string=_("Etat"))

    @api.onchange("categ_stat_id")
    def onchange_product_id(self):
        for rec in self:
            if rec.categ_stat_id:
                rec.description = rec.categ_stat_id.name



class PurchasePaymentPartial(models.Model):
    """
        Class solde
    """

    _name = "purchase.order.payment"
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _description = "Paiement Bon de Commande"
    _order = "date desc"

    @api.model
    def create(self, vals):
        res = super(PurchasePaymentPartial, self).create(vals)
        if res.purchase_order_id.state not in ['purchase']:
            raise ValidationError("Attention, vous ne pouvez initier un decaissement sur un bon de commande non validé !")
        res.set_compute_invoice()
        return res


    def _default_journal(self):
        journal = self.env['account.journal'].search([('id','=',14)], limit=1)
        if journal:
            return journal.id
        return False

    name = fields.Char(string=_("Nom"), default="New Paiement bon de commande", compute="_compute_name", store=True, index=True)
    date = fields.Date(string=_("Date"), default=date.today(), tracking=True,)
    purchase_order_id = fields.Many2one("purchase.order",string=_("Bon de commande concerné"), help="")
    invoice_ids = fields.Many2many("account.move",string=_("Facture Achats"), help="")
    amount = fields.Float(string=_("Montant"), tracking=True, help="")
    state = fields.Selection([('draft', 'Brouillon'),
                              ('to_approv', 'A Approuvé'),
                              ('approved', 'Approuvé'),
                              ('done', 'Fait'),
                              ('cancel', 'Annulé'),
                              ], default='draft', string=_("Etat"), tracking=True,)
    payment_ids = fields.Many2many("account.payment", string=_("Paiements"), help="")
    amount_total = fields.Float(string=_("Montant Total"), compute="_compute_amount", store=True, help="")
    amount_avance = fields.Float(string=_("Cumul déjà payé"), compute="_compute_amount", store=True, help="")
    amount_rest = fields.Float(string=_("Montant Restant"), compute="_compute_amount", store=True, help="")

    motif_depassement = fields.Text(string=_("Motif Dépassement"), help="")
    solde_journal = fields.Float(string=_("solde probable apres operation"), compute="_compute_solde", store=True)

    user_id = fields.Many2one("res.users", string=_("Utilisateur"),tracking=True, default=lambda self: self.env.user)
    responsible_id = fields.Many2one("res.users", string=_("Responsable Caisse"), tracking=True,)
    journal_id = fields.Many2one("account.journal", string=_("Caisse"), default=_default_journal, tracking=True,
                                 help="")
    company_id = fields.Many2one("res.company", string=_("Société"), readonly=True,
                                 default=lambda self: self.env.user.company_id)


    
    @api.depends("purchase_order_id","amount","journal_id")
    def _compute_solde(self):
        for rec in self:
            rec.solde_journal = rec.journal_id.get_solde_caisse_value() - rec.amount # solde_journal - rec.amount


    
    @api.depends("name","purchase_order_id","amount","state")
    def _compute_amount(self):
        som = 0
        somme_paid_iv = 0
        for rec in self:

            list_pay_iv = []
            for iv in rec.invoice_ids:
                if iv.state not in ['cancel','draft']:
                    for pay in iv.payment_ids:
                        list_pay_iv.append(pay.id)
                        if pay.payment_type == 'outbound':
                            somme_paid_iv += pay.amount
                        else:
                            somme_paid_iv -= pay.amount


            if rec.purchase_order_id:
                payments = self.env['purchase.order.payment'].search([('purchase_order_id','=',rec.purchase_order_id.id)])
                for line in payments:
                    for pay in line.payment_ids:
                        if pay.id not in list_pay_iv:
                            som += line.amount

            rec.amount_avance = som + somme_paid_iv
            rec.amount_rest = rec.purchase_order_id.amount_total - som
            if rec.purchase_order_id:
                rec.amount_total = rec.purchase_order_id.amount_total
                if rec.state == "done":
                    rec.purchase_order_id.amount_avance = som
                    rec.purchase_order_id.amount_rest = max(rec.purchase_order_id.amount_total - som, 0)

    def set_purchase_amount(self):
        som = 0
        for rec in self:
            if rec.purchase_order_id:
                payments = self.env['purchase.order.payment'].search(
                    [('purchase_order_id', '=', rec.purchase_order_id.id)])
                for line in payments:
                    som += line.amount
            if rec.purchase_order_id:
                rec.purchase_order_id.amount_avance = som
                rec.purchase_order_id.amount_rest = max(rec.purchase_order_id.amount_total - som, 0)



    def set_compute_invoice(self):
        for rec in self:
            if rec.purchase_order_id:
                invoices = self.env['account.move'].search([('invoice_origin','=',rec.purchase_order_id.name)])
                # for iv in invoices:
                rec.write({'invoice_ids': [(6,0,invoices.ids)]})
            # rec.invoice_ids = False



    @api.onchange("user_id", "amount", "name")
    def onchange_user_id(self):
        res_users = self.env['res.users'].search([])
        responsible = False
        list_id = []
        for rs in res_users:
            if self.env.ref("sale_hotel.group_financial").id in rs.groups_id.ids or self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids:
                responsible = rs.id
                list_id.append(rs.id)
        if not self.responsible_id:
            self.responsible_id = responsible
        user_lines = None
        user_lines = self.env['res.users'].search([('id', 'in', list_id)])
        return {'domain': {'responsible_id': [('id', 'in', user_lines.ids)]}}


    @api.onchange("journal_id")
    def onchange_journal_id(self):
        for rec in self:
            responsible = False
            if rec.journal_id:
                for user in rec.journal_id.responsible_ids:
                    responsible = user.id
                    break
            rec.responsible_id = responsible


    
    @api.depends("purchase_order_id", "date", "journal_id", "amount")
    def _compute_name(self):
        for rec in self:
            rec.name = "New Partial Payment"
            if rec.purchase_order_id and rec.date:
                rec.name = "Paiement " + (rec.purchase_order_id.name or "") + " du " + rec.date.strftime('%d-%m-%Y')


    def set_draft(self):
        for rec in self:
            rec.state = 'draft'

    def set_done(self):
        for rec in self:
            rec.state = 'done'

    def set_cancel(self):
        for rec in self:
            if rec.payment_ids:
                for pay in rec.payment_ids:
                    pay.cancel_payment()
            rec.state = 'cancel'

    def sent_to_approve(self):
        for rec in self:

            if rec.journal_id and len(rec.journal_id.responsible_ids) != 0:
                if rec.responsible_id.id not in rec.journal_id.responsible_ids.ids:
                    raise ValidationError("Attention, le responsable de caisse indiqué n'est pas le bon, veuillez modifier ")

            rec.state = "to_approv"
            res_users = self.env['res.users'].search([])
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref(
                            "sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.purchase_payment_to_approve_template',
                #                             values={'purchase_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'purchase_name': (rec.purchase_order_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  Pour approbation !"))
            return {}

    def approved(self):
        for rec in self:

            if rec.journal_id and len(rec.journal_id.responsible_ids) != 0:
                if rec.responsible_id.id not in rec.journal_id.responsible_ids.ids:
                    raise ValidationError("Attention, le responsable de caisse indiqué n'est pas le bon, veuillez modifier ")

            rec.state = "approved"
            rec.set_compute_invoice()
            res_users = self.env['res.users'].search([])
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref(
                            "sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.purchase_payment_approved_template',
                #                             values={'caisse_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'purchase_name': (rec.purchase_order_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  !"))
            return {}

    def paid(self):
        for rec in self:
            if rec.responsible_id.id != self.env.user.id:
                raise ValidationError(
                    _("Attention, sauf le responsable de la caisse destination peut approuver l'approvisionnement !!! "))

            rec.state = "done"
            rec.set_compute_invoice()
            payment_method_line_id = False
            for met in rec.journal_id.inbound_payment_method_line_ids:
                payment_method_line_id = met.id
            payment = self.env['account.payment'].create({'payment_type': 'outbound',
                                                          'partner_type': 'supplier',
                                                          'amount': rec.amount,
                                                          'partner_id': rec.purchase_order_id.partner_id.id,
                                                          'journal_id': rec.journal_id.id,
                                                          'payment_method_line_id': payment_method_line_id,
                                                          'date': rec.date,
                                                          'payment_method_id': self.env.ref(
                                                              'account.account_payment_method_manual_in').id,
                                                          'ref': rec.name,

                                                          })
            payment.action_post()
            rec.write({'payment_ids':[(4, payment.id)]})
            rec._compute_amount()
            rec.set_purchase_amount()
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref(
                            "sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.purchase_payment_paid_template',
                #                             values={'caisse_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'purchase_name': (rec.purchase_order_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  !"))
            return {}

    def validation_direct(self):
        for rec in self:
            if self.env.ref("sale_hotel.group_dg").id not in self.env.user.groups_id.ids:
                raise ValidationError(
                    _("Désolé, vous n'êtes pas autorisé à faire des validations directes !!! "))

            rec.state = "done"
            rec.set_compute_invoice()
            payment_method_line_id = False
            for met in rec.journal_id.inbound_payment_method_line_ids:
                payment_method_line_id = met.id
            payment = self.env['account.payment'].create({'payment_type': 'outbound',
                                                          'partner_type': 'supplier',
                                                          'amount': rec.amount,
                                                          'partner_id': rec.purchase_order_id.partner_id.id,
                                                          'journal_id': rec.journal_id.id,
                                                          'date': rec.date,
                                                          'payment_method_line_id': payment_method_line_id,
                                                          'payment_method_id': self.env.ref(
                                                              'account.account_payment_method_manual_in').id,
                                                          'ref': rec.name,

                                                          })
            payment.action_post()
            rec.write({'payment_ids':[(4, payment.id)]})
            rec._compute_amount()
            rec.set_purchase_amount()
            try:
                partner_to_subscribe = set()
                for rs in res_users:
                    if self.env.ref("sale_hotel.group_dg").id in rs.groups_id.ids or self.env.ref(
                            "sale_hotel.group_financial").id in rs.groups_id.ids:
                        partner_to_subscribe.add(rs.partner_id.id)

                partner_to_subscribe.add(rec.user_id.partner_id.id)
                partner_to_subscribe.add(rec.responsible_id.partner_id.id)
                self.message_subscribe(partner_ids=list(partner_to_subscribe))

                # self.message_post_with_view('sale_hotel.purchase_payment_paid_template',
                #                             values={'caisse_approv_name': rec.name,
                #                                     'journal': (rec.journal_id.name or ""),
                #                                     'purchase_name': (rec.purchase_order_id.name or ""),
                #                                     'user': (rec.user_id.name or ""),
                #                                     'responsible': (rec.responsible_id.name or ""),
                #                                     'amount': (rec.amount),
                #                                     'date': rec.date.strftime('%d-%m-%Y')})

            except:
                _logger.warning(
                    _("Impossible d'envoyer la notification aux responsables  !"))
            return {}


