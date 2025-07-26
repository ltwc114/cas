// Copyright (c) 2024 Shudou.CN
// License: MIT

frappe.query_reports["Trial Balance (Simple) CN"] = {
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
            "fieldname": "fiscal_year",
            "label": __("Fiscal Year"),
            "fieldtype": "Link",
            "options": "Fiscal Year",
            "reqd": 1,
            "default": frappe.defaults.get_user_default("fiscal_year")
        },
        {
            "fieldname": "periodicity",
            "label": __("Periodicity"),
            "fieldtype": "Check",
            "default": 1,
            "onchange": function() {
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
            "fieldname": "periodicity_type",
            "label": __("Period Type"),
            "fieldtype": "Select",
            "options": [
                "Monthly",
                "Quarterly",
                "Yearly"
            ],
            "default": "Monthly",
            "hidden": 0
        }
    ],

    "onload": function(report) {
        // 加载时的初始化逻辑
        report.page.add_inner_button(__("Export as Excel"), function() {
            report.export_report("Excel");
        });
    },

    "formatter": function(value, row, column, data, default_formatter) {
        // 自定义单元格格式化逻辑
        value = default_formatter(value, row, column, data);
        
        // 对货币类型字段添加千位分隔符样式
        if (column.fieldtype === "Currency") {
            value = $(value).addClass("text-right").html();
        }
        
        // 对总计行添加高亮样式
        if (data && data.account === __("Total")) {
            value = $(value).addClass("font-weight-bold").html();
        }
        
        return value;
    },

    "get_datatable_options": function() {
        // 配置数据表格显示选项
        return {
            checkboxColumn: false,
            responsive: true,
            columnWidths: {
                "account": 300,
                "posting_period": 120,
                "opening_debit": 120,
                "opening_credit": 120,
                "debit": 120,
                "credit": 120,
                "closing_debit": 120,
                "closing_credit": 120
            },
            sortable: true,
            footer: true
        };
    }
};