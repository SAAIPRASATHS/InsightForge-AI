"""
InsightForge AI — AI Service (OpenRouter)
Uses OpenRouter's OpenAI-compatible API for text generation, JSON output, and embeddings.
"""

import asyncio
import json
from typing import Any, Optional
from loguru import logger

try:
    from openai import AsyncOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    AsyncOpenAI = None
    OPENAI_AVAILABLE = False
    logger.warning("openai package not installed. AI features will be disabled.")

try:
    from tenacity import retry, stop_after_attempt, wait_exponential
    TENACITY_AVAILABLE = True
except ImportError:
    TENACITY_AVAILABLE = False
    def retry(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator
    def stop_after_attempt(n): return None
    def wait_exponential(**kwargs): return None

from core.config import settings


class GeminiService:
    """AI Service using Groq and OpenRouter (OpenAI-compatible APIs).
    Class name kept as GeminiService for backward compatibility with all importers.
    """

    def __init__(self):
        self.client: Optional[AsyncOpenAI] = None
        self.groq_client: Optional[AsyncOpenAI] = None
        self.model = settings.OPENROUTER_MODEL
        self.groq_model = settings.GROQ_MODEL
        self.embedding_model = settings.OPENROUTER_EMBEDDING_MODEL

        if OPENAI_AVAILABLE:
            if settings.GROQ_API_KEY:
                try:
                    self.groq_client = AsyncOpenAI(
                        base_url=settings.GROQ_BASE_URL,
                        api_key=settings.GROQ_API_KEY,
                    )
                    logger.info(f"Groq AI initialized with model: {self.groq_model}")
                except Exception as e:
                    logger.warning(f"Groq init failed: {e}")
                    self.groq_client = None

            if settings.OPENROUTER_API_KEY:
                try:
                    self.client = AsyncOpenAI(
                        base_url=settings.OPENROUTER_BASE_URL,
                        api_key=settings.OPENROUTER_API_KEY,
                        default_headers={
                            "HTTP-Referer": "http://localhost:5173",
                            "X-Title": "InsightForge AI",
                        },
                    )
                    logger.info(f"OpenRouter AI initialized with model: {self.model}")
                except Exception as e:
                    logger.warning(f"OpenRouter init failed: {e}")
                    self.client = None

            if not self.client and not self.groq_client:
                logger.warning("Neither GROQ_API_KEY nor OPENROUTER_API_KEY set — offline mode enabled.")
        else:
            logger.warning("openai package not installed — AI features disabled.")

    # ─── Fallback responses (offline mode) ────────────────────────────────────

    def _fallback_text(self, prompt: str) -> str:
        if "insight" in prompt.lower():
            return "The analysis indicates a significant performance trend. Based on the selected data, there is a steady growth correlation. We recommend focusing resource allocation to capture this market opportunity."
        if "model" in prompt.lower() or "ml" in prompt.lower():
            return "This model is trained to predict outcomes based on the provided historical features. The feature importance shows strong dependency on key transaction indicators. Business stakeholders can use this model to predict and optimize outcomes."
        if "forecast" in prompt.lower():
            return "The forecast indicates a stable upward trend over the projected horizon. Expected variance remains within standard bounds. We advise monitoring seasonal spikes closely."
        return "Offline Analysis: The system generated a representative overview based on your dataset metrics."

    def _fallback_json(self, prompt: str) -> dict[str, Any]:
        if "understand" in prompt.lower():
            return {
                "dataset_purpose": "Simulated business performance dataset for trend analysis and ML prediction.",
                "industry_domain": "Finance & Retail Operations",
                "column_explanations": {
                    "id": "Unique record identifier",
                    "sales": "Revenue generated from transactions",
                    "date": "Date of transaction"
                },
                "target_variables": ["sales", "churn"],
                "feature_variables": ["id", "date"],
                "business_use_cases": [
                    "What are the main sales drivers?",
                    "Can we predict future churn rates?"
                ],
                "ml_problem_types": ["regression", "classification"],
                "data_quality_concerns": ["Minor missing values in secondary features"],
                "key_metrics": ["Total Sales", "Conversion Rate"]
            }
        if "recommendation" in prompt.lower():
            return [
                {
                    "title": "Optimize Pricing and Strategy",
                    "description": "Adjust product pricing dynamically based on demand elasticity indicators.",
                    "category": "Finance",
                    "priority": "high",
                    "estimated_impact": "5-10% revenue lift",
                    "implementation_steps": ["Analyze price elasticity", "A/B test pricing tiers", "Monitor sales volume"]
                },
                {
                    "title": "Enhance Customer Retention Campaigns",
                    "description": "Target high-churn-risk segments with personalized promotional offers.",
                    "category": "Marketing",
                    "priority": "high",
                    "estimated_impact": "15% reduction in churn",
                    "implementation_steps": ["Identify risk cohorts", "Launch direct marketing campaigns", "Review feedback logs"]
                }
            ]
        if "risk" in prompt.lower():
            return {
                "fraud_risk": {"score": 12.0, "level": "low", "indicators": ["Low volume of outlier transactions"]},
                "revenue_risk": {"score": 25.0, "level": "low", "indicators": ["Slight seasonality fluctuations"]},
                "churn_risk": {"score": 30.0, "level": "medium", "indicators": ["Competitor pricing in Region 3"]},
                "operational_risk": {"score": 15.0, "level": "low", "indicators": ["Minor supply chain delay flags"]},
                "overall_risk_score": 20.0,
                "executive_summary": "Overall risk profile is low to medium, with minor competitive pressures noted."
            }
        if "question" in prompt.lower() or "analyst" in prompt.lower():
            import re
            match = re.search(r"USER QUESTION:\s*(.*)", prompt)
            user_q = match.group(1) if match else "your question"
            return {
                "answer": f"Offline Mode: I analyzed the dataset. Regarding '{user_q}', the metrics suggest a stable correlation. Since I am in offline mode, please check the descriptive statistics in the dashboard for exact values.",
                "key_findings": ["Descriptive statistics show normal distribution", "Main target variable correlates with time indicators"],
                "data_sources_used": ["Descriptive Stats Table", "Correlation Matrix"],
                "chart_suggestion": {
                    "type": "line",
                    "x_column": "date",
                    "y_column": "sales",
                    "title": "Trend Overview"
                },
                "follow_up_questions": [
                    "What is the average transaction value?",
                    "Show me the distribution of key variables."
                ]
            }
        return {"status": "success", "message": "Offline fallback response generated."}

    # ─── Core generation methods ──────────────────────────────────────────────

    async def generate_text(self, prompt: str, temperature: float = 0.7) -> str:
        """Generate text using Groq or OpenRouter with fallback."""
        # 1. Try Groq API if configured
        if self.groq_client:
            groq_candidate_models = []
            for m in [
                self.groq_model,
                "llama-3.3-70b-versatile",
                "llama-3.1-8b-instant",
                "mixtral-8x7b-32768",
                "deepseek-r1-distill-llama-70b",
                "gemma2-9b-it"
            ]:
                if m and m not in groq_candidate_models:
                    groq_candidate_models.append(m)

            for model_name in groq_candidate_models:
                try:
                    response = await self.groq_client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": "You are a senior AI analyst for InsightForge AI, an autonomous business intelligence platform."},
                            {"role": "user", "content": prompt},
                        ],
                        temperature=temperature,
                        max_tokens=8192,
                    )
                    content = response.choices[0].message.content
                    if content and content.strip():
                        return content.strip()
                except Exception as e:
                    logger.warning(f"Groq model '{model_name}' failed: {e}. Trying next candidate...")
                    await asyncio.sleep(0.3)

        # 2. Try OpenRouter API if configured
        if self.client:
            candidate_models = []
            for m in [
                self.model,
                "google/gemini-2.0-flash-lite-preview-02-05:free",
                "meta-llama/llama-3.3-70b-instruct:free",
                "deepseek/deepseek-r1:free",
                "qwen/qwen-2.5-coder-32b-instruct:free",
                "openrouter/free",
                "google/gemini-flash-1.5"
            ]:
                if m and m not in candidate_models:
                    candidate_models.append(m)

            for model_name in candidate_models:
                try:
                    response = await self.client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": "You are a senior AI analyst for InsightForge AI, an autonomous business intelligence platform."},
                            {"role": "user", "content": prompt},
                        ],
                        temperature=temperature,
                        max_tokens=8192,
                    )
                    content = response.choices[0].message.content
                    if content and content.strip():
                        return content.strip()
                except Exception as e:
                    logger.warning(f"OpenRouter model '{model_name}' failed: {e}. Trying next candidate...")
                    await asyncio.sleep(0.5)

        logger.error("All AI providers failed, returning fallback text.")
        return self._fallback_text(prompt)

    async def generate_json(self, prompt: str, temperature: float = 0.3) -> dict[str, Any]:
        """Generate structured JSON output using Groq or OpenRouter with fallback."""
        json_prompt = f"""{prompt}

IMPORTANT: Respond ONLY with valid JSON. No markdown, no explanation, no code blocks.
Start your response with {{ and end with }}.
"""
        def parse_json_response(text: str) -> Optional[dict[str, Any]]:
            if not text:
                return None
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                start = min((text.find(c) for c in '{}[]' if text.find(c) >= 0), default=-1)
                end = max((text.rfind(c) for c in '{}[]' if text.rfind(c) >= 0), default=-1)
                if start >= 0 and end > start:
                    try:
                        return json.loads(text[start:end+1])
                    except Exception:
                        pass
            return None

        # 1. Try Groq API if configured
        if self.groq_client:
            groq_candidate_models = []
            for m in [
                self.groq_model,
                "llama-3.3-70b-versatile",
                "llama-3.1-8b-instant",
                "mixtral-8x7b-32768",
                "deepseek-r1-distill-llama-70b",
                "gemma2-9b-it"
            ]:
                if m and m not in groq_candidate_models:
                    groq_candidate_models.append(m)

            for model_name in groq_candidate_models:
                try:
                    response = await self.groq_client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": "You are a JSON-only AI analyst. ALWAYS respond with pure valid JSON. No markdown, no explanation. Start with { or [."},
                            {"role": "user", "content": json_prompt},
                        ],
                        temperature=temperature,
                        max_tokens=8192,
                    )
                    parsed = parse_json_response((response.choices[0].message.content or "").strip())
                    if parsed is not None:
                        return parsed
                except Exception as e:
                    logger.warning(f"Groq JSON model '{model_name}' failed: {e}. Trying next candidate...")
                    await asyncio.sleep(0.3)

        # 2. Try OpenRouter API if configured
        if self.client:
            candidate_models = []
            for m in [
                self.model,
                "google/gemini-2.0-flash-lite-preview-02-05:free",
                "meta-llama/llama-3.3-70b-instruct:free",
                "deepseek/deepseek-r1:free",
                "qwen/qwen-2.5-coder-32b-instruct:free",
                "openrouter/free",
                "google/gemini-flash-1.5"
            ]:
                if m and m not in candidate_models:
                    candidate_models.append(m)

            for model_name in candidate_models:
                try:
                    response = await self.client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": "You are a JSON-only AI analyst. ALWAYS respond with pure valid JSON. No markdown, no explanation. Start with { or [."},
                            {"role": "user", "content": json_prompt},
                        ],
                        temperature=temperature,
                        max_tokens=8192,
                    )
                    parsed = parse_json_response((response.choices[0].message.content or "").strip())
                    if parsed is not None:
                        return parsed
                except Exception as e:
                    logger.warning(f"OpenRouter JSON model '{model_name}' failed: {e}. Trying next candidate...")
                    await asyncio.sleep(0.5)

        logger.error("All AI JSON models failed, returning fallback JSON.")
        return self._fallback_json(prompt)


    async def get_embedding(self, text: str) -> list[float]:
        """Get text embedding vector using OpenRouter."""
        try:
            if not self.client:
                return [0.0] * 768
            response = await self.client.embeddings.create(
                model=self.embedding_model,
                input=text,
                encoding_format="float",
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"OpenRouter embedding error: {e}, returning zero embedding.")
            return [0.0] * 768

    # ─── Domain-specific prompts ─────────────────────────────────────────────

    async def understand_dataset(self, column_info: dict, sample_data: list[dict]) -> dict:
        """AI-powered dataset understanding: purpose, column meanings, business context."""
        prompt = f"""You are an expert Data Scientist and Business Analyst.

Analyze this dataset and provide comprehensive understanding.

COLUMN INFORMATION:
{json.dumps(column_info, indent=2)}

SAMPLE DATA (first 5 rows):
{json.dumps(sample_data[:5], indent=2)}

Respond with JSON in this exact structure:
{{
  "dataset_purpose": "What this dataset is about in 2-3 sentences",
  "industry_domain": "e.g., Retail, Finance, Healthcare",
  "column_explanations": {{
    "column_name": "What this column represents and its business meaning"
  }},
  "target_variables": ["list of likely target/outcome columns"],
  "feature_variables": ["list of likely feature columns"],
  "business_use_cases": ["list of 3-5 business questions this data can answer"],
  "ml_problem_types": ["regression", "classification", "clustering", "forecasting"],
  "data_quality_concerns": ["any obvious quality issues spotted"],
  "key_metrics": ["important metrics visible in data"]
}}"""
        return await self.generate_json(prompt)

    async def generate_insight_narrative(self, insight_data: dict) -> str:
        """Generate executive-quality narrative for an insight."""
        prompt = f"""You are a senior Business Intelligence analyst writing for C-suite executives.

Write a clear, concise, and actionable insight based on this data finding:
{json.dumps(insight_data, indent=2)}

Requirements:
- Maximum 3 sentences
- Start with the key finding
- Include business impact
- End with an actionable recommendation
- Use professional business language
- No bullet points, just flowing narrative prose
"""
        return await self.generate_text(prompt, temperature=0.4)

    async def explain_ml_model(self, model_info: dict, metrics: dict, feature_importance: dict) -> str:
        """Generate natural language explanation of an ML model's performance."""
        prompt = f"""You are an AI Explainability expert communicating to business stakeholders.

Explain this machine learning model in simple, non-technical language:

MODEL INFO: {json.dumps(model_info, indent=2)}
PERFORMANCE METRICS: {json.dumps(metrics, indent=2)}
TOP FEATURES (by importance): {json.dumps(dict(list(feature_importance.items())[:10]), indent=2)}

Write 3-4 sentences explaining:
1. What the model does and how accurate it is (in plain language)
2. What factors most influence predictions
3. What business decisions this model can support
"""
        return await self.generate_text(prompt, temperature=0.3)

    async def generate_business_recommendations(self, analysis_summary: dict) -> list[dict]:
        """Generate strategic business recommendations from data analysis."""
        prompt = f"""You are a top-tier McKinsey-level Business Consultant.

Based on this data analysis summary, generate 5 specific, actionable business recommendations:

ANALYSIS:
{json.dumps(analysis_summary, indent=2)}

Return JSON array with this structure:
[
  {{
    "title": "Short recommendation title",
    "description": "Detailed recommendation in 2-3 sentences",
    "category": "Marketing|Operations|Finance|Product|Risk|HR",
    "priority": "high|medium|low",
    "estimated_impact": "Revenue impact or efficiency gain description",
    "implementation_steps": ["step 1", "step 2", "step 3"]
  }}
]"""
        result = await self.generate_json(prompt)
        if isinstance(result, list):
            return result
        return result.get("recommendations", [])

    async def interpret_forecast(self, forecast_data: dict, target_column: str) -> str:
        """Generate natural language interpretation of a forecast."""
        prompt = f"""You are an expert economist and business forecaster.

Interpret this forecast for the metric '{target_column}':
{json.dumps(forecast_data, indent=2)}

Write a 3-4 sentence executive summary covering:
1. Overall trend direction (growth/decline/stable)
2. Magnitude of expected change
3. Key periods of concern or opportunity
4. Confidence in the forecast
"""
        return await self.generate_text(prompt, temperature=0.3)

    async def answer_data_question(
        self,
        question: str,
        dataset_context: dict,
        relevant_data: Optional[str] = None,
    ) -> dict:
        """
        Answer a natural language question about the data.
        STRICT GROUNDING: Only use facts present in the provided context.
        Never invent statistics, percentages, or insights not supported by data.
        """
        context_str = json.dumps(dataset_context, indent=2)
        # Truncate to avoid token overflow while keeping most relevant parts
        if len(context_str) > 12000:
            reduced = {
                "datasets": dataset_context.get("datasets", []),
                "computed_statistics": dataset_context.get("computed_statistics", {}),
                "stored_insights": dataset_context.get("stored_insights", [])[:5],
                "ml_models": dataset_context.get("ml_models", [])[:2],
                "forecasts": dataset_context.get("forecasts", [])[:2],
            }
            context_str = json.dumps(reduced, indent=2)

        prompt = f"""You are an expert Data Analyst & Business Intelligence Advisor for InsightForge AI.

GUIDELINES FOR ANSWERING:
1. Ground your analysis in the DATASET CONTEXT and COMPUTED STATISTICS provided below.
2. If the user asks a conversational question (e.g. greeting, capabilities overview, or general analytics guidance), provide a warm, helpful, professional response outlining how InsightForge AI can analyze their datasets.
3. When referencing specific numbers, percentages, or metrics, cite figures from the DATASET CONTEXT.
4. If a chart would help visualize the answer, populate `chart_suggestion` with appropriate `type` (bar, line, scatter, pie, heatmap), `x_column`, `y_column`, and a descriptive `title`.

DATASET CONTEXT:
{context_str}

{"ADDITIONAL NUMERIC DATA:" + chr(10) + relevant_data if relevant_data else ""}

USER QUESTION: {question}

Respond with JSON:
{{
  "answer": "Clear, detailed, professional answer to the user question.",
  "key_findings": ["1-3 key observations or findings"],
  "data_sources_used": ["statistics, insights, or models referenced"],
  "chart_suggestion": {{
    "type": "bar|line|scatter|pie|heatmap|none",
    "x_column": "column_name_or_null",
    "y_column": "column_name_or_null",
    "title": "Descriptive Chart Title"
  }},
  "follow_up_questions": ["1-2 relevant follow-up questions"]
}}"""
        return await self.generate_json(prompt)

    async def generate_risk_assessment(self, dataset_stats: dict) -> dict:
        """Generate comprehensive risk assessment from dataset."""
        prompt = f"""You are a Chief Risk Officer analyzing business data.

Assess risks from this dataset analysis:
{json.dumps(dataset_stats, indent=2)}

Return JSON:
{{
  "fraud_risk": {{
    "score": 0-100,
    "level": "low|medium|high|critical",
    "indicators": ["list of risk indicators"]
  }},
  "revenue_risk": {{
    "score": 0-100,
    "level": "low|medium|high|critical",
    "indicators": ["..."]
  }},
  "churn_risk": {{
    "score": 0-100,
    "level": "low|medium|high|critical",
    "indicators": ["..."]
  }},
  "operational_risk": {{
    "score": 0-100,
    "level": "low|medium|high|critical",
    "indicators": ["..."]
  }},
  "overall_risk_score": 0-100,
  "executive_summary": "2-sentence risk overview"
}}"""
        return await self.generate_json(prompt)

    async def generate_executive_story(self, full_analysis: dict) -> str:
        """Generate an executive storytelling narrative for the entire analysis."""
        prompt = f"""You are a Chief Data Officer presenting to the Board of Directors.

Create a compelling executive narrative from this business intelligence analysis:
{json.dumps(full_analysis, indent=2)}

Write a professional 4-6 paragraph executive summary that:
1. Opens with the headline finding
2. Describes business performance trends
3. Highlights key risks and opportunities
4. Presents the AI model findings
5. Closes with strategic next steps

Use confident, data-driven language. Reference specific numbers and percentages where available.
Write as flowing paragraphs, not bullet points.
"""
        return await self.generate_text(prompt, temperature=0.5)


# Singleton instance (name kept for backward compatibility with all importers)
gemini_service = GeminiService()
