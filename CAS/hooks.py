app_name = "accounting_cn"
app_title = "AccountingForChina"
app_publisher = "json_wang"
app_description = "Chinese Financial Statements"
app_email = "json_wang@qq.com"
app_license = "agpl-3.0"

override_whitelisted_methods = {
 	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_charts_for_country",   
	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_chart": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_chart",   
}

required_apps = ["erpnext"]

reports = [
    {
        "name": "Financial Statements CN",
        "module": "AccountingForChina",
        "doctype": "GL Entry",
        "report_type": "Query Report",
        "is_standard": "Yes",
        "route": "query-report/Financial Statements CN"
    }
]