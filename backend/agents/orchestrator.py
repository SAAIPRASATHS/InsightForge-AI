"""
InsightForge AI — LangGraph Multi-Agent Orchestrator
Coordinates all AI agents in a stateful pipeline after dataset upload.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import TypedDict, Optional, Annotated
from langgraph.graph import StateGraph, END
from loguru import logger

from services.gemini_service import gemini_service
from services.data_service import data_analysis_service, storage_service
from services.ml_service import ml_service


# ─── Shared Agent State ───────────────────────────────────────────────────────
class AgentState(TypedDict):
    """Shared state passed between all agents in the LangGraph pipeline."""
    dataset_id: int
    project_id: int
    file_path: str
    file_type: str
    dataset_name: str

    # Agent outputs
    profile: Optional[dict]
    health_score: Optional[dict]
    cleaning_report: Optional[dict]
    ai_understanding: Optional[dict]
    eda_charts: Optional[list]
    descriptive_stats: Optional[dict]
    insights: Optional[list]
    ml_results: Optional[list]
    forecast_results: Optional[list]
    risk_assessment: Optional[dict]
    recommendations: Optional[list]
    executive_story: Optional[str]

    # Status tracking
    current_agent: str
    errors: list[str]
    completed_agents: list[str]
    db_session: Optional[object]  # AsyncSession


# ─── Individual Agent Functions ───────────────────────────────────────────────

async def data_cleaning_agent(state: AgentState) -> AgentState:
    """Agent 1: Profile dataset, compute health score, suggest cleaning."""
    logger.info(f"🧹 Data Cleaning Agent starting for dataset {state['dataset_id']}")
    state["current_agent"] = "data_cleaning"

    try:
        df = storage_service.load_dataframe(state["file_path"], state["file_type"])

        # Profile
        profile = data_analysis_service.profile_dataset(df)

        # Health score
        health = data_analysis_service.compute_health_score(df)

        # Cleaning report
        cleaning_issues = []
        for col, col_info in profile["columns"].items():
            if col_info["null_pct"] > 5:
                cleaning_issues.append({
                    "column": col,
                    "issue": "missing_values",
                    "severity": "high" if col_info["null_pct"] > 20 else "medium",
                    "description": f"{col_info['null_pct']}% null values",
                    "suggestion": f"Fill with {'median' if col_info['dtype'] != 'object' else 'mode'}"
                })
            if col_info.get("outlier_count", 0) > profile["row_count"] * 0.05:
                cleaning_issues.append({
                    "column": col,
                    "issue": "outliers",
                    "severity": "medium",
                    "description": f"{col_info['outlier_count']} outlier values detected",
                    "suggestion": "Cap at IQR bounds or investigate individually"
                })

        state["profile"] = profile
        state["health_score"] = health
        state["cleaning_report"] = {
            "issues": cleaning_issues,
            "total_issues": len(cleaning_issues),
            "auto_fix_available": True,
        }
        state["completed_agents"] = state.get("completed_agents", []) + ["data_cleaning"]
        logger.info(f"✅ Data Cleaning Agent done — {len(cleaning_issues)} issues found")

    except Exception as e:
        logger.error(f"Data Cleaning Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"data_cleaning: {str(e)}"]

    return state


async def eda_agent(state: AgentState) -> AgentState:
    """Agent 2: Generate EDA charts and descriptive statistics from the actual DataFrame.
    No hardcoded values — everything is computed from real data.
    """
    logger.info(f"📊 EDA Agent starting for dataset {state['dataset_id']}")
    state["current_agent"] = "eda"

    try:
        import asyncio
        df = storage_service.load_dataframe(state["file_path"], state["file_type"])

        # Generate all chart specs from real DataFrame
        loop = asyncio.get_event_loop()
        charts = await loop.run_in_executor(
            None, data_analysis_service.generate_eda_charts, df
        )
        desc_stats = await loop.run_in_executor(
            None, data_analysis_service.get_descriptive_stats, df
        )

        state["eda_charts"] = charts
        state["descriptive_stats"] = desc_stats
        state["completed_agents"] = state.get("completed_agents", []) + ["eda"]
        logger.info(f"✅ EDA Agent done — {len(charts)} charts, {len(desc_stats)} numeric column stats")

    except Exception as e:
        logger.error(f"EDA Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"eda: {str(e)}"]

    return state


async def insight_detective_agent(state: AgentState) -> AgentState:
    """Agent 3 (AI Detective): Autonomously discover insights without prompts."""
    logger.info(f"🔍 Insight Detective Agent starting for dataset {state['dataset_id']}")
    state["current_agent"] = "insight_detective"

    try:
        df = storage_service.load_dataframe(state["file_path"], state["file_type"])
        profile = state.get("profile", {})
        ai_understanding = state.get("ai_understanding", {})
        insights = []

        # Build analysis summary for Gemini
        analysis_summary = {
            "dataset_name": state["dataset_name"],
            "row_count": profile.get("row_count", 0),
            "column_count": profile.get("column_count", 0),
            "duplicate_rows": profile.get("duplicate_rows", 0),
            "columns": {
                col: {
                    "dtype": info["dtype"],
                    "null_pct": info["null_pct"],
                    "unique_count": info["unique_count"],
                    "mean": info.get("mean"),
                    "std": info.get("std"),
                    "skewness": info.get("skewness"),
                }
                for col, info in profile.get("columns", {}).items()
            },
            "correlations": {},
        }

        # Add top correlations
        corr = data_analysis_service.get_correlation_matrix(df)
        high_corrs = []
        for c1, row in corr.items():
            for c2, val in row.items():
                if c1 != c2 and val is not None and abs(val) > 0.7:
                    high_corrs.append({"col1": c1, "col2": c2, "correlation": val})
        analysis_summary["correlations"] = high_corrs[:10]

        # Use Gemini to discover insights autonomously
        insight_prompt = f"""You are an elite AI Data Detective. Analyze this dataset and autonomously discover 6 business insights.

DATASET ANALYSIS:
{analysis_summary}

Find insights across these categories:
- Revenue patterns or leaks
- Unusual trends or seasonality
- Customer behavior patterns
- Operational inefficiencies
- Anomalies or outliers
- Business opportunities
- Risk indicators
- Correlation discoveries

Return a JSON array of insights:
[
  {{
    "title": "Concise, impactful title",
    "summary": "2-sentence plain English summary",
    "detailed_explanation": "3-4 sentence detailed explanation with specific numbers",
    "recommendation": "Specific, actionable business recommendation",
    "insight_type": "trend|anomaly|correlation|opportunity|risk|seasonality|customer_behavior|revenue_leak",
    "severity": "low|medium|high|critical",
    "confidence_score": 0.0-1.0,
    "impact_score": 0.0-1.0,
    "affected_columns": ["column1", "column2"],
    "chart_type": "bar|line|scatter|pie|heatmap|none"
  }}
]"""

        ai_insights = await gemini_service.generate_json(insight_prompt)
        if isinstance(ai_insights, list):
            insights = ai_insights
        elif isinstance(ai_insights, dict) and "insights" in ai_insights:
            insights = ai_insights["insights"]

        state["insights"] = insights
        state["completed_agents"] = state.get("completed_agents", []) + ["insight_detective"]
        logger.info(f"✅ Insight Detective done — {len(insights)} insights discovered")

    except Exception as e:
        logger.error(f"Insight Detective Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"insight_detective: {str(e)}"]

    return state


async def understanding_agent(state: AgentState) -> AgentState:
    """Agent: AI-powered dataset understanding."""
    logger.info(f"🧠 Understanding Agent starting")
    state["current_agent"] = "understanding"

    try:
        profile = state.get("profile", {})
        sample_data = []
        if state.get("file_path"):
            df = storage_service.load_dataframe(state["file_path"], state["file_type"])
            sample_data = data_analysis_service.get_sample_data(df, 5)

        understanding = await gemini_service.understand_dataset(
            column_info=profile.get("columns", {}),
            sample_data=sample_data,
        )
        state["ai_understanding"] = understanding
        state["completed_agents"] = state.get("completed_agents", []) + ["understanding"]
        logger.info(f"✅ Understanding Agent done")

    except Exception as e:
        logger.error(f"Understanding Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"understanding: {str(e)}"]

    return state


async def business_consultant_agent(state: AgentState) -> AgentState:
    """Agent: Generate business recommendations from all analyses."""
    logger.info(f"💼 Business Consultant Agent starting")
    state["current_agent"] = "business_consultant"

    try:
        analysis_summary = {
            "insights": state.get("insights", [])[:5],
            "health_score": state.get("health_score", {}),
            "ml_results": [
                {k: v for k, v in r.items() if k not in ("model", "X_test", "y_test")}
                for r in (state.get("ml_results") or [])[:3]
            ],
            "understanding": state.get("ai_understanding", {}),
        }
        recommendations = await gemini_service.generate_business_recommendations(analysis_summary)
        state["recommendations"] = recommendations

        # Also generate executive story
        story = await gemini_service.generate_executive_story(analysis_summary)
        state["executive_story"] = story

        state["completed_agents"] = state.get("completed_agents", []) + ["business_consultant"]
        logger.info(f"✅ Business Consultant Agent done — {len(recommendations)} recommendations")

    except Exception as e:
        logger.error(f"Business Consultant Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"business_consultant: {str(e)}"]

    return state


async def risk_detection_agent(state: AgentState) -> AgentState:
    """Agent: Compute risk radar scores."""
    logger.info(f"⚠️ Risk Detection Agent starting")
    state["current_agent"] = "risk_detection"

    try:
        profile = state.get("profile", {})
        health = state.get("health_score", {})
        insights = state.get("insights", [])

        dataset_stats = {
            "profile": profile,
            "health_score": health,
            "insights_summary": [i.get("title", "") for i in insights[:5]],
            "high_severity_insights": [i for i in insights if i.get("severity") in ("high", "critical")],
        }

        risk_assessment = await gemini_service.generate_risk_assessment(dataset_stats)
        state["risk_assessment"] = risk_assessment
        state["completed_agents"] = state.get("completed_agents", []) + ["risk_detection"]
        logger.info(f"✅ Risk Detection Agent done")

    except Exception as e:
        logger.error(f"Risk Detection Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"risk_detection: {str(e)}"]

    return state


async def automl_agent(state: AgentState) -> AgentState:
    """Agent: Train AutoML models, pick champion, generate AI explanation."""
    logger.info(f"🤖 AutoML Agent starting for dataset {state['dataset_id']}")
    state["current_agent"] = "automl"

    try:
        df = storage_service.load_dataframe(state["file_path"], state["file_type"])
        ai_understanding = state.get("ai_understanding", {})
        
        # Determine target column
        target_candidates = ai_understanding.get("target_variables", [])
        target_col = None
        if target_candidates:
            target_col = next((c for c in target_candidates if c in df.columns), None)
        if not target_col:
            # Fallback to last numeric or categorical column
            valid_cols = [c for c in df.columns if not c.lower().endswith("id")]
            target_col = valid_cols[-1] if valid_cols else df.columns[-1]

        task_type = ml_service.detect_task_type(df, target_col)
        ml_results = ml_service.train_all_models(df, target_col, task_type)

        if ml_results:
            champion = ml_results[0]
            explanation = await gemini_service.explain_ml_model(
                model_info={"algorithm": champion["algorithm"], "task_type": task_type, "target_column": target_col},
                metrics=champion["metrics"],
                feature_importance=champion.get("feature_importance", {}),
            )
            champion["ai_explanation"] = explanation

        state["ml_results"] = ml_results
        state["completed_agents"] = state.get("completed_agents", []) + ["automl"]
        logger.info(f"✅ AutoML Agent done — trained {len(ml_results)} models")

    except Exception as e:
        logger.error(f"AutoML Agent error: {e}")
        state["errors"] = state.get("errors", []) + [f"automl: {str(e)}"]

    return state


# ─── Build LangGraph Pipeline ────────────────────────────────────────────────

def build_pipeline() -> StateGraph:
    """Construct the multi-agent LangGraph workflow."""
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("data_cleaning", data_cleaning_agent)
    workflow.add_node("understanding", understanding_agent)
    workflow.add_node("eda", eda_agent)
    workflow.add_node("insight_detective", insight_detective_agent)
    workflow.add_node("automl", automl_agent)
    workflow.add_node("business_consultant", business_consultant_agent)
    workflow.add_node("risk_detection", risk_detection_agent)

    # Define flow: sequential pipeline
    workflow.set_entry_point("data_cleaning")
    workflow.add_edge("data_cleaning", "understanding")
    workflow.add_edge("understanding", "eda")
    workflow.add_edge("eda", "insight_detective")
    workflow.add_edge("insight_detective", "automl")
    workflow.add_edge("automl", "business_consultant")
    workflow.add_edge("business_consultant", "risk_detection")
    workflow.add_edge("risk_detection", END)

    return workflow.compile()


# Singleton compiled pipeline
pipeline = build_pipeline()


async def run_pipeline(
    dataset_id: int,
    project_id: int,
    file_path: str,
    file_type: str,
    dataset_name: str,
) -> AgentState:
    """Run the full multi-agent pipeline and return final state."""
    initial_state: AgentState = {
        "dataset_id": dataset_id,
        "project_id": project_id,
        "file_path": file_path,
        "file_type": file_type,
        "dataset_name": dataset_name,
        "profile": None,
        "health_score": None,
        "cleaning_report": None,
        "ai_understanding": None,
        "eda_charts": None,
        "descriptive_stats": None,
        "insights": None,
        "ml_results": None,
        "forecast_results": None,
        "risk_assessment": None,
        "recommendations": None,
        "executive_story": None,
        "current_agent": "starting",
        "errors": [],
        "completed_agents": [],
        "db_session": None,
    }

    logger.info(f"🚀 Starting InsightForge AI Pipeline for dataset {dataset_id}")
    final_state = await pipeline.ainvoke(initial_state)
    logger.info(f"✅ Pipeline complete. Completed agents: {final_state.get('completed_agents', [])}")
    return final_state
