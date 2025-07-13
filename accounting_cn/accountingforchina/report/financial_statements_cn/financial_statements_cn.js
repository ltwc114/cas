// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt
const REPORT_TYPES = ["Balance Sheet", "Profit and Loss Statement", "Cash Flow"];
const PERIODICITIES = ["Yearly", "Quarterly", "Monthly"];
const FILTER_BASES = ["Fiscal Year", "Date Range"];

frappe.query_reports["financial_statements_cn"] = {  // 报表名称与注册一致
    "filters": [
        {
            "fieldname": "company",
            "label": __("Company"),
            "fieldtype": "Link",
            "options": "Company",
            "default": frappe.defaults.get_user_default("Company"),
            "reqd": 1,
            "description": __("Select the company for which to generate the report")
        },
        {
            "fieldname": "report_type",
            "label": __("Report Type"),
            "fieldtype": "Select",
            "options": REPORT_TYPES,
            "default": "Balance Sheet",
            "reqd": 1,
            "on_change": function() {
                frappe.query_report.refresh();
            },
            "description": __("Choose the type of financial statement to generate")
        },
        {
            "fieldname": "filter_based_on",
            "label": __("Filter Based On"),
            "fieldtype": "Select",
            "options": FILTER_BASES,
            "default": "Fiscal Year",
            "reqd": 1,
            "on_change": function() {
                updateFilterVisibility();
            },
            "description": __("Filter data by fiscal year range or custom date range")
        },
        {
            "fieldname": "from_fiscal_year",
            "label": __("From Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1,
            "description": __("Start of the fiscal year range")
        },
        {
            "fieldname": "to_fiscal_year",
            "label": __("To Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1,
            "description": __("End of the fiscal year range")
        },
        {
            "fieldname": "period_start_date",
            "label": __("Period Start Date"),
            "fieldtype": "Date",
            "hidden": 1,
            "description": __("Start date for custom date range filter")
        },
        {
            "fieldname": "period_end_date",
            "label": __("Period End Date"),
            "fieldtype": "Date",
            "hidden": 1,
            "description": __("End date for custom date range filter")
        },
        {
            "fieldname": "periodicity",
            "label": __("Periodicity"),
            "fieldtype": "Select",
            "options": PERIODICITIES,
            "default": "Yearly",
            "description": __("Frequency of report periods (yearly/quarterly/monthly)")
        },
        {
            "fieldname": "accumulated_values",
            "label": __("Accumulated Values"),
            "fieldtype": "Check",
            "default": 1,
            "description": __("Check to show accumulated values across periods")
        },
        {
            "fieldname": "presentation_currency",
            "label": __("Presentation Currency"),
            "fieldtype": "Select",
            "options": erpnext.get_presentation_currency_list(),
            "description": __("Currency in which the report will be displayed")
        }
    ],
    "formatter": function(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (data && data.is_group) {
            return `<span style="font-weight: bold;">${value}</span>`;
        }
        return value;
    },
    "onload": function() {
        erpnext.utils.add_dimensions("financial_statements_cn", 10);  // 与报表名称一致
        updateFilterVisibility();
    }
};

function updateFilterVisibility() {
    const filterBasedOn = frappe.query_report.get_filter_value("filter_based_on");
    const isDateRange = filterBasedOn === "Date Range";
    
    frappe.query_report.toggle_filter_display("from_fiscal_year", isDateRange);
    frappe.query_report.toggle_filter_display("to_fiscal_year", isDateRange);
    frappe.query_report.toggle_filter_display("period_start_date", !isDateRange);
    frappe.query_report.toggle_filter_display("period_end_date", !isDateRange);
}