'use client';
import { useEffect, useState } from 'react';
import { assignmentsApi, teacherApi, type AssignmentItem, type Class } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import Link from 'next/link';
import {
  FileText,
  Plus,
  Send,
  Calendar,
  Sparkles,
  Users,
  CheckCircle2,
  Clock,
  Eye,
} from 'lucide-react';

export default function TeacherAssignmentsPage() {
  const [assignments, setAssignments] = useState<AssignmentItem[]>([]);
  const [classes, setClasses] = useState<Class[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [creating, setCreating] = useState(false);

  const [form, setForm] = useState({
    class_id: '',
    title: '',
    topic_name: '',
    topic_code: '',
    description: '',
    instructions: '',
    due_date: '',
    max_score: 20,
  });

  const loadData = async () => {
    try {
      const [assList, clsList] = await Promise.all([
        assignmentsApi.listTeacher(),
        teacherApi.listClasses(),
      ]);
      setAssignments(assList);
      setClasses(clsList);
      if (clsList.length > 0 && !form.class_id) {
        setForm((prev) => ({ ...prev, class_id: clsList[0].id }));
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.class_id || !form.title.trim() || !form.topic_name.trim()) return;

    setCreating(true);
    try {
      const topic_code = form.topic_name.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_');
      await assignmentsApi.create({
        ...form,
        topic_code,
        due_date: form.due_date || undefined,
        max_score: Number(form.max_score),
      });
      setShowModal(false);
      setForm({
        class_id: classes[0]?.id || '',
        title: '',
        topic_name: '',
        topic_code: '',
        description: '',
        instructions: '',
        due_date: '',
        max_score: 20,
      });
      loadData();
    } catch (err: any) {
      alert(err.message || 'Erreur création du devoir');
    } finally {
      setCreating(false);
    }
  };

  const handlePublish = async (id: string) => {
    try {
      await assignmentsApi.publish(id);
      loadData();
    } catch (err: any) {
      alert(err.message || 'Erreur lors de la publication');
    }
  };

  return (
    <div className="py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Gestion des Devoirs & Évaluations</h1>
          <p className="text-slate-500 mt-1">
            Créez des devoirs, générez des questions avec l'IA et suivez les soumissions des élèves.
          </p>
        </div>
        <Button onClick={() => setShowModal(true)} className="gap-2">
          <Plus className="w-4 h-4" />
          Nouveau devoir
        </Button>
      </div>

      {/* Modal Création Devoir */}
      {showModal && (
        <Card className="border-lime-500/40 shadow-lg">
          <CardContent className="p-6">
            <h2 className="text-lg font-bold text-slate-900 mb-4">Créer un nouveau devoir</h2>
            <form onSubmit={handleCreate} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-semibold text-slate-600 block mb-1">Classe</label>
                  <select
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-lime-500"
                    value={form.class_id}
                    onChange={(e) => setForm({ ...form, class_id: e.target.value })}
                    required
                  >
                    {classes.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.level})
                      </option>
                    ))}
                  </select>
                </div>

                <Input
                  label="Titre du devoir"
                  placeholder="ex: Devoir maison : Équations & Problèmes"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  required
                />

                <Input
                  label="Notion mathématique"
                  placeholder="ex: Équations du premier degré"
                  value={form.topic_name}
                  onChange={(e) => setForm({ ...form, topic_name: e.target.value })}
                  required
                />

                <Input
                  label="Date limite de rendu"
                  type="date"
                  value={form.due_date}
                  onChange={(e) => setForm({ ...form, due_date: e.target.value })}
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-600 block mb-1">Consignes</label>
                <textarea
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-lime-500"
                  rows={2}
                  placeholder="Instructions à destination des élèves..."
                  value={form.instructions}
                  onChange={(e) => setForm({ ...form, instructions: e.target.value })}
                />
              </div>

              <div className="flex gap-2">
                <Button type="submit" loading={creating}>
                  Créer et configurer les questions
                </Button>
                <Button type="button" variant="outline" onClick={() => setShowModal(false)}>
                  Annuler
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Liste des devoirs */}
      {loading ? (
        <div className="flex justify-center py-16">
          <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : assignments.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-slate-500">
            <FileText className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <p>Aucun devoir n'a été créé pour le moment.</p>
            <Button onClick={() => setShowModal(true)} variant="secondary" className="mt-4">
              Créer mon premier devoir
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {assignments.map((a) => (
            <Card key={a.id} hover className="transition-all">
              <CardContent className="p-6 space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-bold text-slate-900 text-base">{a.title}</h3>
                    <p className="text-xs text-slate-500">
                      Notion : <span className="font-medium text-slate-700">{a.topic_name}</span>
                    </p>
                  </div>
                  <span
                    className={`text-xs px-2.5 py-1 rounded-full font-semibold ${
                      a.is_published
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {a.is_published ? 'Publié' : 'Brouillon'}
                  </span>
                </div>

                <div className="flex flex-wrap gap-4 text-xs text-slate-600 bg-slate-50 p-3 rounded-xl">
                  <div className="flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-slate-400" />
                    <span>{a.questions_count} question(s)</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Users className="w-4 h-4 text-slate-400" />
                    <span>{a.submissions_count} soumission(s)</span>
                  </div>
                  {a.due_date && (
                    <div className="flex items-center gap-1.5">
                      <Calendar className="w-4 h-4 text-slate-400" />
                      <span>À rendre : {new Date(a.due_date).toLocaleDateString('fr-FR')}</span>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                  <Link href={`/teacher/assignments/${a.id}`} className="flex-1">
                    <Button variant="outline" size="sm" className="w-full gap-1">
                      <Eye className="w-3.5 h-3.5" />
                      Détails & Questions
                    </Button>
                  </Link>

                  {!a.is_published && (
                    <Button
                      size="sm"
                      onClick={() => handlePublish(a.id)}
                      className="gap-1 bg-lime-500 hover:bg-lime-600 text-slate-900 font-semibold"
                    >
                      <Send className="w-3.5 h-3.5" />
                      Publier
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
