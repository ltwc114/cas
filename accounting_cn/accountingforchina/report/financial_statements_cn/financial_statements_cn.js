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
            "options": ["Balance Sheet", "Profit and Loss", "Cash Flow"],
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
            "options": ["None", "Last Year", "Budget"],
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

        if (column.fieldname === "account" && data && data.is_group) {
            value = `<b>${value}</b>`;
        }

        if (column.fieldname === "percent_change" && data && data.percent_change) {
            const percent = parseFloat(data.percent_change);
            const colorClass = percent > 0 ? "text-green" : "text-red";
            value = `<span class='${colorClass}'>${value}%</span>`;
        }

        return value;
    },

    "onload": function(report) {
        report.page.add_inner_button(__("Export to Excel"), () => {
            frappe.query_reports["Financial Statements CN"].export_to_excel(report);
        });
    },

    "export_to_excel": function(report) {
        const filters = report.get_values();
        if (!filters) {
            frappe.throw(__("无法获取报表过滤条件"));
            return;
        }

        const args = {
            "doctype": "Report",
            "name": "Financial Statements CN",
            "filters": filters
        };

        frappe.call({
            method: "frappe.utils.print_format.download_pdf",
            args: args,
            callback: function(r) {
                if (!r.exc) {
                    const url = `/api/method/frappe.utils.print_format.download_pdf?${$.param(args)}`;
                    window.open(frappe.urllib.get_full_url(url));
                } else {
                    frappe.msgprint(__("导出失败，请重试"));
                }
            }
        });
    }
};