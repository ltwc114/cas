# Copyright (c) 2024, json_wang and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from erpnext.accounts.utils import FiscalYearError, get_balance_on, get_currency_precision, get_fiscal_year
import datetime
from frappe.utils import getdate
from frappe.utils.data import cstr, nowdate
import pandas as pd
from erpnext.accounts.utils import get_balance_on
from frappe.utils import flt


class AC_CashFlow(Document):
	@frappe.whitelist()
	def build_report(self):
		doc = frappe.get_doc("AC_IncomeStatement_Config", self.company)
		if not doc:
			frappe.throw("没有找到当前公司的报表配置!")
		doc_dict = doc.as_dict()
		from_date =  self.report_date[:4] + "-01-01"
		to_date = self.report_date[:4] + "-12-31"	


		account = frappe.qb.DocType('Account')    
		gle = frappe.qb.DocType('GL Entry')
		pe = frappe.qb.DocType('Payment Entry')
		data = frappe.qb.from_(gle
            ).join(account
            ).on( (gle.account == account.name) & (gle.company == account.company)
            ).left_join(pe
            ).on((gle.voucher_type == 'Payment Entry') & (gle.voucher_no == pe.name)
            ).where(
                (account.company == self.company) &
                (gle.is_cancelled == 0) &
                (gle.posting_date >= from_date) &
                (gle.posting_date <= to_date) &
                (account.account_type.isin(['Cash','Bank']))
            ).select(
                gle.name.as_('gl_entry'),
                gle.posting_date,                
                gle.account,
                pe.party_type,
                pe.party,
                gle.cost_center,
                gle.debit,
                gle.credit,                
                gle.against,
                gle.voucher_type,
                gle.voucher_no,                
                gle.project,
                gle.remarks
            ).run(as_dict = True)
		
		# df_gl = pd.DataFrame.from_dict(data)
		# df_map = pd.DataFrame.from_dict(doc_dict['items'])
		print(data)
		print(doc_dict['items'])
		return


		acct_list = []
		for item in doc.items:
			# print(item.acct)
			last_year_total = 0
			this_year_total = get_balance_on(company=self.company, 
									account=item.acct, 
									start_date=from_date,
									date=to_date,
									ignore_account_permission=True)
			acct_list.append(
				{
					"报表项目": item.rpt_item,
					"科目": item.acct,
					"去年": last_year_total * item.rate,
					"今年": this_year_total * item.rate,
					"序号": item.sort_id,
				}
			)
		# 从字典创建DataFrame
		df = pd.DataFrame.from_dict(acct_list)
		print(df)
		summary = (
			df.groupby("报表项目")
			.agg({"去年": "sum", "今年": "sum", "序号": "max"})
			.reset_index()
			.sort_values(by="序号")
		)
		print(summary)
		# temp = df[["科目","期初","期末"]].rename(columns={'科目': '报表项目'})
		# summary1 = pd.concat([summary,temp]).reset_index(drop=True)
		# print(summary1)
		self.childs = []
		for index, row in summary.iterrows():
			self.append(
				"childs",
				{
					"rpt_item": row["报表项目"],
					"last_year": row["去年"],
					"this_year": row["今年"],
					"sort_id": row["序号"],
				},
			)
		self.refresh_time = datetime.datetime.now()
		self.save(ignore_permissions=True)
