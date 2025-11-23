# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import *


class GroupCategoryVisibly(models.Model):
    """

    """

    _name = "group.category.visibly"
    _description = "Group visibly"

    name = fields.Char(string=_("Nom Catégory group"), required=True, help="")
    group_doc_ids = fields.Many2many("res.groups", string=_("Liste Groupe"))
    company_id = fields.Many2one("res.company", string=_("Société"), default=lambda self: self.env.user.company_id)
    module_category_id = fields.Many2one("ir.module.category", required=True, string=_("Application"),
                                         help="Indique la catégory de sécurité du module concerné")


class ChangePasswordUser(models.TransientModel):
    """ """
    _inherit = "change.password.user"

    def change_password_button(self):
        if self.user_id.id == self.env.ref("base.user_root").id:
            if self.env.ref("base.group_system").id not in self.env.user.groups_id.ids:
                raise UserError(_("Désolé, vous ne pouvez pas modifier le mot de passe de ce compte utilisateur !!!"))

        res = super(ChangePasswordUser, self).change_password_button()
        return res


class ResUsers(models.Model):
    """
    Res user inherit for check right
    """

    _inherit = "res.users"
    _name = "res.users"

    # def write(self, vals):
    #     if 'groups_id' in vals:
    #         if self.id == self.env.ref("base.user_root").id:
    #             if self.env.ref("base.group_system").id not in self.env.user.groups_id.ids:
    #                 raise ValidationError(
    #                     _("Désolé, vous ne pouvez pas modifier le group de ce compte utilisateur !!!"))
    #     res = super(ResUsers, self).write(vals)
    #
    #     return res

    groups_list = fields.Char(string=_("GroupList"), compute="compute_group_users")  #

    def compute_group_users(self):
        liste_of_grp = []
        resultat = []
        ir_modul_cat = []
        list_groups = []
        # recuperation de tous les groupes de visibilité crées jusqu'ici
        group_visiblys = self.env['group.category.visibly'].search([])
        # recuperation des categories groupe module liées
        for g_visibly in group_visiblys:
            ir_modul_cat.append(g_visibly.module_category_id.id)

        # recuperation des categories groupe module liées
        for g_visibly in group_visiblys:
            for g in g_visibly.group_doc_ids:
                if g.id in self.groups_id.ids:
                    list_groups.append(g.id)

        # recherche des groupes visibilité utilisateur connecté qui correspondant a ces groups de visibilités
        gpe = self.env['res.groups'].search([('id', 'in', list_groups)],
                                            order='id asc')  # ('category_id', 'in', ir_modul_cat),

        if len(gpe) != 0:
            for d in gpe:
                liste_of_grp.append(d.id)
            liste_of_grp.sort()
            longueur = len(liste_of_grp)
            cpt = 1
            while cpt <= longueur:
                res = self.combinaison_chaine_all(liste_of_grp, cpt)
                for r in res:
                    if r not in resultat:
                        resultat.append(r)
                cpt = cpt + 1
        if len(resultat) == 0:
            resultat = [[]]
        return resultat

    # fonction qui prend une liste d'element (chiffre ou caractere) et une longueur de sous chaine,
    # retourne une liste de sous chaine formé a partir de ses elements
    def combinaison_chaine(self, liste, lgueur):
        nb = len(liste)
        result = []
        if nb >= lgueur:
            i = 0
            while i <= nb:
                chn = ""
                s_list = liste[i:(i + lgueur)]
                for l in s_list:
                    chn = chn + str(l)
                if (len(chn) != 0):
                    result.append(chn)
                i = i + 1
        return result

    def copie_list(self, liste_of_elmt):
        res = []
        for l in liste_of_elmt:
            res.append(l)
        return res

    # fonction qui prend une liste d'element (chiffre ou caractere) et une longueur de sous chaine
    #  et se sert de la fonction plus haut pour retourner un univers plus grand de sous chaine
    def combinaison_chaine_all(self, liste, lgueur):
        nb = len(liste)
        result = []
        i = 1
        while i <= nb:
            l_work = self.copie_list(liste)
            while len(l_work) != 0:
                res = self.combinaison_chaine(l_work, lgueur)
                for r in res:
                    if r not in result:
                        result.append(r)
                if len(l_work) == i:
                    break
                l_work.remove(l_work[i])
            i = i + 1
        return result

    def set_group_user(self):
        for rec in self:
            rec.sudo().write({'groups_id': [(5, 0)]})
            # user = self.env['res.users'].search([('id','=',199),('active','in',[True,False])])

            groups = self.env['res.groups'].search([])
            for g in groups:
                if rec.id in g.users.ids:
                    g.write({'users': [(3, rec.id)]})

            rec.sudo().write({'groups_id': [(6, 0, [1])]})
            # if user:
            #     for u in user:
            #         for g in u.groups_id.ids:

            # rec.sudo().write({'groups_id': [(4, 1)]})
            # rec.sudo().write({'groups_id': [(4, 8)]})
            # rec.sudo().write({'groups_id': [(4, 9)]})
            rec._check_one_user_type()
            rec._compute_share()
            rec._compute_accesses_count()



