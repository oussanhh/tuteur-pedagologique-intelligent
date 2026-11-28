/**
 * Store global Zustand — état d'authentification et de l'interface.
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { UserResponse } from './api';

interface AuthState {
  user: UserResponse | null;
  accessToken: string | null;
  conversationId: string | null;
  setAuth: (user: UserResponse, token: string) => void;
  setConversationId: (id: string | null) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      conversationId: null,

      setAuth: (user, token) => {
        if (typeof window !== 'undefined') {
          localStorage.setItem('access_token', token);
        }
        set({ user, accessToken: token });
      },

      setConversationId: (id) => set({ conversationId: id }),

      logout: () => {
        if (typeof window !== 'undefined') {
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
        }
        set({ user: null, accessToken: null, conversationId: null });
      },
    }),
    {
      name: 'tuteur-auth',
      partialize: (state) => ({ user: state.user, accessToken: state.accessToken }),
    }
  )
);
