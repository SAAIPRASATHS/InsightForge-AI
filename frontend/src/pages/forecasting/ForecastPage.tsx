import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import Plot from '../../components/common/SafePlot';
import { forecastApi, datasetsApi } from '../../api/client';
import {
  TrendingUp, Sparkles, Sliders, Calendar, Play, Loader2,
  CheckCircle2, Info, ArrowUpRight, Activity, AlertCircle
} from 'lucide-react';
import toast from 'react-hot-toast';

export default function ForecastPage() {
  const { id } = useParams<{ id: string }>();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [dateCols, setDateCols] = useState<string[]>([]);
  const [targetCols, setTargetCols] = useState<string[]>([]);
  const [selectedDateCol, setSelectedDateCol] = useState<string>('');
  const [selectedTargetCol, setSelectedTargetCol] = useState<string>('');
  const [periods, setPeriods] = useState(30);
  const [algorithm, setAlgorithm] = useState('prophet');
  const [running, setRunning] = useState(false);
  const [forecasts, setForecasts] = useState<any[]>([]);
  const [activeForecast, setActiveForecast] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      const fcRes = await forecastApi.list(Number(id));
      setForecasts(fcRes.data);
      if (fcRes.data && fcRes.data.length > 0) {
        setActiveForecast(fcRes.data[0]);
      }

      const dsRes = await datasetsApi.list(Number(id));
      setDatasets(dsRes.data);
      if (dsRes.data && dsRes.data.length > 0) {
        const dsId = dsRes.data[0].id;
        setSelectedDatasetId(dsId);
        await detectCols(dsId);
      }
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const detectCols = async (dsId: number) => {
    try {
      const res = await forecastApi.detect(dsId);
      setDateCols(res.data.date_columns || []);
      setTargetCols(res.data.numeric_targets || []);
      if (res.data.date_columns?.length > 0) setSelectedDateCol(res.data.date_columns[0]);
      if (res.data.numeric_targets?.length > 0) setSelectedTargetCol(res.data.numeric_targets[res.data.numeric_targets.length - 1]);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchData();
  }, [id]);

  const handleDatasetChange = async (dsId: number) => {
    setSelectedDatasetId(dsId);
    await detectCols(dsId);
  };

  const handleRunForecast = async () => {
    if (!selectedDatasetId || !selectedDateCol || !selectedTargetCol) {
      toast.error('Please select a dataset with date and target columns');
      return;
    }

    setRunning(true);
    const startTime = new Date();

    try {
      await forecastApi.run({
        dataset_id: selectedDatasetId,
        target_column: selectedTargetCol,
        date_column: selectedDateCol,
        periods: periods,
        algorithm: algorithm,
      });
      toast.success(`Forecast calculation initiated (${algorithm})! Computing prediction...`);

      const pollInterval = setInterval(async () => {
        try {
          const updated = await forecastApi.list(Number(id));
          const listData = updated.data || [];
          const newlyCreated = listData.find((f: any) => {
            if (f.target_column !== selectedTargetCol) return false;
            if (!f.created_at) return true;
            return new Date(f.created_at) >= startTime;
          });

          if (newlyCreated) {
            clearInterval(pollInterval);
            setForecasts(listData);
            setActiveForecast(newlyCreated);
            setRunning(false);
            toast.success(`✅ Real-time forecast complete for '${selectedTargetCol}'!`);
          }
        } catch (e) {
          console.error(e);
        }
      }, 2000);

      setTimeout(async () => {
        clearInterval(pollInterval);
        const updated = await forecastApi.list(Number(id));
        setForecasts(updated.data);
        if (updated.data.length > 0) setActiveForecast(updated.data[0]);
        setRunning(false);
      }, 30000);
    } catch (err: any) {
      setRunning(false);
      toast.error(err.response?.data?.detail || 'Forecast execution failed');
    }
  };

  const forecastData = activeForecast?.forecast_data || {};
  // Only plot real computed values — never fabricate placeholder data.
  const histDates = forecastData.historical_dates || [];
  const histVals = forecastData.historical_values || [];
  const futureDates = forecastData.dates || [];
  const futureVals = forecastData.values || [];
  const upperBands = forecastData.upper || [];
  const lowerBands = forecastData.lower || [];
  const hasForecastData = histVals.length > 0 || futureVals.length > 0;

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#38BDF8', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>
              <TrendingUp size={14} /> Time-Series Predictive Engine
            </div>
            <h1 className="heading-1" style={{ marginBottom: 4, color: 'var(--color-text-primary)' }}>
              Prophet & ARIMA Predictive Forecast
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem' }}>
              Interactive predictions with statistical confidence bounds and AI-generated narrative explanations.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 12 }}>
            <button className="btn btn-primary btn-lg" onClick={handleRunForecast} disabled={running}>
              {running ? <Loader2 size={18} className="animate-spin" /> : <Play size={18} />}
              {running ? 'Executing Forecast...' : 'Run Prediction Engine'}
            </button>
          </div>
        </div>
      </motion.div>

      {/* Main Grid: Parameters Sidebar & Chart */}
      <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 24, marginBottom: 32 }}>
        
        {/* Parameters Controls Panel */}
        <div className="glass-card" style={{ padding: 24 }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Sliders size={16} color="var(--color-primary)" /> Forecast Parameters
          </h3>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            {datasets.length > 0 && (
              <div>
                <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  Dataset
                </label>
                <select className="input" value={selectedDatasetId || ''} onChange={e => handleDatasetChange(Number(e.target.value))}>
                  {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
            )}

            <div>
              <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                Date Column
              </label>
              <select className="input" value={selectedDateCol} onChange={e => setSelectedDateCol(e.target.value)}>
                {dateCols.length === 0 && <option value="">No date cols detected</option>}
                {dateCols.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                Target Metric Column
              </label>
              <select className="input" value={selectedTargetCol} onChange={e => setSelectedTargetCol(e.target.value)}>
                {targetCols.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                Model Algorithm
              </label>
              <select className="input" value={algorithm} onChange={e => setAlgorithm(e.target.value)}>
                <option value="prophet">Meta Prophet (Recommended)</option>
                <option value="arima">Auto-ARIMA (Seasonal)</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', marginBottom: 6, fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                Forecast Horizon ({periods} days)
              </label>
              <input
                type="range" min="7" max="90" value={periods}
                onChange={e => setPeriods(Number(e.target.value))}
                style={{ width: '100%', accentColor: 'var(--color-primary)' }}
              />
            </div>

            {activeForecast && (
              <div style={{ background: 'var(--color-surface-2)', padding: 14, borderRadius: 10, border: '1px solid var(--color-border)', fontSize: '0.75rem' }}>
                <div style={{ color: 'var(--color-text-muted)', marginBottom: 4 }}>MODEL METRICS</div>
                {activeForecast.mape !== null && <div>MAPE Error: <strong style={{ color: '#10B981' }}>{activeForecast.mape?.toFixed(2)}%</strong></div>}
                {activeForecast.mae !== null && <div>MAE: <strong style={{ color: '#38BDF8' }}>{activeForecast.mae?.toFixed(4)}</strong></div>}
                {activeForecast.rmse !== null && <div>RMSE: <strong style={{ color: '#F59E0B' }}>{activeForecast.rmse?.toFixed(4)}</strong></div>}
              </div>
            )}
          </div>
        </div>

        {/* Large Interactive Plotly Chart Container */}
        <div className="glass-card" style={{ padding: 24, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>
              {activeForecast ? `${activeForecast.target_column} Projection (${activeForecast.algorithm})` : 'Time-Series Forecast Diagram'}
            </h3>
            {activeForecast?.mape !== null && activeForecast?.mape !== undefined && (
              <span className="badge badge-success">MAPE: {activeForecast.mape.toFixed(1)}% Optimal</span>
            )}
          </div>

          {/* Plotly Chart View — ALWAYS RENDERED */}
          <div style={{ height: 380, width: '100%' }}>
            <Plot
              data={[
                {
                  x: histDates,
                  y: histVals,
                  type: 'scatter',
                  mode: 'lines+markers',
                  name: 'Historical Data',
                  line: { color: '#38BDF8', width: 2.5 },
                },
                {
                  x: futureDates,
                  y: upperBands,
                  type: 'scatter',
                  mode: 'lines',
                  line: { color: 'transparent' },
                  showlegend: false,
                },
                {
                  x: futureDates,
                  y: lowerBands,
                  type: 'scatter',
                  mode: 'lines',
                  fill: 'tonexty',
                  fillcolor: 'rgba(79,70,229,0.15)',
                  line: { color: 'transparent' },
                  name: 'Confidence Bounds',
                },
                {
                  x: futureDates,
                  y: futureVals,
                  type: 'scatter',
                  mode: 'lines+markers',
                  name: 'Predicted Forecast',
                  line: { color: '#4F46E5', width: 3, dash: 'dash' },
                },
              ]}
              layout={{
                autosize: true,
                margin: { t: 10, b: 36, l: 50, r: 10 },
                paper_bgcolor: 'transparent',
                plot_bgcolor: 'transparent',
                font: { color: '#374151', family: 'Inter', size: 13 },
                xaxis: { showgrid: false, zeroline: false },
                yaxis: { gridcolor: 'rgba(229,231,235,1)', zeroline: false },
                legend: { orientation: 'h', y: -0.15, x: 0.5, xanchor: 'center' },
              }}
              useResizeHandler
              style={{ width: '100%', height: '100%' }}
              config={{ displayModeBar: false }}
            />
          </div>
        </div>
      </div>

      {/* AI Explanation Card Below Chart */}
      {activeForecast?.ai_interpretation && (
        <div className="glass-panel" style={{ padding: 24, borderLeft: '4px solid var(--color-primary)' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Sparkles size={18} color="var(--color-primary)" /> AI Forecast Explanation & Business Context
          </h3>
          <p style={{ fontSize: '0.88rem', color: 'var(--color-text-secondary)', lineHeight: 1.7 }}>
            {activeForecast.ai_interpretation}
          </p>
        </div>
      )}
    </div>
  );
}
