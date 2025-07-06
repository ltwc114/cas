# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, getdate, add_months, add_years, get_last_day
from erpnext.accounts.report.financial_statements import get_period_list
from typing import Dict, List, Optional, Any, Tuple

class FinancialStatementsCN:
    """企业财务报表生成器（支持多版本对比）"""
    
    REPORT_TYPES = {
        "balance_sheet": "Balance Sheet",
        "profit_loss": "Profit and Loss"
    }
    COMPARISON_TYPES = {
        "last_year": "Previous Year",
        "budget": "Budget"
    }
    
    def __init__(self, filters: dict = None):
        self.validate_permissions()
        self.filters = self.normalize_filters(filters)
        self.init_properties()
        
    def validate_permissions(self):
        """验证用户权限"""
        if not frappe.has_permission("GL Entry", "read"):
            frappe.throw(_("You do not have permission to view financial data"))
            
    def normalize_filters(self, filters: dict) -> dict:
        """标准化过滤参数"""
        defaults = {
            "report_type": self.REPORT_TYPES.get("balance_sheet"),
            "comparison_type": None,
            "phase_by_month": False,
            "show_by_group": False,
            "layout": "vertical"
        }
        return {**defaults, **(filters or {})}
    
    def init_properties(self):
        """初始化属性"""
        self.columns = []
        self.data = []
        self.report_type = self.filters["report_type"]
        self.comparison_type = self.filters.get("comparison_type")
        self.phase_months = self.filters["phase_by_month"]
        self.group_by_subsidiary = self.filters["show_by_group"]
        self.horizontal_layout = self.filters["layout"] == "horizontal"
        
    def run(self) -> Tuple[List[dict], List[dict]]:
        """执行报表生成"""
        self.prepare_columns()
        self.fetch_data()
        self.calculate_totals()
        return self.columns, self.data
    
    def prepare_columns(self):
        """准备报表列"""
        self.columns = self.get_base_columns()
        
        if self.comparison_type:
            self.add_comparison_columns()
            
        if self.phase_months:
            self.add_monthly_columns()
            
        if self.group_by_subsidiary:
            self.add_subsidiary_columns()
            
    def get_base_columns(self) -> List[dict]:
        """获取基础列"""
        return [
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
    
    def add_comparison_columns(self):
        """添加对比列"""
        compare_label = self.COMPARISON_TYPES.get(self.comparison_type, "")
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
    
    def fetch_data(self):
        """获取财务报表数据"""
        self.accounts = self.get_filtered_accounts()
        self.gl_entries = self.get_gl_entries()
        self.monthly_data = self.get_monthly_gl_entries() if self.phase_months else {}
        self.subsidiary_data = self.get_subsidiary_gl_entries() if self.group_by_subsidiary else {}
        
        for account in self.accounts:
            self.process_account(account)
            
    def get_filtered_accounts(self) -> List[dict]:
        """获取过滤后的科目"""
        return frappe.get_all(
            "Account",
            filters={
                "company": self.filters["company"],
                "report_type": self.report_type
            },
            fields=["name", "account_name", "parent_account", "is_group", "root_type"],
            order_by="lft"
        )
    
    def get_gl_entries(self) -> dict:
        """获取总账分录"""
        cache_key = (self.filters["company"], self.filters["from_date"], self.filters["to_date"])
        if not hasattr(self, "_gl_cache"):
            self._gl_cache = {}
            
        if cache_key not in self._gl_cache:
            self._gl_cache[cache_key] = frappe.get_all(
                "GL Entry",
                filters={
                    "company": self.filters["company"],
                    "posting_date": ["between", [self.filters["from_date"], self.filters["to_date"]]]
                },
                fields=["account", "debit", "credit"],
                as_dict=True
            )
            
        return self._gl_cache[cache_key]
    
    def process_account(self, account: dict):
        """处理单个科目数据"""
        account_data = {
            "account": account.name,
            "account_name": account.account_name,
            "parent_account": account.parent_account,
            "is_group": account.is_group,
            "balance": self.calculate_balance(account.name),
            "compare_balance": self.get_comparison_balance(account.name),
            "change": self.calculate_change(account.name),
            "percent_change": self.calculate_percent_change(account.name)
        }
        
        if self.phase_months:
            account_data.update(self.get_monthly_balances(account.name))
            
        if self.group_by_subsidiary:
            account_data.update(self.get_subsidiary_balances(account.name))
            
        self.data.append(account_data)
        
    def calculate_balance(self, account: str) -> float:
        """计算科目余额"""
        return sum(flt(entry.debit) - flt(entry.credit) for entry in self.gl_entries.get(account, []))
    
    def get_comparison_balance(self, account: str) -> float:
        """获取对比期余额"""
        if self.comparison_type == "last_year":
            date_range = self.get_last_year_date_range()
        elif self.comparison_type == "budget":
            date_range = None
            budget_amount = self.get_budget_amount(account)
            
        if date_range:
            return self.calculate_balance_for_period(account, date_range)
        elif budget_amount is not None:
            return budget_amount
        return 0.0
    
    def get_last_year_date_range(self) -> Tuple[str, str]:
        """获取去年日期范围"""
        from_date = add_years(self.filters["from_date"], -1)
        to_date = add_years(self.filters["to_date"], -1)
        return from_date, to_date
    
    def calculate_balance_for_period(self, account: str, date_range: Tuple[str, str]) -> float:
        """计算指定期间的科目余额"""
        entries = frappe.get_all(
            "GL Entry",
            filters={
                "account": account,
                "company": self.filters["company"],
                "posting_date": ["between", date_range]
            },
            fields=["debit", "credit"],
            as_dict=True
        )
        return sum(flt(entry.debit) - flt(entry.credit) for entry in entries)
    
    def get_budget_amount(self, account: str) -> Optional[float]:
        """获取预算金额"""
        budget = frappe.get_value(
            "Budget Detail",
            {
                "account": account,
                "fiscal_year": self.filters["fiscal_year"],
                "company": self.filters["company"]
            },
            "budget_amount"
        )
        return flt(budget) if budget else None
    
    def calculate_change(self, account: str) -> float:
        """计算变动金额"""
        compare = self.data[-1].get("compare_balance")  # 假设最后一个为对比数据
        return self.data[-1]["balance"] - compare if compare else 0.0
    
    def calculate_percent_change(self, account: str) -> float:
        """计算变动百分比"""
        compare = self.data[-1].get("compare_balance")
        return (self.data[-1]["balance"] / compare - 1) * 100 if compare else 0.0
    
    def get_monthly_balances(self, account: str) -> dict:
        """获取月度余额"""
        return {
            f"month_{i}": sum(
                flt(entry.debit) - flt(entry.credit)
                for entry in self.monthly_data.get(account, [])
                if getdate(entry.posting_date).month == i
            ) for i in range(1, 13)
        }
    
    def get_subsidiary_balances(self, account: str) -> dict:
        """获取子公司余额"""
        return {
            f"company_{subsidiary}": sum(
                flt(entry.debit) - flt(entry.credit)
                for entry in self.subsidiary_data.get(subsidiary, [])
                if entry.account == account
            ) for subsidiary in self.subsidiary_data
        }
    
    def calculate_totals(self):
        """计算总计行"""
        total_row = self.create_total_row(_("Total"))
        self.data.append(total_row)
        
        if self.comparison_type:
            compare_total = self.create_total_row(_("Comparison Total"))
            self.data.append(compare_total)
            
        if self.group_by_subsidiary:
            group_total = self.create_total_row(_("Group Total"))
            self.data.append(group_total)
            
    def create_total_row(self, label: str) -> dict:
        """创建总计行"""
        total = {
            "account": label,
            "account_name": label,
            "is_group": 1,
            "balance": sum(flt(d["balance"]) for d in self.data),
            "compare_balance": sum(flt(d["compare_balance"]) for d in self.data),
            "change": sum(flt(d["change"]) for d in self.data),
            "percent_change": sum(flt(d["percent_change"]) for d in self.data)
        }
        return total

def execute(filters: dict = None) -> Tuple[List[dict], List[dict]]:
    """执行入口"""
    return FinancialStatementsCN(filters).run()