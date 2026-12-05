import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { mlApi, datasetsApi } from '../../api/client';
import {
  Bot, Trophy, Award, Zap, BarChart3, CheckCircle2,
  Play, Cpu, Activity, Loader2, XCircle, Clock,
  TrendingUp, Layers, Target, Sparkles, ChevronDown, ChevronUp
} from 'lucide-react';
import toast from 'react-hot-toast';

// ─── Types ───────────────────────────────────────────────────────────────────
interface MLModelItem {
  id: number;
  name: string;
  algorithm: string;
  task_type: string;
  target_column: string;
  metrics: Record<string, number> | null;
  feature_importance: Record<string, number> | null;
  is_best: boolean;
  training_duration_seconds?: number;
  ai_explanation?: string;
}

type ModelStatus = 'pending' | 'training' | 'done' | 'error';

interface LiveModel {
  name: string;
  index: number;
  status: ModelStatus;
  metrics?: Record<string, number>;
  feature_importance?: Record<string, number>;
  duration?: number;
  error?: string;
}

interface TrainingState {
  phase: 'idle' | 'running' | 'done' | 'error';
  total: number;
  completed: number;
  taskType?: string;
  targetColumn?: string;
  bestModel?: string;
  bestMetrics?: Record<string, number>;
  elapsed: number;
  liveModels: LiveModel[];
}

const ALGO_COLORS: Record<string, string> = {
  'Random Forest':     'from-emerald-500 to-teal-600',
  'LightGBM':         'from-yellow-500 to-amber-600',
  'XGBoost':          'from-blue-500 to-indigo-600',
  'CatBoost':         'from-purple-500 to-violet-600',
  'Logistic Regression': 'from-pink-500 to-rose-600',
  'Linear Regression':   'from-cyan-500 to-sky-600',
};

const ALGO_ICONS: Record<string, string> = {
  'Random Forest': '🌲',
  'LightGBM': '⚡',
  'XGBoost': '🚀',
  'CatBoost': '🐈',
  'Logistic Regression': '📊',
  'Linear Regression': '📈',
};

// ─── Component ────────────────────────────────────────────────────────────────
export default function MLPage() {
  const { id } = useParams<{ id: string }>();
  const [models, setModels] = useState<MLModelItem[]>([]);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [targetCol, setTargetCol] = useState<string>('');
  const [availableCols, setAvailableCols] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedModel, setExpandedModel] = useState<string | null>(null);

  const [training, setTraining] = useState<TrainingState>({
    phase: 'idle',
    total: 0,
    completed: 0,
    elapsed: 0,
    liveModels: [],
  });

  const wsRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // ─── Helpers ─────────────────────────────────────────────────────────────
  const getBestTargetCol = (cols: string[], currentTarget?: string, modelsList: MLModelItem[] = []) => {
    if (modelsList.length > 0 && modelsList[0].target_column) {
      const modelTarget = modelsList[0].target_column;
      if (cols.includes(modelTarget)) return modelTarget;
    }
    const ignoreRegex = /(id|email|url|phone|address|name|uuid)$/i;
    if (currentTarget && cols.includes(currentTarget) && !ignoreRegex.test(currentTarget)) {
      return currentTarget;
    }
    const priorityRegex = /(sales|revenue|profit|price|churn|amount|quantity|status|target|total)/i;
    const priorityMatch = cols.find(c => priorityRegex.test(c) && !ignoreRegex.test(c));
    if (priorityMatch) return priorityMatch;
    const candidates = cols.filter(c => !ignoreRegex.test(c.trim()));
    return candidates.length > 0 ? candidates[candidates.length - 1] : cols[cols.length - 1] || '';
  };

  const isReg = (taskType?: string) => taskType === 'regression';

  const primaryScore = (metrics?: Record<string, number> | null, taskType?: string) => {
    if (!metrics) return 'N/A';
    if (isReg(taskType)) return metrics.r2 !== undefined ? `${(metrics.r2 * 100).toFixed(1)}% R²` : 'N/A';
    return metrics.accuracy !== undefined ? `${(metrics.accuracy * 100).toFixed(1)}% Acc` : 'N/A';
  };

  // ─── Fetch Saved Models ──────────────────────────────────────────────────
  const fetchData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      const [lbRes, dsRes] = await Promise.all([
        mlApi.leaderboard(Number(id)),
        datasetsApi.list(Number(id)),
      ]);
      const loadedModels: MLModelItem[] = lbRes.data || [];
      setModels(loadedModels);
      setDatasets(dsRes.data || []);

      if (dsRes.data?.length > 0) {
        const activeDs = dsRes.data[0];
        setSelectedDatasetId(activeDs.id);
        if (activeDs.column_info) {
          const cols = Object.keys(activeDs.column_info);
          setAvailableCols(cols);
          if (cols.length > 0) setTargetCol(getBestTargetCol(cols, targetCol, loadedModels));
        }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [id]);

  const handleDatasetChange = async (dsId: number) => {
    setSelectedDatasetId(dsId);
    try {
      const dsRes = await datasetsApi.get(dsId);
      if (dsRes.data?.column_info) {
        const cols = Object.keys(dsRes.data.column_info);
        setAvailableCols(cols);
        if (cols.length > 0) setTargetCol(getBestTargetCol(cols, targetCol, models));
      }
    } catch (e) { console.error(e); }
  };

  // ─── Cleanup WS + timer ───────────────────────────────────────────────────
  const cleanup = () => {
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null; }
  };

  useEffect(() => cleanup, []);

  // ─── Run AutoML ───────────────────────────────────────────────────────────
  const handleRunAutoML = async () => {
    if (!selectedDatasetId || !targetCol) {
      toast.error('Please upload a dataset and select a target column to train models');
      return;
    }

    cleanup();

    setTraining({ phase: 'running', total: 0, completed: 0, elapsed: 0, liveModels: [] });

    const startTs = Date.now();
    timerRef.current = setInterval(() => {
      setTraining(prev => ({ ...prev, elapsed: Math.floor((Date.now() - startTs) / 1000) }));
    }, 1000);

    try {
      const res = await mlApi.train({ dataset_id: selectedDatasetId, target_column: targetCol });
      const runId: string = res.data.run_id;
      toast.success(`AutoML started for '${targetCol}' — live progress streaming 🚀`);

      const ws = mlApi.openTrainingSocket(runId);
      wsRef.current = ws;

      ws.onmessage = (e) => {
        try {
          const event = JSON.parse(e.data);
          handleWsEvent(event);
        } catch { /* ignore malformed */ }
      };

      ws.onerror = () => {
        toast.error('WebSocket connection error — falling back to polling');
        cleanup();
        startPolling(startTs);
      };

      ws.onclose = () => {
        // If training is still running when WS closes unexpectedly, poll
        setTraining(prev => {
          if (prev.phase === 'running') {
            startPolling(startTs);
            return prev;
          }
          return prev;
        });
      };

    } catch (err: any) {
      cleanup();
      setTraining(prev => ({ ...prev, phase: 'error' }));
      toast.error(err.response?.data?.detail || 'AutoML training failed to start');
    }
  };

  // ─── Handle WS Events ────────────────────────────────────────────────────
  const handleWsEvent = (event: any) => {
    switch (event.event) {
      case 'training_started':
        setTraining(prev => ({
          ...prev,
          total: event.total_models || 0,
          taskType: event.task_type,
          targetColumn: event.target_column,
          liveModels: [],
        }));
        break;

      case 'model_begin':
        setTraining(prev => {
          const exists = prev.liveModels.some(m => m.name === event.model_name);
          const newModel: LiveModel = {
            name: event.model_name,
            index: event.model_index,
            status: 'training',
          };
          return {
            ...prev,
            total: event.total_models || prev.total,
            liveModels: exists
              ? prev.liveModels.map(m => m.name === event.model_name ? { ...m, status: 'training' } : m)
              : [...prev.liveModels, newModel],
          };
        });
        break;

      case 'model_done':
        setTraining(prev => ({
          ...prev,
          completed: event.completed || prev.completed + 1,
          total: event.total_models || prev.total,
          liveModels: prev.liveModels.map(m =>
            m.name === event.model_name
              ? { ...m, status: 'done', metrics: event.metrics, feature_importance: event.feature_importance, duration: event.training_duration_seconds }
              : m
          ),
        }));
        break;

      case 'model_error':
        setTraining(prev => ({
          ...prev,
          liveModels: prev.liveModels.map(m =>
            m.name === event.model_name
              ? { ...m, status: 'error', error: event.error }
              : m
          ),
        }));
        break;

      case 'training_complete':
        cleanup();
        setTraining(prev => ({
          ...prev,
          phase: 'done',
          bestModel: event.best_model,
          bestMetrics: event.best_metrics,
        }));
        toast.success(`✅ AutoML complete! Champion: ${event.best_model}`);
        // Re-fetch the leaderboard to load persisted models from DB
        setTimeout(fetchData, 1500);
        break;

      case 'training_error':
        cleanup();
        setTraining(prev => ({ ...prev, phase: 'error' }));
        toast.error(`Training failed: ${event.error}`);
        break;

      default:
        break; // heartbeat etc.
    }
  };

  // ─── Fallback Polling ─────────────────────────────────────────────────────
  const startPolling = (startTs: number) => {
    const poll = setInterval(async () => {
      try {
        const lbRes = await mlApi.leaderboard(Number(id));
        const newModels: MLModelItem[] = lbRes.data || [];
        const newlyTrained = newModels.find((m: MLModelItem) => {
          if (m.target_column !== targetCol) return false;
          return true;
        });
        if (newlyTrained) {
          clearInterval(poll);
          cleanup();
          setModels(newModels);
          setTraining(prev => ({ ...prev, phase: 'done', bestModel: newlyTrained.name }));
          toast.success(`✅ AutoML complete! Champion: ${newlyTrained.name}`);
        }
      } catch { /* ignore */ }
    }, 3000);

    // Hard timeout after 5 minutes
    setTimeout(() => {
      clearInterval(poll);
      cleanup();
      fetchData();
      setTraining(prev => ({ ...prev, phase: 'idle' }));
    }, 300000);
  };

  // ─── Derived State ────────────────────────────────────────────────────────
  const bestModel = models.find(m => m.is_best) || models[0];
  const isRunning = training.phase === 'running';
  const progress = training.total > 0 ? Math.round((training.completed / training.total) * 100) : 0;

  // ─── Render ───────────────────────────────────────────────────────────────
  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>

      {/* ── Header ── */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#38BDF8', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <Bot size={14} /> AutoML Engine
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              AutoML Leaderboard &amp; Live Training
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Real-time model training with live per-algorithm progress streaming.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
            {datasets.length > 0 && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <select
                  className="input"
                  value={selectedDatasetId || ''}
                  onChange={e => handleDatasetChange(Number(e.target.value))}
                  style={{ width: 180 }}
                  disabled={isRunning}
                >
                  {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
                <select
                  className="input"
                  value={targetCol}
                  onChange={e => setTargetCol(e.target.value)}
                  style={{ width: 160 }}
                  disabled={isRunning}
                >
                  <option value="">Select Target...</option>
                  {availableCols.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            )}

            <button
              className="btn btn-primary btn-lg"
              onClick={handleRunAutoML}
              disabled={isRunning}
              style={{ minWidth: 200 }}
            >
              {isRunning
                ? <><Loader2 size={18} className="animate-spin" /> Training... ({training.elapsed}s)</>
                : <><Play size={18} /> Run AutoML Pipeline</>
              }
            </button>
          </div>
        </div>
      </motion.div>

      {/* ── Live Training Panel ── */}
      <AnimatePresence>
        {isRunning && (
          <motion.div
            key="live-panel"
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            style={{ marginBottom: 32 }}
          >
            {/* Header bar */}
            <div style={{
              background: 'linear-gradient(135deg, rgba(79,70,229,0.15) 0%, rgba(56,189,248,0.1) 100%)',
              border: '1px solid rgba(79,70,229,0.35)',
              borderRadius: '16px 16px 0 0',
              padding: '18px 24px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: 12,
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div style={{
                  width: 40, height: 40, borderRadius: 12,
                  background: 'var(--gradient-primary)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  boxShadow: '0 0 20px rgba(79,70,229,0.4)',
                }}>
                  <Cpu size={20} color="white" className="animate-pulse" />
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: '#38BDF8', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                    Live Training — {training.taskType || 'Auto'} Task
                  </div>
                  <div style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>
                    Target: <code style={{ color: '#A78BFA' }}>{training.targetColumn || targetCol}</code>
                    &nbsp;·&nbsp; {training.completed}/{training.total} models complete
                    &nbsp;·&nbsp; {training.elapsed}s elapsed
                  </div>
                </div>
              </div>

              {/* Overall progress */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 180 }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--color-text-muted)', marginBottom: 4 }}>
                    <span>Progress</span><span>{progress}%</span>
                  </div>
                  <div style={{ background: 'rgba(255,255,255,0.1)', borderRadius: 8, height: 8, overflow: 'hidden' }}>
                    <motion.div
                      style={{ height: '100%', borderRadius: 8, background: 'linear-gradient(90deg, #4F46E5, #38BDF8)' }}
                      animate={{ width: `${progress}%` }}
                      transition={{ duration: 0.5 }}
                    />
                  </div>
                </div>
                <div style={{ fontSize: '1.3rem', fontWeight: 900, color: '#38BDF8', minWidth: 48, textAlign: 'right' }}>
                  {progress}%
                </div>
              </div>
            </div>

            {/* Per-model cards */}
            <div style={{
              background: 'rgba(15,20,40,0.6)',
              border: '1px solid rgba(79,70,229,0.2)',
              borderTop: 'none',
              borderRadius: '0 0 16px 16px',
              padding: '20px 24px',
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
              gap: 16,
            }}>
              {training.liveModels.length === 0 && (
                <div style={{ gridColumn: '1/-1', textAlign: 'center', padding: '30px 0', color: 'var(--color-text-muted)', fontSize: '0.88rem' }}>
                  <Loader2 size={24} className="animate-spin" style={{ margin: '0 auto 8px', display: 'block' }} />
                  Initialising training pipeline…
                </div>
              )}
              {training.liveModels.map((m) => (
                <ModelCard key={m.name} model={m} taskType={training.taskType} />
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Champion Banner ── */}
      {bestModel && !isRunning ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          className="glass-panel"
          style={{
            padding: 32, marginBottom: 32,
            background: 'linear-gradient(135deg, rgba(16,185,129,0.12) 0%, rgba(56,189,248,0.06) 100%)',
            border: '1px solid rgba(16,185,129,0.3)',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 20,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 20, flex: 1, minWidth: 280 }}>
            <div style={{
              width: 64, height: 64, borderRadius: 20,
              background: 'var(--gradient-success)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 30px rgba(16,185,129,0.4)', flexShrink: 0,
            }}>
              <Trophy size={32} color="white" />
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: '0.72rem', fontWeight: 800, color: '#10B981', textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 4 }}>
                CROWNED CHAMPION MODEL
              </div>
              <h2 style={{ fontSize: '1.8rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 4 }}>
                {ALGO_ICONS[bestModel.name] || '🏆'} {bestModel.name || bestModel.algorithm}
              </h2>
              <div style={{ fontSize: '0.84rem', color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                Targeting '<code style={{ color: '#10B981' }}>{bestModel.target_column}</code>' ({bestModel.task_type}).{' '}
                {bestModel.ai_explanation || 'Selected as champion model.'}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', gap: 16, flexShrink: 0, flexWrap: 'wrap' }}>
            {bestModel.metrics?.r2 !== undefined ? (
              <MetricBadge label="R² SCORE" value={bestModel.metrics.r2 >= 0 ? `${(bestModel.metrics.r2 * 100).toFixed(1)}%` : bestModel.metrics.r2.toFixed(3)} color="#10B981" />
            ) : (
              <MetricBadge label="ACCURACY" value={`${((bestModel.metrics?.accuracy || 0) * 100).toFixed(1)}%`} color="#10B981" />
            )}
            <MetricBadge label="CV MEAN" value={(bestModel.metrics?.cv_mean || 0).toFixed(3)} color="#38BDF8" />
            {bestModel.metrics?.mae !== undefined && (
              <MetricBadge label="MAE" value={bestModel.metrics.mae.toFixed(3)} color="#F59E0B" />
            )}
            {bestModel.metrics?.f1 !== undefined && (
              <MetricBadge label="F1 SCORE" value={`${(bestModel.metrics.f1 * 100).toFixed(1)}%`} color="#A78BFA" />
            )}
          </div>
        </motion.div>
      ) : !isRunning && (
        <div className="glass-card" style={{ padding: 40, textAlign: 'center', marginBottom: 32 }}>
          <Bot size={40} style={{ margin: '0 auto 12px', color: 'var(--color-text-muted)' }} />
          <h3 style={{ fontSize: '1.1rem', color: 'var(--color-text-primary)', fontWeight: 800 }}>No Models Trained Yet</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--color-text-secondary)', marginBottom: 16 }}>
            Select your target column and click <strong>Run AutoML Pipeline</strong> to train models on your uploaded dataset.
          </p>
        </div>
      )}

      {/* ── Leaderboard Table ── */}
      {models.length > 0 && !isRunning && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card"
          style={{ padding: 24, marginBottom: 36 }}
        >
          <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Award size={18} color="#F59E0B" /> Algorithm Benchmark Leaderboard ({models.length} Models)
          </h3>

          <div style={{ overflowX: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Algorithm</th>
                  <th>Task Type</th>
                  <th>Primary Score</th>
                  <th>F1 / MAE</th>
                  <th>Precision / RMSE</th>
                  <th>Duration</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {models.map((m, idx) => {
                  const met = m.metrics || {};
                  const reg = m.task_type === 'regression';
                  const mainScore = reg ? (met.r2 !== undefined ? `R²: ${met.r2.toFixed(4)}` : 'N/A') : `Acc: ${((met.accuracy || 0) * 100).toFixed(1)}%`;
                  const secondScore = reg ? `MAE: ${met.mae?.toFixed(4) || 'N/A'}` : `F1: ${met.f1?.toFixed(4) || 'N/A'}`;
                  const thirdScore = reg ? `RMSE: ${met.rmse?.toFixed(4) || 'N/A'}` : `Prec: ${met.precision?.toFixed(4) || 'N/A'}`;

                  return (
                    <tr key={m.id || idx} style={{ background: m.is_best ? 'rgba(16,185,129,0.06)' : 'transparent' }}>
                      <td style={{ fontWeight: 800, color: m.is_best ? '#10B981' : 'var(--color-text-primary)' }}>
                        {idx === 0 ? '🏆' : idx === 1 ? '🥈' : idx === 2 ? '🥉' : `#${idx + 1}`}
                      </td>
                      <td style={{ fontWeight: 800, color: 'var(--color-text-primary)' }}>
                        {ALGO_ICONS[m.name] || '🤖'} {m.name || m.algorithm}
                      </td>
                      <td>{m.task_type}</td>
                      <td style={{ fontWeight: 700, color: '#10B981' }}>{mainScore}</td>
                      <td>{secondScore}</td>
                      <td>{thirdScore}</td>
                      <td style={{ color: 'var(--color-text-muted)', fontSize: '0.82rem' }}>
                        {m.training_duration_seconds ? `${m.training_duration_seconds.toFixed(1)}s` : '—'}
                      </td>
                      <td>
                        {m.is_best
                          ? <span className="badge badge-success">Champion 🏆</span>
                          : <span className="badge badge-muted">Runner-up</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}

      {/* ── SHAP Feature Importance ── */}
      {bestModel?.feature_importance && Object.keys(bestModel.feature_importance).length > 0 && !isRunning && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card"
          style={{ padding: 28 }}
        >
          <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <BarChart3 size={18} color="#4F46E5" /> SHAP Feature Importance — {bestModel.name}
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {Object.entries(bestModel.feature_importance).slice(0, 8).map(([feat, imp]) => {
              const maxVal = Math.max(...Object.values(bestModel.feature_importance!));
              const pct = maxVal > 0 ? (imp / maxVal) * 100 : 0;
              return (
                <div key={feat}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', fontWeight: 700, marginBottom: 6 }}>
                    <span style={{ color: 'var(--color-text-primary)' }}><code style={{ color: 'var(--color-primary)' }}>{feat}</code></span>
                    <span style={{ color: 'var(--color-primary)' }}>{imp.toFixed(4)} Impact</span>
                  </div>
                  <div className="progress-bar">
                    <motion.div
                      className="progress-bar-fill"
                      initial={{ width: 0 }}
                      animate={{ width: `${Math.min(100, pct)}%` }}
                      transition={{ duration: 0.8, delay: 0.1 }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </motion.div>
      )}
    </div>
  );
}

// ─── Sub-components ────────────────────────────────────────────────────────────
function ModelCard({ model, taskType }: { model: LiveModel; taskType?: string }) {
  const gradClass = ALGO_COLORS[model.name] || 'from-slate-500 to-slate-600';
  const icon = ALGO_ICONS[model.name] || '🤖';
  const reg = taskType === 'regression';
  const [expanded, setExpanded] = useState(false);

  const statusColor = {
    pending: '#64748B',
    training: '#38BDF8',
    done: '#10B981',
    error: '#EF4444',
  }[model.status];

  const statusLabel = {
    pending: 'Queued',
    training: 'Training…',
    done: 'Complete',
    error: 'Failed',
  }[model.status];

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      style={{
        background: 'rgba(255,255,255,0.04)',
        border: `1px solid ${model.status === 'done' ? 'rgba(16,185,129,0.35)' : model.status === 'error' ? 'rgba(239,68,68,0.35)' : 'rgba(255,255,255,0.1)'}`,
        borderRadius: 14,
        padding: 18,
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Shimmering training pulse */}
      {model.status === 'training' && (
        <motion.div
          style={{
            position: 'absolute', inset: 0, pointerEvents: 'none',
            background: 'linear-gradient(90deg, transparent 0%, rgba(56,189,248,0.06) 50%, transparent 100%)',
          }}
          animate={{ x: ['-100%', '200%'] }}
          transition={{ repeat: Infinity, duration: 1.6, ease: 'linear' }}
        />
      )}

      {/* Model header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
        <div style={{
          width: 38, height: 38, borderRadius: 10, flexShrink: 0,
          background: `linear-gradient(135deg, var(--tw-gradient-stops))`,
          backgroundImage: `linear-gradient(135deg, ${gradClass.includes('emerald') ? '#10B981, #0D9488' : gradClass.includes('yellow') ? '#EAB308, #D97706' : gradClass.includes('blue') ? '#3B82F6, #4338CA' : gradClass.includes('purple') ? '#A855F7, #7C3AED' : gradClass.includes('pink') ? '#EC4899, #E11D48' : '#06B6D4, #0284C7'})`,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: '1.1rem',
        }}>
          {icon}
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontWeight: 800, fontSize: '0.9rem', color: 'var(--color-text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {model.name}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 2 }}>
            {model.status === 'training' && <Loader2 size={11} className="animate-spin" style={{ color: statusColor }} />}
            {model.status === 'done' && <CheckCircle2 size={11} style={{ color: statusColor }} />}
            {model.status === 'error' && <XCircle size={11} style={{ color: statusColor }} />}
            {model.status === 'pending' && <Clock size={11} style={{ color: statusColor }} />}
            <span style={{ fontSize: '0.72rem', fontWeight: 700, color: statusColor, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              {statusLabel}
            </span>
            {model.duration && (
              <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)', marginLeft: 4 }}>· {model.duration}s</span>
            )}
          </div>
        </div>
      </div>

      {/* Metrics on completion */}
      {model.status === 'done' && model.metrics && (
        <>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
            {reg ? (
              <>
                {model.metrics.r2 !== undefined && (
                  <MiniMetric label="R²" value={`${(model.metrics.r2 * 100).toFixed(1)}%`} good={model.metrics.r2 > 0} />
                )}
                {model.metrics.mae !== undefined && <MiniMetric label="MAE" value={model.metrics.mae.toFixed(3)} good />}
                {model.metrics.rmse !== undefined && <MiniMetric label="RMSE" value={model.metrics.rmse.toFixed(3)} good />}
              </>
            ) : (
              <>
                {model.metrics.accuracy !== undefined && (
                  <MiniMetric label="Acc" value={`${(model.metrics.accuracy * 100).toFixed(1)}%`} good={model.metrics.accuracy > 0.5} />
                )}
                {model.metrics.f1 !== undefined && (
                  <MiniMetric label="F1" value={`${(model.metrics.f1 * 100).toFixed(1)}%`} good={model.metrics.f1 > 0.5} />
                )}
              </>
            )}
          </div>

          {/* Toggle feature importance */}
          {model.feature_importance && Object.keys(model.feature_importance).length > 0 && (
            <>
              <button
                onClick={() => setExpanded(e => !e)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4, color: 'var(--color-text-muted)', fontSize: '0.75rem', padding: 0, marginBottom: expanded ? 10 : 0 }}
              >
                {expanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                {expanded ? 'Hide' : 'Show'} top features
              </button>
              <AnimatePresence>
                {expanded && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }}>
                    {Object.entries(model.feature_importance).slice(0, 5).map(([feat, imp]) => {
                      const max = Math.max(...Object.values(model.feature_importance!));
                      const pct = max > 0 ? (imp / max) * 100 : 0;
                      return (
                        <div key={feat} style={{ marginBottom: 6 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--color-text-muted)', marginBottom: 2 }}>
                            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '70%' }}>{feat}</span>
                            <span>{imp.toFixed(3)}</span>
                          </div>
                          <div style={{ background: 'rgba(255,255,255,0.08)', borderRadius: 4, height: 4 }}>
                            <motion.div
                              initial={{ width: 0 }}
                              animate={{ width: `${pct}%` }}
                              transition={{ duration: 0.5 }}
                              style={{ height: '100%', borderRadius: 4, background: 'linear-gradient(90deg, #4F46E5, #38BDF8)' }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </motion.div>
                )}
              </AnimatePresence>
            </>
          )}
        </>
      )}

      {/* Error message */}
      {model.status === 'error' && (
        <div style={{ fontSize: '0.75rem', color: '#EF4444', background: 'rgba(239,68,68,0.1)', padding: '6px 10px', borderRadius: 8, marginTop: 4 }}>
          {model.error || 'Training failed'}
        </div>
      )}
    </motion.div>
  );
}

function MiniMetric({ label, value, good }: { label: string; value: string; good: boolean }) {
  return (
    <div style={{
      background: good ? 'rgba(16,185,129,0.12)' : 'rgba(245,158,11,0.12)',
      border: `1px solid ${good ? 'rgba(16,185,129,0.3)' : 'rgba(245,158,11,0.3)'}`,
      borderRadius: 8,
      padding: '3px 8px',
      fontSize: '0.72rem',
      fontWeight: 700,
      color: good ? '#10B981' : '#F59E0B',
    }}>
      {label}: {value}
    </div>
  );
}

function MetricBadge({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div style={{
      background: 'var(--color-surface-2)',
      padding: '12px 20px',
      borderRadius: 12,
      border: '1px solid var(--color-border)',
      textAlign: 'center',
      minWidth: 110,
    }}>
      <div style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>{label}</div>
      <div style={{ fontSize: '1.4rem', fontWeight: 900, color }}>{value}</div>
    </div>
  );
}
