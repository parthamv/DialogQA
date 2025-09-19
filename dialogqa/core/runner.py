from __future__ import annotations

from typing import Optional, Sequence, Tuple, Dict, Any
import time
import hashlib

from dialogqa.core.metrics import (
    compute_scenario_score,
    evaluate_step_contains,
    is_goal_achieved,
    evaluate_deepeval_metrics,
)
from dialogqa.core.models import EvaluationReport, Playbook, ScenarioResult, StepResult
from dialogqa.core.sut_adapters import EchoMockSUT, HttpSUT, WebSocketSUT, OpenAISUT
from dialogqa.core.env import load_env


def estimate_openai_cost_usd(model: str, tokens_input: Optional[int], tokens_output: Optional[int]) -> float:
    # Simplified price table (USD per 1K tokens). Adjust as needed.
    price: Dict[str, Tuple[float, float]] = {
        "gpt-4o-mini": (0.15, 0.6),
        "gpt-4o": (5.0, 15.0),
        "gpt-4.1-mini": (0.15, 0.6),
        "gpt-3.5-turbo": (0.5, 1.5),
    }
    inp_rate, out_rate = price.get(model, (0.5, 1.5))
    tin = (tokens_input or 0)
    tout = (tokens_output or 0)
    return (tin * inp_rate + tout * out_rate) / 1000.0


def _hash_prompt(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return h[:16]


class EvaluationRunner:
    def __init__(
        self,
        playbook: Playbook,
        sut,
        metrics: Sequence[str] | None = None,
        include_personas: Sequence[str] | None = None,
        deepeval_metrics: Sequence[str] | None = None,
        openai_model: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        contexts_override: Sequence[Sequence[str]] | None = None,
        expected_outputs_override: Sequence[str] | None = None,
        tools_called_override: Sequence[object] | None = None,
        expected_tools_sequence_override: Sequence[Sequence[str]] | None = None,
        budget_ms: Optional[float] = None,
        budget_tokens: Optional[int] = None,
        budget_usd: Optional[float] = None,
        prompt_tag: Optional[str] = None,
        openai_system_prompt: Optional[str] = None,
    ):
        load_env()
        self.playbook = playbook
        self.sut = sut
        self.metrics = metrics
        self.include_personas = set(p.strip() for p in include_personas) if include_personas else None
        self.deepeval_metrics = list(deepeval_metrics or [])
        self.openai_model = openai_model
        self.openai_api_key = openai_api_key
        self.contexts_override = list(contexts_override) if contexts_override is not None else None
        self.expected_outputs_override = list(expected_outputs_override) if expected_outputs_override is not None else None
        self.tools_called_override = list(tools_called_override) if tools_called_override is not None else None
        self.expected_tools_sequence_override = list(expected_tools_sequence_override) if expected_tools_sequence_override is not None else None
        self.budget_ms = budget_ms
        self.budget_tokens = budget_tokens
        self.budget_usd = budget_usd
        self.prompt_tag = prompt_tag
        self.openai_system_prompt = openai_system_prompt

    @classmethod
    def from_config(
        cls,
        playbook: dict,
        http_base_url: Optional[str] = None,
        websocket_url: Optional[str] = None,
        metrics: Sequence[str] | None = None,
        openai_model: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        openai_system_prompt: Optional[str] = None,
        openai_temperature: float = 0.2,
        include_personas: Sequence[str] | None = None,
        deepeval_metrics: Sequence[str] | None = None,
        allow_echo_fallback: bool = True,
        contexts_override: Sequence[Sequence[str]] | None = None,
        expected_outputs_override: Sequence[str] | None = None,
        tools_called_override: Sequence[object] | None = None,
        expected_tools_sequence_override: Sequence[Sequence[str]] | None = None,
        budget_ms: Optional[float] = None,
        budget_tokens: Optional[int] = None,
        budget_usd: Optional[float] = None,
        prompt_tag: Optional[str] = None,
    ) -> "EvaluationRunner":
        pb = Playbook.model_validate(playbook)
        sut = None
        if openai_model:
            sut = OpenAISUT(
                model=openai_model,
                api_key=openai_api_key,
                system_prompt=openai_system_prompt,
                temperature=openai_temperature,
            )
        elif websocket_url:
            sut = WebSocketSUT(websocket_url)
        elif http_base_url:
            sut = HttpSUT(http_base_url)
        elif allow_echo_fallback:
            sut = EchoMockSUT(suffix=" :: echo")
        else:
            raise ValueError("No SUT configured. Provide --sut-url, --ws-url, or --openai-model.")
        return cls(
            playbook=pb,
            sut=sut,
            metrics=metrics,
            include_personas=include_personas,
            deepeval_metrics=deepeval_metrics,
            openai_model=openai_model,
            openai_api_key=openai_api_key,
            contexts_override=contexts_override,
            expected_outputs_override=expected_outputs_override,
            tools_called_override=tools_called_override,
            expected_tools_sequence_override=expected_tools_sequence_override,
            budget_ms=budget_ms,
            budget_tokens=budget_tokens,
            budget_usd=budget_usd,
            prompt_tag=prompt_tag,
            openai_system_prompt=openai_system_prompt,
        )

    def run(self) -> EvaluationReport:
        report = EvaluationReport(
            title=self.playbook.title,
            budget_ms=self.budget_ms,
            budget_tokens=self.budget_tokens,
            budget_usd=self.budget_usd,
        )
        # Stamp prompt metadata when using OpenAI SUT
        if isinstance(self.sut, OpenAISUT):
            report.prompt_tag = self.prompt_tag
            report.prompt_hash = _hash_prompt(self.openai_system_prompt)
            if self.openai_system_prompt:
                report.system_prompt_preview = self.openai_system_prompt[:120]
        for scenario in self.playbook.scenarios:
            if self.include_personas is not None:
                persona_name = scenario.persona.name if scenario.persona else None
                if persona_name not in self.include_personas:
                    continue

            scenario_result = ScenarioResult(
                scenario_id=scenario.id,
                persona_name=scenario.persona.name if scenario.persona else None,
            )
            progress = 0.0
            # For DeepEval contexts/expected
            contexts: list[list[str]] = []
            expected_outputs: list[str] = []
            tools_called: list[object] = []

            for idx, step in enumerate(scenario.steps):
                user_msg = step.user_utterance
                # Measure latency for all SUTs; capture usage for OpenAI
                latency_ms: Optional[float] = None
                tokens_in = tokens_out = tokens_total = None
                cost_usd = 0.0
                if isinstance(self.sut, OpenAISUT):
                    reply, usage = self.sut.send_with_usage(user_msg)
                    latency_ms = float(usage.get("latency_ms") or 0.0)
                    tokens_in = usage.get("prompt_tokens")
                    tokens_out = usage.get("completion_tokens")
                    tokens_total = usage.get("total_tokens")
                    cost_usd = estimate_openai_cost_usd(self.openai_model or "", tokens_in, tokens_out)
                else:
                    t0 = time.perf_counter()
                    reply = self.sut.send(user_msg)
                    latency_ms = (time.perf_counter() - t0) * 1000.0

                contains_pass = evaluate_step_contains(step.expected_contains, reply)

                # Tools metadata: prefer overrides; otherwise empty
                step_tools: list[str] = []
                if self.tools_called_override is not None and idx < len(self.tools_called_override):
                    override_obj = self.tools_called_override[idx]
                    if isinstance(override_obj, dict):
                        step_tools = [str(x) for x in override_obj.get("tools_called", [])]
                    elif isinstance(override_obj, list):
                        step_tools = [str(x) for x in override_obj]
                    elif isinstance(override_obj, str):
                        step_tools = [override_obj]

                # Expected tools sequence (override or from playbook)
                expected_seq = None
                if self.expected_tools_sequence_override is not None and idx < len(self.expected_tools_sequence_override):
                    expected_seq = [str(x) for x in (self.expected_tools_sequence_override[idx] or [])]
                elif step.expected_tools_sequence:
                    expected_seq = [str(x) for x in step.expected_tools_sequence]

                # Expected tools sequence check (ordered subsequence)
                seq_pass: Optional[bool] = None
                if expected_seq is not None:
                    def is_subsequence(need: list[str], have: list[str]) -> bool:
                        if not need:
                            return True
                        it = iter(have)
                        return all(any(h == want for h in it) for want in need)
                    seq_pass = is_subsequence(expected_seq, step_tools)

                if step.expected_goal_progress is not None:
                    progress = max(progress, float(step.expected_goal_progress))
                step_result = StepResult(
                    step_index=idx,
                    user_utterance=user_msg,
                    sut_response=reply,
                    contains_pass=contains_pass,
                    goal_progress=progress,
                    latency_ms=latency_ms,
                    tokens_input=tokens_in,
                    tokens_output=tokens_out,
                    tokens_total=tokens_total,
                    cost_usd=round(cost_usd, 6) if cost_usd else None,
                    tools_called=step_tools,
                    tools_sequence_pass=seq_pass,
                )
                scenario_result.steps.append(step_result)

                contexts.append(step.retrieval_context or [])
                expected_outputs.append(step.expected_output or "")
                tools_called.append(None)  # placeholder unless UI provides overrides

            # Override contexts/expected/tools from UI if provided
            if self.contexts_override is not None:
                fixed_ctx: list[list[str]] = []
                for i in range(len(scenario_result.steps)):
                    if i < len(self.contexts_override):
                        v = self.contexts_override[i]
                        fixed_ctx.append([str(x) for x in v])
                    else:
                        fixed_ctx.append([])
                contexts = fixed_ctx

            if self.expected_outputs_override is not None:
                fixed_exp: list[str] = []
                for i in range(len(scenario_result.steps)):
                    if i < len(self.expected_outputs_override):
                        fixed_exp.append(str(self.expected_outputs_override[i]))
                    else:
                        fixed_exp.append("")
                expected_outputs = fixed_exp

            if self.tools_called_override is not None:
                fixed_tools: list[object] = []
                for i in range(len(scenario_result.steps)):
                    fixed_tools.append(self.tools_called_override[i] if i < len(self.tools_called_override) else None)
                tools_called = fixed_tools

            # Aggregates: perf & tools
            scenario_result.total_latency_ms = sum((s.latency_ms or 0.0) for s in scenario_result.steps)
            scenario_result.total_tokens = sum((s.tokens_total or 0) for s in scenario_result.steps)
            scenario_result.total_cost_usd = sum((s.cost_usd or 0.0) for s in scenario_result.steps)
            # Tool aggregates
            all_tools = [t for s in scenario_result.steps for t in (s.tools_called or [])]
            scenario_result.total_tools = len(all_tools)
            tool_pass_flags = [bool(s.tools_sequence_pass) for s in scenario_result.steps if s.tools_sequence_pass is not None]
            scenario_result.tool_sequence_pass_rate = (sum(tool_pass_flags) / len(tool_pass_flags)) if tool_pass_flags else 0.0

            scenario_result.goal_achieved = is_goal_achieved(scenario_result.steps)
            scenario_result.score = compute_scenario_score(
                scenario_result.steps, include=self.metrics
            )

            if self.deepeval_metrics:
                pairs = [
                    {"input": s.user_utterance, "output": s.sut_response}
                    for s in scenario_result.steps
                ]
                # Build expected tools list per step for Tool Correctness when available
                expected_tools: list[list[str] | None] = []
                for i, step in enumerate(scenario.steps):
                    exp_seq = None
                    if self.expected_tools_sequence_override is not None and i < len(self.expected_tools_sequence_override):
                        exp_seq = [str(x) for x in (self.expected_tools_sequence_override[i] or [])]
                    elif step.expected_tools_sequence:
                        exp_seq = [str(x) for x in step.expected_tools_sequence]
                    expected_tools.append(exp_seq)

                scenario_result.deepeval_scores = evaluate_deepeval_metrics(
                    pairs,
                    self.deepeval_metrics,
                    eval_model=self.openai_model,
                    api_key=self.openai_api_key,
                    contexts=contexts,
                    expected_outputs=expected_outputs,
                    tools_called=tools_called,
                    expected_tools=expected_tools,
                )

            report.results.append(scenario_result)
        return report 