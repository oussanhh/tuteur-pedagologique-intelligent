'use client';
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { teacherStudentsApi } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Link from 'next/link';
import {
  ArrowLeft,
  User,
  CheckCircle2,
  AlertTriangle,
  History,
  BookOpen,
  Award,
} from 'lucide-react';

export default function StudentDossierPage() {
  const params = useParams();
  const classId = params.classId as string;
  const studentId = params.studentId as string;

  const [dossier, setDossier] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!classId || !studentId) return;
    teacherStudentsApi
      .studentDossier(classId, studentId)
      .then((data) => {
        setDossier(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Impossible de charger le dossier de l’élève.');
        setLoading(false);
      });
  }, [classId, studentId]);

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (error || !dossier) {
    return (
      <div className="py-8 space-y-4">
        <Link href={`/teacher/classes/${classId}/students`}>
          <Button variant="outline" size="sm">
            <ArrowLeft className="w-4 h-4 mr-1" /> Retour
          </Button>
        </Link>
        <div className="bg-red-50 text-red-700 p-4 rounded-xl">{error || 'Dossier introuvable'}</div>
      </div>
    );
  }

  const { student, global_stats, topics, recent_exercises } = dossier;

  return (
    <div className="py-8 space-y-6">
      <Link href={`/teacher/classes/${classId}/students`}>
        <Button variant="outline" size="sm">
          <ArrowLeft className="w-4 h-4 mr-1" /> Retour à la liste des élèves
        </Button>
      </Link>

      {/* Profil de l'élève */}
      <Card>
        <CardContent className="p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-full bg-lime-100 flex items-center justify-center text-lime-700 font-bold text-lg">
                <User className="w-6 h-6" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-slate-900">
                  {student.display_name || student.pseudonym}
                </h1>
                <p className="text-xs text-slate-500">
                  Pseudonyme : {student.pseudonym} · Niveau scolaire : {student.level}{' '}
                  {student.grade && `(${student.grade})`}
                </p>
              </div>
            </div>

            {/* Statistiques globales rapides */}
            <div className="grid grid-cols-3 gap-4 text-center">
              <div className="bg-slate-50 px-3 py-2 rounded-xl">
                <div className="text-xs text-slate-400">Exercices</div>
                <div className="font-bold text-slate-900">{global_stats.total_exercises}</div>
              </div>
              <div className="bg-slate-50 px-3 py-2 rounded-xl">
                <div className="text-xs text-slate-400">Taux réussite</div>
                <div className="font-bold text-lime-600">{global_stats.success_rate}%</div>
              </div>
              <div className="bg-slate-50 px-3 py-2 rounded-xl">
                <div className="text-xs text-slate-400">Notions acquises</div>
                <div className="font-bold text-slate-900">{global_stats.topics_acquired}</div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Progression détaillée par notion */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-lime-500" />
            <h2 className="font-bold text-slate-900">Progression par notion</h2>
          </div>

          {topics.length === 0 ? (
            <p className="text-slate-500 text-sm">Aucune activité enregistrée sur les notions pour cet élève.</p>
          ) : (
            <div className="space-y-3">
              {topics.map((t: any) => (
                <div
                  key={t.topic_code}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col md:flex-row md:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900 text-sm">{t.topic_name}</span>
                      {t.is_acquired ? (
                        <span className="text-[11px] bg-emerald-100 text-emerald-800 font-medium px-2 py-0.5 rounded-full flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" /> Acquis
                        </span>
                      ) : (
                        <span className="text-[11px] bg-amber-100 text-amber-800 font-medium px-2 py-0.5 rounded-full">
                          En cours (Niv. {t.current_level}/4)
                        </span>
                      )}
                    </div>
                    {t.recent_errors?.length > 0 && (
                      <p className="text-xs text-slate-500">
                        Erreurs récentes identifiées : {t.recent_errors.join(', ')}
                      </p>
                    )}
                  </div>

                  <div className="flex items-center gap-4 text-xs font-medium text-slate-700">
                    <div>
                      {t.total_successes} / {t.total_exercises} réussis ({t.success_rate}%)
                    </div>
                    <div className="w-24 bg-slate-200 h-2 rounded-full overflow-hidden">
                      <div
                        className="bg-lime-500 h-full rounded-full"
                        style={{ width: `${t.success_rate}%` }}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Historique des récentes tentatives */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex items-center gap-2">
            <History className="w-5 h-5 text-slate-600" />
            <h2 className="font-bold text-slate-900">Dernières tentatives d'exercices</h2>
          </div>

          {recent_exercises.length === 0 ? (
            <p className="text-slate-500 text-sm">Aucun historique d'exercice récent.</p>
          ) : (
            <div className="space-y-2">
              {recent_exercises.map((ex: any) => (
                <div
                  key={ex.assignment_id}
                  className="p-3 rounded-lg border border-slate-200 flex items-center justify-between text-xs"
                >
                  <div>
                    <span className="font-medium text-slate-800">
                      Tentative ({ex.attempt_count} essai(s))
                    </span>{' '}
                    · {new Date(ex.assigned_at).toLocaleDateString('fr-FR')}
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2 py-0.5 rounded-full font-medium ${
                        ex.is_success
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {ex.is_success ? 'Succès' : `Palier aide ${ex.current_palier}`}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
