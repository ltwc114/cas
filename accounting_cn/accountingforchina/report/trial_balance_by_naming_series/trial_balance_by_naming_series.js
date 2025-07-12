// trial_balance_by_naming_series.js
// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

frappe.query_reports["Trial Balance by Naming Series"] = {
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
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today()),
            reqd: 1,
            on_change: function (query_report) {
                var fiscal_year = query_report.get_values().fiscal_year;
                if (!fiscal_year) return;
                frappe.model.with_doc("Fiscal Year", fiscal_year, function () {
                    var fy = frappe.model.get_doc("Fiscal Year", fiscal_year);
                    frappe.query_report.set_filter_value({
                        from_date: fy.year_start_date,
                        to_date: fy.year_end_date,
                    });
                });
            },
        },
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[1],
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[2],
        },
        {
            fieldname: "by_naming_series",
            label: __("Show by Naming Series"),
            fieldtype: "Check",
            default: 0,
            on_change: function (query_report) {
                var show = query_report.get_filter_value("by_naming_series");
                ["group_by_company", "group_by_period", "group_by_type"].forEach(field => {
                    frappe.query_report.toggle_filter_display(field, show);
                });
                query_report.refresh();
            },
        },
        {
            fieldname: "naming_series_pattern",
            label: __("Naming Series Pattern"),
            fieldtype: "Data",
            default: ".{company}.-type-.YYMM",
            description: __("Use {company}, {type}, {period} as placeholders"),
            depends_on: "by_naming_series",
        },
        {
            fieldname: "group_by_company",
            label: __("Group by Company"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
        },
        {
            fieldname: "group_by_period",
            label: __("Group by Period"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
        },
        {
            fieldname: "group_by_type",
            label: __("Group by Type"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
        },
        {
            fieldname: "merge_debit_credit",
            label: __("Merge Debit/Credit"),
            fieldtype: "Check",
            default: 0,
        },
    ],
    
    onload: function(report) {
        // Hide dependent filters initially
        ["naming_series_pattern", "group_by_company", "group_by_period", "group_by_type"].forEach(field => {
            frappe.query_report.toggle_filter_display(field, false);
        });
        
        // Ensure doctype parameter is passed
        report.get_query = function() {
            return {
                "doctype": "GL Entry",
                "filters": report.get_filters()
            };
        };
        
        report.page.add_inner_button(__("Refresh"), function() {
            report.refresh();
        });
    },
    
    get_columns: function () {
        var filters = frappe.query_report.get_filters();
        var merge = filters.merge_debit_credit;
        var by_series = filters.by_naming_series;
        var group_by_company = filters.group_by_company;
        var group_by_period = filters.group_by_period;
        var group_by_type = filters.group_by_type;
        
        var columns = [
            {
                fieldname: "account",
                label: __("Account"),
                fieldtype: "Link",
                options: "Account",
                width: 300
            },
            {
                fieldname: "account_name",
                label: __("Account Name"),
                fieldtype: "Data",
                width: 200
            },
            {
                fieldname: "currency",
                label: __("Currency"),
                fieldtype: "Link",
                options: "Currency",
                hidden: 1
            },
            {
                fieldname: "opening",
                label: __("Opening"),
                fieldtype: "Currency",
                options: "currency",
                width: 120
            }
        ];
        
        // Add dimension columns if grouping is enabled
        if (by_series) {
            if (group_by_company) {
                columns.push({
                    fieldname: "company_debit",
                    label: __("Company Debit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
                columns.push({
                    fieldname: "company_credit",
                    label: __("Company Credit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
            }
            
            if (group_by_period) {
                columns.push({
                    fieldname: "period_debit",
                    label: __("Period Debit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
                columns.push({
                    fieldname: "period_credit",
                    label: __("Period Credit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
            }
            
            if (group_by_type) {
                columns.push({
                    fieldname: "type_debit",
                    label: __("Type Debit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
                columns.push({
                    fieldname: "type_credit",
                    label: __("Type Credit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
            }
        }
        
        // Add debit/credit columns based on merge setting
        if (merge) {
            columns.push({
                fieldname: "debit_credit",
                label: __("Debit/Credit"),
                fieldtype: "Currency",
                options: "currency",
                width: 120
            });
        } else {
            columns.push({
                fieldname: "debit",
                label: __("Debit"),
                fieldtype: "Currency",
                options: "currency",
                width: 120
            });
            columns.push({
                fieldname: "credit",
                label: __("Credit"),
                fieldtype: "Currency",
                options: "currency",
                width: 120
            });
        }
        
        // Add closing column
        columns.push({
            fieldname: "closing",
            label: __("Closing"),
            fieldtype: "Currency",
            options: "currency",
            width: 120
        });
        
        return columns;
    },
    
    formatter: function (value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data, default_formatter);
        
        // Highlight negative values in red
        if (column.fieldname === "debit_credit" && flt(value) < 0) {
            value = `<span style="color: red;">${value}</span>`;
        }
        
        return value;
    },
    
    tree: true,
    name_field: "account",
    parent_field: "parent_account",
    initial_depth: 3
};

// Add accounting dimensions support
erpnext.utils.add_dimensions("Trial Balance by Naming Series", 9);

// Ensure doctype parameter is always included in requests
frappe.provide("frappe.desk.form.load");
const originalGetDocType = frappe.desk.form.load.getdoctype;

frappe.desk.form.load.getdoctype = function(doctype, ...args) {
    if (!doctype) {
        doctype = "GL Entry";
    }
    return originalGetDocType.call(this, doctype, ...args);
};

// Handle page load to ensure doctype parameter
$(document).on("page:load", function() {
    if (window.location.pathname.includes("query-report/trial_balance_by_naming_series")) {
        const url = new URL(window.location.href);
        if (!url.searchParams.get("doctype")) {
            url.searchParams.set("doctype", "GL Entry");
            window.history.replaceState({}, "", url);
        }
    }
});