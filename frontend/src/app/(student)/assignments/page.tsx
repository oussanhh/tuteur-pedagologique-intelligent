'use client';
import { useEffect, useState } from 'react';
import { assignmentsApi, type AssignmentItem } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Link from 'next/link';
import {
  FileText,
  Calendar,
  CheckCircle2,
  Clock,
  ArrowRight,
  BookOpen,
} from 'lucide-react';

export default function StudentAssignmentsPage() {
  const [assignments, setAssignments] = useState<AssignmentItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    assignmentsApi
      .listStudent()
      .then((data) => {
        setAssignments(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error(err);
        setLoading(false);
      });
  }, []);

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Mes Devoirs & Évaluations</h1>
        <p className="text-slate-500 mt-1">
          Consulte les devoirs assignés par tes professeurs, réponds aux questions et soumets ton travail.
        </p>
      </div>

      {loading ? (
        <div className="flex justify-center py-16">
          <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : assignments.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-slate-500">
            <FileText className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <p>Aucun devoir à rendre pour l'instant. Bravo !</p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {assignments.map((a) => {
            const isSubmitted = a.submission_status === 'submitted' || a.submission_status === 'graded';
            return (
              <Card key={a.id} hover className="transition-all">
                <CardContent className="p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <h2 className="font-bold text-slate-900 text-base">{a.title}</h2>
                      {isSubmitted ? (
                        <span className="text-xs bg-emerald-100 text-emerald-800 font-semibold px-2.5 py-0.5 rounded-full flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" /> Rendu
                        </span>
                      ) : (
                        <span className="text-xs bg-amber-100 text-amber-800 font-semibold px-2.5 py-0.5 rounded-full flex items-center gap-1">
                          <Clock className="w-3 h-3" /> À faire
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500">
                      Notion : <span className="font-medium text-slate-700">{a.topic_name}</span> · {a.questions_count} question(s)
                    </p>
                    {a.due_date && (
                      <p className="text-xs text-slate-400 flex items-center gap-1">
                        <Calendar className="w-3.5 h-3.5" />
                        Date limite : {new Date(a.due_date).toLocaleDateString('fr-FR')}
                      </p>
                    )}
                  </div>

                  <div className="flex items-center gap-3">
                    {a.my_score !== null && a.my_score !== undefined && (
                      <div className="text-right">
                        <div className="text-xs text-slate-400">Note obtenue</div>
                        <div className="font-bold text-slate-900 text-base">
                          {a.my_score} / {a.max_score}
                        </div>
                      </div>
                    )}

                    <Link href={`/assignments/${a.id}`}>
                      <Button
                        variant={isSubmitted ? 'outline' : 'primary'}
                        className={!isSubmitted ? 'bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold' : ''}
                      >
                        {isSubmitted ? 'Consulter mon devoir' : 'Commencer le devoir'}
                        <ArrowRight className="w-4 h-4 ml-1.5" />
                      </Button>
                    </Link>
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
