// frappe.ui.form.on('Zakat Type', {
//     refresh: function(frm) {
//         console.log("🚀 Zakat Type JS Loaded Successfully!");
//     },

//     asset_type: function(frm) {
//         console.log("⚡ Change Detected! Value:", frm.doc.asset_type);

//         if (!frm.doc.asset_type) return;

//         // 1. تعريف الإعدادات
//         const defaults = {
//             'gold': {
//                 mode: 'weight_based',
//                 unit: 'Gram',
//                 schema: [{"name": "weight", "label": "الوزن (جرام)", "type": "Float", "reqd": 1}]
//             },
//             'silver': {
//                 mode: 'weight_based',
//                 unit: 'Gram',
//                 schema: [{"name": "weight", "label": "الوزن (جرام)", "type": "Float", "reqd": 1}]
//             },
//             'honey': {
//                 mode: 'weight_based',
//                 unit: 'Kg',
//                 schema: [{"name": "weight", "label": "الوزن (كيلو)", "type": "Float", "reqd": 1}]
//             },
//             'crops': { 
//                 mode: 'weight_based',
//                 unit: 'Kg',
//                 schema: [{"name": "weight", "label": "الوزن (كيلو)", "type": "Float", "reqd": 1}]
//             },
//             'fitr': {
//                 mode: 'count_based',
//                 unit: 'Person',
//                 schema: [{"name": "count", "label": "عدد الأفراد", "type": "Int", "reqd": 1}]
//             },
//             'cash': {
//                 mode: 'fixed_rate',
//                 unit: 'Currency',
//                 schema: [{"name": "amount", "label": "المبلغ المالي", "type": "Float", "reqd": 1}]
//             },
//             'trade': {
//                 mode: 'fixed_rate',
//                 unit: 'Currency',
//                 schema: [{"name": "amount", "label": "قيمة البضاعة", "type": "Float", "reqd": 1}]
//             }
//         };

//         // 2. تطبيق الإعدادات
//         const settings = defaults[frm.doc.asset_type];

//         if (settings) {
//             console.log("✅ Settings Found. Applying...", settings);
            
//             frm.set_value('calculation_mode', settings.mode);
//             frm.set_value('unit', settings.unit);
//             frm.set_value('input_schema', JSON.stringify(settings.schema, null, 2));
            
//             frappe.show_alert({
//                 message: `✅ تم ضبط الإعدادات لـ ${frm.doc.asset_type}`,
//                 indicator: 'green'
//             });
//         } else {
//             console.log("⚠️ No settings defined for this type:", frm.doc.asset_type);
//             frappe.msgprint("⚠️ لم يتم العثور على إعدادات لهذا النوع في الكود.");
//         }
//     }
// });