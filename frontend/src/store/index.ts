import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { authApi } from '../api/client';

interface User {
  id: number;
  email: string;
  full_name: string;
  avatar_url?: string;
  is_active: boolean;
  created_at: string;
}

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => void;
  fetchMe: () => Promise<void>;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      isAuthenticated: false,
      isLoading: false,

      login: async (email, password) => {
        set({ isLoading: true });
        try {
          const { data } = await authApi.login({ email, password });
          localStorage.setItem('access_token', data.access_token);
          localStorage.setItem('refresh_token', data.refresh_token);
          const meRes = await authApi.me();
          set({ user: meRes.data, isAuthenticated: true, isLoading: false });
        } catch (err) {
          set({ isLoading: false });
          throw err;
        }
      },

      register: async (email, fullName, password) => {
        set({ isLoading: true });
        try {
          await authApi.register({ email, full_name: fullName, password });
          const { data } = await authApi.login({ email, password });
          localStorage.setItem('access_token', data.access_token);
          localStorage.setItem('refresh_token', data.refresh_token);
          const meRes = await authApi.me();
          set({ user: meRes.data, isAuthenticated: true, isLoading: false });
        } catch (err) {
          set({ isLoading: false });
          throw err;
        }
      },

      logout: () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        set({ user: null, isAuthenticated: false });
      },

      fetchMe: async () => {
        try {
          const { data } = await authApi.me();
          set({ user: data, isAuthenticated: true });
        } catch {
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          set({ user: null, isAuthenticated: false });
        }
      },
    }),
    { name: 'auth-store', partialize: (state) => ({ user: state.user, isAuthenticated: state.isAuthenticated }) }
  )
);

// ─── Projects Store ───────────────────────────────────────────────────────────
import { projectsApi } from '../api/client';

interface Project {
  id: number;
  name: string;
  description?: string;
  status: string;
  tags: string[];
  owner_id: number;
  created_at: string;
  updated_at: string;
  dataset_count: number;
  insight_count: number;
}

interface ProjectsState {
  projects: Project[];
  currentProject: Project | null;
  isLoading: boolean;
  fetchProjects: () => Promise<void>;
  fetchProject: (id: number) => Promise<void>;
  createProject: (name: string, description?: string, tags?: string[]) => Promise<Project>;
  deleteProject: (id: number) => Promise<void>;
  setCurrentProject: (p: Project | null) => void;
}

export const useProjectsStore = create<ProjectsState>()((set, get) => ({
  projects: [],
  currentProject: null,
  isLoading: false,

  fetchProjects: async () => {
    set({ isLoading: true });
    const { data } = await projectsApi.list();
    set({ projects: data, isLoading: false });
  },

  fetchProject: async (id) => {
    const { data } = await projectsApi.get(id);
    set({ currentProject: data });
  },

  createProject: async (name, description, tags) => {
    const { data } = await projectsApi.create({ name, description, tags });
    set((s) => ({ projects: [data, ...s.projects] }));
    return data;
  },

  deleteProject: async (id) => {
    await projectsApi.delete(id);
    set((s) => ({ projects: s.projects.filter((p) => p.id !== id) }));
  },

  setCurrentProject: (p) => set({ currentProject: p }),
}));

// ─── Insights Store ───────────────────────────────────────────────────────────
import { insightsApi } from '../api/client';

interface Insight {
  id: number;
  project_id: number;
  dataset_id: number;
  agent_name: string;
  title: string;
  summary: string;
  detailed_explanation?: string;
  recommendation?: string;
  insight_type: string;
  severity: string;
  confidence_score?: number;
  impact_score?: number;
  chart_spec?: Record<string, unknown>;
  chart_type?: string;
  affected_columns?: string[];
  is_starred: boolean;
  created_at: string;
}

interface InsightsState {
  insights: Insight[];
  isLoading: boolean;
  fetchInsights: (projectId: number, filters?: { insight_type?: string; severity?: string }) => Promise<void>;
  toggleStar: (insightId: number) => Promise<void>;
}

export const useInsightsStore = create<InsightsState>()((set, get) => ({
  insights: [],
  isLoading: false,

  fetchInsights: async (projectId, filters) => {
    set({ isLoading: true });
    const { data } = await insightsApi.list(projectId, filters);
    set({ insights: data, isLoading: false });
  },

  toggleStar: async (insightId) => {
    await insightsApi.star(insightId);
    set((s) => ({
      insights: s.insights.map((i) =>
        i.id === insightId ? { ...i, is_starred: !i.is_starred } : i
      ),
    }));
  },
}));

// ─── Chat Store ───────────────────────────────────────────────────────────────
import { chatApi } from '../api/client';

interface ChatMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  chart_spec?: Record<string, unknown>;
  sql_query?: string;
  created_at: string;
}

interface ChatState {
  messages: ChatMessage[];
  sessionId: number | null;
  isLoading: boolean;
  initSession: (projectId: number) => Promise<void>;
  sendMessage: (content: string) => Promise<void>;
  clearMessages: () => void;
}

export const useChatStore = create<ChatState>()((set, get) => ({
  messages: [],
  sessionId: null,
  isLoading: false,

  initSession: async (projectId) => {
    const { data } = await chatApi.createSession(projectId);
    set({ sessionId: data.session_id, messages: [] });
  },

  sendMessage: async (content) => {
    const { sessionId } = get();
    if (!sessionId) return;

    const userMsg: ChatMessage = {
      id: Date.now(),
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    };
    set((s) => ({ messages: [...s.messages, userMsg], isLoading: true }));

    try {
      const { data } = await chatApi.sendMessage(sessionId, content);
      set((s) => ({ messages: [...s.messages, data], isLoading: false }));
    } catch (err) {
      set({ isLoading: false });
      throw err;
    }
  },

  clearMessages: () => set({ messages: [], sessionId: null }),
}));
