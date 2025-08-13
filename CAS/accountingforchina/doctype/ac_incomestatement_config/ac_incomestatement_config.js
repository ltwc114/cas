frappe.ui.form.on('AC_IncomeStatement_Config', {
    refresh: function(frm) {
        // 添加导入示例数据按钮
        if (!frm.doc.items || frm.doc.items.length === 0) {
            frm.add_custom_button('配置报税格式', function() {
                frm.call('import_example_data');
            });
        }
    }
});