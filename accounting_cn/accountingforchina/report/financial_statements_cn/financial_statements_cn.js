// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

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
            "fieldname": "report_type",
            "label": __("Report Type"),
            "fieldtype": "Select",
            "options": [
                "Balance Sheet",
                "Profit and Loss Statement",
                "Cash Flow"
            ],
            "default": "Balance Sheet",
            "reqd": 1,
            "on_change": function() {
                frappe.query_report.refresh();
            }
        },
        {
            "fieldname": "filter_based_on",
            "label": __("Filter Based On"),
            "fieldtype": "Select",
            "options": ["Fiscal Year", "Date Range"],
            "default": "Fiscal Year",
            "reqd": 1,
            "on_change": function() {
                let filter_based_on = frappe.query_report.get_filter_value("filter_based_on");
                frappe.query_report.toggle_filter_display("from_fiscal_year", filter_based_on === "Date Range");
                frappe.query_report.toggle_filter_display("to_fiscal_year", filter_based_on === "Date Range");
                frappe.query_report.toggle_filter_display("period_start_date", filter_based_on === "Fiscal Year");
                frappe.query_report.toggle_filter_display("period_end_date", filter_based_on === "Fiscal Year");
            }
        },
        {
            "fieldname": "from_fiscal_year",
            "label": __("From Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1
        },
        {
            "fieldname": "to_fiscal_year",
            "label": __("To Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1
        },
        {
            "fieldname": "period_start_date",
            "label": __("Period Start Date"),
            "fieldtype": "Date",
            "hidden": 1
        },
        {
            "fieldname": "period_end_date",
            "label": __("Period End Date"),
            "fieldtype": "Date",
            "hidden": 1
        },
        {
            "fieldname": "periodicity",
            "label": __("Periodicity"),
            "fieldtype": "Select",
            "options": ["Yearly", "Quarterly", "Monthly"],
            "default": "Yearly"
        },
        {
            "fieldname": "accumulated_values",
            "label": __("Accumulated Values"),
            "fieldtype": "Check",
            "default": 1
        },
        {
            "fieldname": "presentation_currency",
            "label": __("Presentation Currency"),
            "fieldtype": "Select",
            "options": erpnext.get_presentation_currency_list()
        }
    ],
    "formatter": function(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (data && data.is_group) {
            value = $(`<span>${value}</span>`).css("font-weight", "bold");
        }
        return value;
    },
    "onload": function() {
        erpnext.utils.add_dimensions("Financial Statements CN", 10);
    }
};
