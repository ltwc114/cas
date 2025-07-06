# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, getdate, add_months, add_years, get_last_day
from erpnext.accounts.report.financial_statements import get_period_list
from typing import Dict, List, Optional, Any, Union

class FinancialStatementsCN:
    REPORT_TYPE_BALANCE_SHEET = "Balance Sheet"
    REPORT_TYPE_PROFIT_LOSS = "Profit and Loss"
    COMPARISON_TYPE_LAST_YEAR = "Last Year"
    COMPARISON_TYPE_BUDGET = "budget"
    def __init__(self, filters=None):
        if not frappe.has_permission("GL Entry"):
            frappe.throw(_("You do not have permission to view financial data"))
        self.filters = frappe._dict(filters or {})
        # 验证必要参数
        required_fields = ["company", "from_date", "to_date"]
        for field in required_fields:
            if not self.filters.get(field):
                frappe.throw(_(f"{field} is required for financial statements"))
        
        # 初始化其他属性
        self.columns = []
        self.data = []
        self.report_type = self.filters.get("report_type") or self.REPORT_TYPE_BALANCE_SHEET
        self.comparison_type = self.filters.get("comparison_type")
        self.phase_months = self.filters.get("phase_by_month") == "Yes"
        self.under_group = self.filters.get("show_by_group") == "Yes"
        self.horizontal = self.filters.get("layout") == "Horizontal"

    def _init_columns(self):
        self.columns = []
        self._add_base_columns()
        if self.comparison_type:
            self._add_comparison_columns()
        if self.phase_months:
            self._add_monthly_columns()
        if self.under_group:
            self._add_subsidiary_columns()

    def _add_base_columns(self):
        self.columns.extend([
            {
                "label": _("Account"),
                "fieldname": "account",
                "fieldtype": "Link",
                "options": "Account",
                "width": 300
            },
            {
                "label": _("Balance"),
                "fieldname": "balance",
                "fieldtype": "Currency",
                "options": "company_currency",
                "width": 150
            }
        ])

    def _add_comparison_columns(self):
        compare_label = _("Previous Year") if self.comparison_type == self.COMPARISON_TYPE_LAST_YEAR else _("Budget")
        self.columns.extend([
            {
                "label": compare_label,
                "fieldname": "compare_balance",
                "fieldtype": "Currency",
                "options": "company_currency",
                "width": 150
            },
            {
                "label": _("Change"),
                "fieldname": "change",
                "fieldtype": "Currency",
                "options": "company_currency",
                "width": 150
            },
            {
                "label": _("% Change"),
                "fieldname": "percent_change",
                "fieldtype": "Percent",
                "width": 100
            }
        ])

    def run(self):
        self.get_columns()
        self.get_data()
        return self.columns, self.data

    def get_columns(self):
        self.columns = [
            {
                "label": _("Account"),
                "fieldname": "account",
                "fieldtype": "Link",
                "options": "Account",
                "width": 300
            },
            {
                "label": _("Balance"),
                "fieldname": "balance",
                "fieldtype": "Currency",
                "options": "company_currency",
                "width": 150
            }
        ]

        # 添加对比列
        if self.comparison_type:
            compare_label = _("Previous Year") if self.comparison_type == "Last Year" else _("Budget")
            self.columns.extend([
                {
                    "label": compare_label,
                    "fieldname": "compare_balance",
                    "fieldtype": "Currency",
                    "options": "company_currency",
                    "width": 150
                },
                {
                    "label": _("Change"),
                    "fieldname": "change",
                    "fieldtype": "Currency",
                    "options": "company_currency",
                    "width": 150
                },
                {
                    "label": _("% Change"),
                    "fieldname": "percent_change",
                    "fieldtype": "Percent",
                    "width": 100
                }
            ])

        # 添加月度分解列
        if self.phase_months:
            to_date = getdate(self.filters.get("to_date") or getdate())
            for i in range(1, to_date.month + 1):
                month_name = _(getdate(f"{to_date.year}-{i}-01").strftime("%B"))
                self.columns.append({
                    "label": month_name,
                    "fieldname": f"month_{i}",
                    "fieldtype": "Currency",
                    "options": "company_currency",
                    "width": 100
                })

        # 添加子公司分解列
        if self.under_group:
            subsidiaries = self.get_subsidiaries()
            for company in subsidiaries:
                self.columns.append({
                    "label": company.name,
                    "fieldname": f"company_{company.name}",
                    "fieldtype": "Currency",
                    "options": "company_currency",
                    "width": 120
                })

    def get_data(self):
        # 获取基础数据
        company = self.filters.get("company")
        from_date = self.filters.get("from_date")
        to_date = self.filters.get("to_date")
        
        if not company or not from_date or not to_date:
            frappe.throw(_("Company, From Date and To Date are required"))
        
        # 获取账户列表
        accounts = self.get_accounts()
        
        # 获取余额数据
        gl_entries = self.get_gl_entries(company, from_date, to_date)
        
        # 预计算月度数据
        monthly_data = {}
        if self.phase_months:
            monthly_data = self.get_monthly_data(company, from_date, to_date)
        
        # 预计算子公司数据
        subsidiary_data = {}
        if self.under_group:
            subsidiaries = self.get_subsidiaries()
            for subsidiary in subsidiaries:
                subsidiary_data[subsidiary.name] = self.get_gl_entries(subsidiary.name, from_date, to_date)
        
        # 构建报表数据
        for account in accounts:
            account_data = {
                "account": account.name,
                "account_name": account.account_name,
                "parent_account": account.parent_account,
                "is_group": account.is_group,
                "balance": 0.0
            }
            
            # 计算账户余额
            for entry in gl_entries.get(account.name, []):
                account_data["balance"] += flt(entry.debit) - flt(entry.credit)
            
            # 添加对比数据
            if self.comparison_type:
                compare_balance = self.get_comparison_data(account.name, company, from_date, to_date)
                account_data["compare_balance"] = compare_balance
                account_data["change"] = account_data["balance"] - compare_balance
                
                if compare_balance:
                    account_data["percent_change"] = (account_data["change"] / compare_balance) * 100
            
            # 添加月度分解数据
            if self.phase_months and account.name in monthly_data:
                for i in range(1, 13):
                    if i <= getdate(to_date).month:
                        account_data[f"month_{i}"] = monthly_data[account.name].get(i, 0.0)
            
            # 添加子公司分解数据
            if self.under_group:
                for subsidiary in subsidiary_data:
                    balance = 0.0
                    for entry in subsidiary_data[subsidiary].get(account.name, []):
                        balance += flt(entry.debit) - flt(entry.credit)
                    account_data[f"company_{subsidiary}"] = balance
            
            self.data.append(account_data)
        
        # 计算合计行
        self.add_total_row()

    def get_accounts(self):
        # 获取账户树
        accounts = frappe.get_all("Account", 
            filters={"company": self.filters.get("company")},
            fields=["name", "account_name", "parent_account", "is_group", "report_type", "root_type"],
            order_by="lft"
        )
        
        # 根据报表类型过滤账户
        if self.report_type == "Balance Sheet":
            return [a for a in accounts if a.report_type == "Balance Sheet"]
        elif self.report_type == "Profit and Loss":
            return [a for a in accounts if a.report_type == "Profit and Loss"]
        else:
            return accounts

#    def get_gl_entries(self, company, from_date, to_date):
    def get_gl_entries(self, company: str, from_date: str, to_date: str) -> Dict[str, List[Dict]]:
        try:
        cache_key = (company, from_date, to_date)
        if not hasattr(self, '_gl_entry_cache'):
            self._gl_entry_cache = {}
        if cache_key not in self._gl_entry_cache:
            entries = frappe.get_list("GL Entry",
                filters={
                    "company": company,
                    "posting_date": ["between", [from_date, to_date]]
                },
                fields=["account", "debit", "credit", "posting_date"],
                as_list=False
            )
            self._gl_entry_cache[cache_key] = grouped_entries
        return self._gl_entry_cache[cache_key] 
        except Exception as e:
            frappe.log_error(f"Error fetching GL Entries: {str(e)}")
            frappe.throw(_("An error occurred while fetching financial data"))

        # 按账户分组
        grouped_entries = {}
        for entry in entries:
            if entry.account not in grouped_entries:
                grouped_entries[entry.account] = []
            grouped_entries[entry.account].append(entry)
        
        return grouped_entries

    def get_comparison_data(self, account, company, from_date, to_date):
        # 获取对比数据（去年或预算）
        if self.comparison_type == "Last Year":
            prev_from_date = add_years(from_date, -1)
            prev_to_date = add_years(to_date, -1)
            
            # 使用frappe.db.get_list替代直接SQL查询
            entries = frappe.get_list("GL Entry",
                filters={
                    "account": account,
                    "company": company,
                    "posting_date": ["between", [prev_from_date, prev_to_date]]
                },
                fields=["account", "debit", "credit"],
                as_list=False
            )
            
            balance = 0.0
            for entry in entries:
                balance += flt(entry.debit) - flt(entry.credit)
            return balance
        
        elif self.comparison_type == "budget":
            # 使用frappe.db.get_list替代直接SQL查询
            budget_data = frappe.get_list("Budget Detail",
                filters={
                    "parenttype": "Budget",
                    "account": account,
                    "fiscal_year": self.filters.get("fiscal_year"),
                    "company": company
                },
                fields=["budget_amount"],
                as_list=False
            )
            
            return sum([flt(item.budget_amount) for item in budget_data])
        
        return 0.0

    def get_monthly_data(self, company, from_date, to_date):
        # 获取整个期间的数据一次性
        entries = frappe.get_list("GL Entry",
            filters={
                "company": company,
                "posting_date": ["between", [from_date, to_date]]
            },
            fields=["account", "debit", "credit", "posting_date"],
            as_list=False
        )
        
        monthly_data = {}
        for entry in entries:
            month = getdate(entry.posting_date).month
            if entry.account not in monthly_data:
                monthly_data[entry.account] = {i: 0.0 for i in range(1, 13)}
            monthly_data[entry.account][month] += flt(entry.debit) - flt(entry.credit)
        
        return monthly_data

    def get_subsidiaries(self):
        # 获取子公司列表
        parent_company = self.filters.get("company")
        return frappe.get_all("Company", 
            filters={"parent_company": parent_company},
            fields=["name", "company_name"]
        )

    def add_total_row(self):
        """
        在报表末尾添加总计行，包含所有账户余额的总和。
        如果启用了对比、月度分解或子公司分解，也会计算相应的总计。
        """
        if not self.data:
            return
            
        total_row = {
            "account": _("Total"),
            "account_name": _("Total"),
            "is_group": 1,
            "balance": sum(flt(d.get("balance", 0)) for d in self.data)
        }
        
        if self.comparison_type:
            total_row["compare_balance"] = sum([flt(d.get("compare_balance", 0)) for d in self.data])
            total_row["change"] = total_row["balance"] - total_row["compare_balance"]
            
            if total_row["compare_balance"]:
                total_row["percent_change"] = (total_row["change"] / total_row["compare_balance"]) * 100
        
        if self.phase_months:
            for i in range(1, 13):
                total_row[f"month_{i}"] = sum([flt(d.get(f"month_{i}", 0)) for d in self.data])
        
        if self.under_group:
            subsidiaries = self.get_subsidiaries()
            for subsidiary in subsidiaries:
                total_row[f"company_{subsidiary.name}"] = sum([flt(d.get(f"company_{subsidiary.name}", 0)) for d in self.data])
        
        self.data.append(total_row)

def execute(filters=None):
    return FinancialStatementsCN(filters).run()