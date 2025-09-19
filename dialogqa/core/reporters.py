from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dialogqa.core.models import EvaluationReport


def _default_out_path(title: str, fmt: str) -> Path:
    safe_title = "".join(c.lower() if c.isalnum() else "_" for c in title).strip("_")
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir / f"{safe_title}_{ts}.{fmt}"


def write_report(report: EvaluationReport, out_path: Optional[str] = None, fmt: str = "json") -> Path:
    fmt = fmt.lower()
    if fmt not in {"json", "html"}:
        raise ValueError("Unsupported format. Use 'json' or 'html'.")

    out = Path(out_path) if out_path else _default_out_path(report.title, fmt)
    out.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "json":
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"summary": report.summary(), "details": report.to_dict()}, f, ensure_ascii=False, indent=2)
        return out

    # HTML rendering
    summary = report.summary()
    html = [
        "<!DOCTYPE html>",
        "<html><head><meta charset='utf-8' />",
        f"<title>{report.title} - Report</title>",
        "<style>body{font-family:system-ui, -apple-system, Segoe UI, Roboto, sans-serif;padding:24px;}table{border-collapse:collapse;width:100%;}th,td{border:1px solid #ddd;padding:8px;}th{background:#f7f7f7;text-align:left;}code{background:#f5f5f5;padding:2px 4px;border-radius:4px;}</style>",
        "</head><body>",
        f"<h1>{report.title}</h1>",
        f"<p><strong>Total:</strong> {summary['total']} &middot; <strong>Achieved:</strong> {summary['achieved']} &middot; <strong>Avg Score:</strong> {summary['avg_score']}</p>",
        f"<p><strong>Totals:</strong> latency={summary.get('totals',{}).get('latency_ms',0)} ms, tokens={summary.get('totals',{}).get('tokens',0)}, cost=${summary.get('totals',{}).get('cost_usd',0)}" \
        f" &middot; <strong>Budgets:</strong> latency={summary.get('budgets',{}).get('latency_ms','-')} ms, tokens={summary.get('budgets',{}).get('tokens','-')}, cost=${summary.get('budgets',{}).get('cost_usd','-')}" \
        f" &middot; <strong>Alerts:</strong> {', '.join(summary.get('alerts', [])) or 'none'}</p>",
        "<h2>Scenarios</h2>",
        "<table><thead><tr><th>ID</th><th>Persona</th><th>Goal Achieved</th><th>Score</th><th>Latency (ms)</th><th>Tokens</th><th>Cost ($)</th><th>Tools (#)</th><th>Tool Seq Pass</th><th>Steps</th></tr></thead><tbody>",
    ]

    for r in report.results:
        steps_html = ["<ol>"]
        for s in r.steps:
            steps_html.append(
                "<li>"
                f"<div><strong>User:</strong> <code>{_escape(s.user_utterance)}</code></div>"
                f"<div><strong>SUT:</strong> <code>{_escape(s.sut_response)}</code></div>"
                f"<div>contains_pass: {_bool_to_str(s.contains_pass)} &middot; progress: {round(s.goal_progress,3)}"
                f" &middot; latency_ms: {round(s.latency_ms or 0.0,2)} &middot; tokens_total: {int(s.tokens_total or 0)} &middot; cost: ${round(s.cost_usd or 0.0,6)}</div>"
                f"<div>tools_called: <code>{_escape(', '.join(s.tools_called or []))}</code> &middot; tool_sequence_pass: {_bool_to_str(s.tools_sequence_pass)}</div>"
                "</li>"
            )
        steps_html.append("</ol>")
        html.append(
            "<tr>"
            f"<td>{_escape(r.scenario_id)}</td>"
            f"<td>{_escape(r.persona_name or '')}</td>"
            f"<td>{'✅' if r.goal_achieved else '❌'}</td>"
            f"<td>{round(r.score,3)}</td>"
            f"<td>{round(r.total_latency_ms,2)}</td>"
            f"<td>{int(r.total_tokens)}</td>"
            f"<td>${round(r.total_cost_usd,6)}</td>"
            f"<td>{int(r.total_tools)}</td>"
            f"<td>{round(r.tool_sequence_pass_rate,3)}</td>"
            f"<td>{''.join(steps_html)}</td>"
            "</tr>"
        )

    html.extend(["</tbody></table>", "</body></html>"])

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    return out


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\"", "&quot;")
        .replace("'", "&#39;")
    )


def _bool_to_str(val) -> str:
    if val is None:
        return "-"
    return "true" if bool(val) else "false" 