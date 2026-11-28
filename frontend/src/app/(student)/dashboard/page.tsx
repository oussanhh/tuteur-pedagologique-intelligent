'use client';
import { useEffect, useState } from 'react';
import { useAuthStore } from '@/lib/store';
import {
  progressApi,
  exercisesApi,
  achievementsApi,
  recommendationsApi,
  type ProgressSummary,
  type Exercise,
  type AchievementItem,
} from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Link from 'next/link';
import {
  TrendingUp,
  BookOpen,
  Award,
  AlertCircle,
  ArrowRight,
  Zap,
  Sparkles,
  FileText,
  Lock,
} from 'lucide-react';
import { ERROR_TYPE_LABELS } from '@/lib/utils';

export default function StudentDashboard() {
  const { user } = useAuthStore();
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [badges, setBadges] = useState<{ earned: AchievementItem[]; locked: AchievementItem[] }>({
    earned: [],
    locked: [],
  });
  const [recommendations, setRecommendations] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // 1. Charger immédiatement les données critiques du dashboard
    Promise.all([
      progressApi.summary().catch(() => null),
      exercisesApi.my().catch(() => []),
      achievementsApi.my().catch(() => ({ earned: [], locked: [] })),
    ]).then(([s, e, b]) => {
      setSummary(s);
      setExercises(e as Exercise[]);
      setBadges(b);
      setLoading(false);
    });

    // 2. Charger les recommandations en tâche de fond sans bloquer l'affichage
    recommendationsApi
      .get()
      .then((r) => setRecommendations(r.recommendations || []))
      .catch(() => {});
  }, []);

  const displayName = user?.display_name || 'Élève';
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Bonjour' : hour < 18 ? 'Bon après-midi' : 'Bonsoir';

  return (
    <div className="space-y-8 py-6">
      {/* En-tête */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {greeting}, {displayName} 👋
          </h1>
          <p className="text-slate-500 mt-1">
            {user?.is_demo ? '⚠️ Compte de démonstration — ' : ''}
            Bienvenue sur ton espace d'apprentissage intelligent.
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/courses">
            <Button variant="outline" className="hidden sm:flex gap-2">
              <BookOpen className="w-4 h-4 text-lime-600" />
              Mes cours
            </Button>
          </Link>
          <Link href="/assignments">
            <Button variant="outline" className="hidden sm:flex gap-2">
              <FileText className="w-4 h-4" />
              Mes devoirs
            </Button>
          </Link>
          <Link href="/assistant">
            <Button className="hidden sm:flex gap-2 bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold">
              <Zap className="w-4 h-4" />
              Poser une question
            </Button>
          </Link>
        </div>
      </div>

      {/* Statistiques principales */}
      {summary && summary.total_exercises > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Notions travaillées', value: summary.topics_worked, icon: BookOpen, color: 'text-lime-400' },
            { label: 'Exercices réalisés', value: summary.total_exercises, icon: TrendingUp, color: 'text-cyan-400' },
            { label: 'Notions acquises', value: summary.topics_acquired, icon: Award, color: 'text-lime-400' },
            { label: 'Taux de réussite', value: `${summary.global_success_rate}%`, icon: Zap, color: 'text-amber-400' },
          ].map(({ label, value, icon: Icon, color }) => (
            <Card key={label}>
              <CardContent className="p-5">
                <div className={`${color} mb-2`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div className="text-2xl font-bold text-white">{value}</div>
                <div className="text-xs text-slate-400 mt-0.5">{label}</div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Recommandations Pédagogiques IA */}
      {recommendations.length > 0 && (
        <div className="rounded-2xl border-2 border-[#C6F432]/60 bg-[#111810] p-6 space-y-4 shadow-md">
          <div className="flex items-center gap-2.5 border-b border-[#C6F432]/20 pb-3">
            <Sparkles className="w-5 h-5 text-[#C6F432]" />
            <h2 className="font-extrabold text-[#C6F432] text-base tracking-wide">
              Recommandations pédagogiques de ton tuteur
            </h2>
          </div>
          <div className="space-y-2.5">
            {recommendations.map((rec, idx) => (
              <div
                key={idx}
                className="bg-[#1a2414] p-4 rounded-xl border border-[#C6F432]/30 flex items-start gap-3 shadow-sm"
              >
                <span className="text-[#C6F432] font-extrabold text-lg leading-none mt-0.5">•</span>
                <span className="text-[#FFFFFF] font-medium text-sm leading-relaxed">{rec}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Badges et récompenses */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Award className="w-5 h-5 text-amber-500" />
              <h2 className="font-bold text-slate-900">Mes Badges ({badges.earned.length} débloqué(s))</h2>
            </div>
            <span className="text-xs text-slate-500">
              {badges.earned.length} / {badges.earned.length + badges.locked.length} badges
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-3">
            {badges.earned.map((b) => (
              <div
                key={`earned-${b.code || b.id}`}
                className="p-3 rounded-2xl border border-amber-200 bg-amber-50/40 text-center space-y-1"
                title={b.description}
              >
                <div className="text-2xl">{b.icon}</div>
                <div className="text-xs font-bold text-slate-800 truncate">{b.name}</div>
                <div className="text-[10px] text-amber-700 font-medium">Obtenu</div>
              </div>
            ))}
            {badges.locked.map((b) => (
              <div
                key={`locked-${b.code || b.id}`}
                className="p-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-center space-y-1 opacity-50"
                title={b.description}
              >
                <div className="text-2xl grayscale">{b.icon}</div>
                <div className="text-xs font-medium text-slate-600 truncate">{b.name}</div>
                <div className="text-[10px] text-slate-400 flex items-center justify-center gap-0.5">
                  <Lock className="w-2.5 h-2.5" /> À débloquer
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Actions rapides */}
        <div className="lg:col-span-1 space-y-3">
          <h2 className="font-semibold text-slate-900">Actions rapides</h2>
          {[
            { href: '/exercises', label: 'Parcours d\'exercices', icon: '🎯', desc: 'Progression pas-à-pas' },
            { href: '/assignments', label: 'Mes devoirs', icon: '📝', desc: 'Évaluations à rendre' },
            { href: '/assistant', label: 'Poser une question', icon: '💡', desc: 'Aide et explications' },
            { href: '/progress', label: 'Voir ma progression', icon: '📈', desc: 'Statistiques complètes' },
          ].map(({ href, label, icon, desc }) => (
            <Link key={href} href={href}>
              <Card hover className="mb-2">
                <CardContent className="p-4 flex items-center gap-3">
                  <span className="text-2xl">{icon}</span>
                  <div>
                    <div className="font-medium text-slate-900 text-sm">{label}</div>
                    <div className="text-xs text-slate-500">{desc}</div>
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-300 ml-auto" />
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>

        {/* Exercices récents */}
        <div className="lg:col-span-2">
          <h2 className="font-semibold text-slate-900 mb-3">Derniers exercices</h2>
          {exercises.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center">
                <BookOpen className="w-10 h-10 text-slate-200 mx-auto mb-3" />
                <p className="text-slate-500 text-sm">Aucun exercice pour l'instant.</p>
                <Link href="/exercises" className="mt-4 inline-block">
                  <Button size="sm">Commencer mon parcours</Button>
                </Link>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {exercises.slice(0, 4).map((ex) => (
                <Card key={ex.id}>
                  <CardContent className="p-4 flex items-center gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-sm font-medium text-slate-900 truncate">{ex.topic}</span>
                        <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-medium">
                          Niv. {ex.difficulty}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 truncate">{ex.statement}</p>
                    </div>
                  </CardContent>
                </Card>
              ))}
              <Link href="/exercises">
                <Button variant="ghost" size="sm" className="w-full gap-2">
                  Voir tous mes exercices
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Points à améliorer */}
      {summary?.top_errors && summary.top_errors.length > 0 && (
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <AlertCircle className="w-5 h-5 text-amber-500" />
              <h2 className="font-semibold text-slate-900">Points à renforcer identifiés</h2>
            </div>
            <div className="flex flex-wrap gap-2">
              {summary.top_errors.map(({ type, count }) => (
                <div
                  key={type}
                  className="flex items-center gap-2 bg-amber-50 border border-amber-200 text-amber-900 px-3 py-1.5 rounded-xl text-sm"
                >
                  <span className="font-medium">{ERROR_TYPE_LABELS[type] || type}</span>
                  <span className="text-amber-700 text-xs font-bold">× {count}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
