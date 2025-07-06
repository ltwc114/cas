frappe.query_reports["Financial Statements CN"] = {
    "filters": [
        {
            "fieldname": "company",
            "label": __("Company"),
            "fieldtype": "Link",
            "options": "Company",
            "default": frappe.defaults.get_user_default("Company"),
            "reqd": 1
        },
        {
            "fieldname": "from_date",
            "label": __("From Date"),
            "fieldtype": "Date",
            "default": frappe.sys_defaults.year_start_date,
            "reqd": 1
        },
        {
            "fieldname": "to_date",
            "label": __("To Date"),
            "fieldtype": "Date",
            "default": frappe.datetime.get_today(),
            "reqd": 1
        },
        {
            "fieldname": "periodicity",
            "label": __("Periodicity"),
            "fieldtype": "Select",
            "options": ["Monthly", "Quarterly", "Yearly"],
            "default": "Monthly"
        },
        {
            "fieldname": "compared",
            "label": __("Compared"),
            "fieldtype": "Select",
            "options": ["", "Last Year", "budget"],
            "default": ""
        },
        {
            "fieldname": "phasing",
            "label": __("Phasing"),
            "fieldtype": "Select",
            "options": ["No", "Yes"],
            "default": "No"
        },
        {
            "fieldname": "under_group",
            "label": __("Under Group"),
            "fieldtype": "Select",
            "options": ["No", "Yes"],
            "default": "No"
        },
        {
            "fieldname": "horizontal",
            "label": __("Horizontal"),
            "fieldtype": "Select",
            "options": ["No", "Yes"],
            "default": "No",
            "hidden": true
        }
    ],
    
    onload: function(report) {
        // 如果是资产负债表，显示Horizontal选项
        if (report.report_name === "Balance Sheet CN") {
            report.page.fields_dict.horizontal.df.hidden = 0;
            report.page.refresh_field("horizontal");
        }
    },
    
    // 调整报表样式
    formatters: {
        "balance": function(value, row, column, data, default_formatter) {
            value = default_formatter(value, row, column, data);
            if (data && data.account_type === "Total" && value) {
                return "<b>" + value + "</b>";
            }
            return value;
        }
    }
};    