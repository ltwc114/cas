import frappe
from frappe import _
from frappe.utils import getdate, formatdate, flt, today, add_months, add_days, cstr
from erpnext.accounts.utils import get_fiscal_year
from erpnext.accounts.report.financial_statements import get_period_month_ranges, get_from_and_to_date, get_accounting_dimensions
from erpnext.accounts.report.utils import get_currency, convert_to_presentation_currency
import calendar
from dateutil.relativedelta import relativedelta

value_fields = [
    "opening_debit", "opening_credit", "debit", "credit",
    "closing_debit", "closing_credit"
]

def execute(filters=None):
    filters = frappe._dict(filters or {})
    valid_filters = validate_filters(filters)
    if not valid_filters:
        return [], []
    
    filters.to_fiscal_year = ensure_valid_fiscal_year(filters.to_fiscal_year, filters.fiscal_year)
    filters.fiscal_year = ensure_valid_fiscal_year(filters.fiscal_year)
    
    if filters.get("trends"):
        columns = get_columns(filters)
        data = get_data(filters)
    else:
        columns = get_trial_balance_columns()
        data = get_trial_balance_data(filters)
    
    return columns, data

def ensure_valid_fiscal_year(fy, fallback=None):
    if not fy:
        fy = frappe.defaults.get_user_default("fiscal_year")
    
    try:
        if fy and frappe.db.exists("Fiscal Year", fy):
            get_from_and_to_date(fy)
            return fy
    except Exception:
        pass
    
    if fallback:
        try:
            if frappe.db.exists("Fiscal Year", fallback):
                get_from_and_to_date(fallback)
                frappe.log_error(f"财政年度 '{fy}' 无效，使用fallback '{fallback}'")
                return fallback
        except Exception:
            pass
    
    current_date = getdate(today())
    try:
        current_fy = get_fiscal_year(current_date)[0]
        if current_fy and frappe.db.exists("Fiscal Year", current_fy):
            get_from_and_to_date(current_fy)
            frappe.log_error(f"财政年度 '{fy}' 和 fallback '{fallback}' 均无效，使用当前日期所在年度 '{current_fy}'")
            return current_fy
    except Exception:
        pass
    
    current_year = str(current_date.year)
    frappe.log_error(f"所有财政年度验证失败，使用当前年份 '{current_year}' 作为最后手段")
    return current_year

def validate_filters(filters):
    if not filters.company:
        frappe.throw(_("公司是必填项"))
        return False
    
    if not filters.fiscal_year:
        filters.fiscal_year = frappe.defaults.get_user_default("fiscal_year")
        if not filters.fiscal_year:
            current_date = getdate(today())
            try:
                filters.fiscal_year = get_fiscal_year(current_date)[0]
            except:
                filters.fiscal_year = str(current_date.year)
            frappe.msgprint(_(f"未指定财政年度，使用默认值: {filters.fiscal_year}"))
    
    filters.to_fiscal_year = filters.to_fiscal_year or filters.fiscal_year
    
    try:
        if not frappe.db.exists("Fiscal Year", filters.fiscal_year):
            raise ValueError(f"财政年度 '{filters.fiscal_year}' 不存在")
        main_fy_range = get_from_and_to_date(filters.fiscal_year)
        if not main_fy_range or not main_fy_range.get('from_date') or not main_fy_range.get('to_date'):
            raise ValueError(f"财政年度 '{filters.fiscal_year}' 没有有效的日期范围")
    except Exception as e:
        frappe.throw(_(f"主财政年度验证失败: {str(e)}"))
        return False
    
    try:
        if filters.to_fiscal_year != filters.fiscal_year and not frappe.db.exists("Fiscal Year", filters.to_fiscal_year):
            raise ValueError(f"财政年度 '{filters.to_fiscal_year}' 不存在")
        to_fy_range = get_from_and_to_date(filters.to_fiscal_year)
        if not to_fy_range or not to_fy_range.get('from_date') or not to_fy_range.get('to_date'):
            raise ValueError(f"财政年度 '{filters.to_fiscal_year}' 没有有效的日期范围")
    except Exception as e:
        frappe.msgprint(_(f"to_fiscal_year '{filters.to_fiscal_year}' 无效，将使用主财政年度 '{filters.fiscal_year}'"))
        filters.to_fiscal_year = filters.fiscal_year
    
    if not filters.get("from_date"):
        filters.from_date = get_from_and_to_date(filters.fiscal_year)["from_date"]
    
    if not filters.get("to_date"):
        filters.to_date = get_from_and_to_date(filters.fiscal_year)["to_date"]
    
    try:
        filters.from_date = getdate(filters.from_date)
        filters.to_date = getdate(filters.to_date)
    except Exception as e:
        frappe.throw(_(f"日期格式无效: {str(e)}"))
        return False
    
    if filters.from_date > filters.to_date:
        frappe.throw(_("开始日期不能大于结束日期"))
        return False
    
    if not filters.get("account"):
        filters.show_against_account = 0
    return True

def get_columns(filters):
    if not filters.get("trends"):
        return get_trial_balance_columns()
    
    columns = [
        {"label": _("方向"), "fieldname": "amount_type", "fieldtype": "Data", "width": 100},
        {"label": _("科目编码"), "fieldname": "account_code", "fieldtype": "Data", "width": 120},
        {"label": _("科目名称"), "fieldname": "account_name", "fieldtype": "Data", "width": 200}
    ]
    
    if filters.get("account") and filters.get("show_against_account"):
        columns.insert(0, {
            "label": _("类型"), 
            "fieldname": "data_type", 
            "fieldtype": "Data", 
            "width": 100
        })
    
    from_date = getdate(filters.from_date)
    to_date = getdate(filters.to_date)
    fiscal_year = get_fiscal_year_from_dates(from_date, to_date) or filters.get("fiscal_year")
    fiscal_year = ensure_valid_fiscal_year(fiscal_year, filters.fiscal_year)
    
    month_ranges = get_period_month_ranges("Monthly", fiscal_year)
    filtered_months = []
    
    if month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 3:
        for range_name, start, end in month_ranges:
            start_date = getdate(start)
            end_date = getdate(end)
            if start_date >= from_date and end_date <= to_date:
                filtered_months.append((range_name, start_date, end_date))
    elif month_ranges and isinstance(month_ranges[0], tuple) and len(month_ranges[0]) == 2:
        for i, (start, end) in enumerate(month_ranges):
            start_date = getdate(start)
            end_date = getdate(end)
            if start_date >= from_date and end_date <= to_date:
                range_name = f"month_{i+1}"
                filtered_months.append((range_name, start_date, end_date))
    else:
        filtered_months = generate_month_ranges(from_date, to_date)
    
    for month in filtered_months:
        month_label = month[1].strftime('%Y-%m')
        range_name = month[0]
        columns.append({
            "label": _(month_label), 
            "fieldname": f"amount_{range_name}", 
            "fieldtype": "Currency", 
            "width": 120
        })
    
    return columns

def get_trial_balance_columns():
    return [
        {
            "fieldname": "account",
            "label": _("Account"),
            "fieldtype": "Link",
            "options": "Account",
            "width": 300,
        },
        {
            "fieldname": "acc_name",
            "label": _("Account Name"),
            "fieldtype": "Data",
            "hidden": 1,
            "width": 250,
        },
        {
            "fieldname": "acc_number",
            "label": _("Account Number"),
            "fieldtype": "Data",
            "hidden": 1,
            "width": 120,
        },
        {
            "fieldname": "currency",
            "label": _("Currency"),
            "fieldtype": "Link",
            "options": "Currency",
            "hidden": 1,
        },
        {
            "fieldname": "opening_debit",
            "label": _("Opening (Dr)"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "fieldname": "opening_credit",
            "label": _("Opening (Cr)"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "fieldname": "debit",
            "label": _("Debit"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "fieldname": "credit",
            "label": _("Credit"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "fieldname": "closing_debit",
            "label": _("Closing (Dr)"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
        {
            "fieldname": "closing_credit",
            "label": _("Closing (Cr)"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        },
    ]

def get_data(filters):
    if not filters.get("trends"):
        return get_trial_balance_data(filters)
    
    data = []
    account = filters.get("account")
    company = filters.get("company")
    from_date = filters.from_date
    to_date = filters.to_date
    show_against_account = filters.get("show_against_account", 0)
    
    if not company:
        frappe.throw(_("公司是必填项"))
        return data
    
    if not account:
        frappe.msgprint(_("请选择一个会计科目查看趋势数据"))
        return data
    
    if not frappe.db.exists("Account", account):
        frappe.throw(_(f"科目 '{account}' 不存在"))
        return data
    
    accounting_dimensions = get_accounting_dimensions()
    date_field = "posting_date"
    all_accounts = get_accounts_including_children(account, company)
    gl_subset = get_gl_subset(all_accounts, company, from_date, to_date, date_field, filters, accounting_dimensions)
    
    if not gl_subset:
        frappe.msgprint(_(f"主科目及子科目在指定期间内无GL分录"))
        return data
    
    try:
        main_account = frappe.get_doc("Account", account)
    except frappe.DoesNotExistError:
        frappe.throw(_(f"科目 '{account}' 不存在"))
        return data
        
    is_liability = main_account.account_type in ["Liability", "负债"]
    main_balances = calculate_balances_from_gl(gl_subset)
    
    main_rows = []
    if is_liability:
        main_rows.extend(create_account_rows(
            main_account, "本期贷方", main_balances["credit"], filters, "主科目", gl_subset, date_field
        ))
        main_rows.extend(create_account_rows(
            main_account, "本期借方", main_balances["debit"], filters, "主科目", gl_subset, date_field
        ))
    else:
        main_rows.extend(create_account_rows(
            main_account, "本期借方", main_balances["debit"], filters, "主科目", gl_subset, date_field
        ))
        main_rows.extend(create_account_rows(
            main_account, "本期贷方", main_balances["credit"], filters, "主科目", gl_subset, date_field
        ))
    data.extend(main_rows)

    if show_against_account:
        against_groups = group_against_accounts(gl_subset, is_liability)
        
        if not against_groups:
            frappe.msgprint(_(f"未找到关联的对方科目数据"))
            return data
        
        for against_acc, ab in against_groups.items():
            if not frappe.db.exists("Account", against_acc):
                frappe.log_error(f"对方科目[{against_acc}]不存在，跳过")
                continue
            
            against_account = frappe.get_doc("Account", against_acc)
            if is_liability:
                against_rows = [
                    *create_account_rows(against_account, "本期贷方", ab["credit"], filters, "对方科目", gl_subset, date_field),
                    *create_account_rows(against_account, "本期借方", ab["debit"], filters, "对方科目", gl_subset, date_field)
                ]
            else:
                against_rows = [
                    *create_account_rows(against_account, "本期借方", ab["debit"], filters, "对方科目", gl_subset, date_field),
                    *create_account_rows(against_account, "本期贷方", ab["credit"], filters, "对方科目", gl_subset, date_field)
                ]
            
            data.extend(against_rows)
    
    return data

def get_trial_balance_data(filters):
    accounts = frappe.db.sql(
        """select name, account_number, parent_account, account_name, root_type, report_type, is_group, lft, rgt
        from `tabAccount` where company=%s order by lft""",
        filters.company,
        as_dict=True,
    )
    if not accounts:
        return []
        
    company_currency = filters.presentation_currency or frappe.get_cached_value("Company", filters.company, "default_currency")
    ignore_is_opening = frappe.get_single_value("Accounts Settings", "ignore_is_opening_check_for_reporting")

    accounts, accounts_by_name, parent_children_map = filter_accounts(accounts)
    gl_entries_by_account = {}
    opening_balances = get_opening_balances(filters, ignore_is_opening)

    if filters.project:
        filters.project = [filters.project]

    set_gl_entries_by_account(
        company=filters.company,
        from_date=filters.from_date,
        to_date=filters.to_date,
        filters=filters,
        gl_entries_by_account=gl_entries_by_account,
        root_lft=None,
        root_rgt=None,
        ignore_closing_entries=not flt(filters.with_period_closing_entry_for_current_period),
        ignore_opening_entries=True,
        group_by_account=True,
    )

    calculate_values(
        accounts,
        gl_entries_by_account,
        opening_balances,
        filters.get("show_net_values"),
        ignore_is_opening=ignore_is_opening,
    )
    accumulate_values_into_parents(accounts, accounts_by_name)

    data = prepare_data(accounts, filters, parent_children_map, company_currency)
    data = filter_out_zero_value_rows(
        data, parent_children_map, show_zero_values=filters.get("show_zero_values")
    )

    return data

def get_accounts_including_children(parent_account, company):
    acc_details = frappe.db.get_value("Account", parent_account, ["lft", "rgt"], as_dict=True)
    if not acc_details:
        return [parent_account]
    
    accounts = frappe.db.get_all(
        "Account",
        filters={
            "company": company,
            "lft": [">=", acc_details.lft],
            "rgt": ["<=", acc_details.rgt]
        },
        fields=["name"]
    )
    return [acc["name"] for acc in accounts]

def get_gl_subset(accounts, company, from_date, to_date, date_field, filters, accounting_dimensions):
    valid_fiscal_year = ensure_valid_fiscal_year(filters.fiscal_year)
    valid_to_fiscal_year = ensure_valid_fiscal_year(filters.to_fiscal_year, valid_fiscal_year)
    
    filters.fiscal_year = valid_fiscal_year
    filters.to_fiscal_year = valid_to_fiscal_year
    
    gl_filters = frappe._dict({
        "account": accounts,
        "company": company,
        date_field: ["between", (from_date, to_date)],
        "is_cancelled": 0,
        "fiscal_year": valid_fiscal_year,
        "to_fiscal_year": valid_to_fiscal_year
    })
    
    return get_gl_entries(gl_filters, accounting_dimensions)

def calculate_balances_from_gl(gl_subset):
    total_debit = sum(flt(entry.get("debit")) for entry in gl_subset)
    total_credit = sum(flt(entry.get("credit")) for entry in gl_subset)
    return {"debit": total_debit, "credit": total_credit}

def group_against_accounts(gl_subset, is_liability):
    against_groups = {}
    for entry in gl_subset:
        against = entry.get("against")
        if not against or against.strip() == "":
            continue
        
        # 拆分多对方科目
        for acc in [a.strip() for a in against.split(",") if a.strip()]:
            if acc not in against_groups:
                against_groups[acc] = {"debit": 0, "credit": 0}
            
            # 负债类主科目与对方科目逻辑
            if is_liability:
                against_groups[acc]["credit"] += flt(entry.get("debit"))
                against_groups[acc]["debit"] += flt(entry.get("credit"))
            else:
                against_groups[acc]["credit"] += flt(entry.get("debit"))
                against_groups[acc]["debit"] += flt(entry.get("credit"))
    
    return against_groups

def create_account_rows(account, amount_type, amount, filters, data_type, gl_subset, date_field):
    row = {
        "amount_type": amount_type,
        "account_code": account.get("account_number") or "",
        "account_name": account.get("account_name") or "",
        "parent_account": account.get("parent_account"),
        "indent": account.get("indent") or 0,
        "data_type": data_type
    }
    
    # 计算分月数据
    monthly_data = get_monthly_data_from_gl(
        account.get("name"), filters, gl_subset, data_type == "对方科目", date_field, 
        is_liability=(data_type == "主科目" and account.account_type in ["Liability", "负债"])
    )
    for range_name, values in monthly_data.items():
        row[f"amount_{range_name}"] = flt(values.get("debit" if amount_type == "本期借方" else "credit", 0))
    
    return [row]

def get_monthly_data_from_gl(account, filters, gl_subset, is_against, date_field, is_liability):
    from_date = getdate(filters.from_date)
    to_date = getdate(filters.to_date)
    month_ranges = generate_month_ranges(from_date, to_date)
    monthly_data = {}
    
    for range_name, start_date, end_date in month_ranges:
        # 筛选当月GL分录
        monthly_entries = [
            e for e in gl_subset
            if getdate(e.get(date_field)) >= start_date 
            and getdate(e.get(date_field)) <= end_date
        ]
        
        if is_against:
            if is_liability:
                debit = sum(flt(e.get("credit")) for e in monthly_entries)
                credit = sum(flt(e.get("debit")) for e in monthly_entries)
            else:
                debit = sum(flt(e.get("credit")) for e in monthly_entries)
                credit = sum(flt(e.get("debit")) for e in monthly_entries)
        else:
            debit = sum(flt(e.get("debit")) for e in monthly_entries)
            credit = sum(flt(e.get("credit")) for e in monthly_entries)

        monthly_data[range_name] = {"debit": debit, "credit": credit}
    
    return monthly_data

def generate_month_ranges(from_date, to_date):
    month_ranges = []
    current_date = from_date.replace(day=1)
    while current_date <= to_date:
        last_day = calendar.monthrange(current_date.year, current_date.month)[1]
        end_date = current_date.replace(day=last_day)
        if end_date > to_date:
            end_date = to_date
        
        range_name = f"{current_date.year}_{current_date.month}"
        month_ranges.append((range_name, current_date, end_date))
        current_date += relativedelta(months=1)
    
    return month_ranges

def get_fiscal_year_from_dates(from_date, to_date):
    try:
        fiscal_year = frappe.db.get_value(
            "Fiscal Year",
            filters={
                "year_start_date": ["<=", from_date],
                "year_end_date": [">=", to_date]
            },
            fieldname="name"
        )
        
        if not fiscal_year:
            fiscal_year = frappe.db.get_value(
                "Fiscal Year",
                filters={
                    "year_start_date": ["<=", from_date],
                    "year_end_date": [">=", from_date]
                },
                fieldname="name"
            )
        
        # 验证找到的财政年度是否有效
        if fiscal_year:
            get_from_and_to_date(fiscal_year)
        return fiscal_year
    except Exception as e:
        frappe.log_error(f"从日期推断会计年度失败: {str(e)}")
        return None

# Trial Balance 原有函数
def filter_accounts(accounts):
    accounts_by_name = {}
    parent_children_map = {}
    root_accounts = []
    
    for d in accounts:
        accounts_by_name[d.name] = d
        parent_children_map.setdefault(d.parent_account or None, []).append(d)
    
    for d in accounts:
        if d.parent_account and d.parent_account in accounts_by_name:
            d.indent = accounts_by_name[d.parent_account].indent + 1
        else:
            d.indent = 0
            root_accounts.append(d)
    
    return accounts, accounts_by_name, parent_children_map

def get_opening_balances(filters, ignore_is_opening):
    balance_sheet_opening = get_rootwise_opening_balances(filters, "Balance Sheet", ignore_is_opening)
    pl_opening = get_rootwise_opening_balances(filters, "Profit and Loss", ignore_is_opening)
    balance_sheet_opening.update(pl_opening)
    return balance_sheet_opening

def get_rootwise_opening_balances(filters, report_type, ignore_is_opening):
    gle = []
    last_period_closing_voucher = ""
    ignore_closing_balances = frappe.get_single_value("Accounts Settings", "ignore_account_closing_balance")

    if not ignore_closing_balances:
        last_period_closing_voucher = frappe.db.get_all(
            "Period Closing Voucher",
            filters={"docstatus": 1, "company": filters.company, "period_end_date": ("<", filters.from_date)},
            fields=["period_end_date", "name"],
            order_by="period_end_date desc",
            limit=1,
        )

    accounting_dimensions = get_accounting_dimensions(as_list=False)

    if last_period_closing_voucher:
        gle = get_opening_balance(
            "Account Closing Balance",
            filters,
            report_type,
            accounting_dimensions,
            period_closing_voucher=last_period_closing_voucher[0].name,
            ignore_is_opening=ignore_is_opening,
        )

        if getdate(last_period_closing_voucher[0].period_end_date) < getdate(add_days(filters.from_date, -1)):
            start_date = add_days(last_period_closing_voucher[0].period_end_date, 1)
            gle += get_opening_balance(
                "GL Entry",
                filters,
                report_type,
                accounting_dimensions,
                start_date=start_date,
                ignore_is_opening=ignore_is_opening,
            )
    else:
        gle = get_opening_balance(
            "GL Entry", filters, report_type, accounting_dimensions, ignore_is_opening=ignore_is_opening
        )

    opening = frappe._dict()
    for d in gle:
        opening.setdefault(
            d.account,
            {
                "account": d.account,
                "opening_debit": 0.0,
                "opening_credit": 0.0,
            },
        )
        opening[d.account]["opening_debit"] += flt(d.debit)
        opening[d.account]["opening_credit"] += flt(d.credit)

    return opening

def get_opening_balance(
    doctype,
    filters,
    report_type,
    accounting_dimensions,
    period_closing_voucher=None,
    start_date=None,
    ignore_is_opening=0,
):
    closing_balance = frappe.qb.DocType(doctype)
    account = frappe.qb.DocType("Account")

    opening_balance = (
        frappe.qb.from_(closing_balance)
        .select(
            closing_balance.account,
            closing_balance.account_currency,
            frappe.qb.fn.Sum(closing_balance.debit).as_("debit"),
            frappe.qb.fn.Sum(closing_balance.credit).as_("credit"),
            frappe.qb.fn.Sum(closing_balance.debit_in_account_currency).as_("debit_in_account_currency"),
            frappe.qb.fn.Sum(closing_balance.credit_in_account_currency).as_("credit_in_account_currency"),
        )
        .where(
            (closing_balance.company == filters.company)
            & (
                closing_balance.account.isin(
                    frappe.qb.from_(account).select("name").where(account.report_type == report_type)
                )
            )
        )
        .groupby(closing_balance.account)
    )

    if period_closing_voucher:
        opening_balance = opening_balance.where(
            closing_balance.period_closing_voucher == period_closing_voucher
        )
    else:
        if start_date:
            opening_balance = opening_balance.where(
                (closing_balance.posting_date >= start_date)
                & (closing_balance.posting_date < filters.from_date)
            )

            if not ignore_is_opening:
                opening_balance = opening_balance.where(closing_balance.is_opening == "No")

        else:
            if not ignore_is_opening:
                opening_balance = opening_balance.where(
                    (closing_balance.posting_date < filters.from_date) | (closing_balance.is_opening == "Yes")
                )
            else:
                opening_balance = opening_balance.where(closing_balance.posting_date < filters.from_date)

    if doctype == "GL Entry":
        opening_balance = opening_balance.where(closing_balance.is_cancelled == 0)

    if (
        not filters.show_unclosed_fy_pl_balances
        and report_type == "Profit and Loss"
        and doctype == "GL Entry"
    ):
        opening_balance = opening_balance.where(closing_balance.posting_date >= filters.year_start_date)

    if not flt(filters.with_period_closing_entry_for_opening):
        if doctype == "Account Closing Balance":
            opening_balance = opening_balance.where(closing_balance.is_period_closing_voucher_entry == 0)
        else:
            opening_balance = opening_balance.where(closing_balance.voucher_type != "Period Closing Voucher")

    if filters.cost_center:
        lft, rgt = frappe.db.get_value("Cost Center", filters.cost_center, ["lft", "rgt"])
        cost_center = frappe.qb.DocType("Cost Center")
        opening_balance = opening_balance.where(
            closing_balance.cost_center.isin(
                frappe.qb.from_(cost_center)
                .select("name")
                .where((cost_center.lft >= lft) & (cost_center.rgt <= rgt))
            )
        )

    if filters.project:
        opening_balance = opening_balance.where(closing_balance.project == filters.project)

    if filters.get("include_default_book_entries"):
        company_fb = frappe.get_cached_value("Company", filters.company, "default_finance_book")

        if filters.finance_book and company_fb and cstr(filters.finance_book) != cstr(company_fb):
            frappe.throw(_("To use a different finance book, please uncheck 'Include Default FB Entries'"))

        opening_balance = opening_balance.where(
            (closing_balance.finance_book.isin([cstr(filters.finance_book), cstr(company_fb), ""]))
            | (closing_balance.finance_book.isnull())
        )
    else:
        opening_balance = opening_balance.where(
            (closing_balance.finance_book.isin([cstr(filters.finance_book), ""]))
            | (closing_balance.finance_book.isnull())
        )

    if accounting_dimensions:
        for dimension in accounting_dimensions:
            if filters.get(dimension.fieldname):
                if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
                    filters[dimension.fieldname] = get_dimension_with_children(
                        dimension.document_type, filters.get(dimension.fieldname)
                    )
                    opening_balance = opening_balance.where(
                        closing_balance[dimension.fieldname].isin(filters[dimension.fieldname])
                    )
                else:
                    opening_balance = opening_balance.where(
                        closing_balance[dimension.fieldname].isin(filters[dimension.fieldname])
                    )

    gle = opening_balance.run(as_dict=1)

    if filters and filters.get("presentation_currency"):
        # 确保获取货币前财政年度有效
        filters.to_fiscal_year = ensure_valid_fiscal_year(filters.to_fiscal_year, filters.fiscal_year)
        currency_map = get_currency(filters)
        # 传递filters参数给convert_to_presentation_currency函数
        convert_to_presentation_currency(gle, currency_map, filters)

    return gle

def set_gl_entries_by_account(company, from_date, to_date, filters, gl_entries_by_account, root_lft, root_rgt,
    ignore_closing_entries=False, ignore_opening_entries=False, group_by_account=False):
    gl_filters = {
        "company": company,
        "posting_date": ["between", (from_date, to_date)],
        "is_cancelled": 0
    }
    
    if ignore_closing_entries:
        gl_filters["voucher_type"] = ["!=", "Period Closing Voucher"]
    
    if ignore_opening_entries:
        gl_filters["is_opening"] = ["!=", "Yes"]
    
    if root_lft and root_rgt:
        accounts = frappe.db.get_list("Account", filters={
            "lft": [">=", root_lft],
            "rgt": ["<=", root_rgt],
            "company": company
        }, pluck="name")
        if accounts:
            gl_filters["account"] = ["in", accounts]
        else:
            return
    
    if filters.get("project"):
        gl_filters["project"] = filters.get("project")
    
    gl_entries = frappe.db.get_list("GL Entry", 
        filters=gl_filters,
        fields=["account", "debit", "credit", "posting_date", "is_opening", "voucher_type"],
        order_by="posting_date"
    )
    
    for entry in gl_entries:
        if entry.account not in gl_entries_by_account:
            gl_entries_by_account[entry.account] = []
        gl_entries_by_account[entry.account].append(entry)

def calculate_values(accounts, gl_entries_by_account, opening_balances, show_net_values, ignore_is_opening=0):
    init = {
        "opening_debit": 0.0,
        "opening_credit": 0.0,
        "debit": 0.0,
        "credit": 0.0,
        "closing_debit": 0.0,
        "closing_credit": 0.0,
    }

    for d in accounts:
        d.update(init.copy())
        d["opening_debit"] = opening_balances.get(d.name, {}).get("opening_debit", 0)
        d["opening_credit"] = opening_balances.get(d.name, {}).get("opening_credit", 0)

        for entry in gl_entries_by_account.get(d.name, []):
            if cstr(entry.is_opening) != "Yes" or ignore_is_opening:
                d["debit"] += flt(entry.debit)
                d["credit"] += flt(entry.credit)

        d["closing_debit"] = d["opening_debit"] + d["debit"]
        d["closing_credit"] = d["opening_credit"] + d["credit"]

        if show_net_values:
            prepare_opening_closing(d)

def accumulate_values_into_parents(accounts, accounts_by_name):
    for d in reversed(accounts):
        if d.parent_account:
            for key in value_fields:
                accounts_by_name[d.parent_account][key] += d[key]

def prepare_data(accounts, filters, parent_children_map, company_currency):
    data = []

    for d in accounts:
        if parent_children_map.get(d.name) and filters.get("show_net_values"):
            prepare_opening_closing(d)

        has_value = False
        row = {
            "account": d.name,
            "parent_account": d.parent_account,
            "indent": d.indent,
            "from_date": filters.from_date,
            "to_date": filters.to_date,
            "currency": company_currency,
            "is_group_account": d.is_group,
            "acc_name": d.account_name,
            "acc_number": d.account_number,
            "account_name": (
                f"{d.account_number} - {d.account_name}" if d.account_number else d.account_name
            ),
        }

        for key in value_fields:
            row[key] = flt(d.get(key, 0.0), 3)
            if abs(row[key]) >= 0.005:
                has_value = True

        row["has_value"] = has_value
        data.append(row)

    total_row = calculate_total_row(accounts, company_currency)

    if not filters.get("show_group_accounts"):
        data = hide_group_accounts(data)

    data.extend([{}, total_row])

    return data

def calculate_total_row(accounts, company_currency):
    total_row = {
        "account": "'" + _("Total") + "'",
        "account_name": "'" + _("Total") + "'",
        "warn_if_negative": True,
        "opening_debit": 0.0,
        "opening_credit": 0.0,
        "debit": 0.0,
        "credit": 0.0,
        "closing_debit": 0.0,
        "closing_credit": 0.0,
        "parent_account": None,
        "indent": 0,
        "has_value": True,
        "currency": company_currency,
    }

    for d in accounts:
        if not d.parent_account:
            for field in value_fields:
                total_row[field] += d[field]

    return total_row

def filter_out_zero_value_rows(data, parent_children_map, show_zero_values=False):
    if show_zero_values:
        return data

    filtered_data = []
    for d in data:
        if d.get("has_value"):
            filtered_data.append(d)
        else:
            children = parent_children_map.get(d.get("account"))
            if children:
                for child in children:
                    if any(child.get(field) for field in value_fields if abs(child.get(field, 0)) > 0.005):
                        filtered_data.append(d)
                        break
    return filtered_data

def prepare_opening_closing(row):
    dr_or_cr = "debit" if row["root_type"] in ["Asset", "Equity", "Expense"] else "credit"
    reverse_dr_or_cr = "credit" if dr_or_cr == "debit" else "debit"

    for col_type in ["opening", "closing"]:
        valid_col = col_type + "_" + dr_or_cr
        reverse_col = col_type + "_" + reverse_dr_or_cr
        row[valid_col] -= row[reverse_col]
        if row[valid_col] < 0:
            row[reverse_col] = abs(row[valid_col])
            row[valid_col] = 0.0
        else:
            row[reverse_col] = 0.0

def hide_group_accounts(data):
    non_group_accounts_data = []
    for d in data:
        if not d.get("is_group_account"):
            d.update(indent=0)
            non_group_accounts_data.append(d)
    return non_group_accounts_data

# 辅助函数
def get_gl_entries(filters, accounting_dimensions):
    conditions = []
    values = []
    
    for key, value in filters.items():
        if key == "account":
            if isinstance(value, list):
                conditions.append(f"`tabGL Entry`.account in ({', '.join(['%s']*len(value))})")
                values.extend(value)
            else:
                conditions.append("`tabGL Entry`.account = %s")
                values.append(value)
        elif key == "fiscal_year":
            conditions.append("`tabGL Entry`.fiscal_year = %s")
            values.append(value)
        elif key == "to_fiscal_year":
            conditions.append("`tabGL Entry`.fiscal_year <= %s")
            values.append(value)
        elif key == "posting_date" and isinstance(value, list) and len(value) == 2:
            conditions.append("`tabGL Entry`.posting_date between %s and %s")
            values.extend(value)
        elif key == "is_cancelled":
            conditions.append("`tabGL Entry`.is_cancelled = %s")
            values.append(value)
    
    query = f"""
        SELECT * FROM `tabGL Entry`
        WHERE {' AND '.join(conditions)}
        ORDER BY posting_date
    """
    
    return frappe.db.sql(query, tuple(values), as_dict=True)

def get_dimension_with_children(doc_type, value):
    if not value:
        return []
    
    lft, rgt = frappe.db.get_value(doc_type, value, ["lft", "rgt"])
    if not lft or not rgt:
        return [value]
    
    return frappe.db.get_list(doc_type, 
        filters={"lft": [">=", lft], "rgt": ["<=", rgt]},
        pluck="name"
    )



