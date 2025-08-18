#!/usr/bin/env python
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, getdate, add_months, add_days
import calendar  # 使用calendar模块计算月末日期
from erpnext.controllers.trends import get_period_date_ranges, get_period_month_ranges

def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = get_columns(filters)
    data = get_data(filters)
    return columns, data

def get_columns(filters):
    # 未勾选趋势时，使用原生试算平衡表格式
    if not filters.get("trends"):
        columns = [
            {"label": _("科目编码"), "fieldname": "account_code", "fieldtype": "Data", "width": 120},
            {"label": _("科目名称"), "fieldname": "account_name", "fieldtype": "Data", "width": 200},
            {"label": _("期初余额"), "fieldname": "opening_balance", "fieldtype": "Currency", "width": 120},
            {"label": _("本期借方"), "fieldname": "debit", "fieldtype": "Currency", "width": 120},
            {"label": _("本期贷方"), "fieldname": "credit", "fieldtype": "Currency", "width": 120},
            {"label": _("期末余额"), "fieldname": "closing_balance", "fieldtype": "Currency", "width": 120}
        ]
        
        # 处理多期间显示
        if filters.get("periodicity") and filters.get("periodicity") != "Yearly":
            period_list = get_period_list(filters)
            # 移除默认的本期借贷列
            columns = columns[:3]  # 保留科目编码、名称、期初余额
            # 添加各期间列
            for period in period_list:
                columns.append({
                    "label": period.get("label"),
                    "fieldname": period.get("fieldname"),
                    "fieldtype": "Currency",
                    "width": 120
                })
            # 添加期末余额列
            columns.append({"label": _("期末余额"), "fieldname": "closing_balance", "fieldtype": "Currency", "width": 120})
        
        return columns
    
    # 勾选趋势时，使用带方向列的月度格式
    else:
        columns = [
            {"label": _("方向"), "fieldname": "amount_type", "fieldtype": "Data", "width": 100},
            {"label": _("科目编码"), "fieldname": "account_code", "fieldtype": "Data", "width": 120},
            {"label": _("科目名称"), "fieldname": "account_name", "fieldtype": "Data", "width": 200}
        ]
        
        from_date = getdate(filters.get("from_date"))
        to_date = getdate(filters.get("to_date"))
        
        # 获取会计年度
        fiscal_year = get_fiscal_year_from_dates(from_date, to_date) or frappe.defaults.get_user_default("fiscal_year")
        
        # 获取月份范围
        month_ranges = get_period_month_ranges("Monthly", fiscal_year)
        filtered_months = []
        
        # 处理月份范围格式
        if month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 3:
            for range_name, start, end in month_ranges:
                start_date = getdate(start)
                end_date = getdate(end)
                if start_date >= from_date and end_date <= to_date:
                    filtered_months.append((range_name, start_date, end_date))
        elif month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 2:
            for i, (start, end) in enumerate(month_ranges):
                start_date = getdate(start)
                end_date = getdate(end)
                if start_date >= from_date and end_date <= to_date:
                    range_name = f"month_{i+1}"
                    filtered_months.append((range_name, start_date, end_date))
        else:
            filtered_months = generate_month_ranges(from_date, to_date)
        
        # 添加分月列
        for month in filtered_months:
            month_label = month[1].strftime('%Y-%m')
            range_name = month[0]
            columns.append({
                "label": _(month_label), 
                "fieldname": f"amount_{range_name}", 
                "fieldtype": "Currency", 
                "width": 120
            })
        
        return columns

def get_data(filters):
    # 未勾选趋势时，使用原生试算平衡表数据
    if not filters.get("trends"):
        return get_trial_balance_data(filters)
    
    # 勾选趋势时，使用带方向列的月度数据
    else:
        data = []
        account = filters.get("account")
        company = filters.get("company")
        from_date = filters.get("from_date")
        to_date = filters.get("to_date")
        
        if not company:
            return data
        
        # 获取科目列表（支持树形结构）
        accounts = get_accounts_for_report(filters)
        
        for acc in accounts:
            account_type = acc.get("account_type")
            is_asset = account_type in ["Asset", "资产"]
            balances = get_account_balances(acc.get("name"), company, from_date, to_date)
            
            # 根据科目类型决定借贷顺序
            if is_asset:
                data.extend(create_account_rows(acc, "本期借方", balances["debit"], filters))
                data.extend(create_account_rows(acc, "本期贷方", balances["credit"], filters))
            else:
                data.extend(create_account_rows(acc, "本期贷方", balances["credit"], filters))
                data.extend(create_account_rows(acc, "本期借方", balances["debit"], filters))
        
        return data

def get_trial_balance_data(filters):
    """获取原生试算平衡表格式数据，支持树形结构"""
    data = []
    company = filters.get("company")
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    
    if not company:
        return data
    
    # 获取科目列表（树形结构）
    accounts = get_accounts_for_report(filters)
    # 添加缩进以显示层级关系
    accounts = add_indent_to_accounts(accounts)
    
    # 处理多期间数据
    period_list = get_period_list(filters) if filters.get("periodicity") != "Yearly" else []
    
    for acc in accounts:
        # 获取期初余额
        opening_balance = get_opening_balance(acc.get("name"), company, from_date)
        
        # 基础行数据
        row = {
            "account_code": acc.get("account_number"),
            "account_name": acc.get("account_name"),
            "opening_balance": flt(opening_balance),
            "parent_account": acc.get("parent_account"),
            "indent": acc.get("indent")
        }
        
        # 处理多期间数据
        if period_list:
            total_debit = 0
            total_credit = 0
            for period in period_list:
                period_balances = get_account_balances(
                    acc.get("name"), 
                    company, 
                    period.get("start_date"), 
                    period.get("end_date")
                )
                # 根据科目类型计算期间余额
                if acc.get("account_type") in ["Asset", "资产", "Expense", "费用"]:
                    row[period.get("fieldname")] = flt(period_balances["debit"] - period_balances["credit"])
                else:
                    row[period.get("fieldname")] = flt(period_balances["credit"] - period_balances["debit"])
                
                total_debit += period_balances["debit"]
                total_credit += period_balances["credit"]
            
            # 计算期末余额
            if acc.get("account_type") in ["Asset", "资产", "Expense", "费用"]:
                row["closing_balance"] = flt(opening_balance + total_debit - total_credit)
            else:
                row["closing_balance"] = flt(opening_balance + total_credit - total_debit)
        
        # 年度数据
        else:
            period_balances = get_account_balances(acc.get("name"), company, from_date, to_date)
            row["debit"] = flt(period_balances["debit"])
            row["credit"] = flt(period_balances["credit"])
            
            # 计算期末余额
            if acc.get("account_type") in ["Asset", "资产", "Expense", "费用"]:
                row["closing_balance"] = flt(opening_balance + period_balances["debit"] - period_balances["credit"])
            else:
                row["closing_balance"] = flt(opening_balance + period_balances["credit"] - period_balances["debit"])
        
        data.append(row)
    
    # 添加合计行
    data = add_total_row(data, filters, period_list)
    
    return data

def get_accounts_for_report(filters):
    """获取用于报表的科目列表，支持树形结构"""
    company = filters.get("company")
    account = filters.get("account")
    
    # 构建查询条件
    conditions = {
        "company": company,
        "is_group": 0  # 排除组科目
    }
    
    # 如果指定了科目，只获取该科目及其子科目
    if account:
        # 获取指定科目的lft和rgt用于查询子科目
        acc_details = frappe.db.get_value(
            "Account", 
            account, 
            ["lft", "rgt"], 
            as_dict=True
        )
        if acc_details:
            return frappe.db.get_all(
                "Account",
                filters={
                    "company": company,
                    "lft": [">=", acc_details.lft],
                    "rgt": ["<=", acc_details.rgt]
                },
                fields=["name", "account_number", "account_name", "parent_account", "account_type", "lft", "rgt"],
                order_by="lft asc"
            )
    
    # 未指定科目，获取所有科目
    return frappe.db.get_all(
        "Account",
        filters=conditions,
        fields=["name", "account_number", "account_name", "parent_account", "account_type", "lft", "rgt"],
        order_by="lft asc"
    )

def add_indent_to_accounts(accounts):
    """为科目添加缩进，展示树形结构"""
    if not accounts:
        return []
    
    # 构建科目字典，便于查找
    account_dict = {acc["name"]: acc for acc in accounts}
    
    # 计算每个科目的缩进级别
    for acc in accounts:
        indent = 0
        current_parent = acc.get("parent_account")
        
        while current_parent and current_parent in account_dict:
            indent += 1
            current_parent = account_dict[current_parent].get("parent_account")
        
        acc["indent"] = indent
    
    return accounts

def get_period_list(filters):
    """生成期间列表，替代从trial_balance导入的get_period_list"""
    period_list = []
    fiscal_year = filters.get("fiscal_year")
    periodicity = filters.get("periodicity") or "Monthly"
    
    if not fiscal_year:
        return period_list
    
    # 获取会计年度的起止日期
    fy_details = frappe.db.get_value(
        "Fiscal Year", 
        fiscal_year, 
        ["year_start_date", "year_end_date"], 
        as_dict=True
    )
    
    if not fy_details:
        return period_list
    
    start_date = getdate(fy_details.year_start_date)
    end_date = getdate(fy_details.year_end_date)
    
    # 根据周期类型生成期间
    if periodicity == "Monthly":
        current_date = start_date
        while current_date <= end_date:
            # 使用calendar模块计算当月最后一天（替代last_day函数）
            last_day_of_month = calendar.monthrange(current_date.year, current_date.month)[1]
            period_end = current_date.replace(day=last_day_of_month)
            
            if period_end > end_date:
                period_end = end_date
            
            period_label = current_date.strftime("%b %Y")
            period_fieldname = f"period_{current_date.strftime('%Y%m')}"
            
            period_list.append({
                "label": period_label,
                "fieldname": period_fieldname,
                "start_date": current_date,
                "end_date": period_end
            })
            
            current_date = add_months(current_date, 1)
    
    elif periodicity == "Quarterly":
        current_quarter = 1
        current_date = start_date
        while current_date <= end_date:
            # 计算季度结束日期（3个月后）
            period_end = add_months(current_date, 3)
            # 使用calendar模块计算当月最后一天
            last_day_of_month = calendar.monthrange(period_end.year, period_end.month)[1]
            period_end = period_end.replace(day=last_day_of_month)
            
            # 调整为季度最后一天
            period_end = add_days(period_end, -1)
            if period_end > end_date:
                period_end = end_date
            
            period_label = f"Q{current_quarter} {current_date.year}"
            period_fieldname = f"q{current_quarter}_{current_date.year}"
            
            period_list.append({
                "label": period_label,
                "fieldname": period_fieldname,
                "start_date": current_date,
                "end_date": period_end
            })
            
            current_date = add_months(current_date, 3)
            current_quarter += 1
    
    elif periodicity == "Half-Yearly":
        current_half = 1
        current_date = start_date
        while current_date <= end_date:
            # 计算半年度结束日期（6个月后）
            period_end = add_months(current_date, 6)
            # 使用calendar模块计算当月最后一天
            last_day_of_month = calendar.monthrange(period_end.year, period_end.month)[1]
            period_end = period_end.replace(day=last_day_of_month)
            
            # 调整为半年度最后一天
            period_end = add_days(period_end, -1)
            if period_end > end_date:
                period_end = end_date
            
            period_label = f"H{current_half} {current_date.year}"
            period_fieldname = f"h{current_half}_{current_date.year}"
            
            period_list.append({
                "label": period_label,
                "fieldname": period_fieldname,
                "start_date": current_date,
                "end_date": period_end
            })
            
            current_date = add_months(current_date, 6)
            current_half += 1
    
    elif periodicity == "Yearly":
        period_list.append({
            "label": fiscal_year,
            "fieldname": f"year_{fiscal_year}",
            "start_date": start_date,
            "end_date": end_date
        })
    
    return period_list

def create_account_rows(account, amount_type, amount, filters):
    """为趋势视图创建借贷方向行"""
    row = {
        "amount_type": amount_type,
        "account_code": account.get("account_number"),
        "account_name": account.get("account_name"),
        "parent_account": account.get("parent_account"),
        "indent": account.get("indent")
    }
    
    # 添加分月数据
    monthly_data = get_monthly_trends_data(account.get("name"), filters)
    for range_name, values in monthly_data.items():
        if amount_type == "本期借方":
            row[f"amount_{range_name}"] = flt(values.get("debit", 0))
        else:
            row[f"amount_{range_name}"] = flt(values.get("credit", 0))
    
    return [row]

def get_opening_balance(account, company, as_on_date):
    """获取指定日期之前的期初余额"""
    result = frappe.db.get_all(
        "GL Entry",
        filters={
            "account": account,
            "company": company,
            "posting_date": ["<", as_on_date]
        },
        fields=["SUM(debit) as total_debit", "SUM(credit) as total_credit"]
    )
    
    if result and result[0].total_debit is not None:
        return flt(result[0].total_debit) - flt(result[0].total_credit)
    return 0

def get_account_balances(account, company, from_date, to_date):
    """获取指定期间的借贷方发生额"""
    gl_data = frappe.db.get_all(
        "GL Entry",
        filters={
            "account": account,
            "company": company,
            "posting_date": ["between", (from_date, to_date)]
        },
        fields=["SUM(debit) as total_debit", "SUM(credit) as total_credit"]
    )
    
    if gl_data and gl_data[0].total_debit is not None:
        return {
            "debit": flt(gl_data[0].total_debit),
            "credit": flt(gl_data[0].total_credit)
        }
    return {"debit": 0, "credit": 0}

def get_monthly_trends_data(account, filters):
    """获取分月的趋势数据"""
    from_date = getdate(filters.get("from_date"))
    to_date = getdate(filters.get("to_date"))
    company = filters.get("company")
    
    # 获取会计年度
    fiscal_year = get_fiscal_year_from_dates(from_date, to_date) or frappe.defaults.get_user_default("fiscal_year")
    
    # 获取月份范围并处理格式
    month_ranges = get_period_month_ranges("Monthly", fiscal_year)
    filtered_ranges = {}
    
    if month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 3:
        for range_name, start, end in month_ranges:
            start_date = getdate(start)
            end_date = getdate(end)
            if start_date >= from_date and end_date <= to_date:
                filtered_ranges[range_name] = (start_date, end_date)
    elif month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 2:
        for i, (start, end) in enumerate(month_ranges):
            start_date = getdate(start)
            end_date = getdate(end)
            if start_date >= from_date and end_date <= to_date:
                range_name = f"month_{i+1}"
                filtered_ranges[range_name] = (start_date, end_date)
    else:
        generated_months = generate_month_ranges(from_date, to_date)
        for range_name, start_date, end_date in generated_months:
            filtered_ranges[range_name] = (start_date, end_date)
    
    monthly_data = {}
    for range_name, (start_date, end_date) in filtered_ranges.items():
        gl_entries = frappe.db.get_all(
            "GL Entry",
            filters={
                "account": account,
                "company": company,
                "posting_date": ["between", (start_date, end_date)]
            },
            fields=["SUM(debit) as debit", "SUM(credit) as credit"]
        )
        
        monthly_data[range_name] = {
            "debit": flt(gl_entries[0].debit) if (gl_entries and gl_entries[0].debit) else 0,
            "credit": flt(gl_entries[0].credit) if (gl_entries and gl_entries[0].credit) else 0
        }
    
    return monthly_data

def get_fiscal_year_from_dates(from_date, to_date):
    """根据日期范围推断会计年度"""
    fiscal_year = frappe.db.get_value(
        "Fiscal Year",
        filters={
            "year_start_date": ["<=", from_date],
            "year_end_date": [">=", to_date]
        },
        fieldname="name"
    )
    
    if not fiscal_year:
        fiscal_year = frappe.db.get_value(
            "Fiscal Year",
            filters={
                "year_start_date": ["<=", from_date],
                "year_end_date": [">=", from_date]
            },
            fieldname="name"
        )
    
    return fiscal_year

def generate_month_ranges(from_date, to_date):
    """手动生成从from_date到to_date的月份范围，不依赖last_day"""
    import calendar
    from dateutil.relativedelta import relativedelta
    
    month_ranges = []
    current_date = from_date.replace(day=1)
    
    while current_date <= to_date:
        # 使用calendar模块计算当月最后一天
        last_day_of_month = calendar.monthrange(current_date.year, current_date.month)[1]
        end_date = current_date.replace(day=last_day_of_month)
        
        if end_date > to_date:
            end_date = to_date
        
        range_name = f"{current_date.year}_{current_date.month}"
        month_ranges.append((range_name, current_date, end_date))
        
        current_date += relativedelta(months=1)
    
    return month_ranges

def add_total_row(data, filters, period_list):
    """为试算平衡表添加合计行"""
    if not data:
        return data
    
    total_row = {
        "account_code": _("总计"),
        "account_name": "",
        "opening_balance": 0,
        "debit": 0,
        "credit": 0,
        "closing_balance": 0,
        "indent": 0
    }
    
    # 累加数据
    for row in data:
        total_row["opening_balance"] += flt(row.get("opening_balance", 0))
        total_row["debit"] += flt(row.get("debit", 0))
        total_row["credit"] += flt(row.get("credit", 0))
        total_row["closing_balance"] += flt(row.get("closing_balance", 0))
        
        # 累加多期间数据
        if period_list:
            for period in period_list:
                total_row[period.get("fieldname")] = flt(total_row.get(period.get("fieldname"), 0)) + flt(row.get(period.get("fieldname"), 0))
    
    # 格式化合计值
    for key in total_row:
        if key not in ["account_code", "account_name", "indent"]:
            total_row[key] = flt(total_row[key], 2)
    
    data.append(total_row)
    return data
