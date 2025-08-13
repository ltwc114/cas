# Copyright (c) 2024, Vnimy and contributors
# For license information, please see license.txt

import frappe
import re
import traceback
from frappe.utils import flt
from frappe.model.document import Document
from accounting_cn.utils import get_ofd_xml, extract_amount

class ImportOFD(Document):
    def validate(self):
        """在文档验证时自动处理OFD文件并生成凭证"""
        try:
            self.parse_ofd()
            if self.contents:
                self.match_template()
                if self.ofd_template:
                    self.make_journal_entry()
        except Exception as e:
            frappe.log_error(title="OFD导入失败", message=frappe.get_traceback())
            frappe.throw(f"OFD处理失败: {str(e)}")

    def parse_ofd(self):
        """解析OFD文件并提取内容字段"""
        self.contents = []
        self.ofd_template = ''
        self.journal_entry = ''
        
        # 获取附件URL
        if not self.attach:
            self.attach = frappe.db.get_value('File', {
                'attached_to_doctype': self.doctype,
                'attached_to_name': self.name
            }, 'file_url')

        # 检查是否有OFD附件
        if not self.attach or not self.attach.lower().endswith('.ofd'):
            return

        # 解析OFD文件
        try:
            content = get_ofd_xml(self.attach)
            if content and hasattr(content, 'items') and callable(content.items):
                for k, v in content.items():
                    # 跳过金额字段的货币符号
                    if 'Amount' in k and v == '¥':
                        continue
                    
                    # 处理列表值
                    if isinstance(v, list):
                        v = v[0] if v else ''
                    
                    self.append('contents', {
                        'field_name': k,
                        'field_value': v or ''
                    })
            else:
                frappe.msgprint(f'解析OFD文件失败，未找到有效内容')
                
        except Exception as e:
            frappe.log_error(title="OFD解析错误", message=frappe.get_traceback())
            frappe.msgprint(f'解析OFD文件时出错: {str(e)}')

    def match_template(self):
        """根据提取的内容匹配OFD模板"""
        if not self.contents:
            return

        try:
            # 获取所有OFD模板
            templates = frappe.get_all('OFD Template', 
                fields=['name', 'match_condition'], as_list=1)
            
            # 构建上下文数据
            context = {r.field_name: r.field_value for r in self.contents}
            
            # 匹配第一个满足条件的模板
            for template_name, match_condition in templates:
                if not match_condition:
                    continue
                    
                try:
                    if frappe.safe_eval(match_condition, None, context):
                        self.ofd_template = template_name
                        break
                except Exception as e:
                    frappe.log_error(
                        title=f"OFD模板匹配失败: {template_name}", 
                        message=traceback.format_exc()
                    )
                    
        except Exception as e:
            frappe.log_error(title="OFD模板处理错误", message=frappe.get_traceback())
            frappe.msgprint(f'匹配OFD模板时出错: {str(e)}')

    def get_created_journal_entry(self, template_doc, ofd_doc):
        """检查是否已创建相同参考号的日记账凭证"""
        cheque_no = self._render_value(template_doc.cheque_no, ofd_doc)
        if not cheque_no:
            return None
            
        return frappe.db.get_value('Journal Entry', {
            'cheque_no': cheque_no, 
            'docstatus': ('<', 2)
        })

    def make_journal_entry(self):
        """创建日记账凭证"""
        if not self.ofd_template:
            return

        try:
            template_doc = frappe.get_doc('OFD Template', self.ofd_template)
            ofd_doc = {r.field_name: r.field_value for r in self.contents}
            ofd_doc['doc'] = frappe._dict(ofd_doc)  # 支持通过doc.field方式获取字段值
            
            # 检查是否已创建凭证
            journal_entry_name = self.get_created_journal_entry(template_doc, ofd_doc)
            if journal_entry_name:
                self.message = f'日记账凭证 {journal_entry_name} 已经创建过了'
                self.journal_entry = journal_entry_name
                return

            # 创建新的日记账凭证
            je_doc = frappe.new_doc("Journal Entry")
            
            # 设置主表字段
            main_fields = [
                f.fieldname for f in template_doc.meta.fields 
                if f.fieldtype in ['Data', 'Check', 'Link'] 
                and f.fieldname not in ('name', 'template_code', 'template_name')
            ]
            
            for field in main_fields:
                value = self._render_value(template_doc.get(field), ofd_doc)
                if value is not None:
                    je_doc.set(field, value)

            # 设置明细行
            for row in template_doc.accounts:
                je_row_dict = frappe._dict()
                
                for field in row.meta.get_fieldnames_with_value():
                    value = self._render_value(row.get(field), ofd_doc)
                    
                    # 处理金额字段
                    if (('debit' in field or 'credit' in field) or field == 'exchange_rate') and value:
                        value = flt(extract_amount(value))
                        
                    if value is not None:
                        je_row_dict[field] = value
                
                if je_row_dict.get('account'):
                    je_doc.append('accounts', je_row_dict)

            # 自动处理圆整差异
            auto_round_off_account(je_doc)
            
            # 插入凭证
            je_doc.insert(ignore_permissions=1)
            self.journal_entry = je_doc.name
            
            # 关联附件
            if self.attach:
                frappe.get_doc({
                    'doctype': 'File',
                    'file_url': self.attach,
                    'attached_to_doctype': je_doc.doctype,
                    'attached_to_name': je_doc.name
                }).insert(ignore_permissions=1)
                
            self.message = f'日记账凭证 {self.journal_entry} 创建成功'
            
        except Exception as e:
            frappe.log_error(title="日记账凭证创建失败", message=frappe.get_traceback())
            frappe.msgprint(f'创建日记账凭证时出错: {str(e)}')

    def _render_value(self, value, context):
        """安全渲染模板值"""
        if not value or not isinstance(value, str) or '{{' not in value:
            return value
            
        try:
            return frappe.render_template(value, context)
        except Exception:
            frappe.log_error(
                title="模板渲染错误", 
                message=f"值: {value}\n上下文: {context}"
            )
            return value

def auto_round_off_account(doc):
    """
    处理因汇率转换产生的圆整差异，自动添加圆整差异行
    """
    if not (doc.company and doc.multi_currency):
        return

    doc.set_amounts_in_company_currency()
    doc.set_total_debit_credit()
    
    if doc.difference and abs(doc.difference) < 0.5:
        round_off_account = frappe.db.get_value('Company', doc.company, 'round_off_account')
        if round_off_account:
            debit_or_credit = 'credit' if doc.difference > 0 else 'debit'
            doc.append('accounts', {
                'account': round_off_account,
                f'{debit_or_credit}_in_account_currency': abs(doc.difference),
                debit_or_credit: abs(doc.difference)
            })