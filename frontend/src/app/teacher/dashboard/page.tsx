'use client';
import { useEffect, useState } from 'react';
import { useAuthStore } from '@/lib/store';
import { teacherApi, type Class } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import Link from 'next/link';
import { Users, BookOpen, Download, Plus, AlertCircle, AlertTriangle } from 'lucide-react';
import { ERROR_TYPE_LABELS } from '@/lib/utils';

export default function TeacherDashboard() {
  const { user } = useAuthStore();
  const [classes, setClasses] = useState<Class[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [newClass, setNewClass] = useState({ name: '', level: '', academic_year: '' });
  const [creating, setCreating] = useState(false);
  const [dashboards, setDashboards] = useState<Record<string, any>>({});

  useEffect(() => {
    teacherApi
      .listClasses()
      .then(async (c) => {
        setClasses(c);
        setLoading(false);

        // Charger en parallèle les dashboards de classe
        const entries = await Promise.all(
          c.map(async (cls) => {
            try {
              const d = await teacherApi.classDashboard(cls.id);
              return [cls.id, d] as const;
            } catch {
              return [cls.id, null] as const;
            }
          })
        );
        const map: Record<string, any> = {};
        entries.forEach(([id, d]) => {
          if (d) map[id] = d;
        });
        setDashboards(map);
      })
      .catch(() => setLoading(false));
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      const cls = await teacherApi.createClass({
        name: newClass.name,
        level: newClass.level,
        academic_year: newClass.academic_year || undefined,
      });
      setClasses((prev) => [cls, ...prev]);
      setShowCreate(false);
      setNewClass({ name: '', level: '', academic_year: '' });
    } catch (err) {
      console.error(err);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="py-8 space-y-8">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Bonjour, {user?.display_name} 👋
          </h1>
          <p className="text-slate-500 mt-1">Tableau de bord enseignant</p>
        </div>
        <Button onClick={() => setShowCreate(!showCreate)} className="gap-2">
          <Plus className="w-4 h-4" />
          Nouvelle classe
        </Button>
      </div>

      {/* Créer une classe */}
      {showCreate && (
        <Card>
          <CardContent className="p-6">
            <h2 className="font-semibold text-slate-900 mb-4">Créer une classe</h2>
            <form onSubmit={handleCreate} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Nom de la classe"
                  value={newClass.name}
                  onChange={(e) => setNewClass((p) => ({ ...p, name: e.target.value }))}
                  placeholder="ex : 3ème A"
                  required
                />
                <Input
                  label="Niveau"
                  value={newClass.level}
                  onChange={(e) => setNewClass((p) => ({ ...p, level: e.target.value }))}
                  placeholder="ex : 3ème, Terminale"
                  required
                />
                <Input
                  label="Année scolaire (optionnel)"
                  value={newClass.academic_year}
                  onChange={(e) => setNewClass((p) => ({ ...p, academic_year: e.target.value }))}
                  placeholder="2026-2027"
                />
              </div>
              <div className="flex gap-3">
                <Button type="submit" loading={creating}>Créer la classe</Button>
                <Button type="button" variant="ghost" onClick={() => setShowCreate(false)}>Annuler</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Classes */}
      {loading ? (
        <div className="flex justify-center py-16">
          <div className="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : classes.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Users className="w-12 h-12 text-slate-200 mx-auto mb-4" />
            <p className="text-slate-500">Aucune classe créée pour l'instant.</p>
            <Button className="mt-4" onClick={() => setShowCreate(true)}>
              <Plus className="w-4 h-4" />
              Créer ma première classe
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {classes.map((cls) => {
            const dash = dashboards[cls.id];
            return (
              <Card key={cls.id} hover>
                <CardContent className="p-6">
                  <div className="flex items-start justify-between mb-4">
                    <div>
                      <h3 className="font-semibold text-slate-900">{cls.name}</h3>
                      <p className="text-sm text-slate-500">{cls.level} · {cls.subject}</p>
                    </div>
                    <div className="flex items-center gap-1 bg-slate-100 text-slate-600 px-3 py-1.5 rounded-full text-sm">
                      <Users className="w-4 h-4" />
                      {cls.student_count}
                    </div>
                  </div>

                  {/* Stats de la classe */}
                  {dash && (
                    <div className="space-y-3">
                      {/* Notions actives */}
                      {dash.topics?.length > 0 && (
                        <div>
                          <p className="text-xs font-medium text-slate-500 mb-2">Notions travaillées</p>
                          <div className="space-y-1.5">
                            {dash.topics.slice(0, 3).map((t: any) => (
                              <div key={t.code} className="flex items-center justify-between text-sm">
                                <span className="text-slate-700 truncate">{t.name}</span>
                                <div className="flex items-center gap-2">
                                  <span className="text-xs text-slate-400">{t.avg_success_rate}% réussite</span>
                                  <div className="w-16 bg-slate-100 rounded-full h-1.5">
                                    <div
                                      className="bg-violet-400 h-1.5 rounded-full"
                                      style={{ width: `${t.avg_success_rate}%` }}
                                    />
                                  </div>
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Erreurs fréquentes */}
                      {dash.top_errors?.length > 0 && (
                        <div>
                          <p className="text-xs font-medium text-slate-500 mb-2 flex items-center gap-1">
                            <AlertCircle className="w-3.5 h-3.5" />
                            Erreurs fréquentes
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {dash.top_errors.slice(0, 3).map((e: any) => (
                              <span key={e.type} className="text-xs bg-violet-50 text-violet-700 px-2 py-1 rounded-lg">
                                {e.label} · {e.count}×
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Alertes élèves en difficulté */}
                      {dash.alerts?.length > 0 && (
                        <div className="bg-amber-50 border border-amber-200 rounded-xl p-3">
                          <p className="text-xs font-semibold text-amber-800 mb-1.5 flex items-center gap-1.5">
                            <AlertTriangle className="w-3.5 h-3.5" />
                            Élèves à accompagner ({dash.alerts.length})
                          </p>
                          <div className="space-y-1">
                            {dash.alerts.slice(0, 3).map((a: any, idx: number) => (
                              <div key={`${a.student_pseudonym}-${a.topic_code}-${idx}`} className="text-xs text-amber-900 flex justify-between gap-2">
                                <span className="font-medium truncate">{a.student_pseudonym} · {a.topic_name}</span>
                                <span className="text-amber-700 flex-shrink-0">{a.dominant_error_label}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="mt-4 flex flex-wrap gap-2">
                    <Link href={`/teacher/classes/${cls.id}/students`} className="flex-1">
                      <Button variant="primary" size="sm" className="w-full gap-1.5">
                        <Users className="w-4 h-4" />
                        Élèves ({cls.student_count})
                      </Button>
                    </Link>
                    <Link href={`/teacher/courses?class=${cls.id}`}>
                      <Button variant="outline" size="sm" className="gap-1.5">
                        <BookOpen className="w-4 h-4" />
                        Cours
                      </Button>
                    </Link>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="gap-1.5"
                      onClick={() => teacherApi.exportClassCsv(cls.id).catch(console.error)}
                    >
                      <Download className="w-4 h-4" />
                      CSV
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
