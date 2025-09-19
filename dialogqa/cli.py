import json
from pathlib import Path
from typing import List, Optional

import typer
from rich import print

from dialogqa.core.reporters import write_report
from dialogqa.core.runner import EvaluationRunner
from dialogqa.synthesis.generators import synthesize_playbook

app = typer.Typer(help="Synth DiLog QA CLI")


@app.command()
def run(
    playbook: str = typer.Argument(..., help="Path to playbook JSON"),
    sut_url: Optional[str] = typer.Option(
        None, "--sut-url", help="HTTP API base URL for the SUT"
    ),
    websocket_url: Optional[str] = typer.Option(
        None, "--ws-url", help="WebSocket URL for the SUT"
    ),
    metrics: List[str] = typer.Option(
        None, "--metric", help="Metrics to include (repeatable): contains, progress"
    ),
    personas: List[str] = typer.Option(
        None, "--persona", help="Include scenarios for these persona names (repeatable)"
    ),
    deepeval_metrics: List[str] = typer.Option(
        None, "--deepeval-metric", help="DeepEval metrics (repeatable): answer_relevancy, faithfulness, contextual_precision"
    ),
    no_echo_fallback: bool = typer.Option(
        False, "--no-echo-fallback", help="Require a real SUT (HTTP/WS/OpenAI); do not use echo mock"
    ),
    out: Optional[str] = typer.Option(None, "--out", help="Output file path"),
    fmt: str = typer.Option("json", "--format", help="Report format: json|html"),
    openai_model: Optional[str] = typer.Option(
        None, "--openai-model", help="OpenAI chat model, e.g., gpt-4o-mini"
    ),
    openai_api_key: Optional[str] = typer.Option(
        None, "--openai-api-key", help="OpenAI API key (or set OPENAI_API_KEY)"
    ),
    openai_system_prompt: Optional[str] = typer.Option(
        None, "--openai-system", help="Optional system prompt"
    ),
    openai_temperature: float = typer.Option(
        0.2, "--openai-temp", help="Sampling temperature"
    ),
    budget_ms: Optional[float] = typer.Option(None, "--budget-ms", help="Total latency budget (ms) across all scenarios"),
    budget_tokens: Optional[int] = typer.Option(None, "--budget-tokens", help="Total token budget across all scenarios"),
    budget_usd: Optional[float] = typer.Option(None, "--budget-usd", help="Total USD cost budget across all scenarios"),
    prompt_tag: Optional[str] = typer.Option(None, "--prompt-tag", help="Optional tag/name for this prompt"),
):
    playbook_path = Path(playbook)
    if not playbook_path.exists():
        raise typer.BadParameter(f"Playbook not found: {playbook}")

    with open(playbook_path, "r", encoding="utf-8") as f:
        playbook_data = json.load(f)

    runner = EvaluationRunner.from_config(
        playbook=playbook_data,
        http_base_url=sut_url,
        websocket_url=websocket_url,
        metrics=metrics,
        openai_model=openai_model,
        openai_api_key=openai_api_key,
        openai_system_prompt=openai_system_prompt,
        openai_temperature=openai_temperature,
        include_personas=personas,
        deepeval_metrics=deepeval_metrics,
        allow_echo_fallback=not no_echo_fallback,
        budget_ms=budget_ms,
        budget_tokens=budget_tokens,
        budget_usd=budget_usd,
        prompt_tag=prompt_tag,
    )
    report = runner.run()
    outfile = write_report(report, out_path=out, fmt=fmt)
    print({"summary": report.summary(), "written": str(outfile)})


@app.command()
def compare(
    playbook: str = typer.Argument(..., help="Path to playbook JSON"),
    openai_model: str = typer.Option(..., "--openai-model", help="OpenAI chat model"),
    prompt_a: str = typer.Option(..., "--prompt-a", help="System prompt A"),
    prompt_b: str = typer.Option(..., "--prompt-b", help="System prompt B"),
    openai_api_key: Optional[str] = typer.Option(None, "--openai-api-key", help="API key or set OPENAI_API_KEY"),
    personas: List[str] = typer.Option(None, "--persona", help="Filter personas (repeatable)"),
    deepeval_metrics: List[str] = typer.Option(None, "--deepeval-metric", help="DeepEval metrics (repeatable)"),
    out: Optional[str] = typer.Option(None, "--out", help="Output JSON path for the compare report"),
):
    pb = Path(playbook)
    if not pb.exists():
        raise typer.BadParameter(f"Playbook not found: {playbook}")
    with open(pb, "r", encoding="utf-8") as f:
        data = json.load(f)

    run_a = EvaluationRunner.from_config(
        playbook=data,
        openai_model=openai_model,
        openai_api_key=openai_api_key,
        openai_system_prompt=prompt_a,
        include_personas=personas,
        deepeval_metrics=deepeval_metrics,
        allow_echo_fallback=False,
        prompt_tag="A",
    ).run()

    run_b = EvaluationRunner.from_config(
        playbook=data,
        openai_model=openai_model,
        openai_api_key=openai_api_key,
        openai_system_prompt=prompt_b,
        include_personas=personas,
        deepeval_metrics=deepeval_metrics,
        allow_echo_fallback=False,
        prompt_tag="B",
    ).run()

    # Build a minimal compare JSON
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

    out_path = Path(out) if out else Path("reports") / "compare.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(compare, f, ensure_ascii=False, indent=2)
    print({"compare_written": str(out_path)})


@app.command()
def synth(
    playbook: str = typer.Argument(..., help="Path to base playbook JSON"),
    out: str = typer.Option("synth_playbook.json", "--out", help="Output playbook path"),
    paraphrase_k: int = typer.Option(0, "--paraphrase-k", min=0),
    styles: Optional[str] = typer.Option(None, "--styles", help="Comma-separated styles, e.g. polite,slangy"),
    locales: Optional[str] = typer.Option(None, "--locales", help="Comma-separated locales, e.g. en-US,en-GB"),
    noise_prob: float = typer.Option(0.0, "--noise-prob", help="Character-level noise prob per char"),
    seed: int = typer.Option(42, "--seed", help="Random seed"),
    provider: Optional[str] = typer.Option(None, "--provider", help="Paraphrase provider: heuristic|openai|backtranslation"),
    paraphrase_model: Optional[str] = typer.Option(None, "--paraphrase-model", help="Provider model name, e.g. gpt-4o-mini"),
    min_sim: float = typer.Option(0.75, "--min-sim", help="Minimum semantic similarity (0-1)"),
    max_sim: float = typer.Option(0.97, "--max-sim", help="Maximum semantic similarity (0-1)"),
    cache_dir: str = typer.Option("reports/cache", "--cache-dir", help="Cache directory for paraphrases"),
):
    pb_path = Path(playbook)
    if not pb_path.exists():
        raise typer.BadParameter(f"Playbook not found: {playbook}")
    with open(pb_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    styles_list = [s.strip() for s in (styles or "").split(",") if s.strip()] or None
    locales_list = [s.strip() for s in (locales or "").split(",") if s.strip()] or None

    synth_pb = synthesize_playbook(
        data,
        paraphrase_k=paraphrase_k,
        styles=styles_list,
        locales=locales_list,
        noise_prob=noise_prob,
        slots=data.get("metadata", {}).get("slots"),
        seed=seed,
        provider=provider,
        provider_model=paraphrase_model,
        min_sim=min_sim,
        max_sim=max_sim,
        cache_dir=cache_dir,
    )
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(synth_pb, f, ensure_ascii=False, indent=2)
    print({"synth_written": str(out_path), "scenarios": len(synth_pb.get("scenarios", []))})


@app.command()
def dashboard(host: str = "127.0.0.1", port: int = 8000):
    """Launch the reports dashboard."""
    import uvicorn

    # Force asyncio loop to avoid uvloop patch errors inside DeepEval
    uvicorn.run("dialogqa.dashboard.server:app", host=host, port=port, reload=False, loop="asyncio")


if __name__ == "__main__":
    app()