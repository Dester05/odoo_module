
odoo.define('sale_hotel.sale_hotel', function (require) {
    "use strict";

    var models = require('point_of_sale.models');
    var screens = require('point_of_sale.screens');
    var core = require('web.core');
    var QWeb = core.qweb;

    models.load_fields('res.partner',['folio','room']);
    models.load_fields('pos.order',['agence_id','agence_name']);

//    models.load_models({
//    model: 'pos.order', # your model
//    fields: ['agence_id','agence_name'], // fields that will be used from your model
//    domain: [], // domain filter
//    loaded: function(self,agence_order){
//    // a function that will be executed on loading
//    self.agence_order = agence_order;},});


});

