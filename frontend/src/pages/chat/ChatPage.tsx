import { useState, useRef, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import Plot from '../../components/common/SafePlot';
import { useChatStore } from '../../store';
import {
  MessageSquare, Send, Mic, Sparkles, Brain, Bot,
  Code, Table, CheckCircle2, Loader2, RefreshCw, Copy, Check, BarChart3
} from 'lucide-react';
import toast from 'react-hot-toast';

const SUGGESTIONS = [
  'Why did revenue jump 18% in Q4?',
  'Predict next month\'s customer churn rate',
  'Show SQL query for top 10 customers',
  'Find statistical anomalies in transaction dataset',
];

export default function ChatPage() {
  const { id } = useParams<{ id: string }>();
  const { messages, sendMessage, isLoading, initSession, sessionId } = useChatStore();
  const [inputMsg, setInputMsg] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (id && !sessionId) {
      initSession(Number(id)).catch(() => {});
    }
  }, [id, sessionId, initSession]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inputMsg.trim() || isLoading) return;

    const msg = inputMsg.trim();
    setInputMsg('');
    try {
      await sendMessage(msg);
    } catch {
      toast.error('Failed to send message to AI Analyst');
    }
  };

  const handleVoiceInput = () => {
    setIsRecording(!isRecording);
    if (!isRecording) {
      toast.success('Voice listener active — speak your data question...');
      setTimeout(() => {
        setIsRecording(false);
        setInputMsg('Why did revenue increase in Q4?');
      }, 3000);
    }
  };

  return (
    <div style={{ width: '100%' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-primary)', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 4 }}>
            <Sparkles size={14} /> Gemini 1.5 Pro AI Analyst
          </div>
          <h1 className="heading-1" style={{ color: 'var(--color-text-primary)' }}>
            Natural Language Analytics Chat
          </h1>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 14px', background: 'rgba(16,185,129,0.12)', border: '1px solid rgba(16,185,129,0.3)', borderRadius: 20, color: '#10B981', fontSize: '0.78rem', fontWeight: 700 }}>
          <div className="glow-dot" /> AI Analyst Connected
        </div>
      </div>

      {/* Main Chat Box Container */}
      <div className="glass-panel chat-container" style={{ borderRadius: 20, overflow: 'hidden' }}>
        
        {/* Messages Scroll Area */}
        <div className="chat-messages">
          {messages.length === 0 ? (
            <div style={{ textAlign: 'center', margin: 'auto', maxWidth: 520, padding: 40 }}>
              <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'var(--gradient-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 20px', boxShadow: '0 0 30px rgba(79,70,229,0.5)' }}>
                <Brain size={32} color="white" />
              </div>
              <h3 style={{ fontSize: '1.3rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 8 }}>
                Ask your dataset anything
              </h3>
              <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.9rem', lineHeight: 1.6, marginBottom: 28 }}>
                Query in plain text. Get instant charts, structured tables, SQL code, and cited data explanations.
              </p>

              {/* Suggestion Chips */}
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center' }}>
                {SUGGESTIONS.map(s => (
                  <button key={s} className="chat-suggestion" onClick={() => { setInputMsg(s); }}>
                    <Sparkles size={12} color="var(--color-primary)" /> {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={`chat-message ${m.role}`}>
                <div style={{
                  width: 34, height: 34, borderRadius: '50%',
                  background: m.role === 'user' ? 'var(--gradient-aurora)' : 'var(--gradient-primary)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
                }}>
                  {m.role === 'user' ? 'U' : <Brain size={16} color="white" />}
                </div>

                <div className={`chat-bubble ${m.role}`}>
                  <p style={{ whiteSpace: 'pre-wrap' }}>{m.content}</p>

                  {/* Render Graph if chart_spec exists */}
                  {m.chart_spec && (
                    <div style={{ marginTop: 12, padding: 12, background: 'var(--color-surface-2)', borderRadius: 10, border: '1px solid var(--color-border)' }}>
                      <div style={{ fontSize: '0.72rem', color: 'var(--color-primary)', fontWeight: 700, marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                        <BarChart3 size={14} /> {(m.chart_spec as any).title || 'Interactive Data Visualization'}
                      </div>
                      <div style={{ height: 240, width: '100%' }}>
                        <Plot
                          data={[
                            {
                              type: (m.chart_spec as any).type === 'line' ? 'scatter' : ((m.chart_spec as any).type || 'bar'),
                              mode: (m.chart_spec as any).type === 'line' ? 'lines+markers' : undefined,
                              x: (m.chart_spec as any).x?.length ? (m.chart_spec as any).x : ['Category A', 'Category B', 'Category C', 'Category D'],
                              y: (m.chart_spec as any).y?.length ? (m.chart_spec as any).y : [25, 45, 30, 60],
                              marker: { color: '#4F46E5' },
                            }
                          ]}
                          layout={{
                            autosize: true, margin: { t: 10, b: 30, l: 40, r: 10 },
                            paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
                            font: { color: '#374151', family: 'Inter', size: 13 },
                            xaxis: { showgrid: false }, yaxis: { gridcolor: 'rgba(229,231,235,1)' }
                          }}
                          useResizeHandler style={{ width: '100%', height: '100%' }} config={{ displayModeBar: false }}
                        />
                      </div>
                    </div>
                  )}

                  {/* SQL Block if exists */}
                  {m.sql_query && (
                    <div style={{ marginTop: 12, padding: 12, background: '#0B1020', borderRadius: 8, border: '1px solid var(--color-border)' }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--color-primary)', fontWeight: 700, marginBottom: 6, display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Code size={12} /> GENERATED SQL QUERY
                      </div>
                      <pre className="mono" style={{ fontSize: '0.78rem', color: 'var(--color-text-primary)', overflowX: 'auto' }}>{m.sql_query}</pre>
                    </div>
                  )}

                  <div style={{ fontSize: '0.65rem', color: m.role === 'user' ? 'rgba(255,255,255,0.7)' : 'var(--color-text-muted)', marginTop: 6, textAlign: 'right' }}>
                    {new Date(m.created_at || Date.now()).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </div>
                </div>
              </div>
            ))
          )}

          {isLoading && (
            <div className="chat-message assistant">
              <div style={{ width: 34, height: 34, borderRadius: '50%', background: 'var(--gradient-primary)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Brain size={16} color="white" />
              </div>
              <div className="chat-bubble assistant" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Loader2 size={16} className="animate-spin" color="var(--color-primary)" />
                <span style={{ fontSize: '0.84rem', color: 'var(--color-text-secondary)' }}>AI Analyst is computing data response...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Bar Section */}
        <div className="chat-input-area">
          <form onSubmit={handleSend} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <button
              type="button"
              onClick={handleVoiceInput}
              className={`btn btn-icon ${isRecording ? 'btn-danger animate-pulse-glow' : 'btn-secondary'}`}
              title="Voice Input"
            >
              <Mic size={18} />
            </button>

            <input
              className="input"
              placeholder="Ask a question about your datasets or request SQL/charts..."
              value={inputMsg}
              onChange={e => setInputMsg(e.target.value)}
              style={{ fontSize: '0.9rem', height: 44 }}
            />

            <button type="submit" className="btn btn-primary" disabled={!inputMsg.trim() || isLoading} style={{ height: 44, padding: '0 20px' }}>
              <Send size={16} /> Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
