import frappe
from frappe import _
from frappe.query_builder import DocType
from frappe.query_builder.functions import Sum, DateFormat, Year, Quarter, Concat

def execute(filters=None):
    # 补充过滤器验证
    if not filters:
        filters = {}
    if not filters.get("company") or not filters.get("fiscal_year"):
        frappe.throw(_("Please select Company and Fiscal Year"))
   
    # 定义列（当前保留4个核心字段）
    columns = [
        {"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 300},
        {"label": _("Posting Period"), "fieldname": "posting_period", "fieldtype": "Data", "width": 120},
        {"label": _("Debit"), "fieldname": "debit", "fieldtype": "Currency", "width": 120},
        {"label": _("Credit"), "fieldname": "credit", "fieldtype": "Currency", "width": 120}
    ]
    
    # 初始化查询
    gl = DocType("GL Entry")
    query = frappe.qb.from_(gl)\
        .where(gl.company == filters.get("company"))\
        .where(gl.fiscal_year == filters.get("fiscal_year"))
    
    # 处理周期分组
    periodicity = filters.get("periodicity")
    periodicity_type = filters.get("periodicity_type") or "Monthly"
    
    if periodicity:
        # 按周期分组
        if periodicity_type == "Monthly":
            period_expr = DateFormat(gl.posting_date, "%Y-%m").as_("posting_period")
            group_by = [gl.account, DateFormat(gl.posting_date, "%Y-%m")]
        elif periodicity_type == "Quarterly":
            period_expr = Concat(Year(gl.posting_date), "-Q", Quarter(gl.posting_date)).as_("posting_period")
            group_by = [gl.account, Year(gl.posting_date), Quarter(gl.posting_date)]
        else:  # Yearly
            period_expr = Year(gl.posting_date).as_("posting_period")
            group_by = [gl.account, Year(gl.posting_date)]
    else:
        # 不分组（按日期）
        period_expr = gl.posting_date.as_("posting_period")
        group_by = [gl.account, gl.posting_date]
    
    # 构建完整查询（与列字段匹配）
    query = query.select(
        gl.account.as_("account"),
        period_expr,
        Sum(gl.debit).as_("debit"),
        Sum(gl.credit).as_("credit")
    ).groupby(*group_by).orderby(gl.account, period_expr)
    
    # 执行查询并处理空数据
    data = query.run(as_dict=True) or []    
    
    # 确保所有字段存在且类型正确
    for row in data:
        for col in columns:
            field = col["fieldname"]
            if field not in row or row[field] is None:
                row[field] = 0 if col["fieldtype"] == "Currency" else ""
    
    # 可选：添加总计行（根据配置）
    if filters.get("add_total_row", 0):
        total = {
            "account": _("Total"),
            "posting_period": "",
            "debit": sum(row["debit"] for row in data),
            "credit": sum(row["credit"] for row in data)
        }
        data.append(total)
    
    return columns, data