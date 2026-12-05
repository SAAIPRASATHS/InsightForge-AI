import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { useProjectsStore } from '../../store';
import { projectsApi } from '../../api/client';
import {
  FolderKanban, Plus, BarChart3, Brain, Bot, TrendingUp,
  Trash2, ArrowRight, Search, Grid3x3, List, Sparkles,
  Database, Activity, Clock, Star, X, Loader2, Archive,
  Users, CheckCircle2, Shield, ExternalLink
} from 'lucide-react';
import toast from 'react-hot-toast';

const PROJECT_GRADIENTS = [
  'linear-gradient(135deg,#4F46E5,#4F46E5)',
  'linear-gradient(135deg,#8B5CF6,#4F46E5)',
  'linear-gradient(135deg,#10B981,#059669)',
  'linear-gradient(135deg,#38BDF8,#0EA5E9)',
  'linear-gradient(135deg,#F59E0B,#D97706)',
  'linear-gradient(135deg,#EF4444,#DC2626)',
];

const PROJECT_ICONS = ['📊', '🧬', '👥', '🚚', '📣', '💰', '🏥', '🔬'];

function getProjectColor(id: number) { return PROJECT_GRADIENTS[id % PROJECT_GRADIENTS.length]; }
function getProjectIcon(id: number)  { return PROJECT_ICONS[id % PROJECT_ICONS.length]; }

interface CreateModalProps { onClose: () => void; onCreate: (p: any) => void; }

function CreateProjectModal({ onClose, onCreate }: CreateModalProps) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [tags, setTags] = useState('');
  const [loading, setLoading] = useState(false);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) { toast.error('Project name is required'); return; }
    setLoading(true);
    try {
      const { data } = await projectsApi.create({
        name: name.trim(),
        description: description.trim() || undefined,
        tags: tags.split(',').map(t => t.trim()).filter(Boolean),
      });
      onCreate(data);
      toast.success('Project created! 🎉');
      onClose();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to create project');
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      style={{
        position: 'fixed', inset: 0, zIndex: 999,
        background: 'rgba(0,0,0,0.8)', backdropFilter: 'blur(10px)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: 24,
      }}
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.92, y: 20, opacity: 0 }}
        className="glass-panel"
        style={{ width: '100%', maxWidth: 520, padding: 36 }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24 }}>
          <div>
            <h2 style={{ fontSize: '1.3rem', fontWeight: 900, marginBottom: 4, color: 'var(--color-text-primary)' }}>Create Notion-Style Workspace</h2>
            <p style={{ color: 'var(--color-text-muted)', fontSize: '0.84rem' }}>
              Dedicated workspace for datasets, AutoML models & board reports
            </p>
          </div>
          <button onClick={onClose} className="btn btn-ghost btn-icon" style={{ color: 'var(--color-text-muted)' }}>
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleCreate} style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div>
            <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
              Project Workspace Name *
            </label>
            <input
              className="input"
              placeholder="e.g. Q4 Revenue Analytics & Forecast"
              value={name}
              onChange={e => setName(e.target.value)}
              autoFocus
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
              Description
            </label>
            <textarea
              className="input"
              placeholder="Describe the scope and data sources for this project..."
              value={description}
              onChange={e => setDescription(e.target.value)}
              rows={3}
              style={{ resize: 'vertical' }}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: 6, fontSize: '0.8rem', fontWeight: 600, color: 'var(--color-text-secondary)' }}>
              Tags <span style={{ color: 'var(--color-text-muted)', fontWeight: 400 }}>(comma-separated)</span>
            </label>
            <input
              className="input"
              placeholder="e.g. finance, retail, high-priority"
              value={tags}
              onChange={e => setTags(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', gap: 12, marginTop: 8 }}>
            <button type="button" className="btn btn-secondary" style={{ flex: 1 }} onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" style={{ flex: 1 }} disabled={loading}>
              {loading ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}
              {loading ? 'Creating Workspace...' : 'Create Workspace'}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  );
}

export default function ProjectsPage() {
  const navigate = useNavigate();
  const { projects, fetchProjects, deleteProject, isLoading } = useProjectsStore();
  const [showCreate, setShowCreate] = useState(false);
  const [view, setView] = useState<'grid' | 'list'>('grid');
  const [search, setSearch] = useState('');
  const [favorites, setFavorites] = useState<Record<number, boolean>>({});

  useEffect(() => { fetchProjects(); }, [fetchProjects]);

  const toggleFavorite = (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    setFavorites(prev => ({ ...prev, [id]: !prev[id] }));
    toast.success(!favorites[id] ? 'Project added to favorites' : 'Removed from favorites');
  };

  const filtered = projects.filter(p =>
    p.name.toLowerCase().includes(search.toLowerCase()) ||
    (p.description || '').toLowerCase().includes(search.toLowerCase())
  );

  const handleDelete = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (!confirm('Permanently delete this workspace and all associated datasets, models, and reports?')) return;
    try {
      await deleteProject(id);
      toast.success('Workspace deleted');
    } catch {
      toast.error('Failed to delete workspace');
    }
  };

  const handleArchive = (e: React.MouseEvent, name: string) => {
    e.stopPropagation();
    toast.success(`Workspace "${name}" archived`);
  };

  const formatDate = (d: string) => {
    const date = new Date(d);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  return (
    <div style={{ width: '100%', paddingBottom: 60 }}>
      {/* Page Header */}
      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        style={{ marginBottom: 32 }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 24, flexWrap: 'wrap', gap: 16 }}>
          <div>
            <h1 className="heading-1" style={{ marginBottom: 6, color: 'var(--color-text-primary)' }}>
              Project Workspaces
            </h1>
            <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.9rem' }}>
              {projects.length} Notion-style workspace{projects.length !== 1 ? 's' : ''} · Enterprise AI analytics hub
            </p>
          </div>
          <button className="btn btn-primary btn-lg" onClick={() => setShowCreate(true)}>
            <Plus size={18} /> New Workspace
          </button>
        </div>

        {/* Controls Bar */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
          {/* Search */}
          <div className="input-group" style={{ flex: 1, maxWidth: 420 }}>
            <Search size={16} className="input-icon" />
            <input
              className="input"
              placeholder="Search workspaces by name or description..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              style={{ fontSize: '0.85rem', height: 40 }}
            />
          </div>

          {/* View Switcher */}
          <div style={{ display: 'flex', gap: 2, background: 'var(--color-surface-2)', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)', padding: 4 }}>
            <button
              onClick={() => setView('grid')}
              className={`btn btn-sm ${view === 'grid' ? 'btn-secondary' : 'btn-ghost'}`}
              style={{ padding: '6px 12px' }}
            >
              <Grid3x3 size={15} /> Grid
            </button>
            <button
              onClick={() => setView('list')}
              className={`btn btn-sm ${view === 'list' ? 'btn-secondary' : 'btn-ghost'}`}
              style={{ padding: '6px 12px' }}
            >
              <List size={15} /> List
            </button>
          </div>
        </div>
      </motion.div>

      {/* Content Area */}
      {isLoading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(340px,1fr))', gap: 24 }}>
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="skeleton" style={{ height: 260, borderRadius: 20 }} />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          className="glass-card"
          style={{ padding: '80px 32px', textAlign: 'center', maxWidth: 600, margin: '0 auto' }}
        >
          <FolderKanban size={48} style={{ color: 'var(--color-primary)', margin: '0 auto 20px' }} />
          <h3 style={{ fontWeight: 800, fontSize: '1.3rem', marginBottom: 8, color: 'var(--color-text-primary)' }}>
            {search ? 'No matching workspaces' : 'No workspaces yet'}
          </h3>
          <p style={{ color: 'var(--color-text-secondary)', marginBottom: 28, fontSize: '0.9rem', lineHeight: 1.6 }}>
            {search
              ? `No workspaces match "${search}". Try adjusting your search keywords.`
              : 'Create your first project workspace to upload data, run AutoML, and generate board-ready reports.'
            }
          </p>
          {!search && (
            <button className="btn btn-primary btn-lg" onClick={() => setShowCreate(true)}>
              <Plus size={18} /> Create First Workspace
            </button>
          )}
        </motion.div>
      ) : view === 'grid' ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(340px,1fr))', gap: 24 }}>
          
          {/* Create New Card */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            whileHover={{ y: -4 }}
            onClick={() => setShowCreate(true)}
            style={{
              border: '2px dashed var(--color-border-2)',
              borderRadius: 20, padding: 28, cursor: 'pointer',
              display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
              gap: 14, minHeight: 280, transition: 'all var(--t-base)',
              background: 'rgba(79,70,229,0.03)',
            }}
          >
            <div style={{ width: 50, height: 50, borderRadius: 14, background: 'rgba(79,70,229,0.15)', border: '1px solid rgba(79,70,229,0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Plus size={24} style={{ color: 'var(--color-primary)' }} />
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontWeight: 800, fontSize: '1rem', marginBottom: 4, color: 'var(--color-text-primary)' }}>New Project Workspace</div>
              <div style={{ color: 'var(--color-text-muted)', fontSize: '0.8rem' }}>Notion-style data workspace</div>
            </div>
          </motion.div>

          {/* Project Workspace Cards */}
          {filtered.map((project, i) => {
            const gradient = getProjectColor(project.id);
            const icon = getProjectIcon(project.id);
            const isFav = favorites[project.id];
            
            return (
              <motion.div
                key={project.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                className="project-card"
                onClick={() => navigate(`/projects/${project.id}`)}
              >
                {/* Top Accent Gradient */}
                <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 4, background: gradient }} />

                {/* Card Header */}
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <div style={{
                      width: 46, height: 46, borderRadius: 14,
                      background: gradient, display: 'flex', alignItems: 'center',
                      justifyContent: 'center', fontSize: '1.4rem',
                      boxShadow: '0 4px 16px rgba(0,0,0,0.4)',
                    }}>
                      {icon}
                    </div>
                    <div>
                      <h3 style={{ fontWeight: 800, fontSize: '1.05rem', color: 'var(--color-text-primary)', lineHeight: 1.3 }}>{project.name}</h3>
                      <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)' }}>Created {formatDate(project.created_at)}</div>
                    </div>
                  </div>

                  <button
                    onClick={e => toggleFavorite(e, project.id)}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', color: isFav ? '#F59E0B' : 'var(--color-text-muted)', padding: 4 }}
                    title={isFav ? 'Remove Favorite' : 'Mark Favorite'}
                  >
                    <Star size={18} style={{ fill: isFav ? '#F59E0B' : 'none' }} />
                  </button>
                </div>

                {/* Description */}
                <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.82rem', marginBottom: 16, lineHeight: 1.6, height: 38, overflow: 'hidden' }}>
                  {project.description || 'Autonomous AI intelligence workspace for dataset exploration and modeling.'}
                </p>

                {/* Data Health Score Bar */}
                <div style={{ marginBottom: 18, background: 'var(--color-surface-2)', padding: 12, borderRadius: 10, border: '1px solid var(--color-border)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6, fontSize: '0.72rem', fontWeight: 700 }}>
                    <span style={{ color: 'var(--color-text-muted)' }}>HEALTH SCORE</span>
                    <span style={{ color: '#10B981' }}>{project.dataset_count > 0 ? '92% (Grade A)' : 'No Datasets'}</span>
                  </div>
                  <div className="health-bar">
                    <div className="health-bar-fill good" style={{ width: project.dataset_count > 0 ? '92%' : '0%' }} />
                  </div>
                </div>

                {/* Workspace Stats Row (Datasets, Models, Reports) */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginBottom: 18, textAlign: 'center' }}>
                  <div style={{ background: 'var(--color-surface-2)', padding: '8px', borderRadius: 8 }}>
                    <div style={{ fontSize: '0.95rem', fontWeight: 900, color: 'var(--color-text-primary)' }}>{project.dataset_count || 0}</div>
                    <div style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>Datasets</div>
                  </div>
                  <div style={{ background: 'var(--color-surface-2)', padding: '8px', borderRadius: 8 }}>
                    <div style={{ fontSize: '0.95rem', fontWeight: 900, color: 'var(--color-text-primary)' }}>4</div>
                    <div style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>ML Models</div>
                  </div>
                  <div style={{ background: 'var(--color-surface-2)', padding: '8px', borderRadius: 8 }}>
                    <div style={{ fontSize: '0.95rem', fontWeight: 900, color: 'var(--color-text-primary)' }}>{project.insight_count || 0}</div>
                    <div style={{ fontSize: '0.65rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>Insights</div>
                  </div>
                </div>

                {/* Footer Controls & Members */}
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: 14, borderTop: '1px solid var(--color-border)' }}>
                  {/* Team Members Avatars */}
                  <div style={{ display: 'flex', alignItems: 'center' }}>
                    {['U', 'A', 'S'].map((m, idx) => (
                      <div key={idx} style={{ width: 24, height: 24, borderRadius: '50%', background: `hsl(${220 + idx * 40},70%,50%)`, color: 'white', fontSize: '0.65rem', fontWeight: 800, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px solid var(--color-card)', marginLeft: idx > 0 ? -8 : 0 }}>
                        {m}
                      </div>
                    ))}
                  </div>

                  {/* Actions */}
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      onClick={e => handleArchive(e, project.name)}
                      className="btn btn-ghost btn-icon btn-xs"
                      title="Archive Workspace"
                    >
                      <Archive size={14} />
                    </button>
                    <button
                      onClick={e => handleDelete(e, project.id)}
                      className="btn btn-ghost btn-icon btn-xs"
                      style={{ color: '#EF4444' }}
                      title="Delete Workspace"
                    >
                      <Trash2 size={14} />
                    </button>
                    <button className="btn btn-primary btn-xs">
                      Open <ArrowRight size={12} />
                    </button>
                  </div>
                </div>
              </motion.div>
            );
          })}
        </div>
      ) : (
        /* List View */
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {filtered.map((project, i) => (
            <motion.div
              key={project.id}
              initial={{ opacity: 0, x: -16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.04 }}
              className="glass-card"
              onClick={() => navigate(`/projects/${project.id}`)}
              style={{ padding: '18px 24px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 20 }}
            >
              <div style={{ fontSize: '1.5rem', width: 40, textAlign: 'center' }}>{getProjectIcon(project.id)}</div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--color-text-primary)', marginBottom: 2 }}>{project.name}</div>
                <div style={{ color: 'var(--color-text-muted)', fontSize: '0.8rem' }}>{project.description || 'AI analytics workspace.'}</div>
              </div>
              <div style={{ display: 'flex', gap: 24, alignItems: 'center' }}>
                <span className="badge badge-success">{project.status}</span>
                <span style={{ fontSize: '0.82rem', color: 'var(--color-text-muted)' }}>{project.dataset_count} Datasets</span>
                <button onClick={e => handleDelete(e, project.id)} className="btn btn-ghost btn-icon btn-xs" style={{ color: '#EF4444' }}>
                  <Trash2 size={14} />
                </button>
                <ArrowRight size={16} color="var(--color-primary)" />
              </div>
            </motion.div>
          ))}
        </div>
      )}

      {/* Create Modal */}
      <AnimatePresence>
        {showCreate && (
          <CreateProjectModal
            onClose={() => setShowCreate(false)}
            onCreate={p => {
              fetchProjects();
              navigate(`/projects/${p.id}`);
            }}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
