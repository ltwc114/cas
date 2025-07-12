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
    ],
    
    onload: function(report) {
        // 初始隐藏依赖筛选器
        ["naming_series_pattern", "group_by_company", "group_by_period", "group_by_type"].forEach(field => {
            frappe.query_report.toggle_filter_display(field, false);
        });
        
        // 确保报表查询有 doctype 参数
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
        
        // 添加维度列（如果启用了分组）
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
        
        // 基于合并设置添加借贷列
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
        
        // 添加期末列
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
        
        // 红色高亮负值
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

// 添加会计维度支持
erpnext.utils.add_dimensions("Trial Balance by Naming Series", 9);

// 修复 getdoctype 方法缺少 doctype 参数的问题
frappe.provide("frappe.desk.form.load");
const originalGetDocType = frappe.desk.form.load.getdoctype;

frappe.desk.form.load.getdoctype = function(doctype, ...args) {
    // 如果没有提供 doctype，使用默认值
    if (!doctype) {
        doctype = "GL Entry";
    }
    return originalGetDocType.call(this, doctype, ...args);
};

// 确保页面加载时传递 doctype 参数
$(document).on("page:load", function() {
    if (window.location.pathname.includes("query-report/trial_balance_by_naming_series")) {
        const url = new URL(window.location.href);
        if (!url.searchParams.get("doctype")) {
            url.searchParams.set("doctype", "GL Entry");
            window.history.replaceState({}, "", url);
        }
    }
});