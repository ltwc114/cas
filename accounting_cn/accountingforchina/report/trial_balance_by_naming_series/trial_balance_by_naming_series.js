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
        // 按命名系列筛选及二级选项
        {
            fieldname: "by_naming_series",
            label: __("Show Debit/Credit by Naming Series"),
            fieldtype: "Check",
            default: 0,
            on_change: function (query_report) {
                var show = query_report.get_filter_value("by_naming_series");
                // 显示/隐藏二级分组选项
                ["group_by_company", "group_by_period", "group_by_type", "naming_series_pattern"].forEach(field => {
                    frappe.query_report.toggle_filter_display(field, show);
                });
                query_report.refresh();
            },
        },
        {
            fieldname: "naming_series_pattern",
            label: __("Naming Series Pattern (e.g., .{company}.-type-.YYMM)"),
            fieldtype: "Data",
            default: ".{company}.-type-.YYMM",
            hidden: true,
            description: __("Enter the naming series pattern with placeholders for grouping"),
        },
        // 二级分组选项（默认隐藏）
        {
            fieldname: "group_by_company",
            label: __("Group by Company"),
            fieldtype: "Check",
            default: 0,
            hidden: true,
        },
        {
            fieldname: "group_by_period",
            label: __("Group by Period (YYMM)"),
            fieldtype: "Check",
            default: 0,
            hidden: true,
        },
        {
            fieldname: "group_by_type",
            label: __("Group by Type"),
            fieldtype: "Check",
            default: 0,
            hidden: true,
        },
        // 借贷方合并显示
        {
            fieldname: "merge_debit_credit",
            label: __("Debit/Credit in one column"),
            fieldtype: "Check",
            default: 0,
            on_change: function (query_report) {
                query_report.refresh();
            },
        },
    ],
    onload: function(report) {
        // 确保传递 doctype 参数：在报表加载时初始化查询条件
        report.get_query = function() {
            return {
                "doctype": "GL Entry",  // 明确指定核心Doctype为会计分录
                "filters": report.get_filters()
            };
        };

        // 刷新按钮逻辑（可选，确保点击时携带doctype）
        report.page.add_inner_button(__("Refresh"), function() {
            report.refresh();  // 触发报表刷新时，会自动调用get_query()获取参数
        });
    },
    get_columns: function () {
        var filters = frappe.query_report.get_filters();
        var merge = filters.find(f => f.fieldname === "merge_debit_credit")?.value || 0;
        var by_series = filters.find(f => f.fieldname === "by_naming_series")?.value || 0;
        var group_by_company = filters.find(f => f.fieldname === "group_by_company")?.value || 0;
        var group_by_period = filters.find(f => f.fieldname === "group_by_period")?.value || 0;
        var group_by_type = filters.find(f => f.fieldname === "group_by_type")?.value || 0;

        // 基础列：账户 + 期初
        var columns = [
            {
                fieldname: "account",
                label: __("Account"),
                fieldtype: "Link",
                options: "Account",
                width: 300,
            },
            {
                fieldname: "opening",
                label: __("Opening"),
                fieldtype: "Currency",
                options: "currency",
                width: 150,
            }
        ];

        // 动态添加分组列（按选中的分组条件）
        if (by_series) {
            // 按公司分组列
            if (group_by_company) {
                columns.push({
                    fieldname: "debit_credit_company",
                    label: __("Debit/Credit by Company"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 180,
                });
            }
            // 按期间分组列
            if (group_by_period) {
                columns.push({
                    fieldname: "debit_credit_period",
                    label: __("Debit/Credit by Period"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 180,
                });
            }
            // 按类型分组列
            if (group_by_type) {
                columns.push({
                    fieldname: "debit_credit_type",
                    label: __("Debit/Credit by Type"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 180,
                });
            }
        }

        // 中间列：合并模式单列或分借贷列
        if (merge) {
            columns.push({
                fieldname: "debit_credit",
                label: __("Debit/Credit"),
                fieldtype: "Currency",
                options: "currency",
                width: 150,
            });
        } else {
            columns.push(
                {
                    fieldname: "debit",
                    label: __("Debit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120,
                },
                {
                    fieldname: "credit",
                    label: __("Credit"),
                    fieldtype: "Currency",
                    options: "currency",
                    width: 120,
                }
            );
        }

        // 期末列
        columns.push({
            fieldname: "closing",
            label: __("Closing"),
            fieldtype: "Currency",
            options: "currency",
            width: 150,
        });

        return columns;
    },
    formatter: function (value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data, default_formatter);
        if (["debit_credit", "debit_credit_company", "debit_credit_period", "debit_credit_type"].includes(column.fieldname)) {
            if (flt(value) < 0) {
                value = `<span style="color: #ff0000;">${value}</span>`;
            }
        }
        return value;
    },
    tree: true,
    name_field: "account",
    parent_field: "parent_account",
    initial_depth: 3,
};

erpnext.utils.add_dimensions("Trial Balance by Naming Series", 9);

// 重写 Frappe 的 getdoctype 调用逻辑，强制传递 doctype
frappe.provide("frappe.desk.form.load");
const originalGetDocType = frappe.desk.form.load.getdoctype;

frappe.desk.form.load.getdoctype = function(doctype, ...args) {
    // 若未传递 doctype，强制使用 GL Entry
    if (!doctype) {
        doctype = "GL Entry";
    }
    return originalGetDocType.call(this, doctype, ...args);
};

// 同时处理 URL 参数，确保 GET 请求携带 doctype
$(document).on("page:load", function() {
    if (window.location.pathname.includes("query-report/trail_balance_by_naming_series")) {
        // 检查当前 URL 是否包含 doctype 参数，若没有则添加
        const url = new URL(window.location.href);
        if (!url.searchParams.get("doctype")) {
            url.searchParams.set("doctype", "GL Entry");
            window.history.replaceState({}, "", url);
        }
    }
});