frappe.pages['page2'].on_page_load = function(wrapper) {
    // 1. تنظيف الصفحة لمنع التداخل
    $(wrapper).empty();

    // 2. استخدام Try-Catch للحماية من الأخطاء
    try {
        var page = frappe.ui.make_app_page({
            parent: wrapper,
            title: 'لوحة التحكم - الزكاة',
            single_column: true
        });

        // 3. استدعاء دالة الرسم
        render_dashboard(page);
    } catch (e) {
        console.error("Dashboard Error:", e);
        $(wrapper).html('<div class="alert alert-danger">حدث خطأ. راجع الكونسول (Console).</div>');
    }
};

// function render_dashboard(page) {
//     // --- تصميم الصفحة (HTML) ---
//     let layout = `
//         <div class="dashboard-container" style="padding: 20px;">
//             <div class="row">
//                 <div class="col-xs-12 col-md-6">
//                     <div class="dashboard-card" style="background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); text-align: center; margin-bottom: 15px; border-top: 4px solid #D4AF37;">
//                         <h5 class="text-muted">سعر الذهب الحالي</h5>
//                         <h2 id="gold-price" style="color: #333; font-weight: bold; margin: 15px 0;">...</h2>
//                         <p id="last-updated" style="font-size: 12px; color: #999;">جاري التحميل...</p>
//                         <button class="btn btn-primary btn-sm" id="btn-update-price">تحديث السعر</button>
//                     </div>
//                 </div>

//                 <div class="col-xs-12 col-md-6">
//                     <div class="dashboard-card" style="background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); text-align: center; margin-bottom: 15px; border-top: 4px solid #28a745;">
//                         <h5 class="text-muted">إجمالي المدفوعات</h5>
//                         <h2 id="total-paid" style="color: #333; font-weight: bold; margin: 15px 0;">...</h2>
//                         <p style="font-size: 12px; color: #999;">ريال يمني</p>
//                     </div>
//                 </div>
//             </div>

//             <hr style="margin: 20px 0;">

//             <h3>أحدث عمليات الدفع</h3>
//             <div style="background: #fff; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); overflow: hidden;">
//                 <table class="table table-striped" style="margin-bottom: 0;">
//                     <thead style="background-color: #f8f9fa;">
//                         <tr>
//                             <th>رقم العملية</th>
//                             <th>المستخدم</th>
//                             <th>المبلغ</th>
//                             <th>التاريخ</th>
//                             <th>الإيصال</th>
//                         </tr>
//                     </thead>
//                     <tbody id="transactions-body">
//                         <tr><td colspan="5" class="text-center p-3">جاري تحميل البيانات...</td></tr>
//                     </tbody>
//                 </table>
//             </div>
//         </div>
//     `;

//     $(page.body).html(layout);

//     // --- المنطق (جلب البيانات) ---
//     fetch_dashboard_data();
    
//     // تفعيل زر التحديث
//     page.wrapper.find('#btn-update-price').off('click').on('click', function() {
//         show_update_price_dialog();
//     });
// }

// function fetch_dashboard_data() {
//     // 1. جلب سعر الذهب
//     frappe.call({
//         method: "zakatpro_app.api.price.price_source_latest",
//         args: { asset_type: "gold" },
//         callback: function(r) {
//             if(r.message && r.message.status === "success") {
//                 let price = parseFloat(r.message.data.price) || 0;
//                 let currency = r.message.data.currency || "YER";
//                 $('#gold-price').text(price.toLocaleString() + " " + currency);
//                 $('#last-updated').text("آخر تحديث: " + r.message.data.effective_date);
//             } else {
//                 $('#gold-price').text("غير محدد");
//             }
//         }
//     });

//     // 2. جلب العمليات
//     frappe.call({
//         method: "frappe.client.get_list",
//         args: {
//             doctype: "Zakat Record",
//             fields: ["order_number", "user", "amount", "creation", "name"], 
//             filters: { status: "Paid" },
//             order_by: "creation desc",
//             limit_page_length: 5
//         },
//         callback: function(r) {
//             if (r.message) {
//                 let html = "";
//                 let total = 0;
                
//                 if (r.message.length === 0) {
//                     html = '<tr><td colspan="5" class="text-center p-3">لا توجد مدفوعات مسجلة</td></tr>';
//                 } else {
//                     r.message.forEach(row => {
//                         total += row.amount;
//                         html += `
//                             <tr>
//                                 <td>${row.order_number}</td>
//                                 <td>${row.user}</td>
//                                 <td style="font-weight:bold; color: #28a745;">${row.amount.toLocaleString()}</td>
//                                 <td>${frappe.datetime.str_to_user(row.creation)}</td>
//                                 <td><a href="/app/zakat-record/${row.name}" class="btn btn-xs btn-default">عرض</a></td>
//                             </tr>
//                         `;
//                     });
//                 }
                
//                 $('#transactions-body').html(html);
//                 $('#total-paid').text(total.toLocaleString());
//             }
//         }
//     });
// }

// function show_update_price_dialog() {
//     let d = new frappe.ui.Dialog({
//         title: 'تحديث سعر الذهب',
//         fields: [
//             {
//                 label: 'السعر الجديد',
//                 fieldname: 'new_price',
//                 fieldtype: 'Currency',
//                 reqd: 1
//             }
//         ],
//         primary_action_label: 'حفظ وتحديث',
//         primary_action(values) {
//             frappe.call({
//                 method: "zakatpro_app.api.price.update_price",
//                 args: {
//                     asset_type: "gold",
//                     value: values.new_price,
//                     currency: "YER"
//                 },
//                 callback: function(r) {
//                     if (r.message && r.message.status === "success") {
//                         frappe.msgprint("✅ تم التحديث بنجاح");
//                         fetch_dashboard_data();
//                         d.hide();
//                     }
//                 }
//             });
//         }
//     });
//     d.show();
// }