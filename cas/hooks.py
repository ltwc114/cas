app_name = "CAS"
app_title = "CAS"
app_publisher = "Shudou.CN"
app_description = "Chinese Accounting Standard"
app_email = "ShudouCN@feesow.com"
app_license = "agpl-3.0"

override_whitelisted_methods = {
 	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_charts_for_country",   
	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_chart": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_chart",   
}

required_apps = ["erpnext"]
