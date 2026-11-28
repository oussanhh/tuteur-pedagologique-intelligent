'use client';
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { teacherStudentsApi } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Link from 'next/link';
import {
  Users,
  ArrowLeft,
  AlertTriangle,
  CheckCircle2,
  BookOpen,
  ChevronRight,
  TrendingUp,
  Plus,
  Trash2,
} from 'lucide-react';
import Input from '@/components/ui/Input';

interface StudentSummary {
  student_id: string;
  pseudonym: string;
  display_name: string;
  level: string;
  grade: string;
  total_exercises: number;
  total_successes: number;
  success_rate: number;
  topics_count: number;
  topics_acquired: number;
  last_activity: string | null;
  needs_help: boolean;
}

export default function ClassStudentsPage() {
  const params = useParams();
  const classId = params.classId as string;

  const [className, setClassName] = useState('');
  const [students, setStudents] = useState<StudentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [studentIdentifier, setStudentIdentifier] = useState('');
  const [adding, setAdding] = useState(false);

  const loadStudents = () => {
    if (!classId) return;
    setLoading(true);
    teacherStudentsApi
      .listStudents(classId)
      .then((data) => {
        setClassName(data.class_name);
        setStudents(data.students || []);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Impossible de charger la liste des élèves.');
        setLoading(false);
      });
  };

  useEffect(() => {
    loadStudents();
  }, [classId]);

  const handleAddStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!studentIdentifier.trim()) return;
    setAdding(true);
    try {
      await teacherStudentsApi.addStudent(classId, studentIdentifier.trim());
      setShowAddModal(false);
      setStudentIdentifier('');
      loadStudents();
    } catch (err: any) {
      alert(err.message || 'Erreur lors de l’inscription de l’élève.');
    } finally {
      setAdding(false);
    }
  };

  const handleRemoveStudent = async (studentId: string, name: string) => {
    if (!confirm(`Confirmer le retrait de l'élève « ${name} » de cette classe ?`)) return;
    try {
      await teacherStudentsApi.removeStudent(classId, studentId);
      loadStudents();
    } catch (err: any) {
      alert(err.message || 'Erreur lors du retrait de l’élève.');
    }
  };

  return (
    <div className="py-8 space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/teacher/dashboard">
          <Button variant="outline" size="sm">
            <ArrowLeft className="w-4 h-4 mr-1" />
            Retour au tableau de bord
          </Button>
        </Link>
      </div>

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Suivi des élèves {className ? `— ${className}` : ''}
          </h1>
          <p className="text-slate-500 mt-1">
            Consultez les dossiers individuels et identifiez les élèves ayant besoin d'accompagnement.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-2 bg-slate-100 text-slate-700 px-3.5 py-1.5 rounded-full text-sm">
            <Users className="w-4 h-4" />
            <span>{students.length} élève(s)</span>
          </div>
          <Button onClick={() => setShowAddModal(true)} className="gap-1.5 bg-lime-500 hover:bg-lime-600 text-slate-900 font-semibold text-sm">
            <Plus className="w-4 h-4" />
            Inscrire un élève
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="flex justify-center py-16">
          <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : error ? (
        <div className="bg-red-50 text-red-700 p-4 rounded-xl border border-red-200">{error}</div>
      ) : students.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-slate-500">
            Aucun élève inscrit dans cette classe pour le moment.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {students.map((st) => (
            <Card key={st.student_id} hover className="transition-all">
              <CardContent className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900 text-base">
                      {st.display_name || st.pseudonym}
                    </span>
                    <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
                      {st.pseudonym}
                    </span>
                    {st.needs_help && (
                      <span className="text-xs bg-amber-100 text-amber-800 font-semibold px-2.5 py-0.5 rounded-full flex items-center gap-1">
                        <AlertTriangle className="w-3 h-3" />
                        Accompagnement conseillé
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500">
                    Niveau : {st.level} {st.grade && `(${st.grade})`} · Dernière activité :{' '}
                    {st.last_activity ? new Date(st.last_activity).toLocaleDateString('fr-FR') : 'Aucune'}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-6 text-sm">
                  <div>
                    <div className="text-xs text-slate-400">Exercices</div>
                    <div className="font-bold text-slate-700">
                      {st.total_successes} / {st.total_exercises}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400">Taux de réussite</div>
                    <div className="font-bold text-slate-900 flex items-center gap-1">
                      <TrendingUp className="w-3.5 h-3.5 text-lime-600" />
                      {st.success_rate}%
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400">Notions acquises</div>
                    <div className="font-bold text-slate-700">
                      {st.topics_acquired} / {st.topics_count}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <Link href={`/teacher/classes/${classId}/students/${st.student_id}`}>
                      <Button size="sm" variant="secondary" className="gap-1">
                        Dossier complet <ChevronRight className="w-4 h-4" />
                      </Button>
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleRemoveStudent(st.student_id, st.display_name || st.pseudonym)}
                      className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors cursor-pointer"
                      title="Retirer de la classe"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Modal Inscription Élève */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl border border-slate-100">
            <div>
              <h2 className="text-lg font-bold text-slate-900">Inscrire un élève dans la classe</h2>
              <p className="text-xs text-slate-500 mt-1">
                Saisissez l'adresse email de l'élève, son pseudonyme ou son prénom.
              </p>
            </div>

            <form onSubmit={handleAddStudent} className="space-y-4">
              <Input
                label="Identifiant, email ou prénom de l'élève"
                placeholder="ex : eleve@demo.fr, eleve_1, Paul..."
                value={studentIdentifier}
                onChange={(e) => setStudentIdentifier(e.target.value)}
                required
                autoFocus
              />

              <div className="flex justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setShowAddModal(false)}
                  disabled={adding}
                >
                  Annuler
                </Button>
                <Button
                  type="submit"
                  loading={adding}
                  className="bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold"
                >
                  Inscrire
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
