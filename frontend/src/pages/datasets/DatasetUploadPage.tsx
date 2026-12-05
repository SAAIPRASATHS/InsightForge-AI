import { useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { useDropzone, type FileRejection } from 'react-dropzone';
import { datasetsApi } from '../../api/client';
import {
  UploadCloud, FileText, CheckCircle2, AlertCircle, Loader2,
  ArrowRight, Shield, Database, Sparkles, X, FileSpreadsheet, Code, FolderOpen
} from 'lucide-react';
import toast from 'react-hot-toast';

export default function DatasetUploadPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploadedFile, setUploadedFile] = useState<any>(null);
  const manualInputRef = useRef<HTMLInputElement>(null);

  const processFileUpload = async (file: File) => {
    if (!id) {
      toast.error('No active project workspace found');
      return;
    }

    // Validate file extension manually to be 100% resilient across Windows browsers
    const ext = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();
    const validExts = ['.csv', '.xlsx', '.xls', '.json', '.db', '.sqlite'];
    if (!validExts.includes(ext)) {
      toast.error(`Unsupported file type "${ext}". Allowed: ${validExts.join(', ')}`);
      return;
    }

    setUploading(true);
    setProgress(10);

    try {
      const { data } = await datasetsApi.upload(Number(id), file, undefined, (progressEvent) => {
        if (progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          setProgress(percent);
        }
      });
      setProgress(100);
      setUploadedFile(data);
      toast.success('Dataset uploaded & AI pipeline triggered! 🚀');
    } catch (err: any) {
      console.error('Upload error:', err);
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to upload dataset');
      setProgress(0);
    } finally {
      setUploading(false);
    }
  };

  const onDrop = async (acceptedFiles: File[], fileRejections: FileRejection[]) => {
    if (fileRejections && fileRejections.length > 0) {
      const firstErr = fileRejections[0];
      const errMsgs = firstErr.errors.map(e => e.message).join(', ');
      toast.error(`File rejected: ${errMsgs} (${firstErr.file.name})`);
    }

    if (acceptedFiles && acceptedFiles.length > 0) {
      await processFileUpload(acceptedFiles[0]);
    }
  };

  const handleManualSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      processFileUpload(e.target.files[0]);
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'text/csv': ['.csv'],
      'text/plain': ['.csv', '.txt'],
      'application/csv': ['.csv'],
      'application/x-csv': ['.csv'],
      'text/x-csv': ['.csv'],
      'text/comma-separated-values': ['.csv'],
      'application/vnd.ms-excel': ['.csv', '.xls', '.xlsx'],
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
      'application/octet-stream': ['.csv', '.xlsx', '.xls', '.json', '.db', '.sqlite'],
      'application/json': ['.json'],
    },
    multiple: false,
    noClick: false,
  });

  return (
    <div style={{ maxWidth: 1080, margin: '0 auto', paddingBottom: 60 }}>
      {/* Hidden manual input fallback */}
      <input
        ref={manualInputRef}
        type="file"
        accept=".csv,.xlsx,.xls,.json,.db,.sqlite"
        onChange={handleManualSelect}
        style={{ display: 'none' }}
      />

      {/* Header */}
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} style={{ marginBottom: 32 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-primary)', fontSize: '0.8rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 }}>
          <Database size={14} /> Data Management
        </div>
        <h1 style={{ fontSize: '2rem', fontWeight: 900, letterSpacing: '-0.03em', marginBottom: 8, color: 'var(--color-text-primary)' }}>
          Upload Dataset Workspace
        </h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.95rem' }}>
          Upload CSV, Excel, or JSON files up to 500MB. Our 8 specialized AI agents will automatically audit health, compute EDA, and run AutoML models.
        </p>
      </motion.div>

      {/* Main Upload Dropzone */}
      <div className="glass-panel" style={{ padding: 40, marginBottom: 36 }}>
        <div
          {...getRootProps()}
          className={`dropzone ${isDragActive ? 'active' : ''}`}
          style={{
            border: isDragActive ? '2px dashed var(--color-primary)' : '2px dashed var(--color-border-2)',
            borderRadius: 20, padding: '64px 32px', textAlign: 'center',
            background: isDragActive ? 'rgba(79,70,229,0.08)' : 'var(--color-surface-2)',
            transition: 'all 0.2s ease', cursor: 'pointer'
          }}
        >
          <input {...getInputProps()} />
          <div style={{
            width: 72, height: 72, borderRadius: '50%',
            background: 'var(--gradient-primary)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            margin: '0 auto 20px', boxShadow: '0 0 30px rgba(79,70,229,0.4)'
          }}>
            <UploadCloud size={36} color="white" />
          </div>

          <h3 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: 8, color: 'var(--color-text-primary)' }}>
            {isDragActive ? 'Drop your dataset here' : 'Drag & drop your dataset file here'}
          </h3>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: '0.88rem', marginBottom: 24 }}>
            Supports <strong style={{ color: 'var(--color-text-primary)' }}>CSV, XLSX, XLS, and JSON</strong> formats
          </p>

          <button
            type="button"
            className="btn btn-primary btn-lg"
            style={{ margin: '0 auto' }}
            onClick={(e) => {
              e.stopPropagation();
              manualInputRef.current?.click();
            }}
          >
            <FolderOpen size={18} /> Browse Local Files
          </button>
        </div>

        {/* Upload Progress Bar */}
        {uploading && (
          <div style={{ marginTop: 24, padding: 20, background: 'var(--color-surface-3)', borderRadius: 12, border: '1px solid var(--color-border)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: '0.84rem', fontWeight: 700 }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--color-text-primary)' }}>
                <Loader2 size={16} className="animate-spin" color="var(--color-primary)" />
                Uploading & Registering Dataset...
              </span>
              <span style={{ color: 'var(--color-primary)' }}>{progress}%</span>
            </div>
            <div className="progress-bar">
              <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
            </div>
          </div>
        )}

        {/* Upload Success Confirmation Box */}
        {uploadedFile && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            style={{ marginTop: 24, padding: 24, background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', borderRadius: 14 }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <CheckCircle2 size={24} color="#10B981" />
                <div>
                  <h4 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--color-text-primary)' }}>{uploadedFile.name} Ingested</h4>
                  <div style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)' }}>Status: {uploadedFile.status}</div>
                </div>
              </div>
              <button className="btn btn-primary" onClick={() => navigate(`/projects/${id}/dataset`)}>
                Explore Dataset <ArrowRight size={16} />
              </button>
            </div>
          </motion.div>
        )}
      </div>

      {/* Format Guidelines Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 20 }}>
        {[
          { title: 'CSV Datasets', desc: 'Standard comma or tab separated tabular files.', icon: FileText, color: '#4F46E5' },
          { title: 'Excel Sheets', desc: '.xlsx and .xls workbooks with multi-tab support.', icon: FileSpreadsheet, color: '#10B981' },
          { title: 'JSON Records', desc: 'Structured JSON objects or line-delimited records.', icon: Code, color: '#38BDF8' }
        ].map((fmt, idx) => (
          <div key={idx} className="glass-card" style={{ padding: 20 }}>
            <fmt.icon size={24} color={fmt.color} style={{ marginBottom: 12 }} />
            <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--color-text-primary)', marginBottom: 4 }}>{fmt.title}</h4>
            <p style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)' }}>{fmt.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
