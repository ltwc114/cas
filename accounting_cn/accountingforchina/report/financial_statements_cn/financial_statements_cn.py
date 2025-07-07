# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt
import copy
import math
import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, add_months, cint, cstr, flt, formatdate, get_first_day, getdate
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
    get_accounting_dimensions,
    get_dimension_with_children,
)
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
from erpnext.accounts.utils import get_fiscal_year
from erpnext.accounts.report.balance_sheet.balance_sheet import get_period_list as bs_get_period_list
from erpnext.accounts.report.profit_and_loss_statement.profit_and_loss_statement import get_period_list as pl_get_period_list
from erpnext.accounts.report.cash_flow.cash_flow import get_period_list as cf_get_period_list
from erpnext.accounts.report.consolidated_financial_statement.consolidated_financial_statement import get_period_list as cfs_get_period_list

def get_period_list(*args, **kwargs):
    if kwargs.get('report_type') == 'Balance Sheet':
        return bs_get_period_list(*args, **kwargs)
    elif kwargs.get('report_type') == 'Profit and Loss Statement':
        return pl_get_period_list(*args, **kwargs)
    elif kwargs.get('report_type') == 'Cash Flow':
        return cf_get_period_list(*args, **kwargs)
    else:
        return cfs_get_period_list(*args, **kwargs)

def get_columns(periodicity, period_list, accumulated_values, company, is_cash_flow=False):
    columns = []
    columns.append({
        "fieldname": "account",
        "label": _("Account"),
        "fieldtype": "Link",
        "options": "Account",
        "width": 300
    })
    
    for period in period_list:
        columns.append({
            "fieldname": period["key"],
            "label": period["label"],
            "fieldtype": "Currency",
            "options": get_currency(company),
            "width": 150
        })
        
        # 添加对比列
        if periodicity == "Yearly":
            prev_key = f"prev_{period['key']}"
            prev_label = _(f"Last Year End")
        elif periodicity == "Quarterly":
            prev_key = f"prev_q_{period['key']}"
            prev_label = _(f"Last Year Same Quarter")
        else:
            prev_key = f"prev_m_{period['key']}"
            prev_label = _(f"Last Year Same Month")
        
        columns.append({
            "fieldname": prev_key,
            "label": prev_label,
            "fieldtype": "Currency",
            "options": get_currency(company),
            "width": 150
        })
    
    if accumulated_values:
        columns.append({
            "fieldname": "total",
            "label": _("Total"),
            "fieldtype": "Currency",
            "options": get_currency(company),
            "width": 150
        })
    
    return columns

def get_data(*args, **kwargs):
    from erpnext.accounts.report.financial_statements import get_data as original_get_data
    data = original_get_data(*args, **kwargs)
    
    # 处理集团公司数据累计
    company = kwargs.get('company')
    company_doc = frappe.get_doc("Company", company)
    if company_doc.is_group and kwargs.get('accumulated_values'):
        from erpnext.accounts.report.financial_statements import accumulate_values_into_parents
        accounts = kwargs.get('accounts') or []
        accounts_by_name = {d['name']: d for d in accounts}
        accumulate_values_into_parents(accounts, accounts_by_name, kwargs.get('period_list', []))
    
    return data

def filter_out_zero_value_rows(*args, **kwargs):
    from erpnext.accounts.report.financial_statements import filter_out_zero_value_rows
    return filter_out_zero_value_rows(*args, **kwargs)

def accumulate_values_into_parents(*args, **kwargs):
    from erpnext.accounts.report.financial_statements import accumulate_values_into_parents
    return accumulate_values_into_parents(*args, **kwargs)
