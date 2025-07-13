# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt
import frappe
from frappe import _
from frappe.utils import get_currency, getdate, add_years
from erpnext.accounts.report.financial_statements import (
    get_period_list as original_get_period_list,
    get_data as original_get_data,
    accumulate_values_into_parents,
    filter_out_zero_value_rows
)

# 复用原函数，避免冗余包装
get_period_list = original_get_period_list


def get_columns(periodicity, period_list, accumulated_values, company, report_type, is_cash_flow=False):
    """
    生成财务报表的列定义，包含当前期间、对比期间及累计值列。
    
    参数:
        periodicity (str): 周期类型（如"Yearly"、"Quarterly"）
        period_list (list): 期间列表，每个元素为包含"key"、"label"、"to_date"的字典
        accumulated_values (bool): 是否显示累计值列
        company (str): 公司名称
        report_type (str): 报表类型（"Balance Sheet"、"Profit and Loss Statement"等）
        is_cash_flow (bool): 是否为现金流量表（预留参数）
    
    返回:
        list: 列配置列表，每个元素为包含列属性的字典
    """
    columns = []
    # 统一列宽配置，便于后续调整
    COLUMN_WIDTHS = {
        "account": 300,
        "period": 150,
        "total": 150
    }

    # 辅助函数：生成对比列的key和label
    def _get_prev_column_info(period):
        if report_type == "Balance Sheet":
            return (f"prev_year_end_{period['key']}", _("Last Year End"))
        else:
            last_year_to_date = add_years(getdate(period["to_date"]), -1)
            return (f"last_ytd_{period['key']}", _(f"Last YTD ({last_year_to_date.strftime('%Y')})"))

    # 添加账户列
    columns.append({
        "fieldname": "account",
        "label": _("Account"),
        "fieldtype": "Link",
        "options": "Account",
        "width": COLUMN_WIDTHS["account"]
    })

    currency = get_currency(company)
    for period in period_list:
        # 添加当前期间列
        columns.append({
            "fieldname": period["key"],
            "label": period["label"],
            "fieldtype": "Currency",
            "options": currency,
            "width": COLUMN_WIDTHS["period"]
        })

        # 添加对比期间列
        prev_key, prev_label = _get_prev_column_info(period)
        columns.append({
            "fieldname": prev_key,
            "label": prev_label,
            "fieldtype": "Currency",
            "options": currency,
            "width": COLUMN_WIDTHS["period"]
        })

    # 添加累计值列（若启用）
    if accumulated_values:
        columns.append({
            "fieldname": "total",
            "label": _("Total"),
            "fieldtype": "Currency",
            "options": currency,
            "width": COLUMN_WIDTHS["total"]
        })

    return columns


def get_data(company, root_type, balance_must_be, period_list, report_type, **kwargs):
    """
    获取财务报表数据并处理集团公司累计逻辑
    
    参数:
        company (str): 公司名称
        root_type (str): 账户根类型（如"Asset"、"Liability"等）
        balance_must_be (str): 余额方向约束（如"Debit"、"Credit"）
        period_list (list): 期间列表
        report_type (str): 报表类型
       ** kwargs: 额外参数（如accumulated_values）
    
    返回:
        list: 处理后的报表数据
    """
    # 获取原始数据
    data = original_get_data(
        company, root_type, balance_must_be, period_list, **kwargs
    )

    # 处理集团公司累计逻辑
    try:
        company_doc = frappe.get_cached_doc("Company", company)
    except frappe.DoesNotExistError:
        frappe.throw(_(f"Company '{company}' does not exist"))
    except Exception as e:
        frappe.throw(_(f"Failed to load company data: {str(e)}"))

    # 仅当公司为集团且需要累计值时执行累计逻辑
    if company_doc.is_group and kwargs.get("accumulated_values", False):
        accounts_by_name = {d["account"]: d for d in data if "account" in d}
        accumulate_values_into_parents(data, accounts_by_name, period_list)

    return data


# 复用原函数
filter_out_zero_value_rows = filter_out_zero_value_rows
accumulate_values_into_parents = accumulate_values_into_parents