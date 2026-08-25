# 中国商事合同履约管理与证据台账 Skill

`manage-contract-performance-evidence-skill` 从单份中国商事合同及附件建立可持续更新的履约台账。它把合同义务、前置条件、实际履行、发票与付款、期限、材料来源和纠纷证据缺口放在同一套中文XLSX中，并生成可导入日历的ICS提醒。

## 核心能力

- 首次从合同提取付款、交付、验收、开票、通知、续约等义务及依赖关系。
- 以上一版台账和新增单据持续更新，生成V2、V3等新版本，不覆盖历史。
- 对合同应付、发票和付款流水进行三方金额核对。
- 未经确认的材料匹配不能直接成为“已完成”；缺少触发事实不生成虚假截止日。
- 始终维护义务—证据矩阵、风险和补证缺口，为潜在纠纷保留来源定位。

## 输入与输出

输入支持DOCX、PDF、XLSX、图片、TXT和Markdown。扫描件、图片需要本地OCR取得可靠文本。输出为：

- `<合同名称>_履约管理台账_V版本号.xlsx`
- `<合同名称>_履约提醒_V版本号.ics`

## 安装

```bash
python3 -m pip install -r requirements.txt
./install.sh --platform codex
```

Claude Code可将仓库作为Marketplace加入后安装；Copilot和通用Agent Skills目录分别使用`--platform copilot`和`--platform universal`。

## 使用

```text
/manage-contract-performance-evidence-skill
请从这份服务合同建立甲方履约台账，并生成待办提醒。
```

后续提交上一版台账以及发票、付款回单、验收单等新增材料，即可生成下一版本。

## 验证

```bash
python3 -m unittest discover -s tests -v
python3 scripts/run_evals.py --validate
python3 scripts/check_pipeline.py .
```

本Skill不修改合同、不认定材料真实性或司法采信力，不替代财务、审计或律师意见。输出可能包含商业秘密和个人信息，请限制访问。

## License

MIT
