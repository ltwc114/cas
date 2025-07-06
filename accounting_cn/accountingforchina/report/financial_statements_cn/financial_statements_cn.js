frappe.query_reports["Financial Statements CN"] = {
    "filters": [
        {
            "fieldname": "company",
            "label": __("Company"),
            "fieldtype": "Link",
            "options": "Company",
            "reqd": 1,
            "default": frappe.defaults.get_user_default("Company")
        },
        {
            "fieldname": "report_type",
            "label": __("Report Type"),
            "fieldtype": "Select",
            "options": "Balance Sheet\nProfit and Loss\nCash Flow",
            "default": "Balance Sheet"
        },
        {
            "fieldname": "from_date",
            "label": __("From Date"),
            "fieldtype": "Date",
            "reqd": 1,
            "default": frappe.datetime.year_start()
        },
        {
            "fieldname": "to_date",
            "label": __("To Date"),
            "fieldtype": "Date",
            "reqd": 1,
            "default": frappe.datetime.get_today()
        },
        {
            "fieldname": "fiscal_year",
            "label": __("Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1,
            "default": frappe.defaults.get_user_default("fiscal_year")
        },
        {
            "fieldname": "compared",
            "label": __("Compared"),
            "fieldtype": "Select",
            "options": "None\nLast Year\nBudget",
            "default": "None"
        },
        {
            "fieldname": "phasing",
            "label": __("Phasing"),
            "fieldtype": "Check",
            "default": 0
        },
        {
            "fieldname": "under_group",
            "label": __("Under Group"),
            "fieldtype": "Check",
            "default": 0
        },
        {
            "fieldname": "horizontal",
            "label": __("Horizontal"),
            "fieldtype": "Check",
            "default": 0,
            "depends_on": "eval:doc.report_type == 'Balance Sheet'"
        }
    ],
    
    "formatter": function(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        
        if (column.fieldname == "account" && data && data.is_group) {
            value = "<b>" + value + "</b>";
        }
        
        if (column.fieldname == "percent_change" && data && data.percent_change) {
            var percent = parseFloat(data.percent_change);
            if (percent > 0) {
                value = "<span class='text-green'>" + value + "%</span>";
            } else if (percent < 0) {
                value = "<span class='text-red'>" + value + "%</span>";
            }
        }
        
        return value;
    },
    
    "onload": function(report) {
        // 添加按钮以导出为 Excel
        report.page.add_inner_button(__("Export to Excel"), function() {
            frappe.query_reports["Financial Statements CN"].export_to_excel(report);
        });
    },
    
    "export_to_excel": function(report) {
        // 导出报表为 Excel
        var args = {
            "doctype": "Report",
            "name": "Financial Statements CN",
            "filters": report.get_values()
        };
        
        frappe.call({
            method: "frappe.utils.print_format.download_pdf",
            args: args,
            callback: function(r) {
                if (!r.exc) {
                    window.open(frappe.urllib.get_full_url("/api/method/frappe.utils.print_format.download_pdf?" + 
                        $.param(args)));
                }
            }
        });
    }
};