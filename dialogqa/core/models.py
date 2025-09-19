from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class Persona(BaseModel):
    name: str
    age_group: Optional[Literal["child", "teen", "adult", "senior"]] = None
    culture: Optional[str] = None
    style: Optional[str] = Field(
        default=None, description="e.g., concise, verbose, polite, slangy"
    )


class Step(BaseModel):
    user_utterance: str
    expected_contains: Optional[str] = Field(
        default=None, description="Simple contains check against SUT response"
    )
    expected_goal_progress: Optional[float] = Field(
        default=None,
        description="Optional progress value [0,1] to indicate milestone achievement",
    )
    expected_output: Optional[str] = Field(
        default=None, description="Ideal/target output (for some DeepEval metrics)"
    )
    retrieval_context: List[str] = Field(
        default_factory=list,
        description="Optional retrieval context passages (for RAG metrics)",
    )
    expected_tools_sequence: Optional[List[str]] = Field(
        default=None,
        description="Optional expected ordered subsequence of tools for this step (for tool sequence assertions)",
    )


class Scenario(BaseModel):
    id: str
    description: Optional[str] = None
    persona: Optional[Persona] = None
    steps: List[Step]
    goal: Optional[str] = None


class Playbook(BaseModel):
    title: str
    scenarios: List[Scenario]
    metadata: Dict[str, Any] = Field(default_factory=dict)


class StepResult(BaseModel):
    step_index: int
    user_utterance: str
    sut_response: str
    contains_pass: Optional[bool] = None
    goal_progress: float = 0.0
    # Performance & cost
    latency_ms: Optional[float] = Field(default=None, description="End-to-end latency for this turn in milliseconds")
    tokens_input: Optional[int] = Field(default=None, description="Prompt tokens used for this step (if available)")
    tokens_output: Optional[int] = Field(default=None, description="Completion tokens used for this step (if available)")
    tokens_total: Optional[int] = Field(default=None, description="Total tokens used for this step (if available)")
    cost_usd: Optional[float] = Field(default=None, description="Estimated USD cost for this step (if available)")
    # Tools (agent) traces
    tools_called: List[str] = Field(default_factory=list)
    tools_success: Optional[bool] = Field(default=None, description="Overall success flag for tools in this step if provided")
    tools_latency_ms: Optional[float] = Field(default=None, description="Total latency across tool calls if provided")
    tools_sequence_pass: Optional[bool] = Field(default=None, description="Whether expected_tools_sequence matched as an ordered subsequence")


class ScenarioResult(BaseModel):
    scenario_id: str
    persona_name: Optional[str] = None
    steps: List[StepResult] = Field(default_factory=list)
    goal_achieved: bool = False
    score: float = 0.0
    deepeval_scores: Dict[str, float] = Field(default_factory=dict)
    # Aggregates
    total_latency_ms: float = 0.0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    # Tool aggregates
    total_tools: int = 0
    tool_success_rate: float = 0.0
    tool_latency_ms_total: float = 0.0
    tool_sequence_pass_rate: float = 0.0


class EvaluationReport(BaseModel):
    title: str
    results: List[ScenarioResult] = Field(default_factory=list)
    # Optional budgets
    budget_ms: Optional[float] = Field(default=None, description="Total latency budget across all scenarios (ms)")
    budget_tokens: Optional[int] = Field(default=None, description="Total token budget across all scenarios")
    budget_usd: Optional[float] = Field(default=None, description="Total cost budget across all scenarios (USD)")
    # Prompt metadata (optional)
    prompt_tag: Optional[str] = Field(default=None, description="User-provided prompt tag/label")
    prompt_hash: Optional[str] = Field(default=None, description="Hash of the system prompt for versioning")
    system_prompt_preview: Optional[str] = Field(default=None, description="First characters of the system prompt for quick identification")

    def summary(self) -> Dict[str, Any]:
        total = len(self.results)
        achieved = sum(1 for r in self.results if r.goal_achieved)
        avg_score = (
            sum(r.score for r in self.results) / total if total > 0 else 0.0
        )
        total_latency_ms = sum((r.total_latency_ms or 0.0) for r in self.results)
        total_tokens = sum((r.total_tokens or 0) for r in self.results)
        total_cost_usd = sum((r.total_cost_usd or 0.0) for r in self.results)
        alerts: List[str] = []
        if self.budget_ms is not None and total_latency_ms > self.budget_ms:
            alerts.append("latency_budget_exceeded")
        if self.budget_tokens is not None and total_tokens > self.budget_tokens:
            alerts.append("token_budget_exceeded")
        if self.budget_usd is not None and total_cost_usd > self.budget_usd:
            alerts.append("cost_budget_exceeded")
        return {
            "total": total,
            "achieved": achieved,
            "avg_score": round(avg_score, 3),
            "totals": {
                "latency_ms": round(total_latency_ms, 2),
                "tokens": int(total_tokens),
                "cost_usd": round(total_cost_usd, 6),
            },
            "budgets": {
                "latency_ms": self.budget_ms,
                "tokens": self.budget_tokens,
                "cost_usd": self.budget_usd,
            },
            "alerts": alerts,
            "prompt": {
                "tag": self.prompt_tag,
                "hash": self.prompt_hash,
                "preview": self.system_prompt_preview,
            }
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()