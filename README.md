### CAS: China Accounting Standard

**基于中国会计准则（CAS）的<br>会计数据价值链：结账（Closure）、凭证（Accounting）、报表（Statements）和归档（Archive）** 

#### CAS（中国会计准则）三套科目表

|json文件   |准则   |政策原文   |
|---|---|---|
|cn_cnpo_chart_of_accounts2025.json |民间非营利组织会计制度 |https://kjs.mof.gov.cn/zhengcefabu/202501/P020250207583354447746.pdf |
|cn_norm_chart_of_accounts2024.json |企业会计准则（一般企业） |https://kjs.mof.gov.cn/zhengcefabu/201905/P020190510359607790104.pdf |
|cn_smes_chart_of_accounts2024.json |小企业会计准则 |https://kjs.mof.gov.cn/zhengcefabu/201111/P020111118325852734144.pdf |

#### 【Closure】

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/trial_balance_simple_cn">凭证汇总</a>：试算平衡表增加分凭证字

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/trial_balance_cn">试算平衡</a>：将累计借贷方发生额分期

- 关账预检：账实/账证/账账/账表核对表

#### 【Accounting】

- 事项会计：通过Journal Entry Template配置主要事项核算分录模板

- 日清日结：通过导入银行交易明细、<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/doctype/tax_invoice_import_tool">全量发票明细</a>自动生成<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/payment_ledger_report">结算日报</a>

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/doctype/budget">预算编制</a>：编制预算同时建立<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/doctype/fixed_expense_table">预提费用</a>台账（每月运行任务）

#### 【Statements】

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/financial_statements_cn">比较财务报表</a>（<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/consolidated_financial_statement_cn">合并财务报表</a>、
<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/balance_sheet_cn">资产负债表</a>、<a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/profit_and_loss_statement_cn">利润表</a>、现金流量表）

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/disclosure_details_cn">附注披露</a>：应收账款账龄表、应付职工薪酬明细表、应交税费明细表、利润分配表等

- <a href="https://gitee.com/feesow/ShudouCN/tree/v15/cas/cas/report/budget_variance_report_cn">预算反馈</a>：通过期间分解（YTD+BOY+RoFo）跟踪预算进度

#### 【Archive】(in development)
——工商、税务、财政——

- 登记档案查阅 
- 企业年报归档 
- 客户准入建档 
- 纳税申报归档 
- 留存备查资料 
- 审计抽查资料 
- 项目申报资料 