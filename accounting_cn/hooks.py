app_name = "accounting_cn"
app_title = "AccountingForChina"
app_publisher = "json_wang"
app_description = "Chinese Financial Statements compliance solution, including China-specific chart of accounts and multi-version financial reports."
app_email = "json_wang@qq.com"
app_license = "agpl-3.0"
app_version = "1.0.0"  # 新增版本信息

override_whitelisted_methods = {
    "erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country": 
        "accounting_cn.custom_accounts.custom_accounts.custom_account.get_charts_for_country",
    "erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_chart": 
        "accounting_cn.custom_accounts.custom_accounts.custom_account.get_chart",
}

required_apps = ["erpnext"]

# 新增：注册财务报表（对比式）
reports = [
    {
        "name": "financial_statements_cn",  # 报表唯一标识，与CAS.json中link_to一致
        "module": "accounting_cn",  # 所属应用
        "label": "财务报表（对比式）",  # 报表显示名称
        "report_type": "Query Report",  # 报表类型
        "is_standard": True,
        "python": "accounting_cn.accountingforchina.report.financial_statements_cn.financial_statements_cn",  # Python逻辑路径
        "js": "accounting_cn.accountingforchina.report.financial_statements_cn.financial_statements_cn",  # JS前端路径
        "jinja": "accounting_cn/accountingforchina/report/financial_statements_cn/financial_statements_cn.html"  # 报表模板路径（需创建空模板文件）
    }
]