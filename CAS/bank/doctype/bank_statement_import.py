import frappe
from frappe import _
from frappe.utils import getdate, flt, now_datetime
import pandas as pd
import os
from typing import List, Dict, Any, Tuple

class BankStatementImport:
    def __init__(self, file_path: str, company: str, bank_account: str, bank_name: str, 
                 config: Dict[str, Any], history: bool = False):
        self.file_path = file_path
        self.company = company
        self.bank_account = bank_account
        self.bank_name = bank_name
        self.config = config
        self.history = history
        self.file_ext = os.path.splitext(file_path)[1].lower()
        self.bank_config = self.get_bank_config()
        
    def get_bank_config(self) -> Dict[str, Any]:
        """从配置中获取银行特定的导入规则"""
        # 假设config是一个字典，键为银行名称，值为配置项
        return self.config.get(self.bank_name, {})
        
    def import_statement(self) -> Tuple[int, float]:
        """执行银行对账单导入"""
        start_time = now_datetime()
        imported_rows = 0
        
        try:
            # 根据文件扩展名选择解析方法
            if self.file_ext == '.csv':
                df = self._read_csv_file()
            elif self.file_ext in ['.xlsx', '.xls']:
                df = self._read_excel_file()
            else:
                frappe.throw(_("不支持的文件格式: {0}").format(self.file_ext))
                
            # 处理数据
            processed_data = self._process_data(df)
            
            # 导入到ERPNext
            imported_rows = self._insert_to_erpnext(processed_data)
            
            end_time = now_datetime()
            time_taken = (end_time - start_time).total_seconds()
            
            return imported_rows, time_taken
            
        except Exception as e:
            frappe.log_error(title="银行对账单导入失败", message=str(e))
            raise
            
    def _read_csv_file(self) -> pd.DataFrame:
        """读取CSV格式的银行对账单"""
        # 获取配置中的CSV选项
        csv_options = self.bank_config.get('csv_options', {})
        delimiter = csv_options.get('delimiter', ',')
        encoding = csv_options.get('encoding', 'utf-8')
        
        # 读取文件
        return pd.read_csv(
            self.file_path, 
            delimiter=delimiter,
            encoding=encoding,
            skiprows=self.bank_config.get('skip_rows', 0),
            nrows=self.bank_config.get('max_rows', None)
        )
        
    def _read_excel_file(self) -> pd.DataFrame:
        """读取Excel格式的银行对账单"""
        # 获取配置中的Excel选项
        excel_options = self.bank_config.get('excel_options', {})
        sheet_name = excel_options.get('sheet_name', 0)
        
        # 读取文件
        return pd.read_excel(
            self.file_path,
            sheet_name=sheet_name,
            skiprows=self.bank_config.get('skip_rows', 0),
            nrows=self.bank_config.get('max_rows', None)
        )
        
    def _process_data(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """处理数据并转换为ERPNext格式"""
        processed_data = []
        
        # 获取列映射配置
        column_mapping = self.bank_config.get('column_mapping', {})
        
        # 获取日期格式配置
        date_format = self.bank_config.get('date_format', 'yyyy-mm-dd')
        
        # 遍历数据行
        for _, row in df.iterrows():
            try:
                # 提取数据
                transaction_date = self._parse_date(row.get(column_mapping.get('date')), date_format)
                description = row.get(column_mapping.get('description'), '')
                reference = row.get(column_mapping.get('reference'), '')
                debit = flt(row.get(column_mapping.get('debit'), 0))
                credit = flt(row.get(column_mapping.get('credit'), 0))
                balance = flt(row.get(column_mapping.get('balance'), 0))
                
                # 确定交易类型
                transaction_type = "Debit" if debit > 0 else "Credit" if credit > 0 else "None"
                
                # 构建数据项
                data_item = {
                    'company': self.company,
                    'bank_account': self.bank_account,
                    'transaction_date': transaction_date,
                    'description': description,
                    'reference': reference,
                    'debit': debit,
                    'credit': credit,
                    'balance': balance,
                    'transaction_type': transaction_type,
                    'import_date': now_datetime(),
                    'source_file': os.path.basename(self.file_path)
                }
                
                processed_data.append(data_item)
                
            except Exception as e:
                frappe.log_error(title="处理银行对账单行失败", message=str(e))
                # 继续处理下一行
        
        return processed_data
        
    def _parse_date(self, date_value: Any, date_format: str) -> str:
        """解析日期值为标准格式"""
        if pd.isna(date_value):
            return ''
            
        try:
            # 尝试将日期转换为标准格式
            if isinstance(date_value, str):
                # 使用frappe的日期解析功能
                return getdate(date_value).strftime('%Y-%m-%d')
            elif isinstance(date_value, pd.Timestamp):
                return date_value.strftime('%Y-%m-%d')
            else:
                # 尝试其他格式
                return getdate(str(date_value)).strftime('%Y-%m-%d')
                
        except Exception:
            # 如果解析失败，返回空字符串或默认值
            return ''
            
    def _insert_to_erpnext(self, data: List[Dict[str, Any]]) -> int:
        """将处理后的数据插入到ERPNext中"""
        inserted_count = 0
        
        for item in data:
            try:
                # 创建银行对账单条目
                bank_entry = frappe.get_doc({
                    'doctype': 'Bank Transaction',
                    **item
                })
                
                # 保存文档
                bank_entry.insert(ignore_permissions=True)
                inserted_count += 1
                
            except Exception as e:
                frappe.log_error(title="插入银行对账单条目失败", message=str(e))
                # 继续处理下一条目
        
        # 提交所有插入的文档
        frappe.db.commit()
        
        return inserted_count

@frappe.whitelist()
def import_bank_statement(file_url: str, company: str, bank_account: str, bank_name: str, 
                         config: str = None, history: bool = False) -> Dict[str, Any]:
    """处理银行对账单导入的API接口"""
    try:
        # 获取文件路径
        file_doc = frappe.get_doc('File', {'file_url': file_url})
        file_path = frappe.get_site_path('private', 'files', file_doc.file_name)
        
        # 解析配置
        config_dict = frappe.parse_json(config) if config else {}
        
        # 创建导入器实例
        importer = BankStatementImport(
            file_path=file_path,
            company=company,
            bank_account=bank_account,
            bank_name=bank_name,
            config=config_dict,
            history=history
        )
        
        # 执行导入
        rows_imported, time_taken = importer.import_statement()
        
        return {
            'success': True,
            'rows_imported': rows_imported,
            'time_taken': time_taken,
            'message': _('成功导入 {0} 条银行对账单记录').format(rows_imported)
        }
        
    except Exception as e:
        frappe.log_error(title="银行对账单导入失败", message=str(e))
        return {
            'success': False,
            'error': str(e),
            'message': _('银行对账单导入失败: {0}').format(str(e))
        }