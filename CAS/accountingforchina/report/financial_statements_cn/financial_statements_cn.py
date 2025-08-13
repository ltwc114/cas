# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt
import math
import frappe
from frappe import _
from frappe.utils import get_currency, getdate, add_years
from erpnext.accounts.report.financial_statements import (
    get_period_list as original_get_period_list,
    get_data as original_get_data,
    accumulate_values_into_parents,
    filter_out_zero_value_rows
)

def get_period_list(*args, **kwargs):
    return original_get_period_list(*args, **kwargs)

def get_columns(periodicity, period_list, accumulated_values, company, report_type, is_cash_flow=False):
    columns = []
    columns.append({
        "fieldname": "account",
        "label": _("Account"),
        "fieldtype": "Link",
        "options": "Account",
        "width": 300
    })
    
    currency = get_currency(company)
    
    for period in period_list:
        # 当前期间列
        columns.append({
            "fieldname": period["key"],
            "label": period["label"],
            "fieldtype": "Currency",
            "options": currency,
            "width": 150
        })
        
        # 对比列定义
        if report_type == "Balance Sheet":
            # 资产负债表：去年年末（即去年同期的结束日期）
            prev_key = f"prev_year_end_{period['key']}"
            prev_label = _(f"Last Year End")
        else:
            # 利润表/现金流量表：去年同期累计（Year to Date，去年1月1日至去年同期结束日）
            # 计算去年同期的结束日期（当前期间结束日减1年）
            last_year_to_date = add_years(getdate(period["to_date"]), -1)
            # 格式化标签为“YYYY年累计”
            prev_label = _(f"Last YTD ({last_year_to_date.strftime('%Y')})")
            prev_key = f"last_ytd_{period['key']}"
        
        columns.append({
            "fieldname": prev_key,
            "label": prev_label,
            "fieldtype": "Currency",
            "options": currency,
            "width": 150
        })
    
    if accumulated_values:
        columns.append({
            "fieldname": "total",
            "label": _("Total"),
            "fieldtype": "Currency",
            "options": currency,
            "width": 150
        })
    
    return columns

def get_data(company, root_type, balance_must_be, period_list, report_type, **kwargs):
    """获取数据并处理集团公司累计逻辑"""
    data = original_get_data(
        company, root_type, balance_must_be, period_list,** kwargs
    )
    
    # 集团公司按父项累计值（复用原累计函数）
    company_doc = frappe.get_cached_doc("Company", company)
    if company_doc.is_group and kwargs.get("accumulated_values"):
        accounts_by_name = {d["account"]: d for d in data if "account" in d}
        accumulate_values_into_parents(data, accounts_by_name, period_list)
    
    return data

# 复用原函数
filter_out_zero_value_rows = filter_out_zero_value_rows
accumulate_values_into_parents = accumulate_values_into_parents
