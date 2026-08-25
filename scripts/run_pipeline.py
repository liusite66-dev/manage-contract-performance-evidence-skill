#!/usr/bin/env python3
"""Prepare contract materials and render versioned performance-ledger XLSX/ICS files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SUPPORTED = {".docx", ".pdf", ".xlsx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".txt", ".md"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
PERSPECTIVES = {"party_a": "甲方", "party_b": "乙方", "neutral": "中立"}
STATUSES = {"未触发", "待履行", "履行中", "部分履行", "已履行待核验", "已完成", "已逾期", "存在争议", "无法判断"}
MARKER = ".contract-performance-workspace"
STATE_SHEET = "_机器状态"
SCHEMA = "contract-performance-ledger/v1"
W_NS = "http:" + "//schemas.openxmlformats.org/wordprocessingml/2006/main"


class PipelineError(RuntimeError):
    pass


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def reliable(text: str) -> bool:
    return len(re.sub(r"\s+", "", text)) >= 12 and "�" not in text


def read_json(path: str) -> Any:
    if path == "-":
        return json.load(sys.stdin)
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def validate_file(path: Path) -> None:
    if not path.is_file():
        raise PipelineError(f"文件不存在：{path}")
    if path.suffix.lower() not in SUPPORTED:
        raise PipelineError(f"不支持的文件格式：{path.suffix or '(无扩展名)'}")


def markitdown_text(path: Path) -> tuple[str, str]:
    try:
        from markitdown import MarkItDown
        converter = MarkItDown()
        method = getattr(converter, "convert_local", converter.convert)
        result = method(str(path))
        text = getattr(result, "markdown", None) or getattr(result, "text_content", None) or ""
        return text, "MarkItDown本地转换成功"
    except ImportError:
        return "", "未安装MarkItDown，使用格式专用回退"
    except Exception as exc:
        return "", f"MarkItDown转换失败：{type(exc).__name__}"


def native_chunks(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    chunks: list[dict[str, str]] = []
    if suffix in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if text:
            chunks.append({"locator": "全文", "text": text})
    elif suffix == ".docx":
        with zipfile.ZipFile(path) as package:
            root = ET.fromstring(package.read("word/document.xml"))
            for index, p in enumerate(root.findall(f".//{{{W_NS}}}p"), 1):
                text = "".join(node.text or "" for node in p.findall(f".//{{{W_NS}}}t")).strip()
                if text:
                    chunks.append({"locator": f"段落 {index}", "text": text})
    elif suffix == ".xlsx":
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            for sheet in book.worksheets:
                if sheet.title == STATE_SHEET:
                    continue
                for index, row in enumerate(sheet.iter_rows(values_only=True), 1):
                    values = [str(v).strip() for v in row if v is not None and str(v).strip()]
                    if values:
                        chunks.append({"locator": f"工作表“{sheet.title}”第 {index} 行", "text": " | ".join(values)})
        finally:
            book.close()
    elif suffix == ".pdf":
        try:
            from pypdf import PdfReader
            for index, page in enumerate(PdfReader(str(path)).pages, 1):
                text = (page.extract_text() or "").strip()
                if text:
                    chunks.append({"locator": f"第 {index} 页", "text": text})
        except Exception:
            pass
    return chunks


def extract(path: Path, role: str, workspace: Path) -> dict[str, Any]:
    text, note = markitdown_text(path)
    chunks = native_chunks(path)
    ocr = path.suffix.lower() in IMAGE_TYPES
    if not chunks and reliable(text):
        chunks = [{"locator": "提取文本（页码待人工确认）", "text": text.strip()}]
    if not chunks:
        raise PipelineError(f"无法可靠读取：{path.name}（{note}）。扫描件或图片请配置本地OCR后重试")
    ordinal = len(list(workspace.glob("material-*.md"))) + 1
    md_path = workspace / f"material-{ordinal:03d}.md"
    md_path.write_text(f"# {role} / {path.name}\n\n" + "\n\n".join(
        f"## {c['locator']}\n\n{c['text']}" for c in chunks
    ) + "\n", encoding="utf-8")
    os.chmod(md_path, 0o600)
    return {
        "role": role, "source_name": path.name, "source_path": str(path.resolve()),
        "source_sha256": digest(path), "format": path.suffix.lower(),
        "markdown_path": str(md_path), "locators": [c["locator"] for c in chunks],
        "processing_note": note, "ocr_review_required": ocr,
    }


def create_workspace(path: Path) -> Path:
    path = path.resolve()
    if path.exists() and any(path.iterdir()):
        raise PipelineError("工作目录必须不存在或为空")
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)
    (path / MARKER).write_text("temporary\n", encoding="ascii")
    return path


def cleanup(path: Path) -> None:
    path = path.resolve()
    if not (path / MARKER).is_file() or path in {Path("/").resolve(), Path.home().resolve()} or len(path.parts) < 4:
        raise PipelineError("拒绝清理未标记或过于宽泛的目录")
    shutil.rmtree(path)


def safety_gate(args: argparse.Namespace) -> None:
    if args.processing_environment == "cloud" and not args.privacy_confirmed:
        raise PipelineError("云端环境必须先取得用户对读取合同材料的明确知情确认")


def write_bundle(workspace: Path, payload: dict[str, Any]) -> int:
    output = workspace / "performance-bundle.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(output, 0o600)
    print(output)
    return 0


def initialize(args: argparse.Namespace) -> int:
    safety_gate(args)
    contract = Path(args.contract).expanduser().resolve()
    attachments = [Path(p).expanduser().resolve() for p in (args.attachments or [])]
    for path in [contract, *attachments]:
        validate_file(path)
    workspace = create_workspace(Path(args.workspace))
    try:
        materials = [extract(contract, "主合同", workspace)] + [extract(p, "附件/SOW/订单/报价单", workspace) for p in attachments]
        contract_seed = hashlib.sha256((materials[0]["source_sha256"] + "|" + "|".join(m["source_sha256"] for m in materials[1:])).encode()).hexdigest()[:16]
        return write_bundle(workspace, {
            "schema_version": SCHEMA, "operation": "initialize", "ledger_version": 1,
            "contract_seed": contract_seed, "perspective": args.perspective,
            "processing_environment": args.processing_environment,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "materials": materials, "previous_state": None,
        })
    except Exception:
        cleanup(workspace)
        raise


def load_state(ledger: Path) -> dict[str, Any]:
    try:
        book = load_workbook(ledger, read_only=True, data_only=True)
    except Exception as exc:
        raise PipelineError(f"旧台账无法读取：{type(exc).__name__}") from exc
    try:
        if STATE_SHEET not in book.sheetnames:
            raise PipelineError("旧台账缺少受控机器状态，不能增量更新")
        sheet = book[STATE_SHEET]
        parts = [str(row[0]) for row in sheet.iter_rows(min_row=2, values_only=True) if row and row[0] is not None]
        state = json.loads("".join(parts))
    except (json.JSONDecodeError, TypeError) as exc:
        raise PipelineError("旧台账机器状态损坏") from exc
    finally:
        book.close()
    if state.get("schema_version") != SCHEMA or not state.get("contract_seed") or not isinstance(state.get("analysis"), dict):
        raise PipelineError("旧台账状态版本或结构不受支持")
    return state


def update(args: argparse.Namespace) -> int:
    safety_gate(args)
    ledger = Path(args.ledger).expanduser().resolve()
    if not ledger.is_file() or ledger.suffix.lower() != ".xlsx":
        raise PipelineError("必须提供本Skill生成的上一版XLSX台账")
    state = load_state(ledger)
    evidence = [Path(p).expanduser().resolve() for p in args.evidence]
    if not evidence:
        raise PipelineError("增量更新至少需要一份新增履行材料")
    for path in evidence:
        validate_file(path)
    workspace = create_workspace(Path(args.workspace))
    try:
        materials = [extract(p, "新增履行材料", workspace) for p in evidence]
        return write_bundle(workspace, {
            "schema_version": SCHEMA, "operation": "update",
            "ledger_version": int(state["ledger_version"]) + 1,
            "contract_seed": state["contract_seed"], "perspective": state["perspective"],
            "processing_environment": args.processing_environment,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source_ledger": {"name": ledger.name, "path": str(ledger), "sha256": digest(ledger)},
            "materials": materials, "previous_state": state["analysis"],
        })
    except Exception:
        cleanup(workspace)
        raise


ARRAY_KEYS = ["obligations", "dependencies", "materials", "performance_events", "evidence_matrix", "reconciliation", "timeline", "risks", "gaps", "legal_sources", "processing_records"]


def rows(value: Any, key: str) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise PipelineError(f"analysis.{key}必须是对象数组")
    return value


def decimal_value(value: Any, field: str) -> Decimal:
    try:
        return Decimal(str(value or "0").replace(",", ""))
    except InvalidOperation as exc:
        raise PipelineError(f"{field}不是有效金额：{value}") from exc


def validate_analysis(analysis: Any, bundle: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(analysis, dict) or not isinstance(analysis.get("contract"), dict):
        raise PipelineError("analysis必须包含contract对象")
    contract = analysis["contract"]
    if not str(contract.get("name", "")).strip() or not str(contract.get("contract_id", "")).strip():
        raise PipelineError("contract必须包含name和contract_id")
    if bundle["operation"] == "update":
        previous = bundle["previous_state"].get("contract", {})
        if previous.get("contract_id") != contract.get("contract_id"):
            raise PipelineError("合同标识与旧台账不一致")
    for key in ARRAY_KEYS:
        analysis[key] = rows(analysis.get(key), key)
    ids = set()
    for item in analysis["obligations"]:
        item_id = str(item.get("id", "")).strip()
        if not item_id or item_id in ids:
            raise PipelineError("义务ID必须非空且唯一")
        ids.add(item_id)
        status = item.get("status")
        if status not in STATUSES:
            raise PipelineError(f"非法履约状态：{status}")
        calculable = item.get("calculable") is True
        if not calculable and item.get("due_date"):
            raise PipelineError(f"{item_id}不可计算却填写了截止日期")
        if status == "已完成":
            events = [x for x in analysis["performance_events"] if x.get("obligation_id") == item_id]
            deterministic = item.get("deterministic_match") is True
            confirmed = any(x.get("confirmed_by_user") is True for x in events)
            if not (deterministic or confirmed):
                raise PipelineError(f"{item_id}缺少确定性完全匹配或用户确认，不能标记已完成")
    for item in analysis["dependencies"]:
        if item.get("from_id") not in ids or item.get("to_id") not in ids:
            raise PipelineError("义务依赖引用了不存在的义务ID")
    for item in analysis["reconciliation"]:
        contract_amount = decimal_value(item.get("contract_amount"), "contract_amount")
        invoice_amount = decimal_value(item.get("invoice_amount"), "invoice_amount")
        paid_amount = decimal_value(item.get("paid_amount"), "paid_amount")
        expected = contract_amount - paid_amount
        supplied = decimal_value(item.get("difference"), "difference")
        if supplied != expected:
            raise PipelineError(f"核对差额错误：应为{expected}，收到{supplied}")
        if not item.get("currency") or not item.get("tax_basis"):
            raise PipelineError("金额核对必须记录币种和税费口径")
        item["invoice_variance"] = str(contract_amount - invoice_amount)
    return analysis


COLUMNS = {
    "义务台账": [("义务ID","id"),("类别","category"),("义务名称","title"),("责任方","responsible_party"),("相对方","counterparty"),("前置条件","condition"),("触发事实","trigger_fact"),("期限规则","due_rule"),("截止日期","due_date"),("可计算","calculable"),("合同金额","amount"),("币种","currency"),("税费口径","tax_basis"),("当前状态","status"),("所需凭证","required_evidence"),("合同来源定位","source_locator")],
    "履行流程": [("前置义务","from_id"),("后续义务","to_id"),("依赖关系","relation")],
    "材料清单": [("材料ID","id"),("材料名称","name"),("类型","type"),("来源文件","source_file"),("来源定位","locator"),("形成时间","formed_at"),("必要摘要","summary"),("OCR待复核","ocr_review_required"),("形式风险","risk")],
    "义务—证据矩阵": [("义务ID","obligation_id"),("履行条件与期限","condition_and_deadline"),("实际履行事实","performance_fact"),("对应材料","evidence_ids"),("覆盖状态","status"),("证据缺口","gap")],
    "付款与发票核对": [("核对ID","id"),("义务ID","obligation_id"),("批次","batch"),("合同应付","contract_amount"),("发票金额","invoice_amount"),("已付金额","paid_amount"),("币种","currency"),("税费口径","tax_basis"),("未付差额","difference"),("开票差额","invoice_variance"),("核对结果","result"),("对应材料","evidence_ids")],
    "时间线": [("日期","date"),("事件","event"),("义务ID","obligation_id"),("材料ID","evidence_ids"),("来源定位","source_locator")],
    "逾期与风险": [("风险ID","id"),("义务ID","obligation_id"),("等级","level"),("问题","issue"),("理由","reason"),("建议动作","action"),("来源定位","source_locator")],
    "证据缺口": [("缺口ID","id"),("义务ID","obligation_id"),("缺失事实","missing_fact"),("建议材料","suggested_material"),("可能持有人","holder"),("取得方式","acquisition"),("优先级","priority")],
    "法律依据": [("事项ID","issue_id"),("来源类型","source_type"),("来源名称","source_name"),("法律名称","title"),("条款","article"),("适用版本","version"),("记录标识","record_id"),("链接","url"),("检索时间","checked_at"),("适用说明","application"),("冲突状态","conflict_status")],
    "处理记录": [("对象","subject"),("状态","status"),("方式","method"),("说明","note")],
}


SHEET_KEYS = {"义务台账":"obligations","履行流程":"dependencies","材料清单":"materials","义务—证据矩阵":"evidence_matrix","付款与发票核对":"reconciliation","时间线":"timeline","逾期与风险":"risks","证据缺口":"gaps","法律依据":"legal_sources","处理记录":"processing_records"}


def cell(value: Any) -> Any:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value


def style_sheet(ws: Any) -> None:
    fill = PatternFill("solid", fgColor="1F4E78")
    side = Side(style="thin", color="D9E2F3")
    for c in ws[1]:
        c.fill, c.font, c.alignment = fill, Font(color="FFFFFF", bold=True), Alignment(horizontal="center", vertical="center")
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.border = Border(bottom=side)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in range(1, ws.max_column + 1):
        width = max((len(str(ws.cell(r, col).value or "")) for r in range(1, min(ws.max_row, 100) + 1)), default=8)
        ws.column_dimensions[get_column_letter(col)].width = min(max(width + 2, 10), 42)


def append_table(ws: Any, columns: list[tuple[str,str]], data: list[dict[str, Any]]) -> None:
    ws.append([x[0] for x in columns])
    for item in data:
        ws.append([cell(item.get(key, "")) for _, key in columns])
    style_sheet(ws)


def safe_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "合同"


def write_ics(path: Path, analysis: dict[str, Any]) -> None:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Contract Performance Ledger//CN"]
    for item in analysis["obligations"]:
        due = str(item.get("due_date", ""))
        if item.get("calculable") is not True or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due) or item.get("status") == "已完成":
            continue
        lines += ["BEGIN:VEVENT", f"UID:{item['id']}@contract-performance-ledger", f"DTSTAMP:{now}",
                  f"DTSTART;VALUE=DATE:{due.replace('-', '')}", f"SUMMARY:{item.get('title','合同履约事项')}",
                  f"DESCRIPTION:状态：{item.get('status')}；期限规则：{item.get('due_rule','')}", "END:VEVENT"]
    lines += ["END:VCALENDAR", ""]
    path.write_text("\r\n".join(lines), encoding="utf-8")


def render(args: argparse.Namespace) -> int:
    bundle_path = Path(args.case_bundle).resolve()
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    if bundle.get("schema_version") != SCHEMA:
        raise PipelineError("case bundle版本不受支持")
    analysis = validate_analysis(read_json(args.analysis_json), bundle)
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    version = int(bundle["ledger_version"])
    base = safe_name(analysis["contract"]["name"])
    xlsx = output_dir / f"{base}_履约管理台账_V{version}.xlsx"
    ics = output_dir / f"{base}_履约提醒_V{version}.ics"
    if xlsx.exists() or ics.exists():
        raise PipelineError("输出文件已存在，拒绝覆盖")
    book = Workbook()
    overview = book.active
    overview.title = "合同概览"
    counts = {status: sum(1 for x in analysis["obligations"] if x.get("status") == status) for status in STATUSES}
    overview_rows = [
        ("合同名称", analysis["contract"].get("name")), ("合同标识", analysis["contract"].get("contract_id")),
        ("甲方", analysis["contract"].get("party_a")), ("乙方", analysis["contract"].get("party_b")),
        ("合同类型", analysis["contract"].get("type")), ("分析立场", PERSPECTIVES[bundle["perspective"]]),
        ("台账版本", f"V{version}"), ("义务总数", len(analysis["obligations"])),
        ("待办及进行中", sum(counts[x] for x in ["待履行","履行中","部分履行","已履行待核验"])),
        ("已逾期", counts["已逾期"]), ("存在争议", counts["存在争议"]),
        ("风险提示", "台账状态仅供履约管理，不替代财务、审计或司法认定。报告可能包含商业秘密，请限制访问。"),
    ]
    overview.append(["项目", "内容"])
    for row in overview_rows:
        overview.append(row)
    style_sheet(overview)
    for title, columns in COLUMNS.items():
        append_table(book.create_sheet(title), columns, analysis[SHEET_KEYS[title]])
    state = {"schema_version": SCHEMA, "ledger_version": version, "contract_seed": bundle["contract_seed"], "perspective": bundle["perspective"], "analysis": analysis, "generated_at": datetime.now().astimezone().isoformat(timespec="seconds")}
    state_ws = book.create_sheet(STATE_SHEET)
    state_ws.append(["schema", SCHEMA])
    payload = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    for offset in range(0, len(payload), 30000):
        state_ws.append([payload[offset:offset + 30000]])
    state_ws.sheet_state = "veryHidden"
    book.save(xlsx)
    write_ics(ics, analysis)
    if args.cleanup:
        cleanup(bundle_path.parent)
    print(json.dumps({"xlsx": str(xlsx), "ics": str(ics), "version": version}, ensure_ascii=False))
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    sub = root.add_subparsers(dest="command", required=True)
    init = sub.add_parser("initialize")
    init.add_argument("--contract", required=True)
    init.add_argument("--attachments", nargs="*")
    init.add_argument("--perspective", choices=PERSPECTIVES, required=True)
    init.add_argument("--workspace", required=True)
    init.add_argument("--processing-environment", choices=["local", "cloud"], required=True)
    init.add_argument("--privacy-confirmed", action="store_true")
    init.set_defaults(func=initialize)
    upd = sub.add_parser("update")
    upd.add_argument("--ledger", required=True)
    upd.add_argument("--evidence", nargs="+", required=True)
    upd.add_argument("--workspace", required=True)
    upd.add_argument("--processing-environment", choices=["local", "cloud"], required=True)
    upd.add_argument("--privacy-confirmed", action="store_true")
    upd.set_defaults(func=update)
    report = sub.add_parser("report")
    report.add_argument("--case-bundle", required=True)
    report.add_argument("--analysis-json", required=True)
    report.add_argument("--output-dir", required=True)
    report.add_argument("--cleanup", action="store_true")
    report.set_defaults(func=render)
    return root


def main() -> int:
    args = parser().parse_args()
    try:
        return args.func(args)
    except (PipelineError, json.JSONDecodeError, OSError, zipfile.BadZipFile) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
