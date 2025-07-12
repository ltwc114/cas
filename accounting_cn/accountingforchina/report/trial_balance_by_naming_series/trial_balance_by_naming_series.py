# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

import frappe
import re
from collections import defaultdict
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, cstr, flt, formatdate, getdate

import erpnext
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
    get_accounting_dimensions,
    get_dimension_with_children,
)
from erpnext.accounts.report.financial_statements import (
    filter_accounts,
    filter_out_zero_value_rows,
    set_gl_entries_by_account,
)
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency

value_fields = (
    "opening_debit",
    "opening_credit",
    "debit",
    "credit",
    "closing_debit",
    "closing_credit",
)

# Cache for compiled regex patterns
pattern_cache = {}

def execute(filters=None):
    validate_filters(filters)
    data = get_data(filters)
    columns = get_columns(filters)
    return columns, data

def validate_filters(filters):
    if not filters.fiscal_year:
        frappe.throw(_("Fiscal Year {0} is required").format(filters.fiscal_year))

    fiscal_year = frappe.get_cached_value(
        "Fiscal Year", filters.fiscal_year, ["year_start_date", "year_end_date"], as_dict=True
    )
    if not fiscal_year:
        frappe.throw(_("Fiscal Year {0} does not exist").format(filters.fiscal_year))
    else:
        filters.year_start_date = getdate(fiscal_year.year_start_date)
        filters.year_end_date = getdate(fiscal_year.year_end_date)

    if not filters.from_date:
        filters.from_date = filters.year_start_date

    if not filters.to_date:
        filters.to_date = filters.year_end_date

    filters.from_date = getdate(filters.from_date)
    filters.to_date = getdate(filters.to_date)

    if filters.from_date > filters.to_date:
        frappe.throw(_("From Date cannot be greater than To Date"))

    if (filters.from_date < filters.year_start_date) or (filters.from_date > filters.year_end_date):
        frappe.msgprint(
            _("From Date should be within the Fiscal Year. Assuming From Date = {0}").format(
                formatdate(filters.year_start_date)
            )
        )

        filters.from_date = filters.year_start_date

    if (filters.to_date < filters.year_start_date) or (filters.to_date > filters.year_end_date):
        frappe.msgprint(
            _("To Date should be within the Fiscal Year. Assuming To Date = {0}").format(
                formatdate(filters.year_end_date)
            )
        )
        filters.to_date = filters.year_end_date

def get_data(filters=None):
    if not filters:
        filters = {}
    
    if 'doctype' not in filters:
        filters['doctype'] = 'GL Entry'
    
    accounts = frappe.db.sql(
        """select name, account_number, parent_account, account_name, root_type, report_type, lft, rgt
        from `tabAccount` where company=%s order by lft""",
        filters.company,
        as_dict=True,
    )
    company_currency = filters.presentation_currency or erpnext.get_company_currency(filters.company)

    ignore_is_opening = frappe.db.get_single_value(
        "Accounts Settings", "ignore_is_opening_check_for_reporting"
    )

    if not accounts:
        return None

    accounts, accounts_by_name, parent_children_map = filter_accounts(accounts)

    gl_entries_by_account = {}

    opening_balances = get_opening_balances(filters, ignore_is_opening)

    if filters.project:
        filters.project = [filters.project]

    set_gl_entries_by_account(
        filters.company,
        filters.from_date,
        filters.to_date,
        filters,
        gl_entries_by_account,
        root_lft=None,
        root_rgt=None,
        ignore_closing_entries=not flt(filters.with_period_closing_entry_for_current_period),
        ignore_opening_entries=True,
        group_by_account=True,
    )

    group_by = []
    if filters.get("group_by_company"):
        group_by.append("company")
    if filters.get("group_by_period"):
        group_by.append("period")
    if filters.get("group_by_type"):
        group_by.append("type")
        
    pattern = filters.get("naming_series_pattern", ".{company}.-type-.YYMM")
    dimension_values = defaultdict(set)

    filtered_gl_entries = filter_gl_by_naming_series(
        gl_entries_by_account, 
        pattern, 
        group_by,
        dimension_values
    )
    
    calculate_values(
        accounts,
        filtered_gl_entries,
        opening_balances,
        filters.get("show_net_values"),
        ignore_is_opening=ignore_is_opening,
        group_by=group_by,
        dimension_values=dimension_values
    )
    
    accumulate_values_into_parents(accounts, accounts_by_name, group_by)

    data = prepare_data(accounts, filters, parent_children_map, company_currency, dimension_values)
    data = filter_out_zero_value_rows(
        data, parent_children_map, show_zero_values=filters.get("show_zero_values")
    )

    return data

def parse_group_by_fields(filters):
    group_by = []
    if filters.get("group_by_company"):
        group_by.append("company")
    if filters.get("group_by_period"):
        group_by.append("period")
    if filters.get("group_by_type"):
        group_by.append("type")
    return group_by

def filter_gl_by_naming_series(gl_entries_by_account, pattern, group_by, dimension_values):
    filtered = {}
    regex_pattern = get_compiled_pattern(pattern)
    
    for account, entries in gl_entries_by_account.items():
        grouped_entries = []
        for entry in entries:
            group_values = parse_voucher_no(entry.voucher_no, regex_pattern, group_by)
            if group_values:
                entry.group_values = group_values
                grouped_entries.append(entry)
                
                for dim in group_by:
                    value = group_values.get(dim)
                    if value:
                        dimension_values[dim].add(value)
        
        if grouped_entries:
            filtered[account] = grouped_entries
    
    return filtered

def get_compiled_pattern(pattern):
    if pattern in pattern_cache:
        return pattern_cache[pattern]
    
    # Escape the pattern and replace placeholders with regex capture groups
    escaped = re.escape(pattern)
    escaped = escaped.replace(r"\{company\}", r"(?P<company>[^\.]+)")
    escaped = escaped.replace(r"\{type\}", r"(?P<type>[^\.]+)")
    escaped = escaped.replace(r"\{period\}", r"(?P<period>\d{4,6})")
    
    compiled = re.compile(escaped)
    pattern_cache[pattern] = compiled
    return compiled

def parse_voucher_no(voucher_no, pattern, group_by):
    if not pattern:
        return None
        
    match = pattern.match(voucher_no)
    if not match:
        return None
        
    group_dict = match.groupdict()
    return {dim: group_dict.get(dim) for dim in group_by if dim in group_dict and group_dict[dim] is not None}

def get_opening_balances(filters, ignore_is_opening):
    balance_sheet_opening = get_rootwise_opening_balances(filters, "Balance Sheet", ignore_is_opening)
    pl_opening = get_rootwise_opening_balances(filters, "Profit and Loss", ignore_is_opening)

    balance_sheet_opening.update(pl_opening)
    return balance_sheet_opening

def get_rootwise_opening_balances(filters, report_type, ignore_is_opening):
    gle = []

    last_period_closing_voucher = ""
    ignore_closing_balances = frappe.db.get_single_value(
        "Accounts Settings", "ignore_account_closing_balance"
    )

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
            Sum(closing_balance.debit).as_("debit"),
            Sum(closing_balance.credit).as_("credit"),
            Sum(closing_balance.debit_in_account_currency).as_("debit_in_account_currency"),
            Sum(closing_balance.credit_in_account_currency).as_("credit_in_account_currency"),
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
        convert_to_presentation_currency(gle, get_currency(filters))

    return gle

def calculate_values(accounts, gl_entries_by_account, opening_balances, show_net_values, 
                    ignore_is_opening=0, group_by=None, dimension_values=None):
    group_by = group_by or []
    dimension_values = dimension_values or {}
    
    for d in accounts:
        # Initialize standard fields
        for field in value_fields:
            d[field] = 0.0
            
        # Initialize dimension fields
        for dim in group_by:
            d[f"{dim}_debit"] = 0.0
            d[f"{dim}_credit"] = 0.0

        # Add opening balances
        d["opening_debit"] = opening_balances.get(d.name, {}).get("opening_debit", 0)
        d["opening_credit"] = opening_balances.get(d.name, {}).get("opening_credit", 0)

        # Process GL entries
        for entry in gl_entries_by_account.get(d.name, []):
            if cstr(entry.is_opening) != "Yes" or ignore_is_opening:
                d["debit"] += flt(entry.debit)
                d["credit"] += flt(entry.credit)
                
                # Accumulate by dimension
                if hasattr(entry, 'group_values'):
                    for dim in group_by:
                        if dim in entry.group_values:
                            d[f"{dim}_debit"] += flt(entry.debit)
                            d[f"{dim}_credit"] += flt(entry.credit)

        # Calculate closing
        d["closing_debit"] = d["opening_debit"] + d["debit"]
        d["closing_credit"] = d["opening_credit"] + d["credit"]

        if show_net_values:
            prepare_opening_closing(d)

def accumulate_values_into_parents(accounts, accounts_by_name, group_by):
    for d in reversed(accounts):
        if d.parent_account:
            parent = accounts_by_name[d.parent_account]
            
            # Accumulate standard fields
            for field in value_fields:
                parent[field] = parent.get(field, 0) + d[field]
                
            # Accumulate dimension fields
            for dim in group_by:
                parent[f"{dim}_debit"] = parent.get(f"{dim}_debit", 0) + d.get(f"{dim}_debit", 0)
                parent[f"{dim}_credit"] = parent.get(f"{dim}_credit", 0) + d.get(f"{dim}_credit", 0)

def prepare_data(accounts, filters, parent_children_map, company_currency, dimension_values):
    data = []
    merge = filters.get("merge_debit_credit", 0)
    by_series = filters.get("by_naming_series", 0)
    group_by = parse_group_by_fields(filters)
    
    for d in accounts:
        if parent_children_map.get(d.account) and filters.get("show_net_values"):
            prepare_opening_closing(d)

        row = {
            "account": d.name,
            "account_name": d.account_name,
            "parent_account": d.parent_account,
            "indent": d.indent,
            "currency": company_currency,
            "opening": d.opening_debit - d.opening_credit if merge else None,
            "closing": d.closing_debit - d.closing_credit if merge else None,
        }

        if merge:
            row["debit_credit"] = d.debit - d.credit
        else:
            row["debit"] = d.debit
            row["credit"] = d.credit

        # Add dimension fields
        if by_series and group_by:
            for dim in group_by:
                # For each unique value in this dimension, add debit and credit or net
                for value in sorted(dimension_values.get(dim, [])):
                    col_prefix = f"{dim}_{value}"
                    if merge:
                        net_value = d.get(f"{dim}_debit", 0) - d.get(f"{dim}_credit", 0)
                        row[f"{col_prefix}_net"] = net_value
                    else:
                        row[f"{col_prefix}_debit"] = d.get(f"{dim}_debit", 0)
                        row[f"{col_prefix}_credit"] = d.get(f"{dim}_credit", 0)

        data.append(row)

    # Calculate total row
    if data:
        total_row = {
            "account": "'" + _("Total") + "'",
            "account_name": "'" + _("Total") + "'",
            "currency": company_currency,
            "opening": 0.0,
            "closing": 0.0,
        }
        if merge:
            total_row["debit_credit"] = 0.0
        else:
            total_row["debit"] = 0.0
            total_row["credit"] = 0.0

        for d in accounts:
            if not d.parent_account:
                total_row["opening"] += (d.opening_debit - d.opening_credit) if merge else 0
                total_row["closing"] += (d.closing_debit - d.closing_credit) if merge else 0
                if merge:
                    total_row["debit_credit"] += (d.debit - d.credit)
                else:
                    total_row["debit"] += d.debit
                    total_row["credit"] += d.credit

        data.append(total_row)

    return data

def get_columns(filters):
    columns = [
        {
            "fieldname": "account",
            "label": _("Account"),
            "fieldtype": "Link",
            "options": "Account",
            "width": 300,
        },
        {
            "fieldname": "account_name",
            "label": _("Account Name"),
            "fieldtype": "Data",
            "width": 200,
        },
        {
            "fieldname": "currency",
            "label": _("Currency"),
            "fieldtype": "Link",
            "options": "Currency",
            "hidden": 1,
        }
    ]
    
    merge = filters.get("merge_debit_credit", 0)
    by_series = filters.get("by_naming_series", 0)
    group_by = parse_group_by_fields(filters)
    
    # Opening and Closing columns
    columns.extend([
        {
            "fieldname": "opening",
            "label": _("Opening"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        }
    ])
    
    # Dynamic dimension columns
    if by_series and group_by:
        for dim in group_by:
            # In a real implementation, we'd get actual values from dimension_values
            # For simplicity, we assume there will be values
            columns.append({
                "fieldname": f"{dim}_values",
                "label": _(f"{dim.capitalize()} Values"),
                "fieldtype": "Data",
                "width": 150,
            })
    
    # Debit/Credit columns
    if merge:
        columns.append({
            "fieldname": "debit_credit",
            "label": _("Debit/Credit"),
            "fieldtype": "Currency",
            "options": "currency",
            "width": 120,
        })
    else:
        columns.extend([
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
            }
        ])
    
    # Closing column
    columns.append({
        "fieldname": "closing",
        "label": _("Closing"),
        "fieldtype": "Currency",
        "options": "currency",
        "width": 120,
    })
    
    return columns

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