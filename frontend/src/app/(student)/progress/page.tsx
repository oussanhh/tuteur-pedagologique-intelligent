'use client';
import { useEffect, useState } from 'react';
import { progressApi, type ProgressEntry, type ProgressSummary } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import { TrendingUp, Award, AlertCircle, BookOpen, Star } from 'lucide-react';
import { ERROR_TYPE_LABELS, DIFFICULTY_LABELS } from '@/lib/utils';

export default function ProgressPage() {
  const [progresses, setProgresses] = useState<ProgressEntry[]>([]);
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      progressApi.my().catch(() => []),
      progressApi.summary().catch(() => null),
    ]).then(([p, s]) => {
      setProgresses(p as ProgressEntry[]);
      setSummary(s);
      setLoading(false);
    });
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Ma progression</h1>
        <p className="text-slate-500 mt-1">Suivi de tes résultats par notion.</p>
      </div>

      {/* Résumé global */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Notions travaillées', value: summary.topics_worked, icon: BookOpen },
            { label: 'Exercices réalisés', value: summary.total_exercises, icon: TrendingUp },
            { label: 'Notions acquises', value: summary.topics_acquired, icon: Award },
            { label: 'Taux de réussite', value: `${summary.global_success_rate}%`, icon: Star },
          ].map(({ label, value, icon: Icon }) => (
            <Card key={label}>
              <CardContent className="p-5">
                <Icon className="w-5 h-5 text-violet-500 mb-2" />
                <div className="text-2xl font-bold text-slate-900">{value}</div>
                <div className="text-xs text-slate-500">{label}</div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Erreurs récurrentes */}
      {summary?.top_errors && summary.top_errors.length > 0 && (
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center gap-2 mb-4">
              <AlertCircle className="w-5 h-5 text-violet-500" />
              <h2 className="font-semibold text-slate-900">Erreurs à travailler</h2>
            </div>
            <div className="space-y-2">
              {summary.top_errors.map(({ type, count }) => (
                <div key={type} className="flex items-center justify-between bg-violet-50 px-4 py-3 rounded-xl">
                  <span className="text-sm font-medium text-violet-800">
                    {ERROR_TYPE_LABELS[type] || type}
                  </span>
                  <span className="text-xs bg-violet-200 text-violet-800 px-2 py-1 rounded-full font-medium">
                    {count} fois
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Progression par notion */}
      {progresses.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <TrendingUp className="w-12 h-12 text-slate-200 mx-auto mb-4" />
            <p className="text-slate-500">Aucune progression enregistrée pour l'instant.</p>
            <p className="text-slate-400 text-sm mt-1">Commence par poser une question ou générer un exercice.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          <h2 className="font-semibold text-slate-900">Progression par notion</h2>
          {progresses.map((p) => (
            <Card key={p.topic_code}>
              <CardContent className="p-5">
                <div className="flex items-start justify-between mb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-medium text-slate-900">{p.topic_name}</h3>
                      {p.is_acquired && (
                        <span className="text-xs bg-violet-100 text-violet-700 px-2 py-0.5 rounded-full font-medium">
                          ✓ Acquis
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Niveau {p.current_level} · {DIFFICULTY_LABELS[p.current_level]}
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold text-slate-900">{p.success_rate}%</div>
                    <div className="text-xs text-slate-500">réussite</div>
                  </div>
                </div>

                {/* Barre de progression */}
                <div className="bg-slate-100 rounded-full h-2 mb-3">
                  <div
                    className="bg-gradient-to-r from-violet-500 to-cyan-500 h-2 rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, p.success_rate)}%` }}
                  />
                </div>

                <div className="flex gap-4 text-xs text-slate-500">
                  <span>{p.total_exercises} exercices</span>
                  <span>{p.total_successes} réussites</span>
                  <span>{p.consecutive_successes} réussites consécutives</span>
                </div>

                {/* Règle 1 : indicateur palier suivant */}
                {p.consecutive_successes > 0 && p.consecutive_successes < 3 && (
                  <div className="mt-2 text-xs text-violet-600 bg-violet-50 px-3 py-1.5 rounded-lg">
                    💪 {3 - p.consecutive_successes} réussite{3 - p.consecutive_successes > 1 ? 's' : ''} sans aide pour passer au niveau suivant
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
