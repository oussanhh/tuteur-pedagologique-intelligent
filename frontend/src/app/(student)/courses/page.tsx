'use client';
import { useEffect, useState } from 'react';
import { coursesApi, type CourseItem } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import Link from 'next/link';
import {
  BookOpen,
  FileText,
  Download,
  Sparkles,
  GraduationCap,
  ArrowRight,
  CheckCircle2,
  Search,
  MessageSquare,
  Layers,
} from 'lucide-react';

export default function StudentCoursesPage() {
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [error, setError] = useState('');

  const loadCourses = async () => {
    try {
      setLoading(true);
      const data = await coursesApi.my();
      setCourses(data || []);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Impossible de charger vos cours.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCourses();
  }, []);

  const formatFileSize = (bytes: number) => {
    if (!bytes) return '0 Ko';
    const kb = bytes / 1024;
    if (kb < 1024) return `${Math.round(kb)} Ko`;
    return `${(kb / 1024).toFixed(1)} Mo`;
  };

  const filteredCourses = courses.filter((c) => {
    const q = searchQuery.toLowerCase();
    return (
      c.title.toLowerCase().includes(q) ||
      c.topic.toLowerCase().includes(q) ||
      c.class_name.toLowerCase().includes(q)
    );
  });

  return (
    <div className="max-w-5xl mx-auto py-8 space-y-6">
      {/* En-tête */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <BookOpen className="w-6 h-6 text-lime-600" />
            Mes Cours & Documents Pédagogiques
          </h1>
          <p className="text-slate-500 mt-1">
            Retrouvez tous les cours, leçons et fiches déposés par vos professeurs avec support RAG intelligent.
          </p>
        </div>
        <Link href="/exercises">
          <Button className="bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold gap-2">
            <GraduationCap className="w-4 h-4" />
            S'entraîner aux exercices
          </Button>
        </Link>
      </div>

      {/* Barre de recherche */}
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <Input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Rechercher un cours par titre, notion ou classe..."
            className="pl-9"
          />
        </div>
      </div>

      {/* Contenu */}
      {loading ? (
        <div className="flex justify-center py-20">
          <div className="w-8 h-8 border-2 border-lime-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : error ? (
        <Card>
          <CardContent className="p-6 text-center text-red-600">
            {error}
          </CardContent>
        </Card>
      ) : filteredCourses.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center text-slate-500 space-y-3">
            <BookOpen className="w-12 h-12 text-slate-300 mx-auto" />
            <h3 className="text-base font-semibold text-slate-700">Aucun cours trouvé</h3>
            <p className="text-sm max-w-md mx-auto text-slate-500">
              {searchQuery
                ? 'Aucun résultat pour cette recherche.'
                : 'Votre professeur n\'a pas encore publié de support de cours pour votre classe.'}
            </p>
            <Link href="/assistant">
              <Button variant="outline" size="sm" className="mt-2 gap-1.5">
                <MessageSquare className="w-4 h-4" />
                Poser une question à l'assistant
              </Button>
            </Link>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-6">
          {filteredCourses.map((course) => (
            <Card key={course.id} className="overflow-hidden border-slate-200 shadow-sm hover:border-slate-300 transition-all">
              <CardContent className="p-6 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-lime-100 text-lime-800">
                        {course.class_name}
                      </span>
                      <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                        Niveau : {course.level}
                      </span>
                      {course.is_indexed && (
                        <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" /> Indexé dans le RAG
                        </span>
                      )}
                    </div>
                    <h2 className="text-xl font-bold text-slate-900">{course.title}</h2>
                    <p className="text-xs text-slate-500">
                      Notion abordée : <span className="font-semibold text-slate-700">{course.topic}</span>
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <Link href={`/exercises?topic=${encodeURIComponent(course.topic)}`}>
                      <Button size="sm" className="bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold gap-1.5">
                        <Sparkles className="w-3.5 h-3.5" /> S'entraîner
                      </Button>
                    </Link>
                    <Link href="/assistant">
                      <Button size="sm" variant="outline" className="gap-1.5">
                        <MessageSquare className="w-3.5 h-3.5" /> Question
                      </Button>
                    </Link>
                  </div>
                </div>

                {course.description && (
                  <p className="text-sm text-slate-600 bg-slate-50 p-3 rounded-xl">
                    {course.description}
                  </p>
                )}

                {/* Documents rattachés */}
                <div className="pt-2 border-t border-slate-100 space-y-2">
                  <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
                    <Layers className="w-3.5 h-3.5 text-lime-600" />
                    Supports et fichiers du cours ({course.documents?.length || 0})
                  </h3>

                  {(!course.documents || course.documents.length === 0) ? (
                    <p className="text-xs text-slate-400 italic">Aucun fichier attaché.</p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {course.documents.map((doc) => (
                        <div
                          key={doc.id}
                          className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 transition-colors"
                        >
                          <div className="flex items-center gap-2.5 overflow-hidden">
                            <div className="w-8 h-8 rounded-lg bg-lime-50 flex items-center justify-center shrink-0">
                              <FileText className="w-4 h-4 text-lime-600" />
                            </div>
                            <div className="truncate">
                              <p className="text-xs font-semibold text-slate-800 truncate" title={doc.filename}>
                                {doc.filename}
                              </p>
                              <p className="text-[11px] text-slate-400">
                                {doc.file_type.toUpperCase()} · {formatFileSize(doc.file_size_bytes)}
                              </p>
                            </div>
                          </div>

                          <a
                            href={coursesApi.downloadUrl(doc.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-lime-700 hover:text-lime-800 hover:bg-lime-50 rounded-lg transition-colors ml-2 shrink-0"
                          >
                            <Download className="w-3.5 h-3.5" />
                            Télécharger
                          </a>
                        </div>
                      ))}
                    </div>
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
