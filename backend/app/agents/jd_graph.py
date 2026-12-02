import operator
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from backend.app.agents.llm_gateway import LLMCallMetadata, LLMGateway
from backend.app.schemas.ai import HiringRubric, JDAuditResult, ParsedRequirements

MAX_JD_ITERATIONS = 3


class JDArchitectState(TypedDict):
    title: str
    company_name: str
    raw_requirements: str
    recruiter_instructions: str
    existing_jd: str
    parsed_requirements: dict[str, Any]
    jd_markdown: str
    rubric: dict[str, Any]
    audit_status: str
    quality_score: float
    bias_flags: list[str]
    feedback: str
    iteration: int
    revisions: Annotated[list[dict[str, Any]], operator.add]
    usage_logs: Annotated[list[dict[str, Any]], operator.add]


def _meta_to_dict(workflow_name: str, meta: LLMCallMetadata) -> dict[str, Any]:
    return {
        "workflow_name": workflow_name,
        "provider": meta.provider,
        "model": meta.model,
        "prompt_tokens": meta.prompt_tokens,
        "completion_tokens": meta.completion_tokens,
        "estimated_cost_usd": meta.estimated_cost_usd,
        "latency_ms": meta.latency_ms,
    }


class JDArchitectGraph:
    """Bounded LangGraph workflow that parses requirements, drafts/revises JDs, audits bias, and builds a Hiring Rubric."""

    def __init__(self, gateway: LLMGateway | None = None) -> None:
        self.gateway = gateway or LLMGateway()
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()

    async def _parse_requirements(self, state: JDArchitectState) -> dict[str, Any]:
        parsed, meta = await self.gateway.generate_structured(
            system_prompt=(
                "You are an expert technical recruiting architect. Extract structured role "
                "requirements from raw recruiter notes."
            ),
            user_prompt=(
                f"Role Title: {state['title']}\n"
                f"Company: {state['company_name']}\n"
                f"Raw Requirements:\n{state['raw_requirements']}"
            ),
            response_model=ParsedRequirements,
            workflow_name="jd_parse_requirements",
            mock_context={"raw_requirements": state["raw_requirements"]},
        )
        return {
            "parsed_requirements": parsed.model_dump(),
            "usage_logs": [_meta_to_dict("jd_parse_requirements", meta)],
        }

    async def _draft_or_revise_jd(self, state: JDArchitectState) -> dict[str, Any]:
        iteration = state.get("iteration", 0) + 1
        prior_jd = state.get("jd_markdown") or state.get("existing_jd") or ""
        feedback_parts = []
        if state.get("recruiter_instructions"):
            feedback_parts.append(f"Recruiter instructions: {state['recruiter_instructions']}")
        if state.get("feedback"):
            feedback_parts.append(f"Previous audit feedback: {state['feedback']}")

        user_prompt = (
            f"Role Title: {state['title']}\n"
            f"Company: {state['company_name']}\n"
            f"Structured Requirements: {state['parsed_requirements']}\n"
            f"Previous JD Draft: {prior_jd or 'N/A'}\n"
            f"Revision Guidance: {' | '.join(feedback_parts) if feedback_parts else 'Create an initial production-ready Markdown JD.'}"
        )
        jd_markdown, meta = await self.gateway.generate_text(
            system_prompt=(
                "You are a principal engineering recruiter. Write clear, inclusive, "
                "well-structured Markdown job descriptions with sections for About the Role, "
                "Key Responsibilities, Required Qualifications, Preferred Qualifications, and Equal Opportunity. "
                "Avoid exclusionary jargon or unrealistic requirement lists."
            ),
            user_prompt=user_prompt,
            workflow_name="jd_draft",
            temperature=0.3,
        )
        return {
            "jd_markdown": jd_markdown.strip(),
            "iteration": iteration,
            "usage_logs": [_meta_to_dict("jd_draft", meta)],
        }

    async def _audit_jd_and_build_rubric(self, state: JDArchitectState) -> dict[str, Any]:
        must_haves = state.get("parsed_requirements", {}).get("must_have_skills", [])
        audit, meta = await self.gateway.generate_structured(
            system_prompt=(
                "You are a hiring quality auditor. Evaluate the job description for clarity, "
                "alignment with requirements, and inclusive/unbiased language. Also synthesize a "
                "structured weighted Hiring Rubric whose criteria weights sum to 100."
            ),
            user_prompt=(
                f"Requirements: {state['parsed_requirements']}\n\n"
                f"Job Description:\n{state['jd_markdown']}"
            ),
            response_model=JDAuditResult,
            workflow_name="jd_audit_rubric",
            mock_context={"must_have_skills": must_haves},
        )
        normalized_rubric = self._normalize_rubric(audit.rubric)
        revision_entry = {
            "iteration": state["iteration"],
            "jd_markdown": state["jd_markdown"],
            "feedback": audit.feedback,
            "quality_score": audit.quality_score,
        }
        return {
            "audit_status": audit.status,
            "quality_score": audit.quality_score,
            "bias_flags": audit.bias_flags,
            "feedback": audit.feedback,
            "rubric": normalized_rubric.model_dump(),
            "revisions": [revision_entry],
            "usage_logs": [_meta_to_dict("jd_audit_rubric", meta)],
        }

    @staticmethod
    def _normalize_rubric(rubric: HiringRubric) -> HiringRubric:
        """Ensure rubric criterion weights deterministically sum to 100."""
        total = sum(c.weight for c in rubric.criteria)
        if total == 100 or total == 0:
            return rubric
        scaled = [max(5, round(c.weight * 100 / total)) for c in rubric.criteria]
        diff = 100 - sum(scaled)
        scaled[0] = max(5, scaled[0] + diff)
        for criterion, new_weight in zip(rubric.criteria, scaled, strict=True):
            criterion.weight = new_weight
        return rubric

    @staticmethod
    def _should_continue(state: JDArchitectState) -> str:
        if state.get("audit_status") == "approved":
            return END
        if state.get("iteration", 0) >= MAX_JD_ITERATIONS:
            return END
        return "draft_or_revise_jd"

    def _build_graph(self) -> Any:
        builder = StateGraph(JDArchitectState)
        builder.add_node("parse_requirements", self._parse_requirements)
        builder.add_node("draft_or_revise_jd", self._draft_or_revise_jd)
        builder.add_node("audit_jd_and_build_rubric", self._audit_jd_and_build_rubric)

        builder.add_edge(START, "parse_requirements")
        builder.add_edge("parse_requirements", "draft_or_revise_jd")
        builder.add_edge("draft_or_revise_jd", "audit_jd_and_build_rubric")
        builder.add_conditional_edges(
            "audit_jd_and_build_rubric",
            self._should_continue,
            {END: END, "draft_or_revise_jd": "draft_or_revise_jd"},
        )
        return builder.compile(checkpointer=self.checkpointer)

    async def run(
        self,
        thread_id: str,
        title: str,
        company_name: str,
        raw_requirements: str,
        existing_jd: str = "",
        recruiter_instructions: str = "",
    ) -> JDArchitectState:
        initial_state: JDArchitectState = {
            "title": title,
            "company_name": company_name,
            "raw_requirements": raw_requirements,
            "recruiter_instructions": recruiter_instructions,
            "existing_jd": existing_jd,
            "parsed_requirements": {},
            "jd_markdown": existing_jd,
            "rubric": {},
            "audit_status": "",
            "quality_score": 0.0,
            "bias_flags": [],
            "feedback": "",
            "iteration": 0,
            "revisions": [],
            "usage_logs": [],
        }
        result: JDArchitectState = await self.graph.ainvoke(
            initial_state,
            config={"configurable": {"thread_id": thread_id}},
        )
        return result
