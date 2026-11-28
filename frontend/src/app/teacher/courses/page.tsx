'use client';
import { Suspense, useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'next/navigation';
import { teacherApi, coursesApi, teacherStudentsApi, type Class } from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import { Upload, FileText, CheckCircle, AlertCircle, Loader, BookOpen, Plus, Sparkles } from 'lucide-react';

type UploadStatus = 'idle' | 'uploading' | 'pending' | 'indexing' | 'indexed' | 'error';

function CoursesContent() {
  const searchParams = useSearchParams();
  const preselectedClassId = searchParams.get('class');

  const [classes, setClasses] = useState<Class[]>([]);
  const [selectedClassId, setSelectedClassId] = useState(preselectedClassId || '');
  const [courses, setCourses] = useState<any[]>([]);

  const [topic, setTopic] = useState('');
  const [title, setTitle] = useState('');
  const [level, setLevel] = useState('college');
  const [file, setFile] = useState<File | null>(null);
  const [uploadStatus, setUploadStatus] = useState<UploadStatus>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const [docId, setDocId] = useState<string | null>(null);

  // Exercices créés pour cette classe
  const [exercises, setExercises] = useState<any[]>([]);
  const [showAddEx, setShowAddEx] = useState(false);
  const [newEx, setNewEx] = useState({ statement: '', solution: '', difficulty: 1, topic: '' });
  const [creatingEx, setCreatingEx] = useState(false);

  const fileRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  const loadClassExercises = (cid: string) => {
    teacherStudentsApi.listExercises(cid).then(setExercises).catch(() => setExercises([]));
  };

  useEffect(() => {
    teacherApi.listClasses().then(setClasses).catch(console.error);
  }, []);

  useEffect(() => {
    if (selectedClassId) {
      coursesApi.classCourses(selectedClassId).then(setCourses).catch(() => setCourses([]));
      loadClassExercises(selectedClassId);
    }
  }, [selectedClassId]);

  useEffect(() => {
    if (docId && (uploadStatus === 'pending' || uploadStatus === 'indexing')) {
      pollRef.current = setInterval(async () => {
        try {
          const status = await coursesApi.documentStatus(docId);
          if (status.status === 'indexed') {
            setUploadStatus('indexed');
            setUploadMessage(`✓ Document indexé — ${status.chunk_count} passages créés.`);
            clearInterval(pollRef.current!);
            if (selectedClassId) {
              coursesApi.classCourses(selectedClassId).then(setCourses).catch(() => {});
            }
          } else if (status.status === 'error') {
            setUploadStatus('error');
            setUploadMessage("Erreur lors de l'indexation.");
            clearInterval(pollRef.current!);
          } else {
            setUploadStatus('indexing');
            setUploadMessage('Indexation en cours...');
          }
        } catch {
          clearInterval(pollRef.current!);
        }
      }, 3000);
    }
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, [docId, uploadStatus, selectedClassId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !selectedClassId || !topic.trim()) return;
    setUploadStatus('uploading');
    setUploadMessage('Envoi du fichier...');

    const formData = new FormData();
    formData.append('file', file);
    formData.append('class_id', selectedClassId);
    formData.append('topic', topic.trim());
    formData.append('title', title || file.name);
    formData.append('level', level);

    try {
      const res = await coursesApi.uploadDocument(formData);
      if (res.document_id) {
        setDocId(res.document_id);
        setUploadStatus('pending');
        setUploadMessage('Document reçu. Indexation en arrière-plan...');
      } else {
        throw new Error(res.detail || 'Erreur inconnue');
      }
    } catch (err: any) {
      setUploadStatus('error');
      setUploadMessage(err.message || "Erreur lors de l'envoi.");
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Gestion des cours</h1>
        <p className="text-slate-500 mt-1">Importez vos documents PDF ou Word pour alimenter le système RAG.</p>
      </div>

      {/* Sélection de classe */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <h2 className="font-semibold text-slate-900">Sélectionner une classe</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {classes.map((cls) => (
              <button
                key={cls.id}
                onClick={() => setSelectedClassId(cls.id)}
                className={`p-4 rounded-2xl border-2 text-left transition-all ${
                  selectedClassId === cls.id
                    ? 'border-violet-500 bg-violet-50'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className="font-medium text-slate-900 text-sm">{cls.name}</div>
                <div className="text-xs text-slate-500 mt-0.5">{cls.level} · {cls.student_count} élèves</div>
              </button>
            ))}
          </div>
          {classes.length === 0 && (
            <p className="text-sm text-slate-500">Créez d'abord une classe depuis le tableau de bord.</p>
          )}
        </CardContent>
      </Card>

      {/* Import de document */}
      {selectedClassId && (
        <Card>
          <CardContent className="p-6 space-y-5">
            <h2 className="font-semibold text-slate-900">Importer un document</h2>
            <p className="text-sm text-slate-600">
              Formats acceptés : PDF, DOCX. Le document sera automatiquement découpé et indexé pour le système RAG.
            </p>
            <form onSubmit={handleUpload} className="space-y-4">
              <div
                onClick={() => fileRef.current?.click()}
                className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-colors ${
                  file ? 'border-violet-400 bg-violet-50' : 'border-slate-300 hover:border-violet-300'
                }`}
              >
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.docx"
                  className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
                {file ? (
                  <div className="flex items-center justify-center gap-2 text-violet-700">
                    <FileText className="w-6 h-6" />
                    <span className="font-medium">{file.name}</span>
                    <span className="text-xs text-slate-400">({(file.size / 1024).toFixed(0)} Ko)</span>
                  </div>
                ) : (
                  <div className="text-slate-500">
                    <Upload className="w-10 h-10 mx-auto mb-3 text-slate-300" />
                    <p className="font-medium">Cliquez pour choisir un fichier</p>
                    <p className="text-xs mt-1">PDF ou DOCX, max 50 Mo</p>
                  </div>
                )}
              </div>

              <Input label="Notion associée" value={topic} onChange={(e) => setTopic(e.target.value)}
                placeholder="ex : équations du premier degré" required />
              <Input label="Titre du cours (optionnel)" value={title} onChange={(e) => setTitle(e.target.value)}
                placeholder="ex : Cours de mathématiques — Algèbre" />

              <div>
                <label className="text-sm font-medium text-slate-700 block mb-1.5">Niveau</label>
                <select
                  value={level}
                  onChange={(e) => setLevel(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-500"
                >
                  <option value="college">Collège</option>
                  <option value="lycee">Lycée</option>
                  <option value="universite">Université</option>
                </select>
              </div>

              {uploadStatus !== 'idle' && (
                <div className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm ${
                  uploadStatus === 'indexed' ? 'bg-violet-50 text-violet-700' :
                  uploadStatus === 'error' ? 'bg-red-50 text-red-700' : 'bg-cyan-50 text-cyan-700'
                }`}>
                  {(uploadStatus === 'uploading' || uploadStatus === 'pending' || uploadStatus === 'indexing') ? (
                    <Loader className="w-4 h-4 animate-spin" />
                  ) : uploadStatus === 'indexed' ? (
                    <CheckCircle className="w-4 h-4" />
                  ) : (
                    <AlertCircle className="w-4 h-4" />
                  )}
                  {uploadMessage}
                </div>
              )}

              <Button
                type="submit"
                loading={uploadStatus === 'uploading'}
                disabled={!file || !topic.trim() || ['uploading','pending','indexing'].includes(uploadStatus)}
                className="w-full"
              >
                <Upload className="w-4 h-4" />
                Importer le document
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Cours indexés */}
      {courses.length > 0 && (
        <div>
          <h2 className="font-semibold text-slate-900 mb-3">Cours indexés</h2>
          <div className="space-y-3">
            {courses.map((c) => (
              <Card key={c.id}>
                <CardContent className="p-4 flex items-center gap-3">
                  <BookOpen className="w-5 h-5 text-violet-500 flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="font-medium text-slate-900 text-sm truncate">{c.title}</div>
                    <div className="text-xs text-slate-500">{c.topic} · {c.level}</div>
                  </div>
                  {c.is_indexed && (
                    <span className="text-xs bg-violet-100 text-violet-700 px-2 py-1 rounded-full">Indexé</span>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Exercices créés pour cette classe */}
      {selectedClassId && (
        <Card>
          <CardContent className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-bold text-slate-900 text-base">Exercices de la classe</h2>
                <p className="text-xs text-slate-500">
                  Exercices créés manuellement par le professeur pour les élèves de cette classe ({exercises.length}).
                </p>
              </div>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setShowAddEx(!showAddEx)}
                className="gap-1.5"
              >
                <Plus className="w-4 h-4" />
                Ajouter un exercice
              </Button>
            </div>

            {showAddEx && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!newEx.statement.trim() || !newEx.solution.trim()) return;
                  setCreatingEx(true);
                  try {
                    await teacherStudentsApi.createExercise(selectedClassId, {
                      statement: newEx.statement,
                      solution: newEx.solution,
                      difficulty: Number(newEx.difficulty),
                      topic: newEx.topic.trim() || topic || 'mathematiques',
                    });
                    setNewEx({ statement: '', solution: '', difficulty: 1, topic: '' });
                    setShowAddEx(false);
                    loadClassExercises(selectedClassId);
                  } catch (err: any) {
                    alert(err.message || 'Erreur lors de la création de l’exercice');
                  } finally {
                    setCreatingEx(false);
                  }
                }}
                className="bg-slate-50 p-4 rounded-xl space-y-3 border border-slate-200"
              >
                <h3 className="text-xs font-bold text-slate-800">Nouvel exercice pour les élèves</h3>
                <textarea
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-lime-500 bg-white"
                  rows={2}
                  placeholder="Énoncé de l'exercice (ex: Résoudre 3x - 5 = 10)..."
                  value={newEx.statement}
                  onChange={(e) => setNewEx({ ...newEx, statement: e.target.value })}
                  required
                />
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <Input
                    label="Réponse finale exacte"
                    placeholder="ex: x = 5"
                    value={newEx.solution}
                    onChange={(e) => setNewEx({ ...newEx, solution: e.target.value })}
                    required
                  />
                  <Input
                    label="Notion"
                    placeholder="ex: équations du premier degré"
                    value={newEx.topic}
                    onChange={(e) => setNewEx({ ...newEx, topic: e.target.value })}
                  />
                  <div>
                    <label className="text-xs font-medium text-slate-700 block mb-1">Niveau difficulté</label>
                    <select
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none bg-white"
                      value={newEx.difficulty}
                      onChange={(e) => setNewEx({ ...newEx, difficulty: Number(e.target.value) })}
                    >
                      <option value={1}>Niv. 1 - Application directe</option>
                      <option value={2}>Niv. 2 - Multi-étapes</option>
                      <option value={3}>Niv. 3 - Synthèse de règles</option>
                      <option value={4}>Niv. 4 - Problème concret</option>
                    </select>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-1">
                  <Button type="button" variant="outline" size="sm" onClick={() => setShowAddEx(false)}>
                    Annuler
                  </Button>
                  <Button type="submit" size="sm" loading={creatingEx} className="bg-lime-500 hover:bg-lime-600 text-slate-900 font-bold">
                    Enregistrer l'exercice
                  </Button>
                </div>
              </form>
            )}

            {exercises.length === 0 ? (
              <p className="text-xs text-slate-400 italic py-2">
                Aucun exercice personnalisé créé pour cette classe pour le moment.
              </p>
            ) : (
              <div className="space-y-2">
                {exercises.map((ex) => (
                  <div key={ex.id} className="p-3 bg-white border border-slate-200 rounded-xl flex items-center justify-between">
                    <div>
                      <div className="text-sm font-semibold text-slate-900">{ex.statement}</div>
                      <div className="text-xs text-slate-500">
                        Réponse attendue : <code className="bg-slate-100 px-1 py-0.5 rounded text-slate-800">{ex.solution}</code> · Notion : {ex.topic} · Niv. {ex.difficulty}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default function CoursesPage() {
  return (
    <Suspense fallback={
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin" />
      </div>
    }>
      <CoursesContent />
    </Suspense>
  );
}
