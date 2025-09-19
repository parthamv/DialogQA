from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape

from dialogqa.core.reporters import write_report
from dialogqa.core.runner import EvaluationRunner
from dialogqa.synthesis.generators import synthesize_playbook

app = FastAPI()

# Allow Next.js UI to fetch JSON
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates_dir = Path(__file__).parent / "templates"
env = Environment(
    loader=FileSystemLoader(str(templates_dir)),
    autoescape=select_autoescape(["html", "xml"]),
)


@app.get("/", response_class=HTMLResponse)
async def index():
    tpl = env.get_template("index.html")
    return tpl.render()


@app.get("/run", response_class=HTMLResponse)
async def run_get():
    tpl = env.get_template("run.html")
    return tpl.render()


@app.post("/synth")
async def synth_post(
    base_playbook: UploadFile,
    provider: Optional[str] = Form(None),
    paraphrase_model: Optional[str] = Form(None),
    paraphrase_k: int = Form(0),
    styles: Optional[str] = Form(None),
    locales: Optional[str] = Form(None),
    noise_prob: float = Form(0.0),
    min_sim: float = Form(0.75),
    max_sim: float = Form(0.97),
    seed: int = Form(42),
    cache_dir: str = Form("reports/cache"),
):
    pb_bytes = await base_playbook.read()
    try:
        pb = json.loads(pb_bytes)
    except Exception as e:
        raise HTTPException(400, f"Invalid playbook JSON: {e}")

    styles_list = [s.strip() for s in (styles or "").split(",") if s.strip()] or None
    locales_list = [s.strip() for s in (locales or "").split(",") if s.strip()] or None

    synth_pb = synthesize_playbook(
        pb,
        paraphrase_k=int(paraphrase_k),
        styles=styles_list,
        locales=locales_list,
        noise_prob=float(noise_prob),
        slots=pb.get("metadata", {}).get("slots"),
        seed=int(seed),
        provider=provider,
        provider_model=paraphrase_model,
        min_sim=float(min_sim),
        max_sim=float(max_sim),
        cache_dir=cache_dir,
    )
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    name = f"synth_{Path(base_playbook.filename).stem}.json"
    out_path = reports_dir / name
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(synth_pb, f, ensure_ascii=False, indent=2)
    return JSONResponse({"name": name, "written": str(out_path), "scenarios": len(synth_pb.get("scenarios", []))})


@app.post("/run")
async def run_post(
    request: Request,
    playbook: Optional[UploadFile] = None,
    playbook_path: Optional[str] = Form(None),
    sut_type: str = Form(...),
    http_url: Optional[str] = Form(None),
    ws_url: Optional[str] = Form(None),
    openai_model: Optional[str] = Form(None),
    openai_api_key: Optional[str] = Form(None),
    openai_system: Optional[str] = Form(None),
    openai_temp: float = Form(0.2),
    metrics: Optional[str] = Form(None),  # comma-separated
    personas: Optional[str] = Form(None), # comma-separated
    budget_ms: Optional[float] = Form(None),
    budget_tokens: Optional[int] = Form(None),
    budget_usd: Optional[float] = Form(None),
):
    form = await request.form()
    selected_deepeval = form.getlist("deepeval")
    if not selected_deepeval:
        dee_csv = form.get("deepeval_csv")
        if isinstance(dee_csv, str) and dee_csv.strip():
            selected_deepeval = [m.strip() for m in dee_csv.split(",") if m.strip()]
    # UI-provided retrieval contexts and expected outputs as JSON Lines
    contexts_jsonl = form.get("contexts_jsonl")
    expected_outputs_jsonl = form.get("expected_outputs_jsonl")
    tools_called_jsonl = form.get("tools_called_jsonl")
    expected_tools_seq_jsonl = form.get("expected_tools_seq_jsonl")

    # Load playbook from upload or path
    if playbook is not None:
        pb_bytes = await playbook.read()
        try:
            pb = json.loads(pb_bytes)
        except Exception as e:
            raise HTTPException(400, f"Invalid playbook JSON: {e}")
    elif isinstance(playbook_path, str) and playbook_path.strip():
        report_path = Path("reports") / playbook_path
        if not report_path.exists():
            raise HTTPException(400, f"Playbook path not found: {report_path}")
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                pb = json.load(f)
        except Exception as e:
            raise HTTPException(400, f"Invalid playbook JSON at path: {e}")
    else:
        raise HTTPException(400, "Missing playbook: upload a file or provide playbook_path")

    # Validate SUT fields
    if sut_type == "http" and not http_url:
        raise HTTPException(400, "HTTP Base URL is required for HTTP SUT")
    if sut_type == "ws" and not ws_url:
        raise HTTPException(400, "WebSocket URL is required for WebSocket SUT")
    if sut_type == "openai" and not openai_model:
        raise HTTPException(400, "OpenAI model is required for OpenAI SUT")

    metric_list = [m.strip() for m in (metrics or "").split(",") if m.strip()]
    persona_list = [p.strip() for p in (personas or "").split(",") if p.strip()]

    # Prepare contexts/expected/tools overrides
    contexts_override = None
    if isinstance(contexts_jsonl, str) and contexts_jsonl.strip():
        contexts_override = []
        for line in contexts_jsonl.splitlines():
            line = line.strip()
            if not line:
                contexts_override.append([])
                continue
            try:
                arr = json.loads(line)
                if isinstance(arr, list):
                    contexts_override.append([str(x) for x in arr])
                else:
                    contexts_override.append([str(arr)])
            except Exception:
                contexts_override.append([line])

    expected_outputs_override = None
    if isinstance(expected_outputs_jsonl, str) and expected_outputs_jsonl.strip():
        expected_outputs_override = []
        for line in expected_outputs_jsonl.splitlines():
            expected_outputs_override.append(line.strip())

    tools_called_override = None
    if isinstance(tools_called_jsonl, str) and tools_called_jsonl.strip():
        tools_called_override = []
        for line in tools_called_jsonl.splitlines():
            line = line.strip()
            if not line:
                tools_called_override.append(None)
                continue
            try:
                obj = json.loads(line)
                tools_called_override.append(obj)
            except Exception:
                tools_called_override.append(line)

    expected_tools_sequence_override = None
    if isinstance(expected_tools_seq_jsonl, str) and expected_tools_seq_jsonl.strip():
        expected_tools_sequence_override = []
        for line in expected_tools_seq_jsonl.splitlines():
            line = line.strip()
            if not line:
                expected_tools_sequence_override.append([])
                continue
            try:
                arr = json.loads(line)
                if isinstance(arr, list):
                    expected_tools_sequence_override.append([str(x) for x in arr])
                else:
                    expected_tools_sequence_override.append([str(arr)])
            except Exception:
                expected_tools_sequence_override.append([line])

    runner = EvaluationRunner.from_config(
        playbook=pb,
        http_base_url=http_url if sut_type == "http" else None,
        websocket_url=ws_url if sut_type == "ws" else None,
        metrics=metric_list or None,
        openai_model=openai_model if sut_type == "openai" else None,
        openai_api_key=openai_api_key or None,
        openai_system_prompt=openai_system or None,
        openai_temperature=float(openai_temp),
        include_personas=persona_list or None,
        deepeval_metrics=selected_deepeval or None,
        allow_echo_fallback=False,
        contexts_override=contexts_override,
        expected_outputs_override=expected_outputs_override,
        tools_called_override=tools_called_override,
        expected_tools_sequence_override=expected_tools_sequence_override,
        budget_ms=float(budget_ms) if budget_ms is not None else None,
        budget_tokens=int(budget_tokens) if budget_tokens is not None else None,
        budget_usd=float(budget_usd) if budget_usd is not None else None,
    )
    report = runner.run()
    out_path = write_report(report, fmt="json")

    if form.get("ui_redirect") == "1":
        return RedirectResponse(url=f"http://localhost:3000/report/{out_path.name}", status_code=303)

    return RedirectResponse(url=f"/report/{out_path.name}", status_code=303)


@app.post("/compare-run")
async def compare_run(
    request: Request,
    playbook: UploadFile,
    openai_model: str = Form(...),
    prompt_a: str = Form(...),
    prompt_b: str = Form(...),
    openai_api_key: Optional[str] = Form(None),
    personas: Optional[str] = Form(None), # comma-separated
):
    form = await request.form()
    selected_deepeval = form.getlist("deepeval")
    if not selected_deepeval:
        dee_csv = form.get("deepeval_csv")
        if isinstance(dee_csv, str) and dee_csv.strip():
            selected_deepeval = [m.strip() for m in dee_csv.split(",") if m.strip()]

    pb_bytes = await playbook.read()
    try:
        pb = json.loads(pb_bytes)
    except Exception as e:
        raise HTTPException(400, f"Invalid playbook JSON: {e}")

    persona_list = [p.strip() for p in (personas or "").split(",") if p.strip()]

    run_a = EvaluationRunner.from_config(
        playbook=pb,
        openai_model=openai_model,
        openai_api_key=openai_api_key or None,
        openai_system_prompt=prompt_a,
        include_personas=persona_list or None,
        deepeval_metrics=selected_deepeval or None,
        allow_echo_fallback=False,
        prompt_tag="A",
    ).run()

    run_b = EvaluationRunner.from_config(
        playbook=pb,
        openai_model=openai_model,
        openai_api_key=openai_api_key or None,
        openai_system_prompt=prompt_b,
        include_personas=persona_list or None,
        deepeval_metrics=selected_deepeval or None,
        allow_echo_fallback=False,
        prompt_tag="B",
    ).run()

    # Build compare JSON
    def index_by_scenario(report):
        return {r.scenario_id: r for r in report.results}

    a_map = index_by_scenario(run_a)
    b_map = index_by_scenario(run_b)

    compare = {
        "prompt_a": run_a.summary().get("prompt"),
        "prompt_b": run_b.summary().get("prompt"),
        "deltas": [],
    }
    for sid, a in a_map.items():
        b = b_map.get(sid)
        if not b:
            continue
        compare["deltas"].append({
            "scenario_id": sid,
            "score_a": a.score,
            "score_b": b.score,
            "score_delta": round((b.score - a.score), 3),
            "cost_a": a.total_cost_usd,
            "cost_b": b.total_cost_usd,
            "cost_delta": round((b.total_cost_usd - a.total_cost_usd), 6),
        })

    # Save compare file
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    out_path = reports_dir / "compare_tmp.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(compare, f, ensure_ascii=False, indent=2)

    if form.get("ui_redirect") == "1":
        return RedirectResponse(url=f"http://localhost:3000/compare/{out_path.name}", status_code=303)

    return JSONResponse({"written": str(out_path)})


@app.get("/report/{name}", response_class=HTMLResponse)
async def report_detail(name: str):
    report_path = Path("reports") / name
    if not report_path.exists():
        raise HTTPException(404, "Report not found")
    with open(report_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    tpl = env.get_template("report.html")
    return tpl.render(report=data, name=name)


@app.get("/report-json/{name}")
async def report_json(name: str):
    report_path = Path("reports") / name
    if not report_path.exists():
        raise HTTPException(404, "Report not found")
    with open(report_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return JSONResponse(content=data)


@app.get("/compare-json/{name}")
async def compare_json(name: str):
    compare_path = Path("reports") / name
    if not compare_path.exists():
        raise HTTPException(404, "Compare file not found")
    with open(compare_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return JSONResponse(content=data)


@app.get("/compare/{name}")
async def compare_redirect(name: str):
    # Convenience redirect to the Next.js compare view
    return RedirectResponse(url=f"http://localhost:3000/compare/{name}", status_code=303) 