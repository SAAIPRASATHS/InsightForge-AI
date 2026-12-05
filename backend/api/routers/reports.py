"""InsightForge AI — Reports Router (Professional Edition)"""

import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import get_current_user
from core.config import settings
from models.user import User
from models.project import Project, Dataset
from models.insight import Insight
from models.ml_model import MLModel
from models.forecast import Report, ForecastResult, ReportFormat
from schemas.schemas import ReportRequest, ReportResponse
from core.security import verify_token

router = APIRouter()


@router.post("/generate", response_model=ReportResponse, status_code=202)
async def generate_report(
    payload: ReportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Project).where(Project.id == payload.project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    try:
        report_format_enum = ReportFormat(payload.format)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {payload.format}. Use: pdf, pptx, docx")

    report = Report(
        project_id=payload.project_id,
        title=payload.title,
        format=report_format_enum,
        status="generating",
    )
    db.add(report)
    await db.flush()
    await db.refresh(report)

    background_tasks.add_task(
        _generate_report_task,
        report_id=report.id,
        project_id=payload.project_id,
        title=payload.title,
        report_format=payload.format,
    )

    return report


# NOTE: /download/{report_id} MUST be registered BEFORE /{project_id}
# Otherwise FastAPI will try to match "download" as an integer project_id
@router.get("/download/{report_id}")
async def download_report(
    report_id: int,
    token: str | None = None,
    current_user: User | None = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download a generated report file. Supports optional ?token= query param for browser-direct access."""
    # If no user from header auth, try token query param
    if current_user is None and token:
        try:
            user_data = verify_token(token)
            if user_data:
                from sqlalchemy import select as sa_select
                from models.user import User as UserModel
                result_u = await db.execute(sa_select(UserModel).where(UserModel.id == user_data.get("sub")))
                current_user = result_u.scalar_one_or_none()
        except Exception:
            pass

    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if not report or not report.file_path:
        raise HTTPException(status_code=404, detail="Report file not found")

    path = Path(report.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file not found on disk")

    media_types = {
        "pdf": "application/pdf",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    format_str = report.format.value if hasattr(report.format, "value") else str(report.format)
    return FileResponse(
        path=str(path),
        media_type=media_types.get(format_str, "application/octet-stream"),
        filename=path.name,
    )


@router.get("/list/{project_id}", response_model=list[ReportResponse])
async def list_reports_alt(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Alternative list endpoint with explicit path prefix."""
    result = await db.execute(
        select(Report).where(Report.project_id == project_id).order_by(Report.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{project_id}", response_model=list[ReportResponse])
async def list_reports(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Report).where(Report.project_id == project_id).order_by(Report.created_at.desc())
    )
    return result.scalars().all()


async def _generate_report_task(report_id: int, project_id: int, title: str, report_format: str):
    from core.database import AsyncSessionLocal
    from services.data_service import data_analysis_service, storage_service
    from services.gemini_service import gemini_service
    import asyncio

    async with AsyncSessionLocal() as db:
        try:
            # ── Fetch ALL insights (no limit) ──────────────────────────────────
            insights_result = await db.execute(
                select(Insight).where(Insight.project_id == project_id)
            )
            insights = insights_result.scalars().all()

            ml_result = await db.execute(
                select(MLModel).where(MLModel.project_id == project_id).order_by(MLModel.is_best.desc())
            )
            ml_models = ml_result.scalars().all()
            best_model = next((m for m in ml_models if m.is_best), ml_models[0] if ml_models else None)

            forecast_result = await db.execute(
                select(ForecastResult)
                .where(ForecastResult.project_id == project_id)
                .order_by(ForecastResult.created_at.desc())
            )
            forecasts = forecast_result.scalars().all()

            dataset_result = await db.execute(
                select(Dataset).where(Dataset.project_id == project_id)
            )
            datasets = dataset_result.scalars().all()

            # ── Load actual dataset & compute comprehensive analysis ───────────
            dataset_analysis = {}
            for ds in datasets:
                try:
                    df = storage_service.load_dataframe(ds.file_path, ds.file_type)

                    loop = asyncio.get_event_loop()

                    # Column-level profiling
                    profile = await loop.run_in_executor(
                        None, data_analysis_service.profile_dataset, df
                    )

                    # Descriptive statistics (use stored if available, else compute)
                    desc_stats = ds.descriptive_stats
                    if not desc_stats:
                        desc_stats = await loop.run_in_executor(
                            None, data_analysis_service.get_descriptive_stats, df
                        )

                    # Correlation matrix
                    corr_matrix = await loop.run_in_executor(
                        None, data_analysis_service.get_correlation_matrix, df
                    )

                    # Top correlation pairs
                    top_corrs = []
                    seen_pairs = set()
                    for c1, row in corr_matrix.items():
                        for c2, val in row.items():
                            if c1 != c2 and val is not None and abs(val) > 0.3:
                                pair = tuple(sorted([c1, c2]))
                                if pair not in seen_pairs:
                                    seen_pairs.add(pair)
                                    top_corrs.append({"col1": c1, "col2": c2, "correlation": round(val, 3)})
                    top_corrs = sorted(top_corrs, key=lambda x: abs(x["correlation"]), reverse=True)[:15]

                    # Health details (use stored if available, else compute)
                    health_details = ds.health_details
                    if not health_details:
                        health_details = await loop.run_in_executor(
                            None, data_analysis_service.compute_health_score, df
                        )

                    # EDA results (stored from pipeline)
                    eda_results = ds.eda_results or []

                    # Sample data
                    sample_data = await loop.run_in_executor(
                        None, data_analysis_service.get_sample_data, df, 10
                    )

                    dataset_analysis[ds.id] = {
                        "name": ds.name,
                        "profile": profile,
                        "descriptive_stats": desc_stats,
                        "correlation_matrix": corr_matrix,
                        "top_correlations": top_corrs,
                        "health_details": health_details,
                        "eda_results": eda_results,
                        "sample_data": sample_data,
                        "df": df,
                    }
                except Exception as ds_err:
                    from loguru import logger
                    logger.warning(f"Could not load dataset {ds.id} for report: {ds_err}")
                    dataset_analysis[ds.id] = None

            # ── AI-generated executive narrative ───────────────────────────────
            ai_executive_story = ""
            ai_recommendations = []
            ai_risk_assessment = {}
            try:
                # Build analysis summary for AI
                full_analysis = {
                    "datasets": [{"name": ds.name, "rows": ds.row_count, "cols": ds.column_count,
                                  "health": ds.health_score} for ds in datasets],
                    "insights": [{"title": i.title, "severity": str(i.severity.value) if hasattr(i.severity, 'value') else str(i.severity),
                                  "summary": i.summary} for i in insights[:10]],
                    "ml_models": [{"algorithm": m.algorithm, "metrics": m.metrics, "is_best": m.is_best}
                                  for m in ml_models[:5]],
                    "health_scores": {ds.name: ds.health_score for ds in datasets if ds.health_score},
                }

                ai_executive_story = await gemini_service.generate_executive_story(full_analysis)

                ai_recommendations = await gemini_service.generate_business_recommendations(full_analysis)
                if isinstance(ai_recommendations, dict):
                    ai_recommendations = ai_recommendations.get("recommendations", [])

                # Build risk assessment
                risk_input = {
                    "profile": dataset_analysis.get(datasets[0].id, {}).get("profile", {}) if datasets else {},
                    "health_score": dataset_analysis.get(datasets[0].id, {}).get("health_details", {}) if datasets else {},
                    "insights_summary": [i.title for i in insights[:5]],
                    "high_severity_insights": [{"title": i.title, "severity": str(i.severity.value) if hasattr(i.severity, 'value') else str(i.severity)}
                                               for i in insights if hasattr(i, 'severity') and str(i.severity.value if hasattr(i.severity, 'value') else i.severity) in ("high", "critical")],
                }
                ai_risk_assessment = await gemini_service.generate_risk_assessment(risk_input)
            except Exception as ai_err:
                from loguru import logger
                logger.warning(f"AI narrative generation failed: {ai_err}")

            # ── Build enriched context dict ────────────────────────────────────
            enriched = {
                "dataset_analysis": dataset_analysis,
                "ai_executive_story": ai_executive_story,
                "ai_recommendations": ai_recommendations,
                "ai_risk_assessment": ai_risk_assessment,
            }

            reports_dir = Path(settings.REPORTS_DIR) / str(project_id)
            reports_dir.mkdir(parents=True, exist_ok=True)

            if report_format == "pdf":
                file_path = _generate_pdf(reports_dir, report_id, title, insights, ml_models, best_model, forecasts, datasets, enriched)
            elif report_format == "pptx":
                file_path = _generate_pptx(reports_dir, report_id, title, insights, ml_models, best_model, forecasts, datasets, enriched)
            else:
                file_path = _generate_docx(reports_dir, report_id, title, insights, ml_models, best_model, forecasts, datasets, enriched)

            result = await db.execute(select(Report).where(Report.id == report_id))
            report = result.scalar_one_or_none()
            if report:
                report.file_path = str(file_path)
                report.status = "ready"
                report.file_size_bytes = file_path.stat().st_size
                await db.commit()

        except Exception as e:
            from loguru import logger
            logger.error(f"Report generation failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            result = await db.execute(select(Report).where(Report.id == report_id))
            report = result.scalar_one_or_none()
            if report:
                report.status = "error"
                await db.commit()


# ─── Chart Generation ─────────────────────────────────────────────────────────

def _generate_charts(reports_dir: Path, insights, ml_models, enriched: dict = None) -> dict[str, Path]:
    """Generate rich, white-background charts for all report types."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    import numpy as np

    charts = {}

    PALETTE = ["#4F46E5", "#7C3AED", "#EC4899", "#F59E0B", "#10B981", "#06B6D4", "#EF4444"]
    ACCENT = "#4F46E5"
    LIGHT_GRAY = "#F1F5F9"
    DARK_TEXT = "#1E293B"
    MID_TEXT = "#475569"

    def style_ax(ax, title=""):
        ax.set_facecolor("white")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#E2E8F0")
        ax.spines["bottom"].set_color("#E2E8F0")
        ax.tick_params(colors=MID_TEXT, labelsize=9)
        ax.yaxis.label.set_color(MID_TEXT)
        ax.xaxis.label.set_color(MID_TEXT)
        if title:
            ax.set_title(title, fontsize=12, fontweight="bold", color=DARK_TEXT, pad=14)
        ax.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.8, zorder=0)

    # ── Chart 1: Insights by Severity ──────────────────────────────────────────
    if insights:
        try:
            severities = [getattr(i, "severity", "medium") or "medium" for i in insights]
            # Handle enum values
            severities = [s.value if hasattr(s, 'value') else str(s) for s in severities]
            order = ["critical", "high", "medium", "low"]
            sev_colors = {"critical": "#EF4444", "high": "#F59E0B", "medium": "#4F46E5", "low": "#10B981"}
            counts = {s: severities.count(s) for s in order if severities.count(s) > 0}

            fig, ax = plt.subplots(figsize=(7, 3.5), facecolor="white")
            bars = ax.bar(
                [k.capitalize() for k in counts.keys()],
                counts.values(),
                color=[sev_colors[k] for k in counts.keys()],
                width=0.5,
                zorder=3,
            )
            style_ax(ax, "AI-Discovered Insights by Severity")
            ax.set_ylabel("Number of Insights", fontsize=9)
            for bar in bars:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.1,
                    str(int(bar.get_height())),
                    ha="center", va="bottom", fontsize=10, fontweight="bold", color=DARK_TEXT,
                )
            plt.tight_layout(pad=1.5)
            p = reports_dir / "chart_insights_severity.png"
            plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
            plt.close(fig)
            charts["insights_severity"] = p
        except Exception as e:
            from loguru import logger; logger.warning(f"Insights severity chart failed: {e}")

    # ── Chart 2: Insights by Category (Pie) ────────────────────────────────────
    if insights:
        try:
            categories = [getattr(i, "category", None) or getattr(i, "insight_type", None) or "General" for i in insights]
            categories = [c.value if hasattr(c, 'value') else str(c) for c in categories]
            cat_counts = {}
            for c in categories:
                cat_counts[c] = cat_counts.get(c, 0) + 1

            fig, ax = plt.subplots(figsize=(5, 4), facecolor="white")
            wedges, texts, autotexts = ax.pie(
                cat_counts.values(),
                labels=[k.replace("_", " ").title() for k in cat_counts.keys()],
                autopct="%1.0f%%",
                colors=PALETTE[:len(cat_counts)],
                startangle=140,
                pctdistance=0.75,
                wedgeprops={"edgecolor": "white", "linewidth": 2},
            )
            for t in texts:
                t.set_fontsize(9)
                t.set_color(DARK_TEXT)
            for at in autotexts:
                at.set_fontsize(8)
                at.set_color("white")
                at.set_fontweight("bold")
            ax.set_title("Insights by Category", fontsize=12, fontweight="bold", color=DARK_TEXT, pad=12)
            plt.tight_layout(pad=1.5)
            p = reports_dir / "chart_insights_category.png"
            plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
            plt.close(fig)
            charts["insights_category"] = p
        except Exception as e:
            from loguru import logger; logger.warning(f"Insights category chart failed: {e}")

    # ── Chart 3: AutoML Leaderboard (Horizontal Bar) ────────────────────────────
    if ml_models:
        try:
            model_names = [m.algorithm for m in ml_models[:6]]
            scores = []
            for m in ml_models[:6]:
                metrics = m.metrics or {}
                score = metrics.get("accuracy", metrics.get("f1", metrics.get("r2", None)))
                if score is None:
                    score = max(metrics.values()) if metrics else 0.0
                scores.append(float(max(0.0, score)))

            fig, ax = plt.subplots(figsize=(7, max(3, len(model_names) * 0.65 + 1)), facecolor="white")
            colors_bar = [PALETTE[0] if i == 0 else PALETTE[2] for i in range(len(model_names))]
            bars = ax.barh(model_names, scores, color=colors_bar, height=0.55, zorder=3)
            ax.set_facecolor("white")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_color("#E2E8F0")
            ax.spines["bottom"].set_color("#E2E8F0")
            ax.set_xlim(0, 1.05)
            ax.set_xlabel("Score (Accuracy / F1 / R²)", fontsize=9, color=MID_TEXT)
            ax.set_title("AutoML Model Leaderboard", fontsize=12, fontweight="bold", color=DARK_TEXT, pad=14)
            ax.tick_params(colors=MID_TEXT, labelsize=9)
            ax.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.8, zorder=0)
            for bar, score in zip(bars, scores):
                ax.text(
                    bar.get_width() + 0.01,
                    bar.get_y() + bar.get_height() / 2,
                    f"{score:.4f}",
                    va="center", ha="left", fontsize=9, fontweight="bold", color=DARK_TEXT,
                )
            # Champion badge
            if scores:
                bars[0].set_color(PALETTE[0])
                ax.text(
                    0.01,
                    bars[0].get_y() + bars[0].get_height() / 2,
                    "  [BEST]",
                    va="center", ha="left", fontsize=9, fontweight="bold", color="white",
                )
            plt.tight_layout(pad=1.5)
            p = reports_dir / "chart_leaderboard.png"
            plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
            plt.close(fig)
            charts["leaderboard"] = p
        except Exception as e:
            from loguru import logger; logger.warning(f"Leaderboard chart failed: {e}")

    # ── Chart 4: Feature Importance ─────────────────────────────────────────────
    best = next((m for m in ml_models if m.is_best), ml_models[0] if ml_models else None)
    if best and best.feature_importance:
        try:
            fi = best.feature_importance
            top_n = dict(sorted(fi.items(), key=lambda x: x[1], reverse=True)[:10])
            features = list(reversed(list(top_n.keys())))
            values = list(reversed(list(top_n.values())))

            fig, ax = plt.subplots(figsize=(7, max(3, len(features) * 0.5 + 1.5)), facecolor="white")
            color_gradient = plt.cm.Blues(
                [0.4 + 0.6 * (i / max(1, len(features) - 1)) for i in range(len(features))]
            )
            bars = ax.barh(features, values, color=color_gradient, height=0.55, zorder=3)
            ax.set_facecolor("white")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_color("#E2E8F0")
            ax.spines["bottom"].set_color("#E2E8F0")
            ax.set_xlabel("Importance Score", fontsize=9, color=MID_TEXT)
            ax.set_title(f"Feature Importance — {best.algorithm}", fontsize=12, fontweight="bold", color=DARK_TEXT, pad=14)
            ax.tick_params(colors=MID_TEXT, labelsize=9)
            ax.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.8, zorder=0)
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_width() + max(values) * 0.01,
                    bar.get_y() + bar.get_height() / 2,
                    f"{val:.4f}",
                    va="center", ha="left", fontsize=8, color=DARK_TEXT,
                )
            plt.tight_layout(pad=1.5)
            p = reports_dir / "chart_feature_importance.png"
            plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
            plt.close(fig)
            charts["feature_importance"] = p
        except Exception as e:
            from loguru import logger; logger.warning(f"Feature importance chart failed: {e}")

    # ── Chart 5: Model Metrics Radar ────────────────────────────────────────────
    if best and best.metrics:
        try:
            metrics = best.metrics or {}
            metric_keys = [k for k, v in metrics.items() if isinstance(v, (int, float)) and 0 <= float(v) <= 1]
            if len(metric_keys) >= 3:
                values_radar = [float(metrics[k]) for k in metric_keys]
                N = len(metric_keys)
                angles = [n / float(N) * 2 * 3.14159 for n in range(N)]
                angles += angles[:1]
                values_radar += values_radar[:1]

                fig, ax = plt.subplots(1, 1, figsize=(4.5, 4), subplot_kw={"polar": True}, facecolor="white")
                fig.patch.set_facecolor("white")
                ax.set_facecolor("#F8FAFC")
                ax.plot(angles, values_radar, "o-", linewidth=2, color=PALETTE[0])
                ax.fill(angles, values_radar, alpha=0.25, color=PALETTE[0])
                ax.set_xticks(angles[:-1])
                ax.set_xticklabels([k.upper() for k in metric_keys], size=9, color=DARK_TEXT)
                ax.set_ylim(0, 1)
                ax.set_title(f"Champion Model Metrics", size=11, fontweight="bold", color=DARK_TEXT, pad=18)
                ax.grid(color="#CBD5E1", linestyle="--", linewidth=0.8)
                plt.tight_layout()
                p = reports_dir / "chart_metrics_radar.png"
                plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                plt.close(fig)
                charts["metrics_radar"] = p
        except Exception as e:
            from loguru import logger; logger.warning(f"Metrics radar chart failed: {e}")

    # ══════════════════════════════════════════════════════════════════════════
    # NEW CHARTS — Dataset Deep-Dive (from enriched context)
    # ══════════════════════════════════════════════════════════════════════════
    if enriched:
        dataset_analysis = enriched.get("dataset_analysis", {})
        # Use the first available dataset analysis
        first_analysis = None
        for ds_id, analysis in dataset_analysis.items():
            if analysis:
                first_analysis = analysis
                break

        if first_analysis:
            # ── Chart 6: Data Health Radar ──────────────────────────────────────
            health = first_analysis.get("health_details", {})
            if health:
                try:
                    dims = ["completeness", "accuracy", "consistency", "uniqueness", "validity"]
                    dim_vals = [float(health.get(d, 0)) / 100.0 for d in dims]
                    if any(v > 0 for v in dim_vals):
                        N = len(dims)
                        angles = [n / float(N) * 2 * 3.14159 for n in range(N)]
                        angles += angles[:1]
                        dim_vals += dim_vals[:1]

                        fig, ax = plt.subplots(1, 1, figsize=(5, 4.5), subplot_kw={"polar": True}, facecolor="white")
                        fig.patch.set_facecolor("white")
                        ax.set_facecolor("#F8FAFC")
                        ax.plot(angles, dim_vals, "o-", linewidth=2.5, color="#10B981", markersize=8)
                        ax.fill(angles, dim_vals, alpha=0.2, color="#10B981")
                        ax.set_xticks(angles[:-1])
                        ax.set_xticklabels([d.upper() for d in dims], size=10, color=DARK_TEXT, fontweight="bold")
                        ax.set_ylim(0, 1)
                        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
                        ax.set_yticklabels(["20", "40", "60", "80", "100"], size=7, color=MID_TEXT)
                        overall = health.get("overall_score", 0)
                        grade = health.get("grade", "")
                        ax.set_title(f"Data Quality Health — Score: {overall}/100 (Grade {grade})",
                                     size=11, fontweight="bold", color=DARK_TEXT, pad=20)
                        ax.grid(color="#CBD5E1", linestyle="--", linewidth=0.8)
                        plt.tight_layout()
                        p = reports_dir / "chart_health_radar.png"
                        plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                        plt.close(fig)
                        charts["health_radar"] = p
                except Exception as e:
                    from loguru import logger; logger.warning(f"Health radar chart failed: {e}")

            # ── Chart 7: Column Missing Data ───────────────────────────────────
            profile = first_analysis.get("profile", {})
            columns_info = profile.get("columns", {})
            if columns_info:
                try:
                    cols_with_nulls = {col: info.get("null_pct", 0) for col, info in columns_info.items()
                                       if info.get("null_pct", 0) > 0}
                    if cols_with_nulls:
                        sorted_cols = sorted(cols_with_nulls.items(), key=lambda x: x[1], reverse=True)[:15]
                        col_names = [c[0][:20] for c in sorted_cols]
                        null_pcts = [c[1] for c in sorted_cols]

                        fig, ax = plt.subplots(figsize=(7, max(3, len(col_names) * 0.45 + 1)), facecolor="white")
                        colors_null = ["#EF4444" if p > 20 else "#F59E0B" if p > 5 else "#10B981" for p in null_pcts]
                        bars = ax.barh(col_names[::-1], null_pcts[::-1], color=colors_null[::-1], height=0.55, zorder=3)
                        style_ax(ax, "Missing Data by Column (%)")
                        ax.set_xlabel("Missing %", fontsize=9)
                        ax.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.8, zorder=0)
                        for bar, pct in zip(bars, null_pcts[::-1]):
                            ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                                    f"{pct:.1f}%", va="center", ha="left", fontsize=8, color=DARK_TEXT)
                        plt.tight_layout(pad=1.5)
                        p = reports_dir / "chart_missing_data.png"
                        plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                        plt.close(fig)
                        charts["missing_data"] = p
                except Exception as e:
                    from loguru import logger; logger.warning(f"Missing data chart failed: {e}")

            # ── Chart 8: Correlation Heatmap ───────────────────────────────────
            corr_matrix = first_analysis.get("correlation_matrix", {})
            if corr_matrix and len(corr_matrix) >= 2:
                try:
                    cols_list = list(corr_matrix.keys())[:12]  # Limit to 12 for readability
                    z_vals = []
                    for c1 in cols_list:
                        row_vals = []
                        for c2 in cols_list:
                            val = corr_matrix.get(c1, {}).get(c2, 0)
                            row_vals.append(float(val) if val is not None else 0.0)
                        z_vals.append(row_vals)

                    fig, ax = plt.subplots(figsize=(max(6, len(cols_list) * 0.7), max(5, len(cols_list) * 0.6)),
                                           facecolor="white")
                    im = ax.imshow(z_vals, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
                    short_labels = [c[:15] for c in cols_list]
                    ax.set_xticks(range(len(cols_list)))
                    ax.set_yticks(range(len(cols_list)))
                    ax.set_xticklabels(short_labels, rotation=45, ha="right", fontsize=8, color=DARK_TEXT)
                    ax.set_yticklabels(short_labels, fontsize=8, color=DARK_TEXT)

                    # Add correlation values
                    for i in range(len(cols_list)):
                        for j in range(len(cols_list)):
                            val = z_vals[i][j]
                            text_color = "white" if abs(val) > 0.6 else DARK_TEXT
                            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                                    fontsize=7, color=text_color, fontweight="bold" if abs(val) > 0.7 else "normal")

                    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
                    cbar.ax.tick_params(labelsize=8)
                    ax.set_title("Correlation Matrix Heatmap", fontsize=12, fontweight="bold", color=DARK_TEXT, pad=14)
                    plt.tight_layout(pad=1.5)
                    p = reports_dir / "chart_correlation_heatmap.png"
                    plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                    plt.close(fig)
                    charts["correlation_heatmap"] = p
                except Exception as e:
                    from loguru import logger; logger.warning(f"Correlation heatmap chart failed: {e}")

            # ── Chart 9: Top Numeric Distributions ─────────────────────────────
            desc_stats = first_analysis.get("descriptive_stats", {})
            df = first_analysis.get("df")
            if desc_stats and df is not None:
                try:
                    import pandas as pd
                    numeric_cols = list(desc_stats.keys())[:4]
                    if numeric_cols:
                        n_plots = len(numeric_cols)
                        fig, axes = plt.subplots(1, n_plots, figsize=(3.5 * n_plots, 3.5), facecolor="white")
                        if n_plots == 1:
                            axes = [axes]
                        for idx, col in enumerate(numeric_cols):
                            ax = axes[idx]
                            data = df[col].dropna()
                            if len(data) > 0:
                                ax.hist(data, bins=min(30, len(data.unique())), color=PALETTE[idx % len(PALETTE)],
                                        edgecolor="white", linewidth=0.5, alpha=0.85, zorder=3)
                                ax.axvline(data.mean(), color="#EF4444", linestyle="--", linewidth=1.5, label=f"Mean: {data.mean():.2f}")
                                ax.axvline(data.median(), color="#10B981", linestyle="--", linewidth=1.5, label=f"Median: {data.median():.2f}")
                                ax.legend(fontsize=7, loc="upper right")
                            style_ax(ax, col[:20])
                            ax.set_xlabel("")
                        plt.suptitle("Key Numeric Distributions", fontsize=12, fontweight="bold", color=DARK_TEXT, y=1.02)
                        plt.tight_layout(pad=1.5)
                        p = reports_dir / "chart_distributions.png"
                        plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                        plt.close(fig)
                        charts["distributions"] = p
                except Exception as e:
                    from loguru import logger; logger.warning(f"Distribution charts failed: {e}")

            # ── Chart 10: Risk Assessment Radar ────────────────────────────────
            risk = enriched.get("ai_risk_assessment", {})
            if risk and isinstance(risk, dict):
                try:
                    risk_dims = []
                    risk_vals = []
                    for key in ["fraud_risk", "revenue_risk", "churn_risk", "operational_risk"]:
                        if key in risk and isinstance(risk[key], dict):
                            risk_dims.append(key.replace("_risk", "").replace("_", " ").title())
                            risk_vals.append(float(risk[key].get("score", 0)) / 100.0)
                    if len(risk_dims) >= 3:
                        N = len(risk_dims)
                        angles = [n / float(N) * 2 * 3.14159 for n in range(N)]
                        angles += angles[:1]
                        risk_vals_plot = risk_vals + risk_vals[:1]

                        fig, ax = plt.subplots(1, 1, figsize=(5, 4.5), subplot_kw={"polar": True}, facecolor="white")
                        fig.patch.set_facecolor("white")
                        ax.set_facecolor("#FFF7ED")
                        ax.plot(angles, risk_vals_plot, "o-", linewidth=2.5, color="#EF4444", markersize=8)
                        ax.fill(angles, risk_vals_plot, alpha=0.2, color="#EF4444")
                        ax.set_xticks(angles[:-1])
                        ax.set_xticklabels(risk_dims, size=10, color=DARK_TEXT, fontweight="bold")
                        ax.set_ylim(0, 1)
                        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
                        ax.set_yticklabels(["20", "40", "60", "80", "100"], size=7, color=MID_TEXT)
                        overall_risk = risk.get("overall_risk_score", 0)
                        ax.set_title(f"Risk Assessment — Overall Score: {overall_risk}/100",
                                     size=11, fontweight="bold", color=DARK_TEXT, pad=20)
                        ax.grid(color="#FED7AA", linestyle="--", linewidth=0.8)
                        plt.tight_layout()
                        p = reports_dir / "chart_risk_radar.png"
                        plt.savefig(p, dpi=180, bbox_inches="tight", facecolor="white")
                        plt.close(fig)
                        charts["risk_radar"] = p
                except Exception as e:
                    from loguru import logger; logger.warning(f"Risk radar chart failed: {e}")

    return charts



# ─── PDF Generator ────────────────────────────────────────────────────────────

def _generate_pdf(
    reports_dir: Path, report_id: int, title: str,
    insights, ml_models, best_model, forecasts, datasets,
    enriched: dict = None,
) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        Image, HRFlowable, KeepTogether,
    )
    from reportlab.lib.units import inch, mm
    from reportlab.lib import colors
    from reportlab.platypus import PageBreak
    from datetime import datetime

    enriched = enriched or {}
    W, H = A4
    file_path = reports_dir / f"report_{report_id}.pdf"

    # ── Page Template with header/footer ───────────────────────────────────────
    def on_page(canvas, doc):
        canvas.saveState()
        # Header bar
        canvas.setFillColor(HexColor("#4F46E5"))
        canvas.rect(0, H - 38, W, 38, fill=1, stroke=0)
        canvas.setFillColor(HexColor("#FFFFFF"))
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(36, H - 24, "InsightForge AI")
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(W - 36, H - 24, title[:70])
        # Footer bar
        canvas.setFillColor(HexColor("#F1F5F9"))
        canvas.rect(0, 0, W, 28, fill=1, stroke=0)
        canvas.setFillColor(HexColor("#64748B"))
        canvas.setFont("Helvetica", 8)
        canvas.drawString(36, 9, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} · InsightForge AI Autonomous Intelligence Platform")
        canvas.drawRightString(W - 36, 9, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        leftMargin=40, rightMargin=40,
        topMargin=60, bottomMargin=45,
    )

    styles = getSampleStyleSheet()
    # ── Custom Styles ──────────────────────────────────────────────────────────
    cover_title = ParagraphStyle("CoverTitle", fontSize=32, textColor=HexColor("#1E1B4B"),
                                 fontName="Helvetica-Bold", leading=40, spaceAfter=8)
    cover_sub = ParagraphStyle("CoverSub", fontSize=13, textColor=HexColor("#4F46E5"),
                               fontName="Helvetica", leading=18, spaceAfter=6)
    cover_meta = ParagraphStyle("CoverMeta", fontSize=10, textColor=HexColor("#64748B"),
                                fontName="Helvetica", leading=14)
    sec_title = ParagraphStyle("SecTitle", fontSize=16, textColor=HexColor("#1E1B4B"),
                               fontName="Helvetica-Bold", spaceBefore=18, spaceAfter=6, leading=22)
    sub_title = ParagraphStyle("SubTitle", fontSize=12, textColor=HexColor("#4338CA"),
                               fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=4, leading=16)
    body = ParagraphStyle("Body", fontSize=9.5, textColor=HexColor("#334155"),
                          fontName="Helvetica", leading=14, spaceAfter=4)
    italic = ParagraphStyle("Ital", fontSize=9, textColor=HexColor("#64748B"),
                            fontName="Helvetica-Oblique", leading=13, spaceAfter=4)
    label_style = ParagraphStyle("Label", fontSize=8.5, textColor=HexColor("#6366F1"),
                                 fontName="Helvetica-Bold", leading=12)
    kpi_style = ParagraphStyle("KPI", fontSize=22, textColor=HexColor("#1E1B4B"),
                               fontName="Helvetica-Bold", leading=28)
    kpi_label = ParagraphStyle("KPIL", fontSize=8.5, textColor=HexColor("#64748B"),
                               fontName="Helvetica", leading=12)

    def divider(color="#E2E8F0"):
        return HRFlowable(width="100%", thickness=1, color=HexColor(color), spaceAfter=6, spaceBefore=6)

    def section_badge(text, color="#4F46E5"):
        data = [[Paragraph(f'<font color="white"><b>{text}</b></font>',
                           ParagraphStyle("Badge", fontSize=9, fontName="Helvetica-Bold",
                                          textColor=HexColor("#FFFFFF"), leading=13))]]
        t = Table(data, colWidths=[2.5 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), HexColor(color)),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("ROUNDEDCORNERS", [4, 4, 4, 4]),
        ]))
        return t

    story = []
    charts = _generate_charts(reports_dir, insights, ml_models, enriched)

    # Get first dataset analysis
    dataset_analysis = enriched.get("dataset_analysis", {})
    first_analysis = None
    for ds_id, analysis in dataset_analysis.items():
        if analysis:
            first_analysis = analysis
            break

    # ═══════════════════════════════════════════════════════════════════════════
    # COVER PAGE
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Spacer(1, 1.2 * inch))
    # Accent bar
    cover_bar_data = [[""]]
    cover_bar = Table(cover_bar_data, colWidths=[W - 80], rowHeights=[6])
    cover_bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor("#4F46E5"))]))
    story.append(cover_bar)
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph(title, cover_title))
    story.append(Paragraph("Executive Business Intelligence Report", cover_sub))
    story.append(Paragraph(f"Generated by InsightForge AI Autonomous Pipeline  ·  {datetime.now().strftime('%B %d, %Y at %H:%M')}", cover_meta))
    story.append(Spacer(1, 0.4 * inch))

    # KPI Summary Banner
    total_rows = sum(d.row_count or 0 for d in datasets)
    avg_health = 0.0
    if datasets:
        scored = [d.health_score for d in datasets if d.health_score]
        avg_health = sum(scored) / max(1, len(scored))
    kpi_data = [
        [
            Paragraph(str(len(datasets)), kpi_style),
            Paragraph(f"{total_rows:,}", kpi_style),
            Paragraph(str(len(insights)), kpi_style),
            Paragraph(str(len(ml_models)), kpi_style),
            Paragraph(f"{avg_health:.0f}", kpi_style),
        ],
        [
            Paragraph("Datasets", kpi_label),
            Paragraph("Total Records", kpi_label),
            Paragraph("AI Insights", kpi_label),
            Paragraph("ML Models", kpi_label),
            Paragraph("Health Score", kpi_label),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[(W - 80) / 5] * 5, rowHeights=[36, 18])
    kpi_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, -1), HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 1, HexColor("#E2E8F0")),
        ("LINEABOVE", (0, 0), (-1, 0), 3, HexColor("#4F46E5")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.4 * inch))

    story.append(divider("#4F46E5"))
    story.append(Paragraph("This report was autonomously generated by InsightForge AI's multi-agent intelligence pipeline. "
                            "It contains data health assessments, AI-discovered business insights, AutoML model leaderboards, "
                            "feature importance analysis, and predictive forecasts.", italic))
    story.append(PageBreak())

    section_num = 0

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — AI EXECUTIVE NARRATIVE
    # ═══════════════════════════════════════════════════════════════════════════
    ai_story_text = enriched.get("ai_executive_story", "")
    if ai_story_text:
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  AI EXECUTIVE NARRATIVE", "#1E1B4B"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Strategic Intelligence Overview", sec_title))
        story.append(divider())

        # Split into paragraphs and render each
        for para in ai_story_text.split("\n"):
            para = para.strip()
            if para:
                story.append(Paragraph(para, body))
                story.append(Spacer(1, 0.08 * inch))
        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATASET OVERVIEW
    # ═══════════════════════════════════════════════════════════════════════════
    section_num += 1
    story.append(section_badge(f"{section_num:02d}  DATASET OVERVIEW"))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("Data Asset Summary", sec_title))
    story.append(divider())

    if datasets:
        ds_header = [
            Paragraph("<b>Dataset</b>", label_style),
            Paragraph("<b>Rows</b>", label_style),
            Paragraph("<b>Columns</b>", label_style),
            Paragraph("<b>File Type</b>", label_style),
            Paragraph("<b>Health Score</b>", label_style),
            Paragraph("<b>Status</b>", label_style),
        ]
        ds_rows = [ds_header]
        for d in datasets:
            hs = getattr(d, 'health_score', 0) or 0
            hs_color = "#10B981" if hs >= 80 else "#F59E0B" if hs >= 60 else "#EF4444"
            d_name = getattr(d, 'name', None) or f"Dataset #{getattr(d, 'id', 1)}"
            d_rows = getattr(d, 'row_count', 0) or 0
            d_cols = getattr(d, 'column_count', 0) or 0
            d_ftype = getattr(d, 'file_type', 'csv') or "csv"
            ds_rows.append([
                Paragraph(d_name, body),
                Paragraph(f"{d_rows:,}", body),
                Paragraph(str(d_cols), body),
                Paragraph(d_ftype.upper(), body),
                Paragraph(f'<font color="{hs_color}"><b>{hs:.1f}/100</b></font>', body),
                Paragraph('<font color="#10B981">Ready</font>', body),
            ])
        ds_table = Table(
            ds_rows,
            colWidths=[(W - 80) * f for f in [0.28, 0.13, 0.12, 0.13, 0.17, 0.17]],
        )
        ds_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1E1B4B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ("LINEBELOW", (0, 0), (-1, 0), 2, HexColor("#4F46E5")),
        ]))
        story.append(ds_table)
    else:
        story.append(Paragraph("No datasets available for this project.", italic))

    story.append(Spacer(1, 0.3 * inch))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATASET DEEP DIVE (Column-level Statistics)
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis:
        profile = first_analysis.get("profile", {})
        columns_info = profile.get("columns", {})
        desc_stats = first_analysis.get("descriptive_stats", {})

        if columns_info:
            section_num += 1
            story.append(section_badge(f"{section_num:02d}  DATASET DEEP DIVE — COLUMN ANALYSIS", "#06B6D4"))
            story.append(Spacer(1, 0.1 * inch))
            story.append(Paragraph(f"Column-Level Statistical Profile ({len(columns_info)} columns)", sec_title))
            story.append(divider())

            story.append(Paragraph(
                f"The dataset contains <b>{profile.get('row_count', 0):,}</b> rows across "
                f"<b>{profile.get('column_count', 0)}</b> columns, occupying "
                f"<b>{profile.get('memory_mb', 0):.2f} MB</b> in memory. "
                f"<b>{profile.get('duplicate_rows', 0)}</b> duplicate rows were detected.", body))
            story.append(Spacer(1, 0.1 * inch))

            # Column stats table
            col_header = [
                Paragraph("<b>Column</b>", label_style),
                Paragraph("<b>Type</b>", label_style),
                Paragraph("<b>Nulls %</b>", label_style),
                Paragraph("<b>Unique</b>", label_style),
                Paragraph("<b>Mean</b>", label_style),
                Paragraph("<b>Std</b>", label_style),
                Paragraph("<b>Min</b>", label_style),
                Paragraph("<b>Max</b>", label_style),
            ]
            col_rows = [col_header]
            for col_name, info in list(columns_info.items())[:30]:
                null_pct = info.get("null_pct", 0)
                null_color = "#EF4444" if null_pct > 20 else "#F59E0B" if null_pct > 5 else "#10B981"
                mean_str = f"{info.get('mean', 0):.2f}" if info.get("mean") is not None else "—"
                std_str = f"{info.get('std', 0):.2f}" if info.get("std") is not None else "—"
                min_str = f"{info.get('min', 0):.2f}" if info.get("min") is not None else "—"
                max_str = f"{info.get('max', 0):.2f}" if info.get("max") is not None else "—"

                col_rows.append([
                    Paragraph(col_name[:25], body),
                    Paragraph(info.get("dtype", "?")[:10], body),
                    Paragraph(f'<font color="{null_color}"><b>{null_pct:.1f}%</b></font>', body),
                    Paragraph(str(info.get("unique_count", 0)), body),
                    Paragraph(mean_str, body),
                    Paragraph(std_str, body),
                    Paragraph(min_str, body),
                    Paragraph(max_str, body),
                ])

            col_table = Table(
                col_rows,
                colWidths=[(W - 80) * f for f in [0.20, 0.10, 0.10, 0.10, 0.12, 0.12, 0.13, 0.13]],
            )
            col_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#06B6D4")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F0FDFA")]),
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
                ("LINEBELOW", (0, 0), (-1, 0), 2, HexColor("#06B6D4")),
            ]))
            story.append(col_table)
            story.append(Spacer(1, 0.15 * inch))

            # Numeric descriptive stats detail table
            if desc_stats:
                story.append(Paragraph("Descriptive Statistics — Numeric Columns", sub_title))
                num_header = [
                    Paragraph("<b>Column</b>", label_style),
                    Paragraph("<b>Count</b>", label_style),
                    Paragraph("<b>Mean</b>", label_style),
                    Paragraph("<b>Median</b>", label_style),
                    Paragraph("<b>Std Dev</b>", label_style),
                    Paragraph("<b>Skewness</b>", label_style),
                    Paragraph("<b>Kurtosis</b>", label_style),
                    Paragraph("<b>Outliers</b>", label_style),
                ]
                num_rows = [num_header]
                for col_name, stats in list(desc_stats.items())[:20]:
                    skew = stats.get("skewness", 0) or 0
                    skew_color = "#EF4444" if abs(skew) > 2 else "#F59E0B" if abs(skew) > 1 else "#10B981"
                    outliers = stats.get("outliers_iqr", 0) or 0
                    out_color = "#EF4444" if outliers > 50 else "#F59E0B" if outliers > 10 else "#10B981"
                    num_rows.append([
                        Paragraph(col_name[:22], body),
                        Paragraph(f"{stats.get('count', 0):,}", body),
                        Paragraph(f"{stats.get('mean', 0):.3f}" if stats.get('mean') is not None else "—", body),
                        Paragraph(f"{stats.get('median', 0):.3f}" if stats.get('median') is not None else "—", body),
                        Paragraph(f"{stats.get('std', 0):.3f}" if stats.get('std') is not None else "—", body),
                        Paragraph(f'<font color="{skew_color}">{skew:.3f}</font>', body),
                        Paragraph(f"{stats.get('kurtosis', 0):.3f}" if stats.get('kurtosis') is not None else "—", body),
                        Paragraph(f'<font color="{out_color}"><b>{outliers}</b></font>', body),
                    ])
                num_table = Table(
                    num_rows,
                    colWidths=[(W - 80) * f for f in [0.18, 0.10, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12]],
                )
                num_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1E1B4B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
                ]))
                story.append(num_table)

            story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATA HEALTH ASSESSMENT
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("health_details"):
        health = first_analysis["health_details"]
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  DATA QUALITY HEALTH ASSESSMENT", "#10B981"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Comprehensive Data Quality Analysis", sec_title))
        story.append(divider())

        overall = health.get("overall_score", 0)
        grade = health.get("grade", "")
        story.append(Paragraph(
            f"Overall data quality score: <b>{overall}/100</b> (Grade <b>{grade}</b>). "
            f"Missing cells: <b>{health.get('missing_cells', 0):,}</b> ({health.get('missing_pct', 0):.1f}%). "
            f"Duplicate rows: <b>{health.get('duplicate_rows', 0):,}</b>.", body))
        story.append(Spacer(1, 0.1 * inch))

        # Health radar chart
        if "health_radar" in charts and charts["health_radar"].exists():
            img_w = (W - 80) * 0.50
            img_h = img_w * 0.9
            story.append(Image(str(charts["health_radar"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Health dimension breakdown table
        dims = ["completeness", "accuracy", "consistency", "uniqueness", "validity"]
        dim_header = [
            Paragraph("<b>Dimension</b>", label_style),
            Paragraph("<b>Score</b>", label_style),
            Paragraph("<b>Rating</b>", label_style),
        ]
        dim_rows = [dim_header]
        for d in dims:
            score = health.get(d, 0)
            score_color = "#10B981" if score >= 80 else "#F59E0B" if score >= 60 else "#EF4444"
            rating = "Excellent" if score >= 90 else "Good" if score >= 80 else "Fair" if score >= 60 else "Poor"
            dim_rows.append([
                Paragraph(d.capitalize(), body),
                Paragraph(f'<font color="{score_color}"><b>{score:.1f}/100</b></font>', body),
                Paragraph(rating, body),
            ])
        dim_table = Table(dim_rows, colWidths=[(W - 80) * f for f in [0.35, 0.30, 0.35]])
        dim_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#10B981")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F0FDF4")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
        ]))
        story.append(dim_table)
        story.append(Spacer(1, 0.15 * inch))

        # Missing data chart
        if "missing_data" in charts and charts["missing_data"].exists():
            story.append(Paragraph("Missing Data Distribution", sub_title))
            img_w = (W - 80) * 0.65
            img_h = img_w * 0.6
            story.append(Image(str(charts["missing_data"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.1 * inch))

        # Quality issues & suggestions
        suggestions = health.get("suggestions", [])
        critical_issues = health.get("critical_issues", [])
        if critical_issues:
            story.append(Paragraph("Critical Issues", sub_title))
            for issue in critical_issues:
                story.append(Paragraph(f'<font color="#EF4444">⚠ {issue}</font>', body))
        if suggestions:
            story.append(Paragraph("Data Quality Improvement Suggestions", sub_title))
            for sug in suggestions[:8]:
                story.append(Paragraph(f"→ {sug}", body))

        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — CORRELATION ANALYSIS
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("top_correlations"):
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  CORRELATION ANALYSIS", "#7C3AED"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Feature Correlation Analysis", sec_title))
        story.append(divider())

        # Correlation heatmap
        if "correlation_heatmap" in charts and charts["correlation_heatmap"].exists():
            img_w = (W - 80) * 0.75
            img_h = img_w * 0.8
            story.append(Image(str(charts["correlation_heatmap"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Top correlation pairs table
        top_corrs = first_analysis["top_correlations"]
        if top_corrs:
            story.append(Paragraph("Top Correlated Feature Pairs", sub_title))
            corr_header = [
                Paragraph("<b>Feature 1</b>", label_style),
                Paragraph("<b>Feature 2</b>", label_style),
                Paragraph("<b>Correlation</b>", label_style),
                Paragraph("<b>Strength</b>", label_style),
            ]
            corr_rows = [corr_header]
            for pair in top_corrs[:12]:
                val = pair["correlation"]
                strength = "Very Strong" if abs(val) > 0.8 else "Strong" if abs(val) > 0.6 else "Moderate"
                color = "#EF4444" if val < -0.5 else "#4F46E5" if val > 0.5 else "#64748B"
                corr_rows.append([
                    Paragraph(pair["col1"][:25], body),
                    Paragraph(pair["col2"][:25], body),
                    Paragraph(f'<font color="{color}"><b>{val:.3f}</b></font>', body),
                    Paragraph(strength, body),
                ])
            corr_table = Table(corr_rows, colWidths=[(W - 80) * f for f in [0.30, 0.30, 0.20, 0.20]])
            corr_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#7C3AED")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F5F3FF")]),
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ]))
            story.append(corr_table)

        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DISTRIBUTION ANALYSIS
    # ═══════════════════════════════════════════════════════════════════════════
    if "distributions" in charts and charts["distributions"].exists():
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  DISTRIBUTION ANALYSIS", "#F59E0B"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Key Numeric Feature Distributions", sec_title))
        story.append(divider())

        story.append(Paragraph(
            "Histograms of key numeric columns showing data distribution patterns. "
            "Red dashed lines indicate the mean, green dashed lines indicate the median.", body))
        story.append(Spacer(1, 0.1 * inch))

        img_w = (W - 80) * 0.95
        img_h = img_w * 0.28
        story.append(Image(str(charts["distributions"]), width=img_w, height=img_h))
        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — AI INSIGHTS
    # ═══════════════════════════════════════════════════════════════════════════
    if insights:
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  KEY AI-DISCOVERED INSIGHTS", "#7C3AED"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph(f"Autonomous Business Intelligence Findings ({len(insights)} total)", sec_title))
        story.append(divider())

        # Chart: Severity Distribution
        if "insights_severity" in charts and charts["insights_severity"].exists():
            img_w = (W - 80) * 0.55
            img_h = img_w * (3.5 / 7)
            story.append(Image(str(charts["insights_severity"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Category chart
        if "insights_category" in charts and charts["insights_category"].exists():
            img_w = (W - 80) * 0.45
            img_h = img_w * 0.8
            story.append(Image(str(charts["insights_category"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Insights Table — ALL insights
        ins_header = [
            Paragraph("<b>#</b>", label_style),
            Paragraph("<b>Insight Title</b>", label_style),
            Paragraph("<b>Severity</b>", label_style),
            Paragraph("<b>Confidence</b>", label_style),
        ]
        ins_rows = [ins_header]
        sev_colors_hex = {
            "critical": "#FEE2E2", "high": "#FEF3C7",
            "medium": "#EEF2FF", "low": "#DCFCE7",
        }
        sev_text_colors = {
            "critical": "#991B1B", "high": "#92400E",
            "medium": "#3730A3", "low": "#166534",
        }
        for idx, ins in enumerate(insights, 1):
            sev = (getattr(ins, "severity", None) or "medium")
            sev = sev.value if hasattr(sev, 'value') else str(sev)
            sev = sev.lower()
            conf = getattr(ins, "confidence_score", None)
            conf_str = f"{conf*100:.0f}%" if conf else "N/A"
            ins_rows.append([
                Paragraph(f"<b>{idx}</b>", body),
                Paragraph(ins.title or "Insight", body),
                Paragraph(f'<font color="{sev_text_colors.get(sev, "#334155")}"><b>{sev.capitalize()}</b></font>', body),
                Paragraph(conf_str, body),
            ])
        ins_table = Table(
            ins_rows,
            colWidths=[(W - 80) * f for f in [0.07, 0.60, 0.18, 0.15]],
        )
        ins_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1E1B4B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("ALIGN", (2, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ("LINEBELOW", (0, 0), (-1, 0), 2, HexColor("#7C3AED")),
        ]))
        story.append(ins_table)
        story.append(Spacer(1, 0.2 * inch))

        # Detailed insight cards
        story.append(Paragraph("Insight Detail Cards", sub_title))
        for idx, ins in enumerate(insights[:10], 1):
            sev = (getattr(ins, "severity", None) or "medium")
            sev = sev.value if hasattr(sev, 'value') else str(sev)
            sev = sev.lower()
            bg = sev_colors_hex.get(sev, "#F8FAFC")
            border_color = {"critical": "#EF4444", "high": "#F59E0B", "medium": "#6366F1", "low": "#10B981"}.get(sev, "#6366F1")

            card_content = [
                [Paragraph(f"<b>{idx}. {ins.title}</b>", sub_title)],
                [Paragraph(ins.summary or "", body)],
            ]
            if getattr(ins, 'detailed_explanation', None):
                card_content.append([Paragraph(ins.detailed_explanation, body)])
            if ins.recommendation:
                card_content.append([Paragraph(f"→ <b>Recommendation:</b> {ins.recommendation}", italic)])

            card = Table(card_content, colWidths=[W - 80 - 24])
            card.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(bg)),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 1, HexColor("#E2E8F0")),
                ("LINEBEFORE", (0, 0), (-1, -1), 4, HexColor(border_color)),
            ]))
            story.append(KeepTogether([card, Spacer(1, 0.1 * inch)]))

        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — AutoML LEADERBOARD
    # ═══════════════════════════════════════════════════════════════════════════
    if ml_models:
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  AUTOML MODEL LEADERBOARD", "#EC4899"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Machine Learning Model Performance Comparison", sec_title))
        story.append(divider())

        if "leaderboard" in charts and charts["leaderboard"].exists():
            img_w = (W - 80) * 0.80
            img_h = img_w * (max(3, min(6, len(ml_models)) * 0.65 + 1) / 7)
            story.append(Image(str(charts["leaderboard"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Leaderboard table
        lb_header = [
            Paragraph("<b>Rank</b>", label_style),
            Paragraph("<b>Algorithm</b>", label_style),
            Paragraph("<b>Task Type</b>", label_style),
            Paragraph("<b>Primary Score</b>", label_style),
            Paragraph("<b>MAE / Recall</b>", label_style),
            Paragraph("<b>Train Time</b>", label_style),
            Paragraph("<b>Status</b>", label_style),
        ]
        lb_rows = [lb_header]
        for rank, m in enumerate(ml_models[:8], 1):
            metrics = m.metrics or {}
            task_str = str(m.task_type.value if hasattr(m.task_type, "value") else m.task_type)
            if task_str == "regression":
                primary = f"R²: {metrics.get('r2', 0):.4f}"
                secondary = f"MAE: {metrics.get('mae', 0):.4f}"
            else:
                primary = f"Acc: {metrics.get('accuracy', 0)*100:.2f}%"
                secondary = f"F1: {metrics.get('f1', 0):.4f}"
            duration = m.training_duration_seconds
            dur_str = f"{duration:.1f}s" if duration else "—"
            status_str = "Champion" if m.is_best else f"#{rank} Runner-up"
            lb_rows.append([
                Paragraph(f"<b>{rank}</b>", body),
                Paragraph(m.algorithm, body),
                Paragraph(task_str.capitalize(), body),
                Paragraph(f"<b>{primary}</b>", body),
                Paragraph(secondary, body),
                Paragraph(dur_str, body),
                Paragraph(status_str, body),
            ])
        lb_table = Table(
            lb_rows,
            colWidths=[(W - 80) * f for f in [0.07, 0.20, 0.13, 0.18, 0.16, 0.12, 0.14]],
        )
        lb_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1E1B4B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ("LINEBELOW", (0, 0), (-1, 0), 2, HexColor("#EC4899")),
            # Champion row highlight
            ("BACKGROUND", (0, 1), (-1, 1), HexColor("#EEF2FF")),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ]))
        story.append(lb_table)
        story.append(Spacer(1, 0.25 * inch))

        # Champion Model Deep Dive
        if best_model:
            story.append(Paragraph(f"Champion Model Deep Dive: {best_model.algorithm}", sub_title))
            story.append(divider())

            if best_model.ai_explanation:
                story.append(Paragraph(best_model.ai_explanation, body))
                story.append(Spacer(1, 0.1 * inch))

            # Side-by-side: metrics radar + feature importance
            side_imgs = []
            if "metrics_radar" in charts and charts["metrics_radar"].exists():
                side_imgs.append(Image(str(charts["metrics_radar"]), width=(W - 80) * 0.44, height=(W - 80) * 0.36))
            if "feature_importance" in charts and charts["feature_importance"].exists():
                fi_h = max((W - 80) * 0.3, (W - 80) * 0.44 * 0.9)
                side_imgs.append(Image(str(charts["feature_importance"]), width=(W - 80) * 0.50, height=fi_h))

            if len(side_imgs) == 2:
                side_table = Table([[side_imgs[0], side_imgs[1]]], colWidths=[(W - 80) * 0.46, (W - 80) * 0.54])
                side_table.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
                story.append(side_table)
            elif side_imgs:
                story.append(side_imgs[0])
            story.append(Spacer(1, 0.15 * inch))

            # Detailed metrics table
            if best_model.metrics:
                metric_data = [
                    [Paragraph("<b>Metric</b>", label_style), Paragraph("<b>Value</b>", label_style)]
                ]
                for k, v in best_model.metrics.items():
                    if isinstance(v, (int, float)):
                        if k in ("accuracy", "f1", "precision", "recall"):
                            val_str = f"{v*100:.2f}%"
                        elif k in ("mae", "mse", "rmse"):
                            val_str = f"{v:.4f}"
                        else:
                            val_str = f"{v:.4f}"
                        metric_data.append([
                            Paragraph(k.upper().replace("_", " "), body),
                            Paragraph(f"<b>{val_str}</b>", body),
                        ])
                m_table = Table(metric_data, colWidths=[(W - 80) * 0.4, (W - 80) * 0.2])
                m_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor("#4F46E5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#EEF2FF")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ]))
                story.append(m_table)

        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — FORECASTS
    # ═══════════════════════════════════════════════════════════════════════════
    if forecasts:
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  TIME-SERIES FORECASTS", "#10B981"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Predictive Time-Series Analysis", sec_title))
        story.append(divider())

        fc_header = [
            Paragraph("<b>Target Metric</b>", label_style),
            Paragraph("<b>Algorithm</b>", label_style),
            Paragraph("<b>Periods</b>", label_style),
            Paragraph("<b>Trend</b>", label_style),
        ]
        fc_rows = [fc_header]
        for fc in forecasts:
            trend = "Upward" if getattr(fc, "trend", None) == "upward" else \
                    "Downward" if getattr(fc, "trend", None) == "downward" else "Stable"
            fc_rows.append([
                Paragraph(fc.target_column or "—", body),
                Paragraph(fc.algorithm or "—", body),
                Paragraph(str(getattr(fc, "forecast_periods", "—")), body),
                Paragraph(trend, body),
            ])
        fc_table = Table(fc_rows, colWidths=[(W - 80) * f for f in [0.35, 0.25, 0.15, 0.25]])
        fc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1E1B4B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F0FDF4")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ("LINEBELOW", (0, 0), (-1, 0), 2, HexColor("#10B981")),
        ]))
        story.append(fc_table)
        story.append(Spacer(1, 0.15 * inch))

        for fc in forecasts[:3]:
            if fc.ai_interpretation:
                story.append(Paragraph(f"Forecast Interpretation: {fc.target_column}", sub_title))
                story.append(Paragraph(fc.ai_interpretation, body))
                story.append(Spacer(1, 0.08 * inch))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — BUSINESS RECOMMENDATIONS
    # ═══════════════════════════════════════════════════════════════════════════
    ai_recommendations = enriched.get("ai_recommendations", [])
    if ai_recommendations:
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  STRATEGIC BUSINESS RECOMMENDATIONS", "#4F46E5"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("AI-Generated Strategic Recommendations", sec_title))
        story.append(divider())

        for idx, rec in enumerate(ai_recommendations[:8], 1):
            if isinstance(rec, dict):
                rec_title = rec.get("title", "Recommendation")
                rec_desc = rec.get("description", "")
                rec_priority = rec.get("priority", "medium")
                rec_impact = rec.get("estimated_impact", "")
                rec_category = rec.get("category", "")

                priority_color = {"high": "#EF4444", "medium": "#F59E0B", "low": "#10B981"}.get(rec_priority, "#64748B")
                priority_bg = {"high": "#FEE2E2", "medium": "#FEF3C7", "low": "#DCFCE7"}.get(rec_priority, "#F8FAFC")

                card_rows = [
                    [Paragraph(f'<b>{idx}. {rec_title}</b> <font color="{priority_color}"> [{rec_priority.upper()}]</font>', sub_title)],
                    [Paragraph(rec_desc, body)],
                ]
                if rec_impact:
                    card_rows.append([Paragraph(f"<b>Expected Impact:</b> {rec_impact}", body)])
                if rec_category:
                    card_rows.append([Paragraph(f"<b>Category:</b> {rec_category}", italic)])

                steps = rec.get("implementation_steps", [])
                if steps:
                    steps_text = " → ".join(steps[:4])
                    card_rows.append([Paragraph(f"<b>Steps:</b> {steps_text}", italic)])

                card = Table(card_rows, colWidths=[W - 80 - 24])
                card.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), HexColor(priority_bg)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("BOX", (0, 0), (-1, -1), 1, HexColor("#E2E8F0")),
                    ("LINEBEFORE", (0, 0), (-1, -1), 4, HexColor(priority_color)),
                ]))
                story.append(KeepTogether([card, Spacer(1, 0.08 * inch)]))

        story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — RISK ASSESSMENT
    # ═══════════════════════════════════════════════════════════════════════════
    ai_risk = enriched.get("ai_risk_assessment", {})
    if ai_risk and isinstance(ai_risk, dict):
        section_num += 1
        story.append(section_badge(f"{section_num:02d}  RISK ASSESSMENT", "#EF4444"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Business Risk Analysis", sec_title))
        story.append(divider())

        # Risk radar chart
        if "risk_radar" in charts and charts["risk_radar"].exists():
            img_w = (W - 80) * 0.50
            img_h = img_w * 0.9
            story.append(Image(str(charts["risk_radar"]), width=img_w, height=img_h))
            story.append(Spacer(1, 0.15 * inch))

        # Executive summary
        exec_summary = ai_risk.get("executive_summary", "")
        if exec_summary:
            story.append(Paragraph(exec_summary, body))
            story.append(Spacer(1, 0.1 * inch))

        # Risk breakdown table
        risk_header = [
            Paragraph("<b>Risk Category</b>", label_style),
            Paragraph("<b>Score</b>", label_style),
            Paragraph("<b>Level</b>", label_style),
            Paragraph("<b>Key Indicators</b>", label_style),
        ]
        risk_rows = [risk_header]
        for key in ["fraud_risk", "revenue_risk", "churn_risk", "operational_risk"]:
            risk_item = ai_risk.get(key, {})
            if isinstance(risk_item, dict):
                score = risk_item.get("score", 0)
                level = risk_item.get("level", "low")
                indicators = risk_item.get("indicators", [])
                level_color = {"critical": "#EF4444", "high": "#F59E0B", "medium": "#F59E0B", "low": "#10B981"}.get(level, "#64748B")
                risk_rows.append([
                    Paragraph(key.replace("_", " ").title(), body),
                    Paragraph(f"<b>{score:.0f}/100</b>", body),
                    Paragraph(f'<font color="{level_color}"><b>{level.upper()}</b></font>', body),
                    Paragraph(", ".join(indicators[:2]) if indicators else "—", body),
                ])
        risk_table = Table(risk_rows, colWidths=[(W - 80) * f for f in [0.20, 0.12, 0.13, 0.55]])
        risk_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EF4444")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (2, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#FEF2F2")]),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
        ]))
        story.append(risk_table)

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATA SAMPLE
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("sample_data"):
        section_num += 1
        story.append(Spacer(1, 0.2 * inch))
        story.append(section_badge(f"{section_num:02d}  DATA SAMPLE", "#64748B"))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Sample Data (First 10 Rows)", sec_title))
        story.append(divider())

        sample = first_analysis["sample_data"]
        if sample:
            cols = list(sample[0].keys())[:8]  # Limit columns for readability
            sample_header = [Paragraph(f"<b>{c[:15]}</b>", label_style) for c in cols]
            sample_rows = [sample_header]
            for row in sample[:10]:
                sample_rows.append([
                    Paragraph(str(row.get(c, ""))[:20], body) for c in cols
                ])
            sample_table = Table(
                sample_rows,
                colWidths=[(W - 80) / len(cols)] * len(cols),
            )
            sample_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#64748B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#E2E8F0")),
            ]))
            story.append(sample_table)

    # ═══════════════════════════════════════════════════════════════════════════
    # FOOTER PAGE
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Spacer(1, 0.3 * inch))
    story.append(divider("#4F46E5"))
    story.append(Paragraph(
        "This report was autonomously generated by the <b>InsightForge AI</b> Multi-Agent Intelligence Platform. "
        "All insights, model evaluations, and forecasts are based strictly on the datasets provided. "
        "Results should be reviewed by domain experts before making strategic business decisions.",
        italic,
    ))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return file_path


# ─── PPTX Generator ───────────────────────────────────────────────────────────

def _generate_pptx(
    reports_dir: Path, report_id: int, title: str,
    insights, ml_models, best_model, forecasts, datasets,
    enriched: dict = None,
) -> Path:
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from datetime import datetime

    enriched = enriched or {}
    file_path = reports_dir / f"report_{report_id}.pptx"
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    charts = _generate_charts(reports_dir, insights, ml_models, enriched)

    W = prs.slide_width
    H = prs.slide_height

    C_DARK   = RGBColor(0x1E, 0x1B, 0x4B)
    C_ACCENT = RGBColor(0x4F, 0x46, 0xE5)
    C_LIGHT  = RGBColor(0xF8, 0xFA, 0xFC)
    C_WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
    C_GRAY   = RGBColor(0x64, 0x74, 0x8B)
    C_PINK   = RGBColor(0xEC, 0x48, 0x99)
    C_GREEN  = RGBColor(0x10, 0xB9, 0x81)

    blank_layout = prs.slide_layouts[6]  # Completely blank

    def add_rect(slide, l, t, w, h, fill_rgb=None, line_rgb=None, line_width_pt=0):
        shape = slide.shapes.add_shape(1, l, t, w, h)
        shape.line.fill.background()
        if fill_rgb:
            shape.fill.solid()
            shape.fill.fore_color.rgb = fill_rgb
        else:
            shape.fill.background()
        if line_rgb and line_width_pt > 0:
            shape.line.color.rgb = line_rgb
            shape.line.width = Pt(line_width_pt)
        else:
            shape.line.fill.background()
        return shape

    def add_text(slide, text, l, t, w, h, size=18, bold=False, color=None,
                 align=PP_ALIGN.LEFT, wrap=True, italic=False):
        txbox = slide.shapes.add_textbox(l, t, w, h)
        tf = txbox.text_frame
        tf.word_wrap = wrap
        p = tf.paragraphs[0]
        p.alignment = align
        run = p.add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color or C_DARK
        return txbox

    def add_slide_header(slide, section_label, sub_label=""):
        # White background
        add_rect(slide, 0, 0, W, H, fill_rgb=C_WHITE)
        # Top accent bar
        add_rect(slide, 0, 0, W, Inches(0.55), fill_rgb=C_ACCENT)
        add_text(slide, "InsightForge AI", Inches(0.3), Inches(0.1), Inches(4), Inches(0.4),
                 size=11, bold=True, color=C_WHITE)
        add_text(slide, section_label, W - Inches(6), Inches(0.1), Inches(5.8), Inches(0.4),
                 size=10, color=C_WHITE, align=PP_ALIGN.RIGHT)
        # Bottom footer
        add_rect(slide, 0, H - Inches(0.35), W, Inches(0.35), fill_rgb=RGBColor(0xF1, 0xF5, 0xF9))
        add_text(slide, f"InsightForge AI  ·  {datetime.now().strftime('%Y-%m-%d')}",
                 Inches(0.3), H - Inches(0.32), Inches(7), Inches(0.3),
                 size=8, color=C_GRAY)
        if sub_label:
            add_text(slide, sub_label, W - Inches(5), H - Inches(0.32), Inches(4.8), Inches(0.3),
                     size=8, color=C_GRAY, align=PP_ALIGN.RIGHT)

    # ── Slide 1: Cover ──────────────────────────────────────────────────────
    slide = prs.slides.add_slide(blank_layout)
    add_rect(slide, 0, 0, W, H, fill_rgb=C_DARK)
    add_rect(slide, 0, 0, Inches(0.4), H, fill_rgb=C_ACCENT)
    add_rect(slide, Inches(0.6), Inches(2.0), W - Inches(1.2), Inches(0.06), fill_rgb=C_ACCENT)

    add_text(slide, "InsightForge AI", Inches(0.8), Inches(1.2), Inches(11), Inches(0.8),
             size=14, bold=True, color=RGBColor(0x99, 0x8F, 0xFF))
    add_text(slide, title, Inches(0.8), Inches(2.2), Inches(11), Inches(1.8),
             size=36, bold=True, color=C_WHITE)
    add_text(slide, "Executive Business Intelligence Report", Inches(0.8), Inches(4.2), Inches(10), Inches(0.6),
             size=16, color=RGBColor(0xA5, 0xB4, 0xFC))
    add_text(slide, f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}",
             Inches(0.8), Inches(5.0), Inches(8), Inches(0.4),
             size=11, color=C_GRAY)

    total_rows = sum(d.row_count or 0 for d in datasets)
    kpi_items = [
        (str(len(datasets)), "Datasets"),
        (f"{total_rows:,}", "Records"),
        (str(len(insights)), "Insights"),
        (str(len(ml_models)), "ML Models"),
    ]
    for i, (val, lbl) in enumerate(kpi_items):
        x = Inches(0.8 + i * 3.1)
        add_rect(slide, x, Inches(5.7), Inches(2.8), Inches(1.3),
                 fill_rgb=RGBColor(0x2D, 0x27, 0x6B))
        add_text(slide, val, x + Inches(0.15), Inches(5.75), Inches(2.5), Inches(0.7),
                 size=26, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
        add_text(slide, lbl, x + Inches(0.15), Inches(6.45), Inches(2.5), Inches(0.4),
                 size=10, color=RGBColor(0xA5, 0xB4, 0xFC), align=PP_ALIGN.CENTER)

    # ── Slide 2: AI Executive Narrative ──────────────────────────────────────
    ai_story_text = enriched.get("ai_executive_story", "")
    if ai_story_text:
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "AI Executive Narrative")
        add_text(slide, "Strategic Intelligence Overview", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        # Split into paragraphs, show first ~500 chars
        add_text(slide, ai_story_text[:800], Inches(0.5), Inches(1.5), W - Inches(1.0), Inches(5.0),
                 size=12, color=C_DARK, wrap=True)

    # ── Slide 3: Dataset Overview ────────────────────────────────────────────
    slide = prs.slides.add_slide(blank_layout)
    add_slide_header(slide, "01 — Dataset Overview", f"{len(datasets)} dataset(s) loaded")
    add_text(slide, "Data Asset Summary", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
             size=24, bold=True)
    y = Inches(1.5)
    for d in datasets[:4]:
        hs = d.health_score or 0
        row_text = f"{d.name or 'Dataset'}   ·   {d.row_count or 0:,} rows  ×  {d.column_count or 0} cols   ·   Health: {hs:.0f}/100"
        add_rect(slide, Inches(0.5), y, W - Inches(1.0), Inches(0.75), fill_rgb=C_LIGHT)
        add_text(slide, row_text, Inches(0.7), y + Inches(0.12), W - Inches(1.4), Inches(0.55),
                 size=13, color=C_DARK)
        y += Inches(0.85)

    # ── Slide 4: Data Health ─────────────────────────────────────────────────
    if "health_radar" in charts and charts["health_radar"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "Data Quality Health Assessment")
        add_text(slide, "Data Quality Health Assessment", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["health_radar"]),
                                 Inches(0.5), Inches(1.4), Inches(6), Inches(5.2))
        # Add health dimension scores on the right
        dataset_analysis = enriched.get("dataset_analysis", {})
        first_analysis = None
        for ds_id, analysis in dataset_analysis.items():
            if analysis:
                first_analysis = analysis
                break
        if first_analysis:
            health = first_analysis.get("health_details", {})
            if health:
                y_h = Inches(1.5)
                for dim in ["completeness", "accuracy", "consistency", "uniqueness", "validity"]:
                    score = health.get(dim, 0)
                    add_text(slide, f"{dim.upper()}: {score:.1f}/100",
                             W - Inches(5.5), y_h, Inches(5), Inches(0.4),
                             size=14, bold=True, color=C_DARK)
                    y_h += Inches(0.6)
                overall = health.get("overall_score", 0)
                grade = health.get("grade", "")
                add_text(slide, f"OVERALL: {overall}/100 (Grade {grade})",
                         W - Inches(5.5), y_h + Inches(0.3), Inches(5), Inches(0.5),
                         size=18, bold=True, color=C_ACCENT)

    # ── Slide 5: Correlation Heatmap ─────────────────────────────────────────
    if "correlation_heatmap" in charts and charts["correlation_heatmap"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "Correlation Analysis")
        add_text(slide, "Feature Correlation Matrix", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["correlation_heatmap"]),
                                 Inches(0.5), Inches(1.4), Inches(8), Inches(5.2))

    # ── Slide 6: Distributions ───────────────────────────────────────────────
    if "distributions" in charts and charts["distributions"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "Distribution Analysis")
        add_text(slide, "Key Numeric Feature Distributions", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["distributions"]),
                                 Inches(0.3), Inches(1.6), Inches(12.7), Inches(4.5))

    # ── Slide 7: Insights Chart ──────────────────────────────────────────────
    if "insights_severity" in charts and charts["insights_severity"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "02 — AI Insights", f"{len(insights)} insights discovered")
        add_text(slide, "Insights by Severity Distribution", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["insights_severity"]),
                                 Inches(0.5), Inches(1.4), Inches(8), Inches(4.2))
        y = Inches(1.5)
        for ins in insights[:4]:
            add_text(slide, f"• {ins.title}", W - Inches(4.8), y, Inches(4.3), Inches(0.5),
                     size=10, color=C_DARK, wrap=True)
            y += Inches(0.6)

    # ── Slide 8: Key Insights Detail ────────────────────────────────────────
    if insights:
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "02 — AI Insights Detail")
        add_text(slide, "Top Business Intelligence Findings", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        y = Inches(1.45)
        for i, ins in enumerate(insights[:5]):
            sev = (getattr(ins, "severity", None) or "medium")
            sev = sev.value if hasattr(sev, 'value') else str(sev)
            sev = sev.lower()
            bg = {"critical": RGBColor(0xFE, 0xE2, 0xE2), "high": RGBColor(0xFE, 0xF3, 0xC7),
                  "medium": RGBColor(0xEE, 0xF2, 0xFF), "low": RGBColor(0xDC, 0xFC, 0xE7)}.get(sev, C_LIGHT)
            add_rect(slide, Inches(0.5), y, W - Inches(1.0), Inches(0.9), fill_rgb=bg)
            add_text(slide, f"{i+1}. {ins.title}", Inches(0.65), y + Inches(0.05), Inches(11), Inches(0.4),
                     size=12, bold=True, color=C_DARK)
            summary = (ins.summary or "")[:120]
            add_text(slide, summary, Inches(0.65), y + Inches(0.45), W - Inches(1.3), Inches(0.4),
                     size=10, color=C_GRAY, wrap=True)
            y += Inches(1.0)

    # ── Slide 9: ML Leaderboard ──────────────────────────────────────────────
    if "leaderboard" in charts and charts["leaderboard"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "03 — AutoML Leaderboard", f"{len(ml_models)} models trained")
        add_text(slide, "AutoML Model Performance Leaderboard", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["leaderboard"]),
                                 Inches(0.5), Inches(1.4), Inches(8.5), Inches(5.2))
        if ml_models:
            add_text(slide, "Top Models", W - Inches(4.5), Inches(1.5), Inches(4.0), Inches(0.4),
                     size=12, bold=True, color=C_ACCENT)
            y_m = Inches(2.0)
            for m in ml_models[:5]:
                metrics = m.metrics or {}
                score = metrics.get("accuracy", metrics.get("f1", metrics.get("r2", 0)))
                badge = "BEST" if m.is_best else "  "
                add_text(slide, f"{badge} {m.algorithm}: {float(score):.4f}",
                         W - Inches(4.5), y_m, Inches(4.0), Inches(0.45),
                         size=11, color=C_DARK, bold=m.is_best)
                y_m += Inches(0.55)

    # ── Slide 10: Champion Model ──────────────────────────────────────────────
    if best_model:
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "03 — Champion Model Deep Dive")
        add_text(slide, f"Champion: {best_model.algorithm}", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)

        if "metrics_radar" in charts and charts["metrics_radar"].exists():
            slide.shapes.add_picture(str(charts["metrics_radar"]),
                                     Inches(0.5), Inches(1.4), Inches(5.5), Inches(4.2))
        if "feature_importance" in charts and charts["feature_importance"].exists():
            slide.shapes.add_picture(str(charts["feature_importance"]),
                                     Inches(6.5), Inches(1.4), Inches(6.3), Inches(4.5))

        if best_model.ai_explanation:
            add_text(slide, best_model.ai_explanation[:300], Inches(0.5), Inches(6.3), Inches(12), Inches(0.8),
                     size=10, color=C_GRAY, italic=True, wrap=True)

    # ── Slide 11: Business Recommendations ────────────────────────────────────
    ai_recommendations = enriched.get("ai_recommendations", [])
    if ai_recommendations:
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "Strategic Business Recommendations")
        add_text(slide, "AI-Generated Strategic Recommendations", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        y = Inches(1.5)
        for i, rec in enumerate(ai_recommendations[:5]):
            if isinstance(rec, dict):
                rec_title = rec.get("title", "Recommendation")
                rec_desc = rec.get("description", "")[:100]
                priority = rec.get("priority", "medium")
                p_color = {"high": RGBColor(0xFE, 0xE2, 0xE2), "medium": RGBColor(0xFE, 0xF3, 0xC7),
                           "low": RGBColor(0xDC, 0xFC, 0xE7)}.get(priority, C_LIGHT)
                add_rect(slide, Inches(0.5), y, W - Inches(1.0), Inches(1.0), fill_rgb=p_color)
                add_text(slide, f"{i+1}. {rec_title} [{priority.upper()}]",
                         Inches(0.7), y + Inches(0.05), W - Inches(1.4), Inches(0.4),
                         size=13, bold=True, color=C_DARK)
                add_text(slide, rec_desc, Inches(0.7), y + Inches(0.5), W - Inches(1.4), Inches(0.45),
                         size=10, color=C_GRAY, wrap=True)
                y += Inches(1.1)

    # ── Slide 12: Risk Assessment ─────────────────────────────────────────────
    if "risk_radar" in charts and charts["risk_radar"].exists():
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "Risk Assessment")
        add_text(slide, "Business Risk Assessment", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        slide.shapes.add_picture(str(charts["risk_radar"]),
                                 Inches(0.5), Inches(1.4), Inches(6), Inches(5.2))
        ai_risk = enriched.get("ai_risk_assessment", {})
        if ai_risk and ai_risk.get("executive_summary"):
            add_text(slide, ai_risk["executive_summary"][:250],
                     W - Inches(5.5), Inches(2.0), Inches(5), Inches(3),
                     size=12, color=C_DARK, wrap=True)

    # ── Slide 13: Forecasts ───────────────────────────────────────────────────
    if forecasts:
        slide = prs.slides.add_slide(blank_layout)
        add_slide_header(slide, "04 — Predictive Forecasts", f"{len(forecasts)} forecasts")
        add_text(slide, "Time-Series Forecast Summary", Inches(0.5), Inches(0.7), Inches(11), Inches(0.6),
                 size=24, bold=True)
        y = Inches(1.5)
        for fc in forecasts[:4]:
            add_rect(slide, Inches(0.5), y, W - Inches(1.0), Inches(1.1),
                     fill_rgb=RGBColor(0xF0, 0xFD, 0xF4))
            add_text(slide, f"{fc.target_column}  ·  {fc.algorithm}  ·  {getattr(fc, 'forecast_periods', '?')} periods",
                     Inches(0.7), y + Inches(0.08), W - Inches(1.4), Inches(0.4),
                     size=13, bold=True, color=C_DARK)
            interp = (fc.ai_interpretation or "")[:150]
            add_text(slide, interp, Inches(0.7), y + Inches(0.5), W - Inches(1.4), Inches(0.5),
                     size=10, color=C_GRAY, wrap=True)
            y += Inches(1.25)

    prs.save(str(file_path))
    return file_path


# ─── DOCX Generator ───────────────────────────────────────────────────────────

def _generate_docx(
    reports_dir: Path, report_id: int, title: str,
    insights, ml_models, best_model, forecasts, datasets,
    enriched: dict = None,
) -> Path:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor, Cm
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
    from datetime import datetime
    import copy
    from lxml import etree

    enriched = enriched or {}
    file_path = reports_dir / f"report_{report_id}.docx"
    doc = Document()

    # ── Page margins ──────────────────────────────────────────────────────────
    for section in doc.sections:
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(1.8)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(2.0)

    charts = _generate_charts(reports_dir, insights, ml_models, enriched)

    # Get first dataset analysis
    dataset_analysis = enriched.get("dataset_analysis", {})
    first_analysis = None
    for ds_id, analysis in dataset_analysis.items():
        if analysis:
            first_analysis = analysis
            break

    def set_cell_bg(cell, hex_color):
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        shd = etree.SubElement(tcPr, qn("w:shd"))
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_color.lstrip("#"))

    def set_para_bg(para, hex_color):
        pPr = para._p.get_or_add_pPr()
        shd = etree.SubElement(pPr, qn("w:shd"))
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_color.lstrip("#"))

    def heading(text, level=1, color_hex="#1E1B4B"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(text)
        run.bold = True
        run.font.color.rgb = RGBColor.from_string(color_hex.lstrip("#"))
        run.font.size = Pt({1: 22, 2: 16, 3: 13}.get(level, 13))
        p.paragraph_format.space_before = Pt({1: 16, 2: 12, 3: 8}.get(level, 8))
        p.paragraph_format.space_after = Pt(6)
        return p

    def body_text(text, bold=False, italic=False, color_hex="#334155"):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        run.italic = italic
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor.from_string(color_hex.lstrip("#"))
        p.paragraph_format.space_after = Pt(4)
        return p

    def add_divider():
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        pPr = p._p.get_or_add_pPr()
        pBdr = etree.SubElement(pPr, qn("w:pBdr"))
        bottom = etree.SubElement(pBdr, qn("w:bottom"))
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "4F46E5")

    def section_label(text, bg="#4F46E5"):
        table = doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        cell = table.cell(0, 0)
        set_cell_bg(cell, bg)
        p = cell.paragraphs[0]
        run = p.add_run(text)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        run.font.size = Pt(11)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.left_indent = Pt(8)
        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # COVER
    # ═══════════════════════════════════════════════════════════════════════════
    cover = doc.add_paragraph()
    cover.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cover.add_run("InsightForge AI")
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5)
    run.bold = True

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_title.add_run(title)
    r.bold = True
    r.font.size = Pt(28)
    r.font.color.rgb = RGBColor(0x1E, 0x1B, 0x4B)
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(6)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p_sub.add_run("Executive Business Intelligence Report")
    r2.font.size = Pt(14)
    r2.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5)

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p_date.add_run(f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}")
    r3.font.size = Pt(10)
    r3.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    doc.add_paragraph()

    # KPI banner table
    total_rows = sum(d.row_count or 0 for d in datasets)
    avg_health = 0.0
    if datasets:
        scored = [d.health_score for d in datasets if d.health_score]
        avg_health = sum(scored) / max(1, len(scored))

    kpi_headers = ["Datasets", "Total Records", "AI Insights", "ML Models", "Health Score"]
    kpi_vals = [str(len(datasets)), f"{total_rows:,}", str(len(insights)), str(len(ml_models)), f"{avg_health:.0f}/100"]
    kpi_table = doc.add_table(rows=2, cols=5)
    kpi_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for col_i in range(5):
        cell_v = kpi_table.cell(0, col_i)
        set_cell_bg(cell_v, "#EEF2FF")
        p = cell_v.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(kpi_vals[col_i])
        run.bold = True
        run.font.size = Pt(20)
        run.font.color.rgb = RGBColor(0x1E, 0x1B, 0x4B)

        cell_l = kpi_table.cell(1, col_i)
        set_cell_bg(cell_l, "#F8FAFC")
        p2 = cell_l.paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run2 = p2.add_run(kpi_headers[col_i])
        run2.font.size = Pt(9)
        run2.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    doc.add_page_break()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — AI EXECUTIVE NARRATIVE
    # ═══════════════════════════════════════════════════════════════════════════
    ai_story_text = enriched.get("ai_executive_story", "")
    if ai_story_text:
        section_label("AI EXECUTIVE NARRATIVE", "#1E1B4B")
        heading("Strategic Intelligence Overview", level=1)
        add_divider()
        for para in ai_story_text.split("\n"):
            para = para.strip()
            if para:
                body_text(para)
        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATASET OVERVIEW
    # ═══════════════════════════════════════════════════════════════════════════
    section_label("01 — DATASET OVERVIEW")
    heading("Data Asset Summary", level=1)
    add_divider()

    if datasets:
        cols = ["Dataset", "Rows", "Columns", "File Type", "Health Score"]
        tbl = doc.add_table(rows=1, cols=len(cols))
        tbl.style = "Table Grid"
        tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
        hdr = tbl.rows[0]
        for i, col in enumerate(cols):
            cell = hdr.cells[i]
            set_cell_bg(cell, "#1E1B4B")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)

        for d in datasets:
            hs = getattr(d, 'health_score', 0) or 0
            row = tbl.add_row().cells
            d_name = getattr(d, 'name', None) or f"Dataset #{getattr(d, 'id', 1)}"
            d_rows = getattr(d, 'row_count', 0) or 0
            d_cols = getattr(d, 'column_count', 0) or 0
            d_ftype = getattr(d, 'file_type', 'csv') or "csv"
            vals = [d_name, f"{d_rows:,}", str(d_cols), d_ftype.upper(), f"{hs:.1f}/100"]
            bg = "#F0FDF4" if hs >= 80 else "#FEF9C3" if hs >= 60 else "#FEE2E2"
            for i, v in enumerate(vals):
                set_cell_bg(row[i], bg if i == 4 else "FFFFFF")
                p = row[i].paragraphs[0]
                p.add_run(v).font.size = Pt(9)
    else:
        body_text("No datasets available.", italic=True)

    doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATASET DEEP DIVE
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis:
        profile = first_analysis.get("profile", {})
        columns_info = profile.get("columns", {})
        desc_stats = first_analysis.get("descriptive_stats", {})

        if columns_info:
            section_label("DATASET DEEP DIVE — COLUMN ANALYSIS", "#06B6D4")
            heading(f"Column-Level Statistical Profile ({len(columns_info)} columns)", level=1)
            add_divider()

            body_text(f"The dataset contains {profile.get('row_count', 0):,} rows across "
                      f"{profile.get('column_count', 0)} columns, using "
                      f"{profile.get('memory_mb', 0):.2f} MB memory. "
                      f"{profile.get('duplicate_rows', 0)} duplicate rows detected.")

            # Column stats table
            col_cols = ["Column", "Type", "Nulls %", "Unique", "Mean", "Std", "Min", "Max"]
            tbl = doc.add_table(rows=1, cols=len(col_cols))
            tbl.style = "Table Grid"
            hdr = tbl.rows[0]
            for i, col in enumerate(col_cols):
                cell = hdr.cells[i]
                set_cell_bg(cell, "#06B6D4")
                p = cell.paragraphs[0]
                run = p.add_run(col)
                run.bold = True
                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                run.font.size = Pt(8)

            for col_name, info in list(columns_info.items())[:25]:
                row = tbl.add_row().cells
                mean_str = f"{info.get('mean', 0):.2f}" if info.get("mean") is not None else "—"
                std_str = f"{info.get('std', 0):.2f}" if info.get("std") is not None else "—"
                min_str = f"{info.get('min', 0):.2f}" if info.get("min") is not None else "—"
                max_str = f"{info.get('max', 0):.2f}" if info.get("max") is not None else "—"
                vals = [col_name[:25], info.get("dtype", "?")[:10], f"{info.get('null_pct', 0):.1f}%",
                        str(info.get("unique_count", 0)), mean_str, std_str, min_str, max_str]
                for i, v in enumerate(vals):
                    p = row[i].paragraphs[0]
                    p.add_run(v).font.size = Pt(8)

            doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATA HEALTH ASSESSMENT
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("health_details"):
        health = first_analysis["health_details"]
        section_label("DATA QUALITY HEALTH ASSESSMENT", "#10B981")
        heading("Comprehensive Data Quality Analysis", level=1)
        add_divider()

        overall = health.get("overall_score", 0)
        grade = health.get("grade", "")
        body_text(f"Overall data quality score: {overall}/100 (Grade {grade}). "
                  f"Missing cells: {health.get('missing_cells', 0):,} ({health.get('missing_pct', 0):.1f}%). "
                  f"Duplicate rows: {health.get('duplicate_rows', 0):,}.", bold=True)

        if "health_radar" in charts and charts["health_radar"].exists():
            doc.add_picture(str(charts["health_radar"]), width=Inches(4.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Health dimensions
        dims = ["completeness", "accuracy", "consistency", "uniqueness", "validity"]
        tbl = doc.add_table(rows=1, cols=3)
        tbl.style = "Table Grid"
        hdr = tbl.rows[0]
        for i, col in enumerate(["Dimension", "Score", "Rating"]):
            cell = hdr.cells[i]
            set_cell_bg(cell, "#10B981")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)
        for d in dims:
            score = health.get(d, 0)
            rating = "Excellent" if score >= 90 else "Good" if score >= 80 else "Fair" if score >= 60 else "Poor"
            row = tbl.add_row().cells
            bg = "#F0FDF4" if score >= 80 else "#FEF9C3" if score >= 60 else "#FEE2E2"
            for i, v in enumerate([d.capitalize(), f"{score:.1f}/100", rating]):
                set_cell_bg(row[i], bg)
                p = row[i].paragraphs[0]
                p.add_run(v).font.size = Pt(9)

        # Suggestions
        suggestions = health.get("suggestions", [])
        if suggestions:
            heading("Data Quality Improvement Suggestions", level=2)
            for sug in suggestions[:8]:
                body_text(f"→ {sug}")

        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — CORRELATION ANALYSIS
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("top_correlations"):
        section_label("CORRELATION ANALYSIS", "#7C3AED")
        heading("Feature Correlation Analysis", level=1)
        add_divider()

        if "correlation_heatmap" in charts and charts["correlation_heatmap"].exists():
            doc.add_picture(str(charts["correlation_heatmap"]), width=Inches(5.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

        heading("Top Correlated Feature Pairs", level=2)
        tbl = doc.add_table(rows=1, cols=4)
        tbl.style = "Table Grid"
        for i, col in enumerate(["Feature 1", "Feature 2", "Correlation", "Strength"]):
            cell = tbl.rows[0].cells[i]
            set_cell_bg(cell, "#7C3AED")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)

        for pair in first_analysis["top_correlations"][:12]:
            val = pair["correlation"]
            strength = "Very Strong" if abs(val) > 0.8 else "Strong" if abs(val) > 0.6 else "Moderate"
            row = tbl.add_row().cells
            for i, v in enumerate([pair["col1"][:25], pair["col2"][:25], f"{val:.3f}", strength]):
                p = row[i].paragraphs[0]
                p.add_run(v).font.size = Pt(9)

        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DISTRIBUTION ANALYSIS
    # ═══════════════════════════════════════════════════════════════════════════
    if "distributions" in charts and charts["distributions"].exists():
        section_label("DISTRIBUTION ANALYSIS", "#F59E0B")
        heading("Key Numeric Feature Distributions", level=1)
        add_divider()
        body_text("Histograms showing data distribution patterns. Red = mean, Green = median.")
        doc.add_picture(str(charts["distributions"]), width=Inches(6.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — AI INSIGHTS
    # ═══════════════════════════════════════════════════════════════════════════
    if insights:
        section_label("KEY AI-DISCOVERED INSIGHTS", "#7C3AED")
        heading(f"Autonomous Business Intelligence Findings ({len(insights)} total)", level=1)
        add_divider()

        if "insights_severity" in charts and charts["insights_severity"].exists():
            doc.add_picture(str(charts["insights_severity"]), width=Inches(6.0))
            last_p = doc.paragraphs[-1]
            last_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph()
        heading("Insight Detail Cards", level=2)

        sev_bg = {"critical": "FEE2E2", "high": "FEF3C7", "medium": "EEF2FF", "low": "DCFCE7"}
        for idx, ins in enumerate(insights[:15], 1):
            sev = (getattr(ins, "severity", None) or "medium")
            sev = sev.value if hasattr(sev, 'value') else str(sev)
            sev = sev.lower()
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
            cell = tbl.cell(0, 0)
            set_cell_bg(cell, sev_bg.get(sev, "F8FAFC"))
            p = cell.paragraphs[0]
            run = p.add_run(f"{idx}. {ins.title}")
            run.bold = True
            run.font.size = Pt(11)
            run.font.color.rgb = RGBColor(0x1E, 0x1B, 0x4B)

            if ins.summary:
                p2 = cell.add_paragraph(ins.summary)
                p2.runs[0].font.size = Pt(9.5)
                p2.runs[0].font.color.rgb = RGBColor(0x33, 0x41, 0x55)
            if getattr(ins, 'detailed_explanation', None):
                p2b = cell.add_paragraph(ins.detailed_explanation)
                p2b.runs[0].font.size = Pt(9)
                p2b.runs[0].font.color.rgb = RGBColor(0x47, 0x55, 0x69)
            if ins.recommendation:
                p3 = cell.add_paragraph(f"→ Recommendation: {ins.recommendation}")
                p3.runs[0].font.size = Pt(9)
                p3.runs[0].italic = True
                p3.runs[0].font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
            doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — ML LEADERBOARD
    # ═══════════════════════════════════════════════════════════════════════════
    if ml_models:
        doc.add_page_break()
        section_label("AUTOML MODEL LEADERBOARD", "#EC4899")
        heading("Machine Learning Model Performance Comparison", level=1)
        add_divider()

        if "leaderboard" in charts and charts["leaderboard"].exists():
            doc.add_picture(str(charts["leaderboard"]), width=Inches(6.0))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_paragraph()

        lb_cols = ["Rank", "Algorithm", "Task", "Primary Score", "Secondary", "Train Time"]
        tbl = doc.add_table(rows=1, cols=len(lb_cols))
        tbl.style = "Table Grid"
        hdr = tbl.rows[0]
        for i, col in enumerate(lb_cols):
            cell = hdr.cells[i]
            set_cell_bg(cell, "#1E1B4B")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)

        for rank, m in enumerate(ml_models[:8], 1):
            metrics = m.metrics or {}
            task_str = str(m.task_type.value if hasattr(m.task_type, "value") else m.task_type)
            if task_str == "regression":
                primary = f"R²: {metrics.get('r2', 0):.4f}"
                secondary = f"MAE: {metrics.get('mae', 0):.4f}"
            else:
                primary = f"Acc: {metrics.get('accuracy', 0)*100:.2f}%"
                secondary = f"F1: {metrics.get('f1', 0):.4f}"
            dur = m.training_duration_seconds
            row = tbl.add_row().cells
            row_bg = "EEF2FF" if m.is_best else ("FFFFFF" if rank % 2 else "F8FAFC")
            vals = [
                f"{'BEST ' if m.is_best else ''}{rank}",
                m.algorithm,
                task_str.capitalize(),
                primary,
                secondary,
                f"{dur:.1f}s" if dur else "—",
            ]
            for i, v in enumerate(vals):
                set_cell_bg(row[i], row_bg)
                p = row[i].paragraphs[0]
                run = p.add_run(v)
                run.font.size = Pt(9)
                if m.is_best:
                    run.bold = True

        doc.add_paragraph()

        if best_model:
            heading(f"Champion Model: {best_model.algorithm}", level=2)
            if best_model.ai_explanation:
                body_text(best_model.ai_explanation, italic=True, color_hex="#475569")
            doc.add_paragraph()

            if "feature_importance" in charts and charts["feature_importance"].exists():
                heading("Feature Importance Analysis", level=2)
                doc.add_picture(str(charts["feature_importance"]), width=Inches(6.0))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — BUSINESS RECOMMENDATIONS
    # ═══════════════════════════════════════════════════════════════════════════
    ai_recommendations = enriched.get("ai_recommendations", [])
    if ai_recommendations:
        doc.add_page_break()
        section_label("STRATEGIC BUSINESS RECOMMENDATIONS", "#4F46E5")
        heading("AI-Generated Strategic Recommendations", level=1)
        add_divider()

        for idx, rec in enumerate(ai_recommendations[:8], 1):
            if isinstance(rec, dict):
                rec_title = rec.get("title", "Recommendation")
                rec_desc = rec.get("description", "")
                rec_priority = rec.get("priority", "medium")
                rec_impact = rec.get("estimated_impact", "")
                rec_category = rec.get("category", "")

                priority_bg = {"high": "FEE2E2", "medium": "FEF3C7", "low": "DCFCE7"}.get(rec_priority, "F8FAFC")

                tbl = doc.add_table(rows=1, cols=1)
                tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
                cell = tbl.cell(0, 0)
                set_cell_bg(cell, priority_bg)

                p = cell.paragraphs[0]
                run = p.add_run(f"{idx}. {rec_title} [{rec_priority.upper()}]")
                run.bold = True
                run.font.size = Pt(11)
                run.font.color.rgb = RGBColor(0x1E, 0x1B, 0x4B)

                if rec_desc:
                    p2 = cell.add_paragraph(rec_desc)
                    p2.runs[0].font.size = Pt(9.5)
                if rec_impact:
                    p3 = cell.add_paragraph(f"Expected Impact: {rec_impact}")
                    p3.runs[0].font.size = Pt(9)
                    p3.runs[0].italic = True
                if rec_category:
                    p4 = cell.add_paragraph(f"Category: {rec_category}")
                    p4.runs[0].font.size = Pt(9)

                steps = rec.get("implementation_steps", [])
                if steps:
                    p5 = cell.add_paragraph(f"Steps: {' → '.join(steps[:4])}")
                    p5.runs[0].font.size = Pt(9)
                    p5.runs[0].italic = True

                doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — RISK ASSESSMENT
    # ═══════════════════════════════════════════════════════════════════════════
    ai_risk = enriched.get("ai_risk_assessment", {})
    if ai_risk and isinstance(ai_risk, dict):
        section_label("RISK ASSESSMENT", "#EF4444")
        heading("Business Risk Analysis", level=1)
        add_divider()

        if "risk_radar" in charts and charts["risk_radar"].exists():
            doc.add_picture(str(charts["risk_radar"]), width=Inches(4.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

        exec_summary = ai_risk.get("executive_summary", "")
        if exec_summary:
            body_text(exec_summary, bold=True)

        tbl = doc.add_table(rows=1, cols=4)
        tbl.style = "Table Grid"
        for i, col in enumerate(["Risk Category", "Score", "Level", "Indicators"]):
            cell = tbl.rows[0].cells[i]
            set_cell_bg(cell, "#EF4444")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)

        for key in ["fraud_risk", "revenue_risk", "churn_risk", "operational_risk"]:
            risk_item = ai_risk.get(key, {})
            if isinstance(risk_item, dict):
                score = risk_item.get("score", 0)
                level = risk_item.get("level", "low")
                indicators = risk_item.get("indicators", [])
                row = tbl.add_row().cells
                bg = "FEE2E2" if level in ("high", "critical") else "FEF9C3" if level == "medium" else "F0FDF4"
                vals = [key.replace("_", " ").title(), f"{score:.0f}/100", level.upper(),
                        ", ".join(indicators[:2]) if indicators else "—"]
                for i, v in enumerate(vals):
                    set_cell_bg(row[i], bg)
                    p = row[i].paragraphs[0]
                    p.add_run(v).font.size = Pt(9)

        doc.add_paragraph()

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — FORECASTS
    # ═══════════════════════════════════════════════════════════════════════════
    if forecasts:
        doc.add_page_break()
        section_label("TIME-SERIES FORECASTS", "#10B981")
        heading("Predictive Time-Series Analysis", level=1)
        add_divider()

        fc_cols = ["Target Metric", "Algorithm", "Periods", "AI Interpretation"]
        tbl = doc.add_table(rows=1, cols=len(fc_cols))
        tbl.style = "Table Grid"
        hdr = tbl.rows[0]
        for i, col in enumerate(fc_cols):
            cell = hdr.cells[i]
            set_cell_bg(cell, "#10B981")
            p = cell.paragraphs[0]
            run = p.add_run(col)
            run.bold = True
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run.font.size = Pt(9)

        for idx, fc in enumerate(forecasts):
            row = tbl.add_row().cells
            bg = "F0FDF4" if idx % 2 == 0 else "FFFFFF"
            vals = [
                fc.target_column or "—",
                fc.algorithm or "—",
                str(getattr(fc, "forecast_periods", "—")),
                (fc.ai_interpretation or "")[:200],
            ]
            for i, v in enumerate(vals):
                set_cell_bg(row[i], bg)
                p = row[i].paragraphs[0]
                p.add_run(v).font.size = Pt(9)

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION — DATA SAMPLE
    # ═══════════════════════════════════════════════════════════════════════════
    if first_analysis and first_analysis.get("sample_data"):
        doc.add_paragraph()
        section_label("DATA SAMPLE", "#64748B")
        heading("Sample Data (First 10 Rows)", level=1)
        add_divider()

        sample = first_analysis["sample_data"]
        if sample:
            cols = list(sample[0].keys())[:8]
            tbl = doc.add_table(rows=1, cols=len(cols))
            tbl.style = "Table Grid"
            hdr = tbl.rows[0]
            for i, col in enumerate(cols):
                cell = hdr.cells[i]
                set_cell_bg(cell, "#64748B")
                p = cell.paragraphs[0]
                run = p.add_run(col[:15])
                run.bold = True
                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                run.font.size = Pt(8)

            for row_data in sample[:10]:
                row = tbl.add_row().cells
                for i, col in enumerate(cols):
                    p = row[i].paragraphs[0]
                    p.add_run(str(row_data.get(col, ""))[:20]).font.size = Pt(8)

    # ── Footer ────────────────────────────────────────────────────────────────
    doc.add_paragraph()
    add_divider()
    footer_p = doc.add_paragraph()
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_p.add_run(
        "InsightForge AI Autonomous Intelligence Platform  ·  "
        f"Report generated {datetime.now().strftime('%Y-%m-%d %H:%M')}  ·  "
        "All findings are AI-generated and should be reviewed by domain experts."
    )
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
    run.italic = True

    doc.save(str(file_path))
    return file_path
