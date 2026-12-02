import asyncio
import hashlib
import json
import math
import re
import time
from dataclasses import dataclass
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger, get_tracer
from backend.app.core.observability import emit_langfuse_generation
from backend.app.db.models import EMBEDDING_DIM

logger = get_logger(__name__)
tracer = get_tracer("llm-gateway")

T = TypeVar("T", bound=BaseModel)

# Approximate USD per 1M tokens (input, output) for cost ledger estimation
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "claude-3-5-sonnet-latest": (3.00, 15.00),
    "mock": (0.0, 0.0),
}


@dataclass
class LLMCallMetadata:
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    latency_ms: float


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_price, out_price = MODEL_PRICING_PER_1M.get(model, (0.50, 1.50))
    return round((prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000, 6)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def _hash_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic bag-of-tokens hashed embedding for offline/mock semantic similarity."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9+#.-]{2,}", text.lower())
    if not tokens:
        return vec
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


class LLMGateway:
    """Provider-agnostic async LLM & Embeddings gateway with retries, concurrency bounds, and telemetry."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._semaphore = asyncio.Semaphore(self.settings.llm_max_concurrency)

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        workflow_name: str,
        temperature: float = 0.2,
    ) -> tuple[str, LLMCallMetadata]:
        with tracer.start_as_current_span(f"llm.generate_text.{workflow_name}"):
            async with self._semaphore:
                start = time.perf_counter()
                provider = self.settings.llm_provider
                model = self.settings.llm_model if provider != "mock" else "mock"

                if provider == "mock":
                    text = self._mock_text_response(workflow_name, user_prompt)
                    prompt_tokens = max(1, len(user_prompt) // 4)
                    completion_tokens = max(1, len(text) // 4)
                else:
                    text, prompt_tokens, completion_tokens = await self._call_live_provider(
                        provider=provider,
                        model=model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=temperature,
                        json_schema=None,
                    )

                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                meta = LLMCallMetadata(
                    provider=provider,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    estimated_cost_usd=estimate_cost(model, prompt_tokens, completion_tokens),
                    latency_ms=latency_ms,
                )
                logger.info(
                    "llm_call_completed",
                    workflow=workflow_name,
                    provider=provider,
                    model=model,
                    latency_ms=latency_ms,
                    tokens=prompt_tokens + completion_tokens,
                )
                emit_langfuse_generation(
                    workflow_name=workflow_name,
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    output_text=text,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=latency_ms,
                    settings=self.settings,
                    metadata={"provider": provider, "cost_usd": meta.estimated_cost_usd},
                )
                return text, meta

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        workflow_name: str,
        temperature: float = 0.0,
        mock_context: dict[str, Any] | None = None,
    ) -> tuple[T, LLMCallMetadata]:
        with tracer.start_as_current_span(f"llm.generate_structured.{workflow_name}"):
            async with self._semaphore:
                start = time.perf_counter()
                provider = self.settings.llm_provider
                model = self.settings.llm_model if provider != "mock" else "mock"

                if provider == "mock":
                    parsed = self._mock_structured_response(
                        response_model, workflow_name, user_prompt, mock_context or {}
                    )
                    prompt_tokens = max(1, len(user_prompt) // 4)
                    completion_tokens = max(1, len(parsed.model_dump_json()) // 4)
                else:
                    schema = response_model.model_json_schema()
                    last_val_err: Exception | None = None
                    parsed_obj: T | None = None
                    prompt_tokens = 0
                    completion_tokens = 0
                    for parse_attempt in range(3):
                        raw_text, p_tok, c_tok = await self._call_live_provider(
                            provider=provider,
                            model=model,
                            system_prompt=(
                                f"{system_prompt}\n\n"
                                "Return ONLY valid, properly escaped JSON matching this JSON Schema:\n"
                                f"{json.dumps(schema)}"
                            ),
                            user_prompt=user_prompt,
                            temperature=temperature,
                            json_schema=schema,
                        )
                        prompt_tokens += p_tok
                        completion_tokens += c_tok
                        cleaned = self._extract_json_block(raw_text)
                        try:
                            parsed_obj = response_model.model_validate_json(cleaned)
                            break
                        except Exception as exc:
                            last_val_err = exc
                            logger.warning(
                                "llm_structured_json_retry",
                                workflow=workflow_name,
                                attempt=parse_attempt + 1,
                                error=str(exc)[:200],
                            )
                    if parsed_obj is None:
                        assert last_val_err is not None
                        raise last_val_err
                    parsed = parsed_obj

                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                meta = LLMCallMetadata(
                    provider=provider,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    estimated_cost_usd=estimate_cost(model, prompt_tokens, completion_tokens),
                    latency_ms=latency_ms,
                )
                logger.info(
                    "llm_structured_call_completed",
                    workflow=workflow_name,
                    provider=provider,
                    model=model,
                    latency_ms=latency_ms,
                    tokens=prompt_tokens + completion_tokens,
                )
                emit_langfuse_generation(
                    workflow_name=workflow_name,
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    output_text=parsed.model_dump_json(),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=latency_ms,
                    settings=self.settings,
                    metadata={"provider": provider, "cost_usd": meta.estimated_cost_usd},
                )
                return parsed, meta

    async def embed_text(self, text: str) -> list[float]:
        provider = self.settings.embedding_provider
        if provider == "mock" or not text.strip():
            return _hash_embedding(text, EMBEDDING_DIM)

        if provider == "gemini" and self.settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.settings.embedding_model}:embedContent"
            )
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": self.settings.gemini_api_key},
                    json={
                        "content": {"parts": [{"text": text[:8000]}]},
                        "outputDimensionality": EMBEDDING_DIM,
                    },
                )
                resp.raise_for_status()
                values = resp.json().get("embedding", {}).get("values", [])
                if len(values) == EMBEDDING_DIM:
                    return [float(x) for x in values]

        if provider == "openai" and self.settings.openai_api_key:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                    json={
                        "model": self.settings.embedding_model,
                        "input": text[:8000],
                        "dimensions": EMBEDDING_DIM,
                    },
                )
                resp.raise_for_status()
                values = resp.json()["data"][0]["embedding"]
                if len(values) == EMBEDDING_DIM:
                    return [float(x) for x in values]

        return _hash_embedding(text, EMBEDDING_DIM)

    async def _call_live_provider(
        self,
        provider: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_schema: dict[str, Any] | None,
    ) -> tuple[str, int, int]:
        max_retries = 3
        delay = 1.5
        last_exc: Exception | None = None

        for attempt in range(max_retries):
            try:
                if provider == "gemini":
                    return await self._call_gemini(
                        model, system_prompt, user_prompt, temperature, json_schema is not None
                    )
                if provider == "openai":
                    return await self._call_openai(
                        model, system_prompt, user_prompt, temperature, json_schema is not None
                    )
                if provider == "anthropic":
                    return await self._call_anthropic(
                        model, system_prompt, user_prompt, temperature
                    )
                if provider == "ollama":
                    return await self._call_ollama(
                        model, system_prompt, user_prompt, temperature, json_schema is not None
                    )
                raise ValueError(f"Unsupported LLM provider: {provider}")
            except Exception as exc:
                last_exc = exc
                if attempt < max_retries - 1:
                    logger.warning(
                        "llm_call_retry",
                        provider=provider,
                        attempt=attempt + 1,
                        error=str(exc),
                    )
                    await asyncio.sleep(delay)
                    delay *= 2
        assert last_exc is not None
        raise last_exc

    async def _call_gemini(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        expect_json: bool,
    ) -> tuple[str, int, int]:
        if not self.settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if expect_json:
            gen_cfg["responseMimeType"] = "application/json"

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": self.settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata", {})
        return (
            text,
            int(usage.get("promptTokenCount", 0)),
            int(usage.get("candidatesTokenCount", 0)),
        )

    async def _call_openai(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        expect_json: bool,
    ) -> tuple[str, int, int]:
        if not self.settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        payload: dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if expect_json:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return (
            text,
            int(usage.get("prompt_tokens", 0)),
            int(usage.get("completion_tokens", 0)),
        )

    async def _call_anthropic(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> tuple[str, int, int]:
        if not self.settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not configured")
        payload = {
            "model": model,
            "max_tokens": 4096,
            "temperature": temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                },
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["content"][0]["text"]
        usage = data.get("usage", {})
        return (
            text,
            int(usage.get("input_tokens", 0)),
            int(usage.get("output_tokens", 0)),
        )

    async def _call_ollama(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        expect_json: bool,
    ) -> tuple[str, int, int]:
        payload: dict[str, Any] = {
            "model": model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if expect_json:
            payload["format"] = "json"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self.settings.ollama_base_url.rstrip('/')}/api/chat", json=payload
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["message"]["content"]
        return (
            text,
            int(data.get("prompt_eval_count", 0)),
            int(data.get("eval_count", 0)),
        )

    @staticmethod
    def _extract_json_block(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
            stripped = re.sub(r"\s*```$", "", stripped)
        return stripped.strip()

    @staticmethod
    def _mock_text_response(workflow_name: str, user_prompt: str) -> str:
        if "jd_draft" in workflow_name:
            title_match = re.search(r"Role Title:\s*(.+)", user_prompt)
            company_match = re.search(r"Company:\s*(.+)", user_prompt)
            title = title_match.group(1).strip() if title_match else "AI Engineer"
            company = company_match.group(1).strip() if company_match else "Acme AI"
            return (
                f"# {title}\n\n"
                f"**Company:** {company}  \n"
                f"**Location:** Remote / Hybrid | **Employment Type:** Full-time\n\n"
                f"## About the Role\n"
                f"{company} is hiring a **{title}** to design, ship, and scale production AI systems "
                f"and reliable engineering workflows.\n\n"
                f"## Key Responsibilities\n"
                f"- Architect and deploy production backend services and LLM/agentic pipelines.\n"
                f"- Build automated evaluation harnesses, observability, and guardrails.\n"
                f"- Collaborate with product and engineering teams to deliver measurable impact.\n\n"
                f"## Required Qualifications\n"
                f"- Strong proficiency in Python, FastAPI, SQL/PostgreSQL, and modern AI workflows.\n"
                f"- Experience shipping tested, containerized services in production.\n"
                f"- Clear written communication and structured problem-solving skills.\n\n"
                f"## Preferred Qualifications\n"
                f"- Hands-on experience with LangGraph, vector search (`pgvector`), and React/TypeScript.\n"
                f"- Track record of designing LLM evaluation suites and cost/latency optimization.\n\n"
                f"## Equal Opportunity\n"
                f"{company} is an equal opportunity employer and welcomes candidates from all backgrounds.\n"
            )
        return "Mock response generated."

    @staticmethod
    def _mock_structured_response(
        response_model: type[T],
        workflow_name: str,
        user_prompt: str,
        ctx: dict[str, Any],
    ) -> T:
        from backend.app.schemas.ai import (
            CriterionScore,
            HiringRubric,
            InterviewGuideResult,
            InterviewQuestion,
            JDAuditResult,
            OutreachEmailDraft,
            ParsedRequirements,
            ResumeEvaluationResult,
            RubricCriterion,
        )

        if response_model is ParsedRequirements:
            raw = ctx.get("raw_requirements", user_prompt)
            known_skills = [
                "Python",
                "FastAPI",
                "PostgreSQL",
                "Docker",
                "LangGraph",
                "PyTorch",
                "Machine Learning",
                "TypeScript",
                "React",
                "Kubernetes",
                "AWS",
                "NLP",
                "LLM",
                "RAG",
                "SQL",
            ]
            found = [s for s in known_skills if re.search(rf"\b{re.escape(s)}\b", raw, re.IGNORECASE)]
            if not found:
                found = ["Python", "FastAPI", "SQL", "LLM Engineering"]
            return response_model.model_validate(
                ParsedRequirements(
                    seniority="Senior" if "senior" in raw.lower() else "Mid-Level",
                    experience_years="3+ years" if "senior" in raw.lower() else "1-3 years",
                    must_have_skills=found[:5],
                    nice_to_have_skills=found[5:] or ["Docker", "Observability"],
                    location="Remote",
                    employment_type="Full-time",
                    compensation="Competitive + Equity",
                    responsibilities_summary=[
                        "Design and ship production AI workflows",
                        "Maintain high reliability, tests, and observability",
                    ],
                ).model_dump()
            )

        if response_model is JDAuditResult:
            must_haves: list[str] = ctx.get("must_have_skills", ["Python", "FastAPI", "LLM"])
            rubric = HiringRubric(
                criteria=[
                    RubricCriterion(
                        name="Core Technical Stack",
                        weight=40,
                        must_have=True,
                        scoring_guide=f"Demonstrated production experience with {', '.join(must_haves[:4])}.",
                    ),
                    RubricCriterion(
                        name="AI & Systems Architecture",
                        weight=30,
                        must_have=True,
                        scoring_guide="Experience building reliable pipelines, evals, APIs, or ML/LLM systems.",
                    ),
                    RubricCriterion(
                        name="Production & Delivery Impact",
                        weight=20,
                        must_have=False,
                        scoring_guide="Quantified outcomes, testing, CI/CD, Docker/cloud deployment.",
                    ),
                    RubricCriterion(
                        name="Communication & Collaboration",
                        weight=10,
                        must_have=False,
                        scoring_guide="Clear resume structure, leadership, mentoring, or open-source work.",
                    ),
                ],
                shortlist_threshold=75,
                maybe_threshold=55,
            )
            return response_model.model_validate(
                JDAuditResult(
                    status="approved",
                    quality_score=92.0,
                    bias_flags=[],
                    feedback="Clear, inclusive, and well-structured job description with measurable rubric.",
                    rubric=rubric,
                ).model_dump()
            )

        if response_model is ResumeEvaluationResult:
            resume_text: str = ctx.get("resume_text", "")
            rubric_dict: dict[str, Any] = ctx.get("rubric", {})
            injection_flagged: bool = bool(ctx.get("injection_flagged", False))
            injection_evidence: list[str] = list(ctx.get("injection_evidence", []))
            semantic_sim: float = float(ctx.get("semantic_similarity", 0.5))

            criteria = rubric_dict.get("criteria") or [
                {"name": "Core Technical Stack", "weight": 50, "scoring_guide": "Python FastAPI SQL LLM"},
                {"name": "Production Impact", "weight": 50, "scoring_guide": "Docker CI/CD production"},
            ]
            resume_lower = resume_text.lower()
            lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]

            criterion_scores: list[CriterionScore] = []
            for c in criteria:
                guide_tokens = [
                    t
                    for t in re.findall(r"[a-z0-9+#]{2,}", f"{c['name']} {c.get('scoring_guide', '')}".lower())
                    if t not in {"with", "experience", "and", "the", "for", "from", "that", "this", "or"}
                ]
                unique_tokens = list(dict.fromkeys(guide_tokens))
                matched = [t for t in unique_tokens if t in resume_lower]
                ratio = (len(matched) / max(1, min(len(unique_tokens), 6)))
                base = min(98.0, round(25.0 + ratio * 70.0, 1))
                if len(resume_text.strip()) < 80:
                    base = min(base, 25.0)
                if injection_flagged:
                    base = max(10.0, round(base * 0.55, 1))

                quotes = [
                    ln[:160]
                    for ln in lines
                    if any(tok in ln.lower() for tok in matched[:3])
                ][:2]
                if not quotes and lines:
                    quotes = [lines[0][:160]]

                criterion_scores.append(
                    CriterionScore(
                        criterion_name=c["name"],
                        weight=int(c["weight"]),
                        score=base,
                        evidence_quotes=quotes,
                        rationale=(
                            f"Matched {len(matched)} rubric signals ({', '.join(matched[:4]) or 'none'})."
                        ),
                    )
                )

            total_weight = sum(cs.weight for cs in criterion_scores) or 100
            overall = round(
                sum(cs.score * cs.weight for cs in criterion_scores) / total_weight, 1
            )
            shortlist_th = int(rubric_dict.get("shortlist_threshold", 75))
            maybe_th = int(rubric_dict.get("maybe_threshold", 55))

            if injection_flagged:
                decision: Any = "reject"
            elif overall >= shortlist_th:
                decision = "shortlist"
            elif overall >= maybe_th:
                decision = "maybe"
            else:
                decision = "reject"

            strengths = [
                f"Strong alignment on {cs.criterion_name} ({cs.score}/100)"
                for cs in criterion_scores
                if cs.score >= 70
            ]
            gaps = [
                f"Limited evidence for {cs.criterion_name} ({cs.score}/100)"
                for cs in criterion_scores
                if cs.score < 60
            ]
            red_flags = (
                ["Prompt injection attempt detected in resume content."] if injection_flagged else []
            )
            confidence = 0.45 if len(resume_text.strip()) < 80 else 0.86

            return response_model.model_validate(
                ResumeEvaluationResult(
                    summary=(
                        f"Candidate achieved a weighted rubric score of {overall}/100 "
                        f"with semantic similarity {semantic_sim:.2f}."
                    ),
                    criterion_scores=criterion_scores,
                    overall_score=overall,
                    semantic_similarity=round(semantic_sim, 3),
                    decision=decision,
                    strengths=strengths or ["Clear baseline background"],
                    gaps=gaps,
                    red_flags=red_flags,
                    confidence=confidence,
                    injection_attempt_detected=injection_flagged,
                    injection_evidence=injection_evidence,
                ).model_dump()
            )

        if response_model is OutreachEmailDraft:
            candidate_name = ctx.get("candidate_name", "Candidate")
            job_title = ctx.get("job_title", "the role")
            company_name = ctx.get("company_name", "our team")
            email_type = ctx.get("email_type", "shortlist")
            booking_url = ctx.get("booking_url")

            if email_type == "interview_invite" and booking_url:
                return response_model.model_validate(
                    OutreachEmailDraft(
                        subject=f"Interview Invitation: {job_title} at {company_name}",
                        body_markdown=(
                            f"Hi {candidate_name},\n\n"
                            f"We were impressed by your application for **{job_title}** at **{company_name}** "
                            f"and would love to invite you to a 1-on-1 interview.\n\n"
                            f"Please choose a convenient time slot using your personal scheduling link:\n"
                            f"{booking_url}\n\n"
                            f"Best regards,\n{company_name} Recruiting Team"
                        ),
                    ).model_dump()
                )
            if email_type == "shortlist":
                return response_model.model_validate(
                    OutreachEmailDraft(
                        subject=f"Next Steps: {job_title} at {company_name}",
                        body_markdown=(
                            f"Hi {candidate_name},\n\n"
                            f"Thank you for applying for **{job_title}** at **{company_name}**. "
                            f"Our hiring team has reviewed your background and shortlisted you for the next stage.\n\n"
                            f"We will follow up shortly with a 1-on-1 interview booking link.\n\n"
                            f"Best regards,\n{company_name} Recruiting Team"
                        ),
                    ).model_dump()
                )
            return response_model.model_validate(
                OutreachEmailDraft(
                    subject=f"Update on your {job_title} application at {company_name}",
                    body_markdown=(
                        f"Hi {candidate_name},\n\n"
                        f"Thank you for taking the time to apply for **{job_title}** at **{company_name}**. "
                        f"After careful review, we won't be moving forward at this stage, "
                        f"but we appreciate your interest and wish you the best in your search.\n\n"
                        f"Best regards,\n{company_name} Recruiting Team"
                    ),
                ).model_dump()
            )

        if response_model is InterviewGuideResult:
            cand_name = ctx.get("candidate_name", "Candidate")
            job_title = ctx.get("job_title", "AI Engineer")
            gaps = ctx.get("gaps") or ["production deployment scale"]
            return response_model.model_validate(
                InterviewGuideResult(
                    candidate_focus_summary=(
                        f"Tailored 45-minute technical deep-dive for {cand_name} ({job_title}) "
                        f"focusing on verifying hands-on architecture claims and probing {gaps[0]}."
                    ),
                    recommended_duration_minutes=45,
                    questions=[
                        InterviewQuestion(
                            category="claim_verification",
                            target_signal="Core technical stack & production ownership",
                            question=(
                                "Walk through the most complex backend or AI pipeline on your resume—"
                                "what were the latency/cost bottlenecks and how did you measure improvements?"
                            ),
                            strong_answer_rubric=(
                                "Cites concrete metrics, explains trade-offs (caching, batching, async concurrency), "
                                "and owns specific design decisions."
                            ),
                            red_flag_signal="High-level buzzwords with no concrete failure modes or metrics.",
                        ),
                        InterviewQuestion(
                            category="gap_probe",
                            target_signal=str(gaps[0]),
                            question=(
                                f"We noticed limited detail on {gaps[0]}. How would you design and test "
                                "a reliable production rollout for this system under real user traffic?"
                            ),
                            strong_answer_rubric=(
                                "Covers staged rollout, observability, rollback strategy, and automated regression checks."
                            ),
                            red_flag_signal="Ignores failure handling, monitoring, or data safety.",
                        ),
                        InterviewQuestion(
                            category="system_design",
                            target_signal="End-to-end AI reliability & guardrails",
                            question=(
                                "How would you prevent prompt-injection attacks and silent quality regressions "
                                "when an LLM evaluates untrusted user documents at scale?"
                            ),
                            strong_answer_rubric=(
                                "Separates untrusted data from instructions, validates structured outputs deterministically, "
                                "and runs golden-dataset evals in CI."
                            ),
                            red_flag_signal="Relies solely on a single prompt without guardrails or evaluation metrics.",
                        ),
                    ],
                    closing_evaluation_checklist=[
                        "Verified hands-on depth behind top resume claims",
                        "Assessed production debugging & observability instincts",
                        "Evaluated communication clarity and cross-functional collaboration",
                    ],
                ).model_dump()
            )

        raise ValueError(f"No mock handler for {response_model.__name__}")
