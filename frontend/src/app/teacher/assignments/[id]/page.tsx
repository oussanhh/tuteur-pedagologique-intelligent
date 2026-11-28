'use client';
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { assignmentsApi } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import Link from 'next/link';
import {
  ArrowLeft,
  Sparkles,
  Plus,
  Send,
  Users,
  CheckCircle2,
  FileText,
} from 'lucide-react';

export default function TeacherAssignmentDetailPage() {
  const params = useParams();
  const assignmentId = params.id as string;

  const [assignment, setAssignment] = useState<any>(null);
  const [results, setResults] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [manualQuestion, setManualQuestion] = useState({ text: '', answer: '', points: 4 });
  const [showManual, setShowManual] = useState(false);

  const loadData = async () => {
    try {
      const [detail, res] = await Promise.all([
        assignmentsApi.getDetail(assignmentId),
        assignmentsApi.results(assignmentId).catch(() => null),
      ]);
      setAssignment(detail);
      setResults(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (assignmentId) loadData();
  }, [assignmentId]);

  const handleGenerateAIQuestion = async () => {
    setGenerating(true);
    try {
      await assignmentsApi.addAIQuestion(assignmentId, 2);
      await loadData();
    } catch (err: any) {
      alert(err.message || 'Erreur lors de la génération IA de la question');
    } finally {
      setGenerating(false);
    }
  };

  const handleAddManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualQuestion.text.trim()) return;

    try {
      await assignmentsApi.addManualQuestion(
        assignmentId,
        manualQuestion.text,
        manualQuestion.answer || undefined,
        manualQuestion.points
      );
      setManualQuestion({ text: '', answer: '', points: 4 });
      setShowManual(false);
      await loadData();
    } catch (err: any) {
      alert(err.message || 'Erreur lors de l’ajout manuel');
    }
  };

  const handlePublish = async () => {
    try {
      await assignmentsApi.publish(assignmentId);
      await loadData();
    } catch (err: any) {
      alert(err.message || 'Erreur publication');
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!assignment) {
    return <div className="py-8 text-center text-slate-500">Devoir non trouvé.</div>;
  }

  return (
    <div className="py-8 space-y-6">
      <Link href="/teacher/assignments">
        <Button variant="outline" size="sm">
          <ArrowLeft className="w-4 h-4 mr-1" /> Retour aux devoirs
        </Button>
      </Link>

      {/* En-tête du devoir */}
      <Card>
        <CardContent className="p-6 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{assignment.title}</h1>
              <p className="text-xs text-slate-500">
                Notion : <span className="font-semibold text-slate-700">{assignment.topic_name}</span> · Barème total : {assignment.max_score} pts
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`text-xs px-3 py-1 rounded-full font-bold ${
                  assignment.is_published
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {assignment.is_published ? 'Publié' : 'Brouillon'}
              </span>

              {!assignment.is_published && (
                <Button
                  size="sm"
                  onClick={handlePublish}
                  className="bg-lime-500 hover:bg-lime-600 text-slate-900 font-semibold"
                >
                  <Send className="w-3.5 h-3.5 mr-1" /> Publier
                </Button>
              )}
            </div>
          </div>
          {assignment.instructions && (
            <p className="text-sm bg-slate-50 p-3 rounded-xl text-slate-700">
              {assignment.instructions}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Liste des questions */}
      <Card>
        <CardContent className="p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900">
              Questions du devoir ({assignment.questions?.length || 0})
            </h2>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleGenerateAIQuestion}
                loading={generating}
                className="gap-1.5"
              >
                <Sparkles className="w-4 h-4 text-lime-600" />
                Générer question avec l'IA
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setShowManual(!showManual)}
                className="gap-1.5"
              >
                <Plus className="w-4 h-4" />
                Ajouter manuellement
              </Button>
            </div>
          </div>

          {showManual && (
            <form onSubmit={handleAddManual} className="bg-slate-50 p-4 rounded-xl space-y-3">
              <h3 className="text-xs font-bold text-slate-800">Ajout d'une question personnalisée</h3>
              <textarea
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-lime-500"
                rows={2}
                placeholder="Énoncé de la question..."
                value={manualQuestion.text}
                onChange={(e) => setManualQuestion({ ...manualQuestion, text: e.target.value })}
                required
              />
              <div className="grid grid-cols-2 gap-2">
                <Input
                  label="Réponse attendue"
                  placeholder="ex: x = 4"
                  value={manualQuestion.answer}
                  onChange={(e) => setManualQuestion({ ...manualQuestion, answer: e.target.value })}
                />
                <Input
                  label="Points"
                  type="number"
                  value={manualQuestion.points}
                  onChange={(e) => setManualQuestion({ ...manualQuestion, points: Number(e.target.value) })}
                />
              </div>
              <div className="flex gap-2">
                <Button size="sm" type="submit">Enregistrer la question</Button>
                <Button size="sm" variant="ghost" onClick={() => setShowManual(false)}>Annuler</Button>
              </div>
            </form>
          )}

          {assignment.questions?.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">
              Aucune question n'a été ajoutée. Cliquez sur "Générer question avec l'IA" ou ajoutez-en manuellement.
            </p>
          ) : (
            <div className="space-y-3">
              {assignment.questions.map((q: any, idx: number) => (
                <div key={q.id} className="p-4 rounded-xl border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span className="font-bold text-slate-800">Question {idx + 1}</span>
                    <span>{q.max_points} point(s)</span>
                  </div>
                  <p className="text-sm font-medium text-slate-800">{q.question_text}</p>
                  {q.expected_answer && (
                    <div className="text-xs text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-md">
                      Réponse attendue : {q.expected_answer}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Suivi des soumissions */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-slate-600" />
            <h2 className="text-lg font-bold text-slate-900">
              Soumissions de la classe ({results?.submissions?.length || 0})
            </h2>
          </div>

          {!results || results.submissions.length === 0 ? (
            <p className="text-sm text-slate-500 py-4">Aucun élève n'a encore soumis ce devoir.</p>
          ) : (
            <div className="space-y-2">
              {results.submissions.map((sub: any) => (
                <div
                  key={sub.submission_id}
                  className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between text-xs"
                >
                  <div>
                    <span className="font-bold text-slate-900 text-sm">{sub.student_name}</span>
                    <p className="text-slate-500">
                      Rendu le {sub.submitted_at ? new Date(sub.submitted_at).toLocaleDateString('fr-FR') : 'Non rendu'}
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="font-bold text-slate-900 text-sm">
                      {sub.total_score !== null ? `${sub.total_score} pts` : 'Non noté'}
                    </div>
                    <span className="text-[11px] bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full font-medium">
                      {sub.status}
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
