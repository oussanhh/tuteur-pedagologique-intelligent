'use client';
import Link from 'next/link';
import {
  BookOpen, MessageSquare, TrendingUp, Shield, Zap, GraduationCap,
  ArrowRight, CheckCircle2, Sparkles, Users, Brain,
} from 'lucide-react';
import Button from '@/components/ui/Button';

const FEATURES = [
  {
    icon: MessageSquare,
    title: 'Explications adaptées',
    description: 'Chaque notion expliquée en 4 parties : définition, exemple résolu, erreur fréquente, question de vérification.',
    color: 'bg-violet-100 text-violet-600',
  },
  {
    icon: BookOpen,
    title: 'Exercices validés',
    description: 'Exercices générés avec SymPy pour garantir 95 % de solutions correctes. 4 niveaux de difficulté.',
    color: 'bg-cyan-100 text-cyan-600',
  },
  {
    icon: Brain,
    title: 'Correction intelligente',
    description: "Analyse le raisonnement de l'élève, identifie l'erreur précise (calcul, méthode, compréhension ou inattention).",
    color: 'bg-cyan-100 text-cyan-600',
  },
  {
    icon: TrendingUp,
    title: 'Aide progressive',
    description: "4 paliers d'aide : indice → piste → étape guidée → corrigé. La solution complète n'arrive qu'en dernier recours.",
    color: 'bg-violet-100 text-violet-600',
  },
  {
    icon: Shield,
    title: 'Sécurisé et confidentiel',
    description: "Anonymisation des données, détection d'injections, aucun nom transmis au modèle. Vos données restent vos données.",
    color: 'bg-violet-100 text-violet-600',
  },
  {
    icon: Users,
    title: 'Tableau de bord enseignant',
    description: "Importez vos cours, suivez la progression de votre classe, identifiez les erreurs fréquentes.",
    color: 'bg-violet-100 text-violet-600',
  },
];

const STEPS = [
  { step: '1', title: 'Demande une explication', description: "Pose ta question sur n'importe quelle notion de mathématiques." },
  { step: '2', title: 'Pratique avec des exercices', description: 'Génère un exercice adapté à ton niveau et essaie de le résoudre.' },
  { step: '3', title: 'Reçois une correction détaillée', description: 'Le tuteur analyse ton raisonnement et t\'explique précisément ton erreur.' },
  { step: '4', title: 'Progresse à ton rythme', description: 'Le système mémorise tes réussites et adapte la difficulté automatiquement.' },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-slate-950">
      {/* Navbar publique */}
      <header className="fixed top-0 left-0 right-0 z-50 bg-slate-950/95 backdrop-blur border-b border-slate-100">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5 font-bold text-slate-900">
            <div className="w-8 h-8 rounded-xl bg-violet-600 flex items-center justify-center">
              <GraduationCap className="w-5 h-5 text-slate-950" />
            </div>
            Tuteur IA
          </div>
          <div className="flex items-center gap-3">
            <Link href="/login">
              <Button variant="ghost" size="sm">Se connecter</Button>
            </Link>
            <Link href="/register">
              <Button size="sm">Commencer gratuitement</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="pt-32 pb-24 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 bg-violet-50 text-violet-700 px-4 py-2 rounded-full text-sm font-medium mb-6">
            <Sparkles className="w-4 h-4" />
            Tuteur pédagogique intelligent basé sur l'IA
          </div>

          <h1 className="text-5xl sm:text-6xl font-extrabold text-slate-900 mb-6 leading-tight">
            Comprends, pratique,
            <br />
            <span className="bg-gradient-to-r from-violet-600 to-cyan-500 bg-clip-text text-transparent">
              progresse vraiment.
            </span>
          </h1>

          <p className="text-xl text-slate-600 mb-10 max-w-2xl mx-auto leading-relaxed">
            Un tuteur qui explique à ton niveau, génère des exercices validés mathématiquement,
            et corrige ton raisonnement — pas seulement ton résultat.
          </p>

          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/register">
              <Button size="lg" className="gap-2">
                Commencer maintenant
                <ArrowRight className="w-5 h-5" />
              </Button>
            </Link>
            <Link href="/login?demo=true">
              <Button variant="outline" size="lg">
                Essayer avec un compte démo
              </Button>
            </Link>
          </div>

          <div className="flex items-center justify-center gap-6 mt-8 text-sm text-slate-500">
            {['Gratuit pour commencer', 'En français', 'Mathématiques collège & lycée'].map((t) => (
              <div key={t} className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-violet-500" />
                {t}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-24 bg-slate-50 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-slate-900 mb-4">Un vrai tuteur, pas un chatbot</h2>
            <p className="text-slate-600 max-w-2xl mx-auto">
              Conçu pour résoudre les trois problèmes de l'apprentissage autonome : adapter, fiabiliser, diagnostiquer.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ icon: Icon, title, description, color }) => (
              <div key={title} className="bg-slate-100 rounded-2xl p-6 border border-slate-100 shadow-sm hover:shadow-md transition-shadow">
                <div className={`w-10 h-10 rounded-xl ${color} flex items-center justify-center mb-4`}>
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-slate-900 mb-2">{title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Comment ça marche */}
      <section className="py-24 px-6">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-slate-900 mb-4">Comment ça marche</h2>
            <p className="text-slate-600">Une boucle d'apprentissage complète en 4 étapes.</p>
          </div>

          <div className="space-y-6">
            {STEPS.map(({ step, title, description }) => (
              <div key={step} className="flex gap-5 items-start">
                <div className="flex-shrink-0 w-10 h-10 rounded-full bg-violet-600 flex items-center justify-center text-slate-950 font-bold">
                  {step}
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 mb-1">{title}</h3>
                  <p className="text-slate-600 text-sm">{description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-24 bg-slate-100 border-y border-slate-200 px-6">
        <div className="max-w-2xl mx-auto text-center text-slate-900">
          <h2 className="text-3xl font-bold mb-4">Prêt à progresser ?</h2>
          <p className="mb-8 opacity-90">Crée ton compte gratuitement et commence à apprendre dès maintenant.</p>
          <Link href="/register">
            <Button variant="secondary" size="lg">
              Créer mon compte gratuit
              <ArrowRight className="w-5 h-5" />
            </Button>
          </Link>
        </div>
      </section>

      <footer className="py-10 border-t border-slate-100 text-center text-sm text-slate-500">
        <p>Tuteur Pédagogique Intelligent — Projet académique NLP · 2026</p>
        <p className="mt-1 text-xs">Données pseudonymisées · IA contrôlée · Mathématiques vérifiées par SymPy</p>
      </footer>
    </div>
  );
}
