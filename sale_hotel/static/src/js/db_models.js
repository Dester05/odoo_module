/** @odoo-module */
import { PosDB } from "@point_of_sale/app/store/db";
import { patch } from "@web/core/utils/patch";

patch(PosDB.prototype, {
   _partner_search_string(partner) {
       let str = super._partner_search_string(...arguments);
       // Add your custom field to the search string
        if (partner.folio) { // Assuming 'x_custom_field' is your custom field
            str += '|' + partner.folio;
        }

        if (partner.room) { // Assuming 'x_custom_field' is your custom field
            str += '|' + partner.room;
        }
        if (partner.barcode) {
            str += "|" + partner.barcode;
        }
        if (partner.address) {
            str += "|" + partner.address;
        }
        if (partner.phone) {
            str += "|" + partner.phone.split(" ").join("");
        }
        if (partner.mobile) {
            str += "|" + partner.mobile.split(" ").join("");
        }
        if (partner.email) {
            str += "|" + partner.email;
        }
        if (partner.vat) {
            str += "|" + partner.vat;
        }
        if (partner.parent_name) {
            str += "|" + partner.parent_name;
        }
        str = "" + partner.id + ":" + str.replace(":", "").replace(/\n/g, " ") + "\n";

        return str;
   },
});
