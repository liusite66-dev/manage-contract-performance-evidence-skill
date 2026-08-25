# 分析JSON结构

顶层必须为对象。首次建账必须提供`contract`和`obligations`；增量更新应继承旧状态并提交完整的新状态。

```json
{
  "contract": {"name":"云服务合同","contract_id":"CTR-001","party_a":"甲公司","party_b":"乙公司","type":"服务","currency":"CNY","tax_basis":"含税"},
  "obligations": [{"id":"OB-001","category":"付款","title":"支付首期款","responsible_party":"甲方","counterparty":"乙方","condition":"收到合规发票","trigger_fact":"验收完成","due_rule":"验收后10日","due_date":"2026-09-10","calculable":true,"amount":"100000.00","currency":"CNY","tax_basis":"含税","status":"待履行","required_evidence":"发票；付款回单","source_locator":"主合同第5条"}],
  "dependencies": [{"from_id":"OB-002","to_id":"OB-001","relation":"验收完成后触发付款"}],
  "materials": [{"id":"EV-001","name":"增值税发票","type":"发票","source_file":"发票.pdf","locator":"第1页","formed_at":"2026-08-20","summary":"价税合计100000元","ocr_review_required":false,"risk":""}],
  "performance_events": [{"id":"PE-001","obligation_id":"OB-001","date":"2026-08-21","fact":"收到发票","evidence_ids":"EV-001","confirmed_by_user":false}],
  "evidence_matrix": [{"obligation_id":"OB-001","condition_and_deadline":"收到发票后付款","performance_fact":"已收到发票","evidence_ids":"EV-001","status":"履行中","gap":"付款记录缺失"}],
  "reconciliation": [{"id":"RC-001","obligation_id":"OB-001","batch":"首期","contract_amount":"100000.00","invoice_amount":"100000.00","paid_amount":"0.00","currency":"CNY","tax_basis":"含税","difference":"100000.00","result":"待付款","evidence_ids":"EV-001"}],
  "timeline": [], "risks": [], "gaps": [], "legal_sources": [], "processing_records": []
}
```

金额字段用十进制字符串。日期用`YYYY-MM-DD`；未知留空。`confirmed_by_user`只能在用户明确确认后为true。不同币种分别形成核对行。

`risks`字段：`id, obligation_id, level, issue, reason, action, source_locator`。`gaps`字段：`id, obligation_id, missing_fact, suggested_material, holder, acquisition, priority`。`legal_sources`字段：`issue_id, source_type, source_name, title, article, version, record_id, url, checked_at, application, conflict_status`。
