from __future__ import annotations

import os
import importlib
import inspect
from typing import Dict, List, Sequence, Any

from dialogqa.core.models import StepResult
from dialogqa.core.env import load_env

SUPPORTED_METRICS = {"contains", "progress"}
DEEP_EVAL_METRICS = {
    "answer_relevancy": "AnswerRelevancyMetric",
    "faithfulness": "FaithfulnessMetric",
    "contextual_precision": "ContextualPrecisionMetric",
    "contextual_recall": "ContextualRecallMetric",
    "contextual_relevancy": "ContextualRelevancyMetric",
    "hallucination": "HallucinationMetric",
    "summarization": "SummarizationMetric",
    "bias": "BiasMetric",
    "toxicity": "ToxicityMetric",
    "conversation_relevancy": "ConversationRelevancyMetric",
    "conversation_completeness": "ConversationCompletenessMetric",
    "knowledge_retention": "KnowledgeRetentionMetric",
    "role_adherence": "RoleAdherenceMetric",
    "g_eval": "GEval",
    "dag": "DAG",
    "task_completion": "TaskCompletionMetric",
    "tool_correctness": "ToolCorrectnessMetric",
    "ragas": "RagasMetric",
}

# Metrics that require retrieval_context per step
DE_METRIC_NEEDS_CONTEXT = {
    "faithfulness",
    "contextual_precision",
    "contextual_recall",
    "contextual_relevancy",
    "hallucination",
}

# Metrics that require a model argument
DE_METRIC_NEEDS_MODEL = {
    "answer_relevancy",
    "faithfulness",
    "contextual_precision",
    "contextual_recall",
    "contextual_relevancy",
    "hallucination",
    "summarization",
    "g_eval",
    "dag",
    "task_completion",
    # also allow passing model for toxicity when supported
    "toxicity",
}

# Metrics that should not receive model in __init__
DE_METRIC_NO_MODEL = {
    "bias",
}

# Metrics that are conversation-only and not supported in this scaffold (need ConversationalTestCase)
DE_CONVERSATION_ONLY = {
    "conversation_relevancy",
    "conversation_completeness",
    "knowledge_retention",
    "role_adherence",
}

# Metrics that require tools_called (agent traces) per step
DE_METRIC_NEEDS_TOOLS = {
    "task_completion",
    "tool_correctness",
}


def evaluate_step_contains(step_expected_contains: str | None, sut_response: str) -> bool | None:
    if step_expected_contains is None:
        return None
    return step_expected_contains.lower() in sut_response.lower()


def compute_scenario_score(step_results: List[StepResult], include: Sequence[str] | None = None) -> float:
    if not step_results:
        return 0.0
    include = set(include or SUPPORTED_METRICS)
    include = {m for m in include if m in SUPPORTED_METRICS}

    score_parts = []
    if "contains" in include:
        contains_scores = [1.0 if s.contains_pass else 0.0 for s in step_results if s.contains_pass is not None]
        if contains_scores:
            score_parts.append(sum(contains_scores) / len(contains_scores))
    if "progress" in include:
        progress_scores = [s.goal_progress for s in step_results]
        if progress_scores:
            score_parts.append(sum(progress_scores) / len(progress_scores))
    return sum(score_parts) / len(score_parts) if score_parts else 0.0


def is_goal_achieved(step_results: List[StepResult]) -> bool:
    if not step_results:
        return False
    final_progress = step_results[-1].goal_progress
    avg_progress = sum(s.goal_progress for s in step_results) / len(step_results)
    return final_progress >= 1.0 or avg_progress >= 0.8


def try_import_deepeval():
    try:
        import deepeval  # noqa: F401
        return True
    except Exception:
        return False


def evaluate_deepeval_metrics(
    step_pairs: List[Dict[str, str]],
    selected: Sequence[str],
    eval_model: str | None = None,
    api_key: str | None = None,
    contexts: List[List[str]] | None = None,
    expected_outputs: List[str] | None = None,
    tools_called: List[Any] | None = None,
    expected_tools: List[Any] | None = None,
) -> Dict[str, float]:
    selected = [m for m in selected if m in DEEP_EVAL_METRICS]
    if not selected:
        return {}

    if not try_import_deepeval():
        return {}

    load_env()
    if api_key and not os.getenv("OPENAI_API_KEY"):
        os.environ["OPENAI_API_KEY"] = api_key

    # Dynamic import and class resolution to avoid ImportError across versions
    dem = importlib.import_module("deepeval.metrics")
    from deepeval.test_case import LLMTestCase

    scores: Dict[str, float] = {}

    # Build test cases with dynamic support for expected_tools/tools_called if constructor allows
    tc_init_sig = inspect.signature(LLMTestCase)
    tc_allowed = set(tc_init_sig.parameters.keys()) - {"self"}
    test_cases = []
    for idx, p in enumerate(step_pairs):
        base_kwargs = {"input": p.get("input", ""), "actual_output": p.get("output", "")}
        # Pre-attach if constructor supports these fields
        if "tools_called" in tc_allowed and tools_called is not None and idx < len(tools_called):
            v = tools_called[idx]
            if isinstance(v, dict):
                base_kwargs["tools_called"] = [str(x) for x in v.get("tools_called", [])]
            elif isinstance(v, list):
                base_kwargs["tools_called"] = [str(x) for x in v]
            elif isinstance(v, str):
                base_kwargs["tools_called"] = [v]
        if "expected_tools" in tc_allowed and expected_tools is not None and idx < len(expected_tools) and expected_tools[idx] is not None:
            v2 = expected_tools[idx]
            if isinstance(v2, list):
                base_kwargs["expected_tools"] = [str(x) for x in v2]
            elif isinstance(v2, str):
                base_kwargs["expected_tools"] = [v2]
        try:
            tc = LLMTestCase(**base_kwargs)
        except Exception:
            tc = LLMTestCase(input=base_kwargs["input"], actual_output=base_kwargs["actual_output"])
        # Fallback set attributes if not passed via constructor
        if (tools_called is not None and idx < len(tools_called)) and not hasattr(tc, "tools_called"):
            v = tools_called[idx]
            if isinstance(v, dict):
                setattr(tc, "tools_called", [str(x) for x in v.get("tools_called", [])])
            elif isinstance(v, list):
                setattr(tc, "tools_called", [str(x) for x in v])
            elif isinstance(v, str):
                setattr(tc, "tools_called", [v])
            else:
                setattr(tc, "tools_called", [])
        if (expected_tools is not None and idx < len(expected_tools) and expected_tools[idx] is not None) and not hasattr(tc, "expected_tools"):
            v2 = expected_tools[idx]
            if isinstance(v2, list):
                setattr(tc, "expected_tools", [str(x) for x in v2])
            elif isinstance(v2, str):
                setattr(tc, "expected_tools", [v2])
        test_cases.append(tc)

    print({"deepeval_selected": selected, "eval_model": eval_model})

    def run_metric(metric_name: str, class_name: str, init_kwargs: Dict | None = None) -> None:
        MetricClass = getattr(dem, class_name, None)
        if MetricClass is None:
            print({"deepeval_metric_missing": metric_name, "class": class_name})
            return
        # Pre-check required inputs
        if metric_name in DE_METRIC_NEEDS_CONTEXT and not contexts:
            print({"deepeval_metric_skipped": metric_name, "reason": "missing retrieval_context"})
            return
        if metric_name == "g_eval" and not expected_outputs:
            print({"deepeval_metric_skipped": metric_name, "reason": "missing expected_output"})
            return
        if metric_name in DE_METRIC_NEEDS_TOOLS and not tools_called:
            print({"deepeval_metric_skipped": metric_name, "reason": "missing tools_called"})
            return
        if metric_name == "tool_correctness":
            # Ensure at least one step has expected_tools populated
            has_any_expected = any((expected_tools or []))
            if not has_any_expected:
                print({"deepeval_metric_skipped": metric_name, "reason": "missing expected_tools"})
                return

        kw: Dict[str, Any] = {"include_reason": False}
        if init_kwargs:
            kw.update(init_kwargs)
        # Prefer to pass model where supported
        if metric_name == "toxicity":
            # Some versions accept async_mode; strict may not exist — do not set strict.
            if eval_model:
                kw.setdefault("model", eval_model)
            kw.setdefault("async_mode", False)
        # Never pass 'strict' to avoid version mismatches
        if "strict" in kw:
            kw.pop("strict", None)
        # Filter kwargs to those accepted by the class __init__ to avoid unexpected keyword errors
        try:
            sig = inspect.signature(MetricClass.__init__)
            allowed = set(sig.parameters.keys()) - {"self"}
            kw_filtered = {k: v for k, v in kw.items() if k in allowed}
        except Exception:
            kw_filtered = kw
        try:
            metric_obj = MetricClass(**kw_filtered)
        except TypeError as e:
            # Retry with only 'model' if present
            minimal_kw = {}
            if "model" in kw_filtered:
                minimal_kw["model"] = kw_filtered["model"]
            try:
                metric_obj = MetricClass(**minimal_kw)
            except Exception as e2:
                print({"deepeval_metric_init_error": metric_name, "error": str(e2)})
                return
        except Exception as e:
            print({"deepeval_metric_init_error": metric_name, "error": str(e)})
            return

        per_step: List[float] = []
        # Cap excessively long actual outputs to avoid token overflow in evaluator prompts
        MAX_OUTPUT_CHARS = 8000
        for idx, tc in enumerate(test_cases):
            try:
                if isinstance(tc.actual_output, str) and len(tc.actual_output) > MAX_OUTPUT_CHARS and metric_name in {"toxicity", "bias", "answer_relevancy", "summarization"}:
                    tc.actual_output = tc.actual_output[:MAX_OUTPUT_CHARS]
                if metric_name in DE_METRIC_NEEDS_CONTEXT and contexts:
                    tc.retrieval_context = contexts[idx] if idx < len(contexts) else []
                if expected_outputs and hasattr(tc, "expected_output"):
                    tc.expected_output = expected_outputs[idx] if idx < len(expected_outputs) else None
                # For tool_correctness, skip steps without expected_tools to avoid errors
                if metric_name == "tool_correctness":
                    if not getattr(tc, "expected_tools", None):
                        continue
                    if not hasattr(tc, "tools_called"):
                        setattr(tc, "tools_called", [])
                metric_obj.measure(tc)
                score = getattr(metric_obj, "score", None)
                if isinstance(score, (int, float)):
                    per_step.append(max(0.0, min(1.0, float(score))))
            except Exception as e:
                print({"deepeval_metric_runtime_error": metric_name, "step": idx, "error": str(e)})
                continue
        if per_step:
            scores[metric_name] = sum(per_step) / len(per_step)
        else:
            print({"deepeval_metric_no_scores": metric_name})

    model_to_use = eval_model or "gpt-4o-mini"

    for name in selected:
        try:
            if name in DE_CONVERSATION_ONLY:
                print({"deepeval_metric_skipped": name, "reason": "conversation-only metric not supported"})
                continue
            if name == "g_eval":
                init = {"criteria": "Check correctness vs expected_output",
                        "evaluation_params": ["actual_output", "expected_output"]}
                if name in DE_METRIC_NEEDS_MODEL and model_to_use:
                    init["model"] = model_to_use
                run_metric(name, DEEP_EVAL_METRICS[name], init)
                continue
            # remaining metrics
            init: Dict = {}
            if name in DE_METRIC_NEEDS_MODEL and model_to_use and name not in DE_METRIC_NO_MODEL:
                init["model"] = model_to_use
            run_metric(name, DEEP_EVAL_METRICS[name], init)
        except Exception as e:
            print({"deepeval_metric_outer_error": name, "error": str(e)})
            continue

    return scores 