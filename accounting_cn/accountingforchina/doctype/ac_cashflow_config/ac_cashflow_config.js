
frappe.ui.form.on("AC_CashFlow_Config", {
	refresh(frm) {
        frm.set_query("acct", "items", function (doc, cdt, cdn) {            
            return {
                "filters": {
                    "company": ["=",frm.doc.company]
                }
            };
        });
        
	},
});
