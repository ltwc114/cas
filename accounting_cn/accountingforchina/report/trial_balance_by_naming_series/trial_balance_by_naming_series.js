// trial_balance_by_naming_series.js
// Copyright (c) 2015-2023, Frappe Technologies Pvt. Ltd. and Contributors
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
                ["group_by_company", "group_by_period", "group_by_type", "naming_series_pattern"].forEach(field => {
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
            hidden: true
        },
        {
            fieldname: "group_by_company",
            label: __("Group by Company"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
            hidden: true
        },
        {
            fieldname: "group_by_period",
            label: __("Group by Period"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
            hidden: true
        },
        {
            fieldname: "group_by_type",
            label: __("Group by Type"),
            fieldtype: "Check",
            default: 0,
            depends_on: "by_naming_series",
            hidden: true
        },
        {
            fieldname: "merge_debit_credit",
            label: __("Merge Debit/Credit"),
            fieldtype: "Check",
            default: 0,
        },
        {
            fieldname: "show_net_values",
            label: __("Show Net Values"),
            fieldtype: "Check",
            default: 0,
        },
        {
            fieldname: "show_zero_values",
            label: __("Show Zero Values"),
            fieldtype: "Check",
            default: 0,
        }
    ],
    
    onload: function(report) {
        // Initialize dependent filters
        ["naming_series_pattern", "group_by_company", "group_by_period", "group_by_type"].forEach(field => {
            frappe.query_report.toggle_filter_display(field, false);
        });
        
        // Ensure doctype is always passed
        report.get_query = function() {
            return {
                "doctype": "GL Entry",
                "filters": report.get_filters()
            };
        };
        
        // Add refresh button
        report.page.add_inner_button(__("Refresh"), function() {
            report.refresh();
        });
        
        // Fix URL if needed
        fix_report_url();
    },
    
    get_columns: function () {
        var filters = frappe.query_report.get_filters();
        var merge = filters.merge_debit_credit;
        var by_series = filters.by_naming_series;
        var group_by = [];
        
        if (by_series) {
            if (filters.group_by_company) group_by.push("company");
            if (filters.group_by_period) group_by.push("period");
            if (filters.group_by_type) group_by.push("type");
        }
        
        var columns = [
            {
                fieldname: "account",
                label: __("Account"),
                fieldtype: "Link",
                options: "Account",
                width: 300,
                tree: true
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
        
        // Add dynamic dimension columns
        if (by_series && group_by.length) {
            group_by.forEach(dim => {
                columns.push({
                    fieldname: dim + "_debit",
                    label: __(dim.charAt(0).toUpperCase() + dim.slice(1) + " Debit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
                columns.push({
                    fieldname: dim + "_credit",
                    label: __(dim.charAt(0).toUpperCase() + dim.slice(1) + " Credit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120
                });
            });
        }
        
        // Add debit/credit columns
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
        
        // Highlight negative values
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

// ================== CORE FIXES ================== //

// 1. Fix URL routing issues
function fix_report_url() {
    // Correct spelling mistake in path
    if (window.location.pathname.includes('trail_balance_by_naming_series')) {
        const corrected = window.location.pathname.replace(
            'trail_balance_by_naming_series', 
            'trial_balance_by_naming_series'
        );
        window.history.replaceState({}, '', corrected);
    }
    
    // Ensure doctype parameter exists
    if (window.location.pathname.includes('trial_balance_by_naming_series')) {
        const url = new URL(window.location);
        if (!url.searchParams.has('doctype')) {
            url.searchParams.set('doctype', 'GL Entry');
            window.history.replaceState({}, '', url);
        }
    }
}

// 2. Fix getdoctype() parameter issue
frappe.provide("frappe.desk.form.load");

// Save original method
const originalGetDocType = frappe.desk.form.load.getdoctype;

// Create safe wrapper
frappe.desk.form.load.getdoctype = function(doctype, ...args) {
    // Force default doctype if missing or incorrect
    if (!doctype || doctype === 'trail_balance_by_naming_series') {
        doctype = "GL Entry";
    }
    return originalGetDocType.call(this, doctype, ...args);
};

// 3. Add accounting dimensions support
erpnext.utils.add_dimensions("Trial Balance by Naming Series", 9);

// 4. Ensure proper initialization
$(document).on('ready', function() {
    fix_report_url();
});