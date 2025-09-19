### China Accounting Standard

 **【CASA】基于中国会计准则的<br>会计数据价值链：结账、凭证、报表和归档** 

1、预设了三套科目表及两套报税报表格式

|json文件   |准则   |政策原文   |
|---|---|---|
|cn_cnpo_chart_of_accounts2025.json |民间非营利组织会计制度 |https://kjs.mof.gov.cn/zhengcefabu/202501/P020250207583354447746.pdf |
|cn_norm_chart_of_accounts2024.json |企业会计准则（一般企业） |https://kjs.mof.gov.cn/zhengcefabu/201905/P020190510359607790104.pdf |
|cn_smes_chart_of_accounts2024.json |小企业会计准则 |https://kjs.mof.gov.cn/zhengcefabu/201111/P020111118325852734144.pdf |

2、安装后创建公司时，点“会计”标签页，选择按“Standard Template”创建科目表再选择对应的标准模板

![输入图片说明](COA.png)

3、预设报表格式启用方式：
<pre>
① /app/ac_balancesheet_config/new-ac_balancesheet
- [版本]输入NORM或SMES（即公司科目表对应的一般企业会计准则或小企业会计准则）
- 点【配置税务格式】, 关闭(❎)Message弹窗
② /app/ac_balancesheet/new-ac_balancesheet
- 选择公司、报告日期、版本
- 点【生成报表】, 关闭(❎)Message弹窗
③ 点 CAS > AC_BalanceSheet链接即可查看
</pre>

#### 【Closure】

- <a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/trial_balance_simple_cn">凭证汇总</a>：试算平衡表增加分凭证字

#### 【Accounting】

- 事项会计：通过Journal Entry Template配置主要事项核算分录模板

- 日清日结：通过导入银行交易明细、<a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/doctype/tax_invoice_import_tool">全量发票明细</a>自动生成<a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/payment_ledger_report">结算日报</a>

- <a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/doctype/budget">预算编制</a>：编制预算同时建立<a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/doctype/fixed_expense_table">预提费用</a>台账（每月运行任务）

#### 【Statements】

- <a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/financial_statements_cn">比较财务报表</a>（资产负债表、<a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/profit_and_loss_statement_cn">利润表</a>、现金流量表）

- <a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/disclosure_details_cn">附注披露</a>：应收账款账龄表、应付职工薪酬明细表、应交税费明细表、利润分配表等


- <a href="https://gitee.com/feesow/ShudouCN/tree/ofd-v1/accounting_cn/accountingforchina/report/budget_variance_report_cn">预算反馈</a>：通过期间分解（YTD+BOY+RoFo）跟踪预算进度

#### 【Archive】(in development)
——工商、税务、财政——
- 登记档案查阅 
- 企业年报归档 
- 客户准入建档 
- 纳税申报归档 
- 留存备查资料 
- 审计抽查资料 
- 项目申报资料 