// Copyright (c) 2024 Shudou.CN
// License: MIT

frappe.query_reports["Trial Balance Simple CN"] = {
    filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
        {
            fieldname: "fiscal_year",
            label: __("Fiscal Year"),
            fieldtype: "Link",
            options: "Fiscal Year",
            reqd: 1,
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today()),
        },
        {
            fieldname: "periodicity",
            label: __("Periodicity"),
            fieldtype: "Check",
            default: 1,
            onchange: function() {
                const periodicity = frappe.query_report_filters_by_name.periodicity.get_value();
                const periodicity_type = frappe.query_report_filters_by_name.periodicity_type;
                
                if (periodicity) {
                    periodicity_type.df.hidden = 0;
                    periodicity_type.refresh();
                } else {
                    periodicity_type.df.hidden = 1;
                    periodicity_type.refresh();
                }
            }
        },
        {
            fieldname: "periodicity_type",
            label: __("Period Type"),
            fieldtype: "Select",
            options: [
                "Monthly",
                "Quarterly",
                "Yearly"
            ],
            default: "Monthly",
            hidden: 0
        }
    ],

    onload: function(report) {
        // 加载时的初始化逻辑
        report.page.add_inner_button(__("Export as Excel"), function() {
            report.export_report("Excel");
        });
    },

};