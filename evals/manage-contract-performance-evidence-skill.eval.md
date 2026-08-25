# Evaluation: manage-contract-performance-evidence-skill

## Binary checks

- Cloud preparation without explicit confirmation exits nonzero before creating the workspace.
- An obligation without a trigger fact never receives an invented due date or ICS event.
- An unconfirmed evidence match cannot be saved as `已完成`.
- Incremental update produces V2 without overwriting V1.
- Contract, invoice, and payment amounts retain currency and tax basis and the unpaid difference is deterministic.

## Golden cases

1. `tests/fixtures/服务合同.txt`: build a V1 ledger with delivery, acceptance, and payment dependencies.
2. `tests/fixtures/首期发票.txt`: update V1; invoice is matched but payment stays pending and evidence gaps remain.
3. A prior ledger with a missing `_机器状态` sheet: reject incremental update. `split: test`
