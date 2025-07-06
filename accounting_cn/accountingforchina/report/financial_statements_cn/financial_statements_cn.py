# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, getdate, formatdate, add_months, add_days, get_last_day
from erpnext.accounts.report.financial_statements import FinancialStatementGenerator, get_period_list, get_columns
from erpnext.accounts.doctype.account.account import get_account_currency

class FinancialStatementCNGenerator(FinancialStatementGenerator):
    def __init__(self, filters=None):
        super(FinancialStatementCNGenerator, self).__init__(filters)
        self.phase_months = []
        self.under_group_companies = []
        self.horizontal_mode = self.filters.get("horizontal") == "Yes"

    def run(self):
        # 处理新增的过滤条件
        self.process_compared_filter()
        self.process_phasing_filter()
        self.process_under_group_filter()
        
        # 调用父类方法生成基础报表
        super(FinancialStatementCNGenerator, self).run()
        
        # 根据新增条件调整报表数据
        if self.filters.get("phasing") == "Yes":
            self.phase_report_data()
            
        if self.filters.get("under_group") == "Yes":
            self.ungroup_report_data()
            
        if self.horizontal_mode and self.report_type == "Balance Sheet":
            self.transform_to_horizontal()

    def process_compared_filter(self):
        self.compared_filter = self.filters.get("compared", "")
        if self.compared_filter == "Last Year":
            # 处理同比去年的逻辑
            if self.filters.get("from_fiscal_year"):
                prev_fiscal_year = frappe.get_doc("Fiscal Year", self.filters.get("from_fiscal_year"))
                self.prev_year_start_date = prev_fiscal_year.year_start_date
                self.prev_year_end_date = prev_fiscal_year.year_end_date
        elif self.compared_filter == "budget":
            # 处理预算对比的逻辑
            pass

    def process_phasing_filter(self):
        if self.filters.get("phasing") == "Yes":
            if self.filters.get("to_date"):
                to_date = getdate(self.filters.get("to_date"))
                start_date = getdate(add_months(to_date, -11))
                
                # 生成12个月份的周期
                self.phase_months = []
                current_date = start_date
                for i in range(12):
                    month_end = get_last_day(current_date)
                    self.phase_months.append({
                        "label": formatdate(current_date, "MMM yyyy"),
                        "from_date": current_date,
                        "to_date": month_end
                    })
                    current_date = add_months(current_date, 1)

    def process_under_group_filter(self):
        if self.filters.get("under_group") == "Yes":
            parent_company = self.filters.get("company")
            # 获取所有子公司
            self.under_group_companies = frappe.get_all("Company", 
                filters={"parent_company": parent_company}, 
                fields=["name", "company_name"])

    def phase_report_data(self):
        # 将Year To Date数据分解到每个月
        if not self.phase_months:
            return
            
        # 重新获取月度数据
        for account in self.data:
            if account.get("account_type") in ["Group", "Total"]:
                continue
                
            monthly_balances = {}
            for month in self.phase_months:
                # 获取该账户在这个月的余额
                balance = self.get_account_balance_for_period(
                    account.get("account"), 
                    month.get("from_date"), 
                    month.get("to_date")
                )
                monthly_balances[month.get("label")] = balance
                
            # 添加月度数据到账户
            account.update(monthly_balances)
            
        # 更新列定义
        self.columns = []
        self.columns.append({
            "fieldname": "account_name",
            "label": _("Account"),
            "fieldtype": "Link",
            "options": "Account",
            "width": 300
        })
        
        # 添加月度列
        for month in self.phase_months:
            self.columns.append({
                "fieldname": month.get("label"),
                "label": month.get("label"),
                "fieldtype": "Currency",
                "options": "company_currency",
                "width": 120
            })

    def ungroup_report_data(self):
        # 将母公司数据分解到子公司
        if not self.under_group_companies:
            return
            
        # 重新获取每个子公司的数据
        new_data = []
        for account in self.data:
            if account.get("account_type") in ["Group", "Total"]:
                new_data.append(account)
                continue
                
            for company in self.under_group_companies:
                # 复制账户信息
                sub_account = account.copy()
                # 获取子公司在该账户的余额
                balance = self.get_account_balance_for_company(
                    sub_account.get("account"), 
                    company.get("name")
                )
                sub_account["balance"] = balance
                sub_account["account_name"] = f"{company.get('company_name')}: {sub_account.get('account_name')}"
                new_data.append(sub_account)
                
        self.data = new_data

    def transform_to_horizontal(self):
        # 将资产负债表转换为左右格式
        if self.report_type != "Balance Sheet":
            return
            
        # 分割资产和负债+权益
        assets = []
        liabilities_and_equity = []
        
        current_section = None
        for row in self.data:
            if row.get("account_name") == _("Total Assets"):
                current_section = "assets"
            elif row.get("account_name") == _("Total Liabilities"):
                current_section = "liabilities"
            elif row.get("account_name") == _("Total Equity"):
                current_section = "equity"
                
            if current_section == "assets":
                assets.append(row)
            elif current_section in ["liabilities", "equity"]:
                liabilities_and_equity.append(row)
                
        # 创建左右格式数据
        self.horizontal_data = {
            "assets": assets,
            "liabilities_and_equity": liabilities_and_equity
        }

    def get_account_balance_for_period(self, account, from_date, to_date):
        # 获取账户在特定期间的余额
        balance = frappe.db.sql("""
            SELECT 
                SUM(debit) - SUM(credit) as balance
            FROM `tabGL Entry`
            WHERE account = %s
                AND posting_date BETWEEN %s AND %s
                AND company = %s
        """, (account, from_date, to_date, self.filters.get("company")), as_dict=1)
        
        return balance[0].balance if balance and balance[0].balance else 0

    def get_account_balance_for_company(self, account, company):
        # 获取特定公司在账户的余额
        balance = frappe.db.sql("""
            SELECT 
                SUM(debit) - SUM(credit) as balance
            FROM `tabGL Entry`
            WHERE account = %s
                AND company = %s
                AND posting_date BETWEEN %s AND %s
        """, (account, company, self.filters.get("from_date"), self.filters.get("to_date")), as_dict=1)
        
        return balance[0].balance if balance and balance[0].balance else 0

def execute(filters=None):
    generator = FinancialStatementCNGenerator(filters)
    return generator.get_columns(), generator.get_data()    