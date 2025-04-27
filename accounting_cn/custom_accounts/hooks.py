app_name = "custom_accounts"
app_title = "Custom_Accounts"
app_publisher = "json_wang"
app_description = "自定义会计科目表"
app_email = "json_wang@qq.com"
app_license = "mit"



override_whitelisted_methods = {
 	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_charts_for_country",   
	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_chart": "accounting_cn.custom_accounts.custom_accounts.custom_account.get_chart",   
}

required_apps = ["erpnext"]
