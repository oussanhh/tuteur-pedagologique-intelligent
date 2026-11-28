/**
 * Client API — toutes les requêtes vers le backend FastAPI.
 * BNF7 : Le frontend ne contacte jamais directement le LLM.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || (typeof window !== 'undefined' ? `${window.location.protocol}//${window.location.hostname}:8001` : 'http://localhost:8001');

// ===== Utilitaires =====

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('access_token');
}

function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('refresh_token');
}

function clearAuthAndRedirect(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('tuteur-auth');
  if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
    window.location.href = '/login';
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
      .then(async (res) => {
        if (!res.ok) return null;
        const data: TokenResponse = await res.json();
        if (typeof window !== 'undefined') {
          localStorage.setItem('access_token', data.access_token);
          if (data.refresh_token) {
            localStorage.setItem('refresh_token', data.refresh_token);
          }
        }
        return data.access_token;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && retryOn401 && !path.startsWith('/auth/login') && !path.startsWith('/auth/register') && !path.startsWith('/auth/refresh')) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      return apiFetch<T>(path, options, false);
    }
    clearAuthAndRedirect();
    throw new Error('Session expirée. Merci de te reconnecter.');
  }

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
}

// ===== Auth =====

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user_id: string;
  role: string;
  display_name: string;
}

export interface UserResponse {
  id: string;
  pseudonym: string;
  email: string;
  role: string;
  display_name: string;
  level?: string;
  is_demo: boolean;
}

export const authApi = {
  register: (data: {
    email: string;
    password: string;
    display_name: string;
    role: string;
    level?: string;
    grade?: string;
  }) => apiFetch<TokenResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(data),
  }),

  login: (email: string, password: string) =>
    apiFetch<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: () => apiFetch<UserResponse>('/auth/me'),
};

// ===== Chat (SSE streaming) =====

export function streamChat(
  message: string,
  conversationId: string | null,
  onChunk: (chunk: string) => void,
  onDone: () => void,
  onError: (err: string) => void
): () => void {
  const controller = new AbortController();

  const startStream = async (retryOn401: boolean) => {
    const token = getToken();
    const res = await fetch(`${API_BASE}/chat/message`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, conversation_id: conversationId }),
      signal: controller.signal,
    });

    if (res.status === 401 && retryOn401) {
      const newToken = await refreshAccessToken();
      if (newToken) {
        return startStream(false);
      }
      clearAuthAndRedirect();
      onError('Session expirée. Merci de te reconnecter.');
      return;
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Erreur' }));
      onError(err.detail);
      return;
    }

    const reader = res.body?.getReader();
    if (!reader) {
      onError('Streaming non disponible');
      return;
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') {
            onDone();
            return;
          }
          onChunk(data);
        }
      }
    }
    onDone();
  };

  startStream(true).catch((err) => {
    if (err.name !== 'AbortError') {
      onError(err.message);
    }
  });

  return () => controller.abort();
}

// ===== Exercices =====

export interface Exercise {
  id: string;
  assignment_id: string | null;
  topic: string;
  difficulty: number;
  statement: string;
  sympy_verified: boolean;
  current_palier: number;
}

export interface MyExerciseItem {
  assignment_id: string;
  exercise_id: string;
  topic: string;
  difficulty: number;
  statement: string;
  current_palier: number;
  attempt_count: number;
  is_completed: boolean;
  is_success: boolean;
  assigned_at: string;
}

export interface HintResponse {
  hint: string;
  palier: number;
  next_palier: number;
}

export const exercisesApi = {
  generate: (data: {
    topic: string;
    difficulty: number;
    level?: string;
    class_id?: string;
  }) => apiFetch<Exercise>('/exercises/generate', {
    method: 'POST',
    body: JSON.stringify(data),
  }),

  my: () => apiFetch<MyExerciseItem[]>('/exercises/my'),

  requestHint: (exerciseId: string, assignmentId: string) =>
    apiFetch<HintResponse>(
      `/exercises/${exerciseId}/hint?assignment_id=${encodeURIComponent(assignmentId)}`,
      { method: 'POST' }
    ),

  submitAnswer: (
    exerciseId: string,
    assignmentId: string,
    answer: string,
    onChunk: (chunk: string) => void,
    onDone: () => void,
    onError: (err: string) => void
  ) => {
    const token = getToken();
    const controller = new AbortController();

    fetch(
      `${API_BASE}/exercises/${exerciseId}/submit?assignment_id=${assignmentId}&answer=${encodeURIComponent(answer)}`,
      {
        method: 'POST',
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: controller.signal,
      }
    )
      .then(async (res) => {
        if (!res.ok) {
          onError('Erreur lors de la soumission');
          return;
        }
        const reader = res.body?.getReader();
        if (!reader) return;
        const decoder = new TextDecoder();
        let buf = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          const lines = buf.split('\n');
          buf = lines.pop() || '';
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const data = line.slice(6);
              if (data === '[DONE]') { onDone(); return; }
              onChunk(data);
            }
          }
        }
        onDone();
      })
      .catch((err) => { if (err.name !== 'AbortError') onError(err.message); });

    return () => controller.abort();
  },
};

// ===== Progression =====

export interface ProgressEntry {
  topic_code: string;
  topic_name: string;
  current_level: number;
  consecutive_successes: number;
  total_exercises: number;
  total_successes: number;
  success_rate: number;
  is_acquired: boolean;
  recent_errors: string[];
  last_activity: string | null;
}

export interface ProgressSummary {
  topics_worked: number;
  total_exercises: number;
  total_successes: number;
  topics_acquired: number;
  global_success_rate: number;
  top_errors: { type: string; count: number }[];
}

export const progressApi = {
  my: () => apiFetch<ProgressEntry[]>('/progress/my'),
  summary: () => apiFetch<ProgressSummary>('/progress/summary'),
  recommendations: () => apiFetch<{ recommendations: string[] }>('/progress/recommendations'),
};

// ===== Enseignant =====

export interface Class {
  id: string;
  name: string;
  level: string;
  subject: string;
  student_count: number;
  academic_year?: string;
}

export const teacherApi = {
  createClass: (data: { name: string; level: string; subject?: string; academic_year?: string }) =>
    apiFetch<Class>('/teacher/classes', { method: 'POST', body: JSON.stringify(data) }),

  listClasses: () => apiFetch<Class[]>('/teacher/classes'),

  classDashboard: (classId: string) => apiFetch<any>(`/teacher/classes/${classId}/dashboard`),

  exportClassCsv: async (classId: string) => {
    const token = getToken();
    const res = await fetch(`${API_BASE}/teacher/classes/${classId}/export`, {
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    if (!res.ok) throw new Error('Erreur lors de l’export CSV');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `bilan_${classId.slice(0, 8)}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};

// ===== Parcours adaptatif =====

export interface LearningPathLevel {
  level: number;
  label: string;
  status: 'locked' | 'available' | 'passed';
  attempts: number;
  successes: number;
  unlocked_at: string | null;
  passed_at: string | null;
}

export interface LearningPath {
  id: string;
  topic_code: string;
  topic_name: string;
  current_level: number;
  current_level_label: string;
  status: string;
  consecutive_no_hint_successes: number;
  mastery_threshold: number;
  can_unlock_next: boolean;
  levels: LearningPathLevel[];
  created_at: string;
  updated_at: string;
}

export const learningPathApi = {
  start: (topic_code: string, topic_name: string, school_level?: string) =>
    apiFetch<LearningPath>('/learning-path/start', {
      method: 'POST',
      body: JSON.stringify({ topic_code, topic_name, school_level }),
    }),

  my: () => apiFetch<LearningPath[]>('/learning-path/my'),

  get: (topicCode: string) => apiFetch<LearningPath>(`/learning-path/${encodeURIComponent(topicCode)}`),

  recordAttempt: (topicCode: string, success: boolean, hintUsed: boolean) =>
    apiFetch<LearningPath & { level_unlocked: boolean; new_level: number | null }>(
      `/learning-path/${encodeURIComponent(topicCode)}/record-attempt`,
      { method: 'POST', body: JSON.stringify({ success, hint_used: hintUsed }) }
    ),
};

// ===== Notifications =====

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  body: string;
  icon: string;
  is_read: boolean;
  related_id: string | null;
  related_type: string | null;
  created_at: string;
}

export const notificationsApi = {
  list: () => apiFetch<{ unread_count: number; notifications: NotificationItem[] }>('/notifications/'),

  markRead: (id: string) => apiFetch<{ ok: boolean }>(`/notifications/${id}/read`, { method: 'POST' }),

  markAllRead: () => apiFetch<{ ok: boolean }>('/notifications/read-all', { method: 'POST' }),
};

// ===== Badges =====

export interface AchievementItem {
  id: number;
  code: string;
  name: string;
  description: string;
  icon: string;
  category: string;
  condition_type: string;
  condition_value: number;
  earned_at?: string;
}

export const achievementsApi = {
  my: () => apiFetch<{ earned: AchievementItem[]; locked: AchievementItem[]; earned_count: number; total_count: number }>('/achievements/my'),
};

// ===== Devoirs =====

export interface AssignmentItem {
  id: string;
  title: string;
  description: string | null;
  instructions: string | null;
  topic_code: string;
  topic_name: string;
  school_level: string;
  difficulty_min: number;
  difficulty_max: number;
  due_date: string | null;
  is_published: boolean;
  published_at: string | null;
  max_score: number;
  questions_count: number;
  submissions_count: number;
  created_at: string;
  // For student view
  submission_status?: string;
  submission_id?: string | null;
  my_score?: number | null;
}

export const assignmentsApi = {
  // Teacher
  create: (data: {
    class_id: string;
    title: string;
    topic_code: string;
    topic_name: string;
    description?: string;
    instructions?: string;
    due_date?: string;
    difficulty_min?: number;
    difficulty_max?: number;
    max_score?: number;
  }) => apiFetch<AssignmentItem>('/assignments/', { method: 'POST', body: JSON.stringify(data) }),

  listTeacher: () => apiFetch<AssignmentItem[]>('/assignments/teacher'),

  addAIQuestion: (assignmentId: string, difficulty?: number) =>
    apiFetch<any>(`/assignments/${assignmentId}/questions/generate`, {
      method: 'POST',
      body: JSON.stringify({ difficulty }),
    }),

  addManualQuestion: (assignmentId: string, questionText: string, expectedAnswer?: string, maxPoints?: number) =>
    apiFetch<any>(`/assignments/${assignmentId}/questions/manual`, {
      method: 'POST',
      body: JSON.stringify({ question_text: questionText, expected_answer: expectedAnswer, max_points: maxPoints }),
    }),

  publish: (assignmentId: string) =>
    apiFetch<{ ok: boolean }>(`/assignments/${assignmentId}/publish`, { method: 'POST' }),

  results: (assignmentId: string) => apiFetch<any>(`/assignments/${assignmentId}/results`),

  // Student
  listStudent: () => apiFetch<AssignmentItem[]>('/assignments/my'),

  getDetail: (assignmentId: string) => apiFetch<any>(`/assignments/${assignmentId}`),

  submit: (assignmentId: string, answers: { question_id: string; answer: string }[]) =>
    apiFetch<{ ok: boolean; submission_id: string; total_score: number; max_score: number }>(
      `/assignments/${assignmentId}/submit`,
      { method: 'POST', body: JSON.stringify({ answers }) }
    ),
};

// ===== Recommandations =====

export const recommendationsApi = {
  get: () => apiFetch<{ recommendations: string[] }>('/progress/recommendations'),
};

// ===== Suivi élèves (enseignant) =====

export const teacherStudentsApi = {
  listStudents: (classId: string) => apiFetch<any>(`/teacher/classes/${classId}/students`),
  studentDossier: (classId: string, studentId: string) =>
    apiFetch<any>(`/teacher/classes/${classId}/students/${studentId}`),
  addStudent: (classId: string, identifier: string) =>
    apiFetch<any>(`/teacher/classes/${classId}/students`, {
      method: 'POST',
      body: JSON.stringify({ identifier }),
    }),
  removeStudent: (classId: string, studentId: string) =>
    apiFetch<any>(`/teacher/classes/${classId}/students/${studentId}`, {
      method: 'DELETE',
    }),
  createExercise: (classId: string, data: any) =>
    apiFetch<any>(`/teacher/classes/${classId}/exercises`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  listExercises: (classId: string) =>
    apiFetch<any[]>(`/teacher/classes/${classId}/exercises`),
};

// ===== Cours =====

export interface CourseDocumentItem {
  id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  chunk_count: number;
  status: string;
  created_at: string | null;
}

export interface CourseItem {
  id: string;
  class_id: string;
  class_name: string;
  title: string;
  topic: string;
  level: string;
  description?: string;
  is_indexed: boolean;
  created_at: string | null;
  documents: CourseDocumentItem[];
}

export const coursesApi = {
  uploadDocument: (formData: FormData) => {
    const token = getToken();
    return fetch(`${API_BASE}/courses/upload`, {
      method: 'POST',
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: formData,
    }).then((r) => r.json());
  },

  documentStatus: (docId: string) => apiFetch<any>(`/courses/document/${docId}/status`),
  classCourses: (classId: string) => apiFetch<any[]>(`/courses/class/${classId}`),
  my: () => apiFetch<CourseItem[]>('/courses/my'),
  downloadUrl: (docId: string) => `${API_BASE}/courses/documents/${docId}/download`,
};
