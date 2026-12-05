import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 300000, // 5 minutes default timeout
});

// ─── Request Interceptor: Attach JWT ────────────────────────────────────────
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ─── Response Interceptor: Auto-refresh token ────────────────────────────────
api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true;
      const refreshToken = localStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const { data } = await axios.post(`${BASE_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          localStorage.setItem('access_token', data.access_token);
          localStorage.setItem('refresh_token', data.refresh_token);
          original.headers.Authorization = `Bearer ${data.access_token}`;
          return api(original);
        } catch {
          localStorage.clear();
          window.dispatchEvent(new Event('auth:unauthorized'));
        }
      } else {
        localStorage.clear();
        window.dispatchEvent(new Event('auth:unauthorized'));
      }
    }
    return Promise.reject(error);
  }
);

export default api;

// ─── Auth ────────────────────────────────────────────────────────────────────
export const authApi = {
  register: (data: { email: string; full_name: string; password: string }) =>
    api.post('/auth/register', data),
  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),
  me: () => api.get('/auth/me'),
  updateMe: (full_name: string) => api.put(`/auth/me?full_name=${full_name}`),
};

// ─── Projects ────────────────────────────────────────────────────────────────
export const projectsApi = {
  list: (skip = 0, limit = 20) => api.get(`/projects?skip=${skip}&limit=${limit}`),
  get: (id: number) => api.get(`/projects/${id}`),
  dashboard: (id: number) => api.get(`/projects/${id}/dashboard`),
  create: (data: { name: string; description?: string; tags?: string[] }) =>
    api.post('/projects', data),
  update: (id: number, data: object) => api.put(`/projects/${id}`, data),
  delete: (id: number) => api.delete(`/projects/${id}`),
};

// ─── Datasets ────────────────────────────────────────────────────────────────
export const datasetsApi = {
  upload: (projectId: number, file: File, name?: string, onUploadProgress?: (progressEvent: any) => void) => {
    const form = new FormData();
    form.append('file', file);
    if (name) form.append('name', name);
    return api.post(`/datasets/${projectId}/upload`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 0, // Disable timeout limit for file uploads
      onUploadProgress,
    });
  },
  list: (projectId: number) => api.get(`/datasets/${projectId}/datasets`),
  get: (datasetId: number) => api.get(`/datasets/dataset/${datasetId}`),
  preview: (datasetId: number) => api.get(`/datasets/dataset/${datasetId}/preview`),
  eda: (datasetId: number) => api.get(`/datasets/dataset/${datasetId}/eda`, { timeout: 0 }),
};

// ─── Agents ──────────────────────────────────────────────────────────────────
export const agentsApi = {
  status: (datasetId: number) => api.get(`/agents/${datasetId}/status`),
};

// ─── Insights ────────────────────────────────────────────────────────────────
export const insightsApi = {
  list: (projectId: number, params?: { insight_type?: string; severity?: string }) =>
    api.get(`/insights/${projectId}`, { params }),
  star: (insightId: number) => api.post(`/insights/${insightId}/star`),
};

// ─── AutoML ──────────────────────────────────────────────────────────────────
export const mlApi = {
  train: (data: {
    dataset_id: number;
    target_column: string;
    task_type?: string;
    feature_columns?: string[];
    test_size?: number;
  }) => api.post('/ml/train', data),
  leaderboard: (projectId: number) => api.get(`/ml/${projectId}/leaderboard`),
  shap: (modelId: number) => api.get(`/ml/model/${modelId}/shap`),

  /** Open a WebSocket for live training events. Returns the WebSocket instance. */
  openTrainingSocket: (runId: string): WebSocket => {
    const token = localStorage.getItem('access_token') || '';
    let wsOrigin: string;
    if (BASE_URL.startsWith('http')) {
      // Absolute URL — strip /api/v1 suffix and switch protocol to ws(s)
      wsOrigin = BASE_URL.replace(/^http/, 'ws').replace(/\/api\/v1\/?$/, '');
    } else {
      // Relative URL (Vite dev proxy) — derive from current page origin
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      wsOrigin = `${proto}//${window.location.host}`;
    }
    return new WebSocket(`${wsOrigin}/api/v1/ml/ws/train/${runId}?token=${token}`);
  },
};

// ─── Forecasting ─────────────────────────────────────────────────────────────
export const forecastApi = {
  run: (data: {
    dataset_id: number;
    target_column: string;
    date_column: string;
    periods?: number;
    algorithm?: string;
  }) => api.post('/forecasting/run', data),
  list: (projectId: number) => api.get(`/forecasting/${projectId}`),
  detect: (datasetId: number) => api.get(`/forecasting/detect/${datasetId}`),
};

// ─── Anomalies ───────────────────────────────────────────────────────────────
export const anomalyApi = {
  detect: (datasetId: number, method = 'isolation_forest', contamination = 0.05) =>
    api.get(`/anomalies/${datasetId}?method=${method}&contamination=${contamination}`),
};

// ─── Chat ─────────────────────────────────────────────────────────────────────
export const chatApi = {
  createSession: (projectId: number) => api.post(`/chat/${projectId}/session`),
  sendMessage: (sessionId: number, content: string) =>
    api.post(`/chat/${sessionId}/message`, { content }),
  history: (sessionId: number) => api.get(`/chat/${sessionId}/history`),
};

// ─── Reports ─────────────────────────────────────────────────────────────────
export const reportsApi = {
  generate: (data: {
    project_id: number;
    title?: string;
    format?: string;
    include_insights?: boolean;
  }) => api.post('/reports/generate', data),
  list: (projectId: number) => api.get(`/reports/${projectId}`),
  downloadUrl: (reportId: number) => `${BASE_URL}/reports/download/${reportId}`,
  download: async (reportId: number, filename: string) => {
    const response = await api.get(`/reports/download/${reportId}`, {
      responseType: 'blob',
    });
    const contentTypeHeader = response.headers['content-type'];
    const contentType = typeof contentTypeHeader === 'string' ? contentTypeHeader : 'application/octet-stream';
    const blob = response.data instanceof Blob
      ? response.data
      : new Blob([response.data], { type: contentType });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

// ─── What-If ─────────────────────────────────────────────────────────────────
export const whatIfApi = {
  simulate: (data: {
    dataset_id: number;
    model_id: number;
    changes: Record<string, number>;
    description?: string;
  }) => api.post('/whatif/simulate', data),
};

// ─── Risk ─────────────────────────────────────────────────────────────────────
export const riskApi = {
  assess: (projectId: number) => api.get(`/risk/${projectId}`),
};

// ─── Health Score ─────────────────────────────────────────────────────────────
export const healthApi = {
  score: (datasetId: number) => api.get(`/health-score/${datasetId}`),
};
