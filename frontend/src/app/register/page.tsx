'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { GraduationCap, BookOpen, Users } from 'lucide-react';
import { authApi } from '@/lib/api';
import { useAuthStore } from '@/lib/store';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';

export default function RegisterPage() {
  const router = useRouter();
  const { setAuth } = useAuthStore();

  const [role, setRole] = useState<'student' | 'teacher'>('student');
  const [form, setForm] = useState({
    email: '', password: '', display_name: '',
    level: 'college', grade: '', institution: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const update = (field: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [field]: e.target.value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const res = await authApi.register({ ...form, role });
      localStorage.setItem('access_token', res.access_token);
      if (res.refresh_token) {
        localStorage.setItem('refresh_token', res.refresh_token);
      }
      const me = await authApi.me();
      setAuth(me, res.access_token);
      router.push(me.role === 'teacher' ? '/teacher/dashboard' : '/dashboard');
    } catch (err: any) {
      setError(err.message || "Erreur lors de la création du compte.");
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
          <h1 className="text-2xl font-bold text-slate-900 mb-1">Créer un compte</h1>
          <p className="text-slate-500 text-sm mb-6">Rejoins le tuteur pédagogique intelligent.</p>

          {/* Choix du rôle */}
          <div className="grid grid-cols-2 gap-3 mb-6">
            {[
              { key: 'student', label: 'Élève / Étudiant', icon: BookOpen },
              { key: 'teacher', label: 'Enseignant', icon: Users },
            ].map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                type="button"
                onClick={() => setRole(key as any)}
                className={`flex flex-col items-center gap-2 p-4 rounded-2xl border-2 transition-all ${
                  role === key
                    ? 'border-violet-500 bg-violet-50 text-violet-700'
                    : 'border-slate-200 text-slate-500 hover:border-slate-300'
                }`}
              >
                <Icon className="w-6 h-6" />
                <span className="text-sm font-medium">{label}</span>
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input label="Prénom" value={form.display_name} onChange={update('display_name')} required placeholder="Alex" />
            <Input label="E-mail" type="email" value={form.email} onChange={update('email')} required placeholder="alex@exemple.com" />
            <Input label="Mot de passe" type="password" value={form.password} onChange={update('password')} required
              placeholder="8 caractères minimum" hint="Au moins 8 caractères" />

            {role === 'student' && (
              <div className="flex flex-col gap-1.5">
                <label className="text-sm font-medium text-slate-700">Niveau scolaire</label>
                <select
                  value={form.level}
                  onChange={update('level')}
                  className="w-full px-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-500"
                >
                  <option value="college">Collège</option>
                  <option value="lycee">Lycée</option>
                  <option value="universite">Université</option>
                </select>
              </div>
            )}

            {role === 'teacher' && (
              <Input label="Établissement (optionnel)" value={form.institution} onChange={update('institution')} placeholder="Lycée Victor Hugo" />
            )}

            {error && (
              <div className="bg-red-50 border border-red-200 text-red-600 text-sm px-4 py-3 rounded-xl">{error}</div>
            )}

            <Button type="submit" loading={loading} className="w-full" size="lg">
              Créer mon compte
            </Button>
          </form>

          <p className="text-center text-sm text-slate-500 mt-6">
            Déjà un compte ?{' '}
            <Link href="/login" className="text-violet-600 font-medium hover:underline">Se connecter</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
