'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { assignmentsApi } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import MathAnswerField from '@/components/ui/MathAnswerField';
import Link from 'next/link';
import {
  ArrowLeft,
  Send,
  CheckCircle2,
  AlertCircle,
  FileText,
} from 'lucide-react';

export default function StudentAssignmentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const assignmentId = params.id as string;

  const [assignment, setAssignment] = useState<any>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submittedResult, setSubmittedResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!assignmentId) return;
    assignmentsApi
      .getDetail(assignmentId)
      .then((data) => {
        setAssignment(data);
        const initAnswers: Record<string, string> = {};
        data.questions?.forEach((q: any) => {
          initAnswers[q.id] = '';
        });
        setAnswers(initAnswers);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Impossible de charger le devoir.');
        setLoading(false);
      });
  }, [assignmentId]);

  const handleSubmit = async () => {
    setError('');
    const formatted = Object.entries(answers).map(([qid, ans]) => ({
      question_id: qid,
      answer: ans,
    }));

    setSubmitting(true);
    try {
      const res = await assignmentsApi.submit(assignmentId, formatted);
      setSubmittedResult(res);
    } catch (err: any) {
      setError(err.message || 'Erreur lors de la soumission du devoir.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (error || !assignment) {
    return (
      <div className="max-w-3xl mx-auto py-8 space-y-4">
        <Link href="/assignments">
          <Button variant="outline" size="sm">
            <ArrowLeft className="w-4 h-4 mr-1" /> Retour
          </Button>
        </Link>
        <div className="bg-red-50 text-red-700 p-4 rounded-xl">{error || 'Devoir introuvable'}</div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto py-8 space-y-6">
      <Link href="/assignments">
        <Button variant="outline" size="sm">
          <ArrowLeft className="w-4 h-4 mr-1" /> Retour à mes devoirs
        </Button>
      </Link>

      {/* En-tête du devoir */}
      <Card>
        <CardContent className="p-6 space-y-2">
          <h1 className="text-2xl font-bold text-slate-900">{assignment.title}</h1>
          <p className="text-xs text-slate-500">
            Notion : <span className="font-semibold text-slate-700">{assignment.topic_name}</span> · Barème total : {assignment.max_score} pts
          </p>
          {assignment.instructions && (
            <div className="bg-slate-50 p-3 rounded-xl text-xs text-slate-600 mt-2">
              <strong>Instructions :</strong> {assignment.instructions}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Résultat si déjà soumis */}
      {submittedResult ? (
        <Card className="border-emerald-300 bg-emerald-50/40">
          <CardContent className="p-6 text-center space-y-3">
            <CheckCircle2 className="w-12 h-12 text-emerald-600 mx-auto" />
            <h2 className="text-xl font-bold text-slate-900">Devoir soumis avec succès !</h2>
            <p className="text-sm text-slate-600">
              Score obtenu :{' '}
              <strong className="text-emerald-700 text-lg">
                {submittedResult.total_score} / {submittedResult.max_score}
              </strong>
            </p>
            <Link href="/assignments">
              <Button className="mt-2">Retour à la liste des devoirs</Button>
            </Link>
          </CardContent>
        </Card>
      ) : (
        /* Formulaire des questions */
        <div className="space-y-4">
          {assignment.questions?.map((q: any, idx: number) => (
            <Card key={q.id}>
              <CardContent className="p-6 space-y-3">
                <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
                  <span>Question {idx + 1}</span>
                  <span className="text-slate-400">{q.max_points} point(s)</span>
                </div>

                <p className="text-sm font-medium text-slate-900 bg-slate-50 p-3.5 rounded-xl border border-slate-100">
                  {q.question_text}
                </p>

                <div>
                  <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                    Ta réponse :
                  </label>
                  <MathAnswerField
                    value={answers[q.id] || ''}
                    onChange={(val) => setAnswers({ ...answers, [q.id]: val })}
                    disabled={submitting}
                  />
                </div>
              </CardContent>
            </Card>
          ))}

          {error && (
            <div className="bg-red-50 text-red-600 p-4 rounded-xl flex items-center gap-2 text-sm border border-red-200">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              {error}
            </div>
          )}

          <Button
            onClick={handleSubmit}
            loading={submitting}
            className="w-full bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold py-3 text-base shadow-sm"
          >
            <Send className="w-4 h-4 mr-2" />
            Soumettre mon devoir
          </Button>
        </div>
      )}
    </div>
  );
}
