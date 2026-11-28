'use client';
import { Suspense } from 'react';
import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { GraduationCap, Eye, EyeOff } from 'lucide-react';
import { authApi } from '@/lib/api';
import { useAuthStore } from '@/lib/store';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { setAuth, user } = useAuthStore();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (searchParams.get('demo') === 'true') {
      setEmail('demo_eleve@tuteur.demo');
      setPassword('Demo1234!');
    }
  }, [searchParams]);

  useEffect(() => {
    if (user) {
      router.push(user.role === 'teacher' ? '/teacher/dashboard' : '/dashboard');
    }
  }, [user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await authApi.login(email, password);
      localStorage.setItem('access_token', res.access_token);
      if (res.refresh_token) {
        localStorage.setItem('refresh_token', res.refresh_token);
      }
      const me = await authApi.me();
      setAuth(me, res.access_token);
      router.push(me.role === 'teacher' ? '/teacher/dashboard' : '/dashboard');
    } catch (err: any) {
      setError(err.message || 'Email ou mot de passe incorrect.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-violet-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-2xl bg-violet-600 flex items-center justify-center">
              <GraduationCap className="w-6 h-6 text-slate-950" />
            </div>
            <span className="text-xl font-bold text-slate-900">Tuteur IA</span>
          </Link>
        </div>

        <div className="bg-slate-100 rounded-3xl border border-slate-100 shadow-xl p-8">
          <h1 className="text-2xl font-bold text-slate-900 mb-1">Bon retour !</h1>
          <p className="text-slate-500 text-sm mb-6">Connecte-toi pour accéder à ton tuteur.</p>

          {/* Comptes démo */}
          <div className="bg-violet-50 rounded-2xl p-4 mb-6">
            <p className="text-xs font-semibold text-violet-700 mb-2">Comptes de démonstration</p>
            <div className="space-y-1">
              {[
                { label: '🎓 Élève', email: 'demo_eleve@tuteur.demo', pwd: 'Demo1234!' },
                { label: '👩‍🏫 Enseignant', email: 'demo_enseignant@tuteur.demo', pwd: 'Demo1234!' },
              ].map(({ label, email: de, pwd }) => (
                <button
                  key={de}
                  type="button"
                  onClick={() => { setEmail(de); setPassword(pwd); }}
                  className="w-full text-left px-3 py-2 text-xs bg-slate-100 rounded-xl hover:bg-violet-100 transition-colors flex items-center justify-between"
                >
                  <span className="font-medium text-slate-700">{label}</span>
                  <span className="text-slate-400">{de}</span>
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Adresse e-mail"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="ton@email.com"
              required
              autoComplete="email"
            />
            <div className="relative">
              <Input
                label="Mot de passe"
                type={showPwd ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                autoComplete="current-password"
              />
              <button
                type="button"
                onClick={() => setShowPwd(!showPwd)}
                className="absolute right-3 top-9 text-slate-400 hover:text-slate-600"
              >
                {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>

            {error && (
              <div className="bg-red-50 border border-red-200 text-red-600 text-sm px-4 py-3 rounded-xl">
                {error}
              </div>
            )}

            <Button type="submit" loading={loading} className="w-full" size="lg">
              Se connecter
            </Button>
          </form>

          <p className="text-center text-sm text-slate-500 mt-6">
            Pas encore de compte ?{' '}
            <Link href="/register" className="text-violet-600 font-medium hover:underline">
              Créer un compte
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={
      <div className="min-h-screen flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin" />
      </div>
    }>
      <LoginForm />
    </Suspense>
  );
}
