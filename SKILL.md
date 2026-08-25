---
name: manage-contract-performance-evidence-skill
description: Build and incrementally update a Chinese commercial-contract performance ledger from a contract, attachments, invoices, payment records, bank statements, delivery or acceptance records, notices, correspondence, and prior ledger XLSX files. Use when a party, lawyer, procurement, finance, sales, or contract-management team needs a Chinese XLSX and ICS showing contractual obligations, dependencies, due dates, performance status, invoice-payment-contract reconciliation, risks, and dispute evidence gaps. Supports DOCX, PDF, XLSX, images, TXT, and Markdown. Does not modify source files, authenticate evidence, or make judicial admissibility findings.
license: MIT
metadata:
  author: liusite66-dev
  version: 1.0.0
  created: 2026-08-25
  last_reviewed: 2026-08-25
  review_interval_days: 180
---

# /manage-contract-performance-evidence-skill

持续维护单份中国商事合同及附件的履约状态，同时为潜在纠纷沉淀可追溯证据。

## 安全门

1. 先说明当前处理环境是本地还是云端。
2. 云端环境必须取得用户对读取原始材料的明确知情确认，并建议优先提供脱敏材料。未确认时不得运行准备命令。
3. 不修改原文件，不回显不必要的敏感原文。报告仍可能包含商业秘密，交付时提示限制访问。
4. 付费法律数据库只在用户合法授权后调用；不得索取或保存账号、密码、Cookie或Token。

## 首次建账

1. 取得合同名称、分析立场及文件角色。主合同只能有一份，附件可包含SOW、订单、报价单。
2. 运行：

```bash
python3 scripts/run_pipeline.py initialize --contract FILE --attachments FILE... \
  --perspective party_a --workspace TEMP_DIR \
  --processing-environment cloud --privacy-confirmed
```

3. 读取输出的`performance-bundle.json`和临时Markdown。
4. Read `references/analysis-schema.md` for the required analysis JSON, 据此抽取合同概览、义务、依赖、期限、材料要求和风险。区分合同约定、用户陈述和材料印证。
5. 对需要计算的期限调用`chinese-law-deadline-skill`；没有触发事实时将`calculable`置为`false`，不得推定日期。
6. 仅对争议、高风险或需确定法律效果的事项检索。Read `references/source-policy.md` for source precedence, 先提示可使用用户授权的法律数据库MCP/API；未提供或失败时使用官方公网。
7. 提交分析JSON：

```bash
python3 scripts/run_pipeline.py report --case-bundle TEMP_DIR/performance-bundle.json \
  --analysis-json analysis.json --output-dir OUTPUT_DIR --cleanup
```

## 增量更新

1. 使用本Skill生成的上一版XLSX及新增材料运行：

```bash
python3 scripts/run_pipeline.py update --ledger 上一版履约管理台账.xlsx \
  --evidence FILE... --workspace TEMP_DIR \
  --processing-environment cloud --privacy-confirmed
```

2. 读取旧状态和新增材料，保留未受影响的义务；更新材料清单、实际履行、金额核对、时间线、风险和证据缺口。
3. 材料匹配后最高只能标记`已履行待核验`。只有确定性字段完全一致且满足全部条件，或分析JSON记录用户明确确认，才能标记`已完成`。
4. 合同应付、发票、付款流水按义务、批次、币种和含税口径三方核对；不同币种不得直接相加。
5. 报告命令生成下一版本XLSX和ICS，绝不覆盖旧台账。

## 强制约束

- 状态只能是：`未触发`、`待履行`、`履行中`、`部分履行`、`已履行待核验`、`已完成`、`已逾期`、`存在争议`、`无法判断`。
- 一份台账只管理一份主合同及其附件。合同标识不一致时停止更新。
- 五层矩阵固定为：合同义务 → 履行条件与期限 → 实际履行事实 → 对应材料及来源 → 状态与证据缺口。
- OCR内容必须标记待人工复核；定位不稳定时写“页码待人工确认”。
- 不声称单据真实、付款有效或材料必然被仲裁庭、法院采信。
- 不直接操作银行、ERP、开票系统或日历，不计算诉讼时效，不修改合同或履行材料。

## Gotchas

- 旧台账的隐藏工作表`_机器状态`是增量更新的受控输入，不得手工删除或改名。
- ICS只包含已有确定日期的待办；`calculable=false`的义务不得产生日历事件。
- MarkItDown定位与原PDF页码可能不稳定，必须保留原文件名和定位说明。
- `已完成`是管理状态，不是审计、财务入账或司法认定。
