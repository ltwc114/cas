// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

// 常量定义：提取固定选项列表，减少硬编码
const REPORT_TYPES = ["Balance Sheet", "Profit and Loss Statement", "Cash Flow"];
const PERIODICITIES = ["Yearly", "Quarterly", "Monthly"];
const FILTER_BASES = ["Fiscal Year", "Date Range"];

frappe.query_reports["Financial Statements CN"] = {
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
                updateFilterVisibility(); // 调用辅助函数处理显示逻辑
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
        // 先应用默认格式化
        value = default_formatter(value, row, column, data);
        // 对分组行添加加粗样式
        if (data && data.is_group) {
            return `<span style="font-weight: bold;">${value}</span>`;
        }
        return value;
    },
    "onload": function() {
        // 为报表添加维度筛选器（参数10表示维度在过滤器中的插入位置）
        erpnext.utils.add_dimensions("Financial Statements CN", 10);
        // 初始化时执行一次过滤器显示逻辑
        updateFilterVisibility();
    }
};

/**
 * 根据"filter_based_on"的值更新过滤器的显示状态
 * - 当基于"Date Range"时，显示日期筛选器，隐藏会计年度筛选器
 * - 当基于"Fiscal Year"时，显示会计年度筛选器，隐藏日期筛选器
 */
function updateFilterVisibility() {
    const filterBasedOn = frappe.query_report.get_filter_value("filter_based_on");
    const isDateRange = filterBasedOn === "Date Range";
    
    frappe.query_report.toggle_filter_display("from_fiscal_year", isDateRange);
    frappe.query_report.toggle_filter_display("to_fiscal_year", isDateRange);
    frappe.query_report.toggle_filter_display("period_start_date", !isDateRange);
    frappe.query_report.toggle_filter_display("period_end_date", !isDateRange);
}