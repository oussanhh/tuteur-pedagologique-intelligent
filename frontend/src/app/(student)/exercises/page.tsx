'use client';
import { useEffect, useState } from 'react';
import { useAuthStore } from '@/lib/store';
import {
  exercisesApi,
  learningPathApi,
  type Exercise,
  type MyExerciseItem,
  type LearningPath,
} from '@/lib/api';
import Card, { CardContent } from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import MathAnswerField from '@/components/ui/MathAnswerField';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import {
  BookOpen,
  Send,
  AlertCircle,
  CheckCircle2,
  Lightbulb,
  History,
  RotateCcw,
  Sparkles,
  Lock,
  Unlock,
  Award,
  ArrowRight,
} from 'lucide-react';
import { PALIER_LABELS } from '@/lib/utils';

type State = 'idle' | 'generating' | 'exercising' | 'submitting' | 'correcting';

const DEFAULT_TOPICS = [
  { code: 'equations_premier_degre', name: 'Équations du premier degré' },
  { code: 'theoreme_pythagore', name: 'Théorème de Pythagore' },
  { code: 'fractions', name: 'Fractions et calculs' },
  { code: 'developpement_factorisation', name: 'Développement et factorisation' },
  { code: 'theoreme_thales', name: 'Théorème de Thalès' },
  { code: 'probabilites', name: 'Probabilités simples' },
];

export default function ExercisesPage() {
  const { user } = useAuthStore();

  const [topicCode, setTopicCode] = useState(DEFAULT_TOPICS[0].code);
  const [topicName, setTopicName] = useState(DEFAULT_TOPICS[0].name);
  const [customTopic, setCustomTopic] = useState('');
  const [learningPath, setLearningPath] = useState<LearningPath | null>(null);

  const [state, setState] = useState<State>('idle');
  const [currentExercise, setCurrentExercise] = useState<Exercise | null>(null);
  const [answer, setAnswer] = useState('');
  const [correction, setCorrection] = useState('');
  const [hint, setHint] = useState('');
  const [hintLoading, setHintLoading] = useState(false);
  const [hintUsedInAttempt, setHintUsedInAttempt] = useState(false);
  const [palier, setPalier] = useState(1);
  const [history, setHistory] = useState<MyExerciseItem[]>([]);
  const [error, setError] = useState('');
  const [levelUpAlert, setLevelUpAlert] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const items = await exercisesApi.my();
      setHistory(items);
    } catch {
      // Ignorer si non disponible
    }
  };

  const loadPath = async (code: string, name: string) => {
    try {
      const path = await learningPathApi.start(code, name, user?.level);
      setLearningPath(path);
      return path;
    } catch (err: any) {
      console.error(err);
      return null;
    }
  };

  useEffect(() => {
    loadHistory();
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const qTopic = params.get('topic');
      if (qTopic) {
        const match = DEFAULT_TOPICS.find((t) => t.code === qTopic || t.name.toLowerCase() === qTopic.toLowerCase());
        if (match) {
          setTopicCode(match.code);
          setTopicName(match.name);
          loadPath(match.code, match.name);
          return;
        } else {
          const code = qTopic.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_');
          setTopicCode(code);
          setTopicName(qTopic);
          loadPath(code, qTopic);
          return;
        }
      }
    }
    loadPath(topicCode, topicName);
  }, []);

  const handleSelectTopic = async (code: string, name: string) => {
    setTopicCode(code);
    setTopicName(name);
    setCustomTopic('');
    setLevelUpAlert(null);
    await loadPath(code, name);
  };

  const handleCustomTopicSubmit = async () => {
    if (!customTopic.trim()) return;
    const code = customTopic.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_');
    const name = customTopic.trim();
    setTopicCode(code);
    setTopicName(name);
    setLevelUpAlert(null);
    await loadPath(code, name);
  };

  const handleGenerateForLevel = async (targetLevel?: number) => {
    setError('');
    setLevelUpAlert(null);
    setState('generating');

    const activeLevel = targetLevel || learningPath?.current_level || 1;

    try {
      const ex = await exercisesApi.generate({
        topic: topicName,
        difficulty: activeLevel,
        level: user?.level,
      });
      setCurrentExercise(ex);
      setAnswer('');
      setCorrection('');
      setHint('');
      setHintUsedInAttempt(false);
      setPalier(ex.current_palier || 1);
      setState('exercising');
      loadHistory();
    } catch (err: any) {
      setError(err.message || 'Erreur lors de la génération de l’exercice.');
      setState('idle');
    }
  };

  const handleRequestHint = async () => {
    if (!currentExercise?.assignment_id) return;
    setError('');
    setHintLoading(true);
    setHintUsedInAttempt(true);
    try {
      const res = await exercisesApi.requestHint(
        currentExercise.id,
        currentExercise.assignment_id
      );
      setHint(res.hint);
      setPalier(res.next_palier);
    } catch (err: any) {
      setError(err.message || 'Impossible de récupérer un indice.');
    } finally {
      setHintLoading(false);
    }
  };

  const handleSubmit = async () => {
    if (!answer.trim() || !currentExercise) return;
    if (!currentExercise.assignment_id) {
      setError('Identifiant d’exercice manquant. Veuillez en générer un nouveau.');
      return;
    }

    setState('submitting');
    setCorrection('⏳ Analyse pédagogique de ta réponse en cours...');

    let acc = '';
    exercisesApi.submitAnswer(
      currentExercise.id,
      currentExercise.assignment_id,
      answer,
      (chunk) => {
        acc += chunk;
        setCorrection(acc);
        setState('correcting');
      },
      async () => {
        setState('exercising');

        // Récupérer le statut réel de l'exercice depuis la base de données
        let isSuccess = false;
        try {
          const freshHistory = await exercisesApi.my();
          setHistory(freshHistory);
          const current = freshHistory.find((h) => h.assignment_id === currentExercise.assignment_id);
          if (current) {
            isSuccess = Boolean(current.is_success);
          } else {
            isSuccess =
              !acc.includes('❌') &&
              !acc.toLowerCase().includes('incorrect') &&
              (acc.includes('✅') || acc.toLowerCase().includes('correct') || acc.toLowerCase().includes('bravo') || acc.toLowerCase().includes('exactement') || acc.toLowerCase().includes('très bien') || acc.toLowerCase().includes('juste'));
          }
        } catch {
          isSuccess =
            !acc.includes('❌') &&
            !acc.toLowerCase().includes('incorrect') &&
            (acc.includes('✅') || acc.toLowerCase().includes('correct') || acc.toLowerCase().includes('bravo'));
        }

        try {
          const res = await learningPathApi.recordAttempt(topicCode, isSuccess, hintUsedInAttempt);
          setLearningPath(res);
          if (res.level_unlocked && res.new_level) {
            setLevelUpAlert(`🎉 Félicitations ! 2 réussites validées : Passage au Niveau ${res.new_level} (${res.current_level_label}) !`);
            // Génération de l'exercice du nouveau niveau
            setTimeout(() => {
              handleGenerateForLevel(res.new_level as number);
            }, 1200);
          }
        } catch (err) {
          console.error('Erreur enregistrement progression parcours', err);
        }
      },
      (err) => {
        setError(err);
        setState('exercising');
      }
    );
  };

  return (
    <div className="max-w-4xl mx-auto py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Parcours d'Exercices Adaptatifs</h1>
        <p className="text-slate-500 mt-1">
          Progression pédagogique pas-à-pas avec validation de maîtrise (2 réussites sans aide pour débloquer le niveau supérieur).
        </p>
      </div>

      {/* Sélection de notion */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-lime-500" />
            <h2 className="font-semibold text-slate-900">1. Choisis ta notion</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
            {DEFAULT_TOPICS.map((t) => (
              <button
                key={t.code}
                type="button"
                onClick={() => handleSelectTopic(t.code, t.name)}
                className={`p-3.5 rounded-xl border text-left text-sm font-medium transition-all cursor-pointer ${topicCode === t.code
                  ? 'border-lime-400 bg-lime-400 text-slate-950 font-bold shadow-md ring-2 ring-lime-400/30'
                  : 'border-slate-800 bg-[#161619] text-slate-200 hover:border-slate-700 hover:bg-[#202025]'
                  }`}
              >
                {t.name}
              </button>
            ))}
          </div>

          <div className="flex gap-2 pt-2">
            <Input
              value={customTopic}
              onChange={(e) => setCustomTopic(e.target.value)}
              placeholder="Ou saisir une autre notion (ex: trigonométrie, pourcentages)..."
              onKeyDown={(e) => e.key === 'Enter' && handleCustomTopicSubmit()}
              className="bg-[#161619] text-white placeholder-slate-500 border-slate-800"
            />
            <Button
              type="button"
              variant="secondary"
              onClick={handleCustomTopicSubmit}
              disabled={!customTopic.trim()}
              className="bg-slate-800 hover:bg-slate-700 text-white cursor-pointer"
            >
              Valider
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Progression et Niveaux du parcours */}
      <Card>
        <CardContent className="p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h3 className="font-bold text-slate-900 text-base">{learningPath?.topic_name || topicName}</h3>
              <p className="text-xs text-slate-500">
                Niveau actuel : <span className="font-semibold text-lime-600">Niv. {learningPath?.current_level || 1}</span> ({learningPath?.current_level_label || 'Application directe'})
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs bg-slate-100 px-3 py-1.5 rounded-full text-slate-700">
              <Sparkles className="w-3.5 h-3.5 text-amber-500" />
              <span>
                Réussites consécutives sans aide : <strong>{learningPath?.consecutive_no_hint_successes || 0}</strong> / {learningPath?.mastery_threshold || 2}
              </span>
            </div>
          </div>

          {/* Stepper des 4 niveaux */}
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            {(learningPath?.levels || [
              { level: 1, label: "Application directe", status: "available" },
              { level: 2, label: "Exercices multi-étapes", status: "locked" },
              { level: 3, label: "Synthèse de règles", status: "locked" },
              { level: 4, label: "Problèmes concrets", status: "locked" },
            ]).map((lvl: any) => {
              const currentLvl = learningPath?.current_level || 1;
              const isCurrent = lvl.level === currentLvl;
              const isPassed = lvl.status === 'passed';
              const isLocked = lvl.status === 'locked';

              return (
                <button
                  key={lvl.level}
                  type="button"
                  disabled={isLocked || state === 'generating'}
                  onClick={() => !isLocked && handleGenerateForLevel(lvl.level)}
                  className={`p-3.5 rounded-2xl border text-left transition-all ${isLocked ? 'cursor-not-allowed opacity-50 border-slate-800 bg-[#161619] text-slate-500' : 'cursor-pointer'
                    } ${isCurrent
                      ? 'border-lime-400 bg-lime-400/10 text-white shadow-sm ring-1 ring-lime-400/30'
                      : isPassed
                        ? 'border-emerald-500/40 bg-emerald-500/10 text-slate-200 hover:border-emerald-400'
                        : !isLocked
                          ? 'border-slate-700 bg-[#1e2024] text-slate-200 hover:border-lime-400'
                          : ''
                    }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-bold text-white">Niveau {lvl.level}</span>
                    {isPassed ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    ) : isLocked ? (
                      <Lock className="w-3.5 h-3.5 text-slate-500" />
                    ) : (
                      <Unlock className="w-3.5 h-3.5 text-lime-400" />
                    )}
                  </div>
                  <div className={`text-xs font-semibold mb-1 ${isLocked ? 'text-slate-400' : 'text-white'}`}>{lvl.label}</div>
                  <div className={`text-[11px] ${isLocked ? 'text-slate-500' : 'text-lime-300'}`}>
                    {isPassed ? 'Maîtrisé (cliquer pour rejouer)' : isLocked ? 'Verrouillé' : isCurrent ? 'Niveau actuel' : 'Débloqué (cliquer)'}
                  </div>
                </button>
              );
            })}
          </div>

          {levelUpAlert && (
            <div className="bg-lime-500/20 border border-lime-400 text-lime-300 rounded-xl p-3.5 flex items-center justify-between gap-3 animate-fade-in">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Award className="w-5 h-5 text-lime-400" />
                {levelUpAlert}
              </div>
              <Button size="sm" onClick={() => handleGenerateForLevel(learningPath?.current_level)}>
                Passer au niveau suivant <ArrowRight className="w-4 h-4 ml-1" />
              </Button>
            </div>
          )}

          <Button
            onClick={() => handleGenerateForLevel()}
            loading={state === 'generating'}
            className="w-full mt-2 bg-lime-400 hover:bg-lime-300 text-slate-950 font-bold py-3 text-sm cursor-pointer shadow-md"
            disabled={state === 'generating'}
          >
            <BookOpen className="w-4 h-4 mr-2" />
            Générer l'exercice (Niveau {learningPath?.current_level || 1})
          </Button>
        </CardContent>
      </Card>

      {/* Exercice en cours */}
      {currentExercise && (
        <Card>
          <CardContent className="p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-semibold text-slate-900">{currentExercise.topic}</h2>
                <p className="text-xs text-slate-500">
                  Niveau {currentExercise.difficulty} {currentExercise.sympy_verified && ' · ✓ Vérifié par calcul formel SymPy'}
                </p>
              </div>
              <span className={`palier-badge palier-${palier}`}>
                <Lightbulb className="w-3 h-3 mr-1" />
                {PALIER_LABELS[palier]}
              </span>
            </div>

            {/* Énoncé */}
            <div className="bg-slate-50 rounded-2xl p-4 border border-slate-100">
              <div className="prose-tuteur text-sm">
                <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
                  {currentExercise.statement}
                </ReactMarkdown>
              </div>
            </div>

            {/* Zone de saisie avec composant mathématique */}
            <div>
              <label className="text-sm font-medium text-slate-700 block mb-2">Ta réponse</label>
              <MathAnswerField value={answer} onChange={setAnswer} disabled={state === 'submitting'} />
              <p className="mt-2 text-xs text-slate-500">
                Tu peux saisir ta formule ou rédiger pas-à-pas ta démarche.
              </p>
            </div>

            {error && (
              <div className="flex items-center gap-2 text-sm text-red-600 bg-red-50 px-4 py-3 rounded-xl border border-red-200">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                {error}
              </div>
            )}

            <div className="flex flex-col sm:flex-row gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={handleRequestHint}
                loading={hintLoading}
                disabled={!currentExercise.assignment_id || hintLoading || state === 'submitting'}
                className="sm:w-auto bg-[#202025] hover:bg-[#2a2a30] text-slate-200 border border-slate-700 cursor-pointer"
              >
                <Lightbulb className="w-4 h-4 mr-1.5 text-amber-400" />
                Demander un indice
              </Button>
              <Button
                onClick={handleSubmit}
                loading={state === 'submitting'}
                disabled={!answer.trim() || state === 'submitting'}
                className="flex-1 bg-lime-400 hover:bg-lime-300 text-slate-950 font-bold cursor-pointer"
              >
                <Send className="w-4 h-4 mr-1.5" />
                Vérifier ma réponse
              </Button>
            </div>

            {/* Indice */}
            {hint && (
              <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 animate-fade-in">
                <div className="flex items-center gap-2 mb-2">
                  <Lightbulb className="w-4 h-4 text-amber-600" />
                  <span className="font-semibold text-sm text-amber-800">Indice pédagogique</span>
                </div>
                <div className="prose-tuteur text-sm text-slate-700">
                  <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
                    {hint}
                  </ReactMarkdown>
                </div>
              </div>
            )}

            {/* Correction */}
            {correction && (
              <div className="mt-2 bg-slate-50 border border-slate-200 rounded-2xl p-5 animate-fade-in">
                <div className="flex items-center gap-2 mb-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                  <span className="font-semibold text-slate-900">Analyse du tuteur</span>
                </div>
                <div className="prose-tuteur text-sm text-slate-700">
                  <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
                    {correction}
                  </ReactMarkdown>
                </div>
                <div className="mt-4 pt-3 border-t border-slate-200 flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => handleGenerateForLevel()}
                    disabled={state === 'generating' || state === 'submitting'}
                  >
                    <RotateCcw className="w-3.5 h-3.5 mr-1" />
                    Nouvel exercice de ce niveau
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Historique */}
      {history.length > 0 && (
        <Card>
          <CardContent className="p-6 space-y-3">
            <div className="flex items-center gap-2">
              <History className="w-4 h-4 text-slate-500" />
              <h2 className="font-semibold text-slate-900">Mes exercices récents</h2>
            </div>
            <div className="space-y-2">
              {history.slice(0, 5).map((item) => (
                <div
                  key={item.assignment_id}
                  className="w-full text-left p-3 rounded-xl border border-slate-200 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 truncate">
                      {item.topic} · Niveau {item.difficulty}
                    </div>
                    <div className="text-xs text-slate-500 truncate">{item.statement}</div>
                  </div>
                  <span
                    className={`text-xs font-medium px-2.5 py-1 rounded-full flex-shrink-0 ${item.is_success
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-slate-100 text-slate-600'
                      }`}
                  >
                    {item.is_success ? 'Réussi' : `Palier ${item.current_palier}`}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
