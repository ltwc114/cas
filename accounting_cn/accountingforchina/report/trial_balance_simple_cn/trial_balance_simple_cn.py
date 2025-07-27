import frappe
from frappe import _
from frappe.query_builder import DocType, Case
from frappe.query_builder.functions import Sum, DateFormat, Concat

def execute(filters=None):
    if not filters:
        filters = {}
    
    # 基本参数校验
    if not filters.get("company") or not filters.get("fiscal_year"):
        frappe.throw(_("Please select Company and Fiscal Year"))

    # 定义列
    columns = [
        {"label": _("Company"), "fieldname": "company", "fieldtype": "Data", "width": 120}, 
        {"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 300},
        {"label": _("Posting Period"), "fieldname": "posting_period", "fieldtype": "Data", "width": 120},
        {"label": _("Debit"), "fieldname": "debit", "fieldtype": "Currency", "width": 120},
        {"label": _("Credit"), "fieldname": "credit", "fieldtype": "Currency", "width": 120}
    ]

    gl = DocType("GL Entry")
    query = (
        frappe.qb.from_(gl)
        .where(gl.company == filters.get("company"))
        .where(gl.fiscal_year == filters.get("fiscal_year"))
    )

    periodicity_type = filters.get("periodicity_type", "Monthly")
    period_expr, group_by = get_period_expression(periodicity_type, gl)

    query = (
        query.select(
            gl.company.as_("company"),
            gl.account.as_("account"),
            period_expr,
            Sum(gl.debit).as_("debit"),
            Sum(gl.credit).as_("credit")
        )
        .groupby(*group_by)
        .orderby(gl.company, gl.account, period_expr)
    )

    data = query.run(as_dict=True) or []
    # 确保所有字段存在，避免空值错误
    for row in data:
        for field in ("company", "account", "posting_period", "debit", "credit"):
            if field not in row or row[field] is None:
                row[field] = 0 if field in ("debit", "credit") else ""

    # 添加总计行（如果需要）
    if filters.get("add_total_row", 0):
        data.append({
            "company": "",
            "account": _("Total"),
            "posting_period": "",
            "debit": sum(row.get("debit", 0) for row in data),
            "credit": sum(row.get("credit", 0) for row in data)
        })

    return columns, data

def get_period_expression(periodicity_type, gl):
    if periodicity_type == "Monthly":
        # 按月分组：格式如 "2025-01"
        period = DateFormat(gl.posting_date, "%Y-%m").as_("posting_period")
        return period, [gl.account, DateFormat(gl.posting_date, "%Y-%m")]
    
    elif periodicity_type == "Quarterly":
        # 按季度分组：格式如 "2025-Q1"
        month = DateFormat(gl.posting_date, "%m")  # 提取月份（如 "01", "04"）
        
        # 用 Case 函数判断季度
        quarter = Case()\
            .when(month.isin(["01", "02", "03"]), "1")\
            .when(month.isin(["04", "05", "06"]), "2")\
            .when(month.isin(["07", "08", "09"]), "3")\
            .else_("4")
        
        # 拼接年份和季度（使用 DateFormat 提取年份，避免 Year 变量）
        year = DateFormat(gl.posting_date, "%Y")  # 替代 Year(gl.posting_date)
        period = Concat(year, "-Q", quarter).as_("posting_period")
        
        # 分组依据：账号 + 年份 + 季度
        group_by = [
            gl.account,
            year,  # 用 DateFormat 结果分组
            quarter
        ]
        return period, group_by
    
    elif periodicity_type == "Yearly":
        # 按年度分组：格式如 "2025"
        period = DateFormat(gl.posting_date, "%Y").as_("posting_period")
        return period, [gl.account, DateFormat(gl.posting_date, "%Y")]
    
    else:
        period = DateFormat(gl.posting_date).as_("posting_period")