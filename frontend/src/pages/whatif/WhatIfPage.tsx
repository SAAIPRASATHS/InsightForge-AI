import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { whatIfApi, mlApi, datasetsApi } from '../../api/client';
import { Sliders, Sparkles, TrendingUp, RefreshCw, Play, Loader2, AlertCircle } from 'lucide-react';
import toast from 'react-hot-toast';

export default function WhatIfPage() {
  const { id } = useParams<{ id: string }>();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [models, setModels] = useState<any[]>([]);
  const [selectedModelId, setSelectedModelId] = useState<number | null>(null);
  const [featureColumns, setFeatureColumns] = useState<string[]>([]);
  
  // Scenarios state
  const [changes, setChanges] = useState<Record<string, number>>({});
  const [simulating, setSimulating] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const extractFeaturesForModel = (m: any, datasetList: any[]) => {
    let cols: string[] = m.feature_columns || [];
    if (!cols || cols.length === 0) {
      if (m.feature_importance && Object.keys(m.feature_importance).length > 0) {
        cols = Object.keys(m.feature_importance);
      } else if (datasetList && datasetList.length > 0) {
        const ds = datasetList[0];
        if (ds.column_info) {
          cols = Object.keys(ds.column_info).filter(c => c !== m.target_column);
        }
      }
    }
    return cols;
  };

  const applyModelFeatures = (m: any, datasetList: any[]) => {
    const cols = extractFeaturesForModel(m, datasetList);
    setFeatureColumns(cols);
    const initChanges: Record<string, number> = {};
    cols.slice(0, 6).forEach((col: string) => {
      initChanges[col] = 1.0;
    });
    setChanges(initChanges);
  };

  const fetchData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      const dsRes = await datasetsApi.list(Number(id));
      const loadedDatasets = dsRes.data || [];
      setDatasets(loadedDatasets);

      const mlRes = await mlApi.leaderboard(Number(id));
      setModels(mlRes.data || []);

      if (mlRes.data && mlRes.data.length > 0) {
        const best = mlRes.data.find((m: any) => m.is_best) || mlRes.data[0];
        setSelectedModelId(best.id);
        applyModelFeatures(best, loadedDatasets);
      }

      if (loadedDatasets.length > 0) {
        setSelectedDatasetId(loadedDatasets[0].id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [id]);

  const handleModelChange = (modelId: number) => {
    setSelectedModelId(modelId);
    const m = models.find(mod => mod.id === modelId);
    if (m) {
      applyModelFeatures(m, datasets);
      setResult(null);
    }
  };

  const handleReset = () => {
    const initChanges: Record<string, number> = {};
    Object.keys(changes).forEach(col => {
      initChanges[col] = 1.0;
    });
    setChanges(initChanges);
    setResult(null);
  };

  const handleSliderChange = (col: string, val: number) => {
    setChanges(prev => ({ ...prev, [col]: val }));
  };

  const handleSimulate = async () => {
    if (!selectedDatasetId || !selectedModelId) {
      toast.error('Train an AutoML model first to run simulations');
      return;
    }

    setSimulating(true);
    try {
      const res = await whatIfApi.simulate({
        dataset_id: selectedDatasetId,
        model_id: selectedModelId,
        changes: changes,
      });
      setResult(res.data);
      toast.success('What-If Scenario simulation calculated!');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Simulation failed');
    } finally {
      setSimulating(false);
    }
  };

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 400, gap: 12, color: 'var(--color-primary)' }}>
        <Loader2 size={24} className="animate-spin" />
        <span style={{ fontSize: '0.95rem', fontWeight: 600 }}>Loading What-If Simulation Engine...</span>
      </div>
    );
  }

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#4F46E5', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <Sliders size={14} /> Predictive Decision Support
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              What-If Scenario Simulator
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Adjust strategic feature levers to simulate predicted outcome impact using real trained ML models.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <button className="btn btn-secondary" onClick={handleReset} disabled={simulating || !selectedModelId}>
              <RefreshCw size={16} /> Reset Sliders
            </button>
            <button className="btn btn-primary btn-lg" onClick={handleSimulate} disabled={simulating || !selectedModelId}>
              {simulating ? <Loader2 size={18} className="animate-spin" /> : <Play size={18} />}
              {simulating ? 'Simulating...' : 'Run Simulation'}
            </button>
          </div>
        </div>
      </motion.div>

      {/* Model & Dataset Selectors */}
      {models.length > 0 && (
        <div className="glass-card" style={{ padding: '16px 24px', marginBottom: 24, display: 'flex', alignItems: 'center', gap: 24, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--color-text-secondary)' }}>Target Model:</span>
            <select
              value={selectedModelId || ''}
              onChange={(e) => handleModelChange(Number(e.target.value))}
              style={{
                padding: '8px 14px',
                borderRadius: '8px',
                border: '1px solid var(--color-border)',
                background: 'var(--color-surface)',
                color: 'var(--color-text-primary)',
                fontWeight: 600,
                fontSize: '0.88rem',
              }}
            >
              {models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.algorithm}) {m.is_best ? '⭐ Best' : ''} — Target: {m.target_column}
                </option>
              ))}
            </select>
          </div>

          {datasets.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--color-text-secondary)' }}>Dataset Baseline:</span>
              <select
                value={selectedDatasetId || ''}
                onChange={(e) => setSelectedDatasetId(Number(e.target.value))}
                style={{
                  padding: '8px 14px',
                  borderRadius: '8px',
                  border: '1px solid var(--color-border)',
                  background: 'var(--color-surface)',
                  color: 'var(--color-text-primary)',
                  fontWeight: 600,
                  fontSize: '0.88rem',
                }}
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.row_count || 0} rows)
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      )}

      {/* Main Grid: Sliders & Outcome Cards */}
      {selectedModelId ? (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
          
          {/* Left Sliders Controls */}
          <div className="glass-card" style={{ padding: 28 }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 24, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Sliders size={18} color="var(--color-primary)" /> Strategic Variable Sliders (Multiplier factor)
            </h3>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
              {Object.keys(changes).length > 0 ? (
                Object.keys(changes).map((col) => {
                  const val = changes[col];
                  const pctChange = Math.round((val - 1.0) * 100);
                  return (
                    <div key={col}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', fontWeight: 700, marginBottom: 8 }}>
                        <span style={{ color: 'var(--color-text-primary)' }}><code style={{ color: 'var(--color-primary)' }}>{col}</code></span>
                        <span style={{ color: pctChange >= 0 ? '#10B981' : '#EF4444' }}>
                          {pctChange >= 0 ? `+${pctChange}%` : `${pctChange}%`} ({val.toFixed(2)}x)
                        </span>
                      </div>
                      <input 
                        type="range" 
                        min="0.5" 
                        max="2.0" 
                        step="0.05"
                        value={val} 
                        onChange={e => handleSliderChange(col, Number(e.target.value))} 
                        style={{ width: '100%', accentColor: 'var(--color-primary)' }} 
                      />
                    </div>
                  );
                })
              ) : (
                <div style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem', padding: '20px 0' }}>
                  No feature sliders available for this model.
                </div>
              )}
            </div>
          </div>

          {/* Right Simulation Outcome Comparison */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {result ? (
              <>
                <div className="glass-panel" style={{ padding: 28, background: 'linear-gradient(135deg, rgba(79,70,229,0.12) 0%, rgba(224,231,255,1) 100%)' }}>
                  <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--color-primary)', textTransform: 'uppercase', marginBottom: 6 }}>
                    SIMULATED PREDICTION OUTCOME
                  </div>
                  <div style={{ fontSize: '2.5rem', fontWeight: 900, color: 'var(--color-text-primary)', marginBottom: 4 }}>
                    {result.new_prediction.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                  </div>
                  <div style={{ fontSize: '0.9rem', color: result.delta_pct >= 0 ? '#10B981' : '#EF4444', fontWeight: 800 }}>
                    {result.delta_pct >= 0 ? `+${result.delta_pct}%` : `${result.delta_pct}%`} Impact vs Baseline ({result.original_prediction.toFixed(2)})
                  </div>
                </div>

                <div className="glass-card" style={{ padding: 24, flex: 1 }}>
                  <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Sparkles size={16} color="var(--color-primary)" /> AI Scenario Diagnosis
                  </h3>
                  <p style={{ fontSize: '0.88rem', color: 'var(--color-text-secondary)', lineHeight: 1.7 }}>
                    {result.ai_interpretation}
                  </p>
                </div>
              </>
            ) : (
              <div className="glass-card" style={{ padding: 40, textAlign: 'center', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
                <TrendingUp size={40} style={{ color: 'var(--color-text-muted)', marginBottom: 12 }} />
                <h3 style={{ fontSize: '1.1rem', color: 'var(--color-text-primary)', fontWeight: 800, marginBottom: 6 }}>Ready for Simulation</h3>
                <p style={{ fontSize: '0.86rem', color: 'var(--color-text-secondary)' }}>
                  Adjust the sliders on the left and click <strong>Run Simulation</strong> to compute the target prediction.
                </p>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="glass-card" style={{ padding: 50, textAlign: 'center' }}>
          <AlertCircle size={40} style={{ color: 'var(--color-text-muted)', margin: '0 auto 12px' }} />
          <h3 style={{ fontSize: '1.1rem', color: 'var(--color-text-primary)', fontWeight: 800, marginBottom: 8 }}>No Trained Model Available</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--color-text-secondary)' }}>
            Please train an AutoML model in the <strong>AutoML Engine</strong> tab first to enable What-If scenario simulations.
          </p>
        </div>
      )}
    </div>
  );
}
