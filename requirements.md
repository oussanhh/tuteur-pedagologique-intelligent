# Exigences — Tuteur Pédagogique Intelligent

## Matrice de traçabilité des exigences

| Réf. | Exigence | Sous-tâches | Objectifs | Priorité |
|------|----------|-------------|-----------|----------|
| BF1 | Expliquer une notion (4 parties : définition, exemple, erreur fréquente, question) | T1, T2, T3, T4 | O1 | Essentielle |
| BF2 | Reformuler l'explication | T1, T4 | O1 | Essentielle |
| BF3 | Générer des exercices (4 niveaux, avec solution et erreurs probables) | T1, T2, T5 | O2 | Essentielle |
| BF4 | Évaluer la réponse (raisonnement, pas seulement résultat) | T1, T6, T7 | O3 | Essentielle |
| BF5 | Expliquer l'erreur (4 catégories, 3 questions Hattie-Timperley) | T7, T8 | O3 | Essentielle |
| BF6 | Aide progressive (4 paliers, déclencheurs contrôlés côté backend) | T8 | O4 | Essentielle |
| BF7 | Suivi de progression (réussites, erreurs récurrentes, règles d'avancement) | — | O5 | Importante |
| BF8 | Espace enseignant (import cours, suivi classe, génération exercices) | T3 (RAG) | — | Importante |
| BNF1 | Fiabilité — RAG + SymPy | T3, T5, T6, T7 | O2, O3 | — |
| BNF2 | Rapidité — SSE streaming < 5 s | — | — | — |
| BNF3 | Simplicité — PWA responsive | — | — | — |
| BNF4 | Langue — français | — | — | — |
| BNF5 | Confidentialité — pseudonymes + anonymisation | T9 | — | — |
| BNF6 | Sécurité — injection prompt + validation sorties | T10 | — | — |
| BNF7 | Évolutivité — LiteLLM + prompts externes + vérificateurs par matière | — | — | — |

## Objectifs mesurables

| Réf. | Objectif | Indicateur | Cible |
|------|----------|------------|-------|
| O1 | Exactitude des explications | % correct sur 50 exemples (éval. enseignant) | ≥ 90 % |
| O2 | Validité des exercices | % solution juste sur 100 exercices | ≥ 95 % |
| O3 | Qualité correction | Accord enseignant sur verdict + type erreur, 50 copies | ≥ 85 % |
| O4 | Réflexion autonome | % demandes solution → indice d'abord | ≥ 95 % |
| O5 | Progression | Score avant/après, ≥ 10 apprenants | Hausse |

## Dix sous-tâches NLP

| Réf. | Sous-tâche | Modèle/Outil | Besoin |
|------|-----------|--------------|--------|
| T1 | Classification d'intention | Claude Haiku | BF1–BF6 |
| T2 | Extraction entités + liaison programme | Claude Haiku + BGE-M3 | BF1, BF3 |
| T3 | Recherche sémantique RAG | BGE-M3 + pgvector + reranker | BF1, BNF1 |
| T4 | Génération explications + reformulation | Claude Sonnet + T3 | BF1, BF2 |
| T5 | Génération exercices | Claude Sonnet + SymPy | BF3 |
| T6 | Analyse sémantique (texte → expressions) | Claude Sonnet + SymPy | BF4 |
| T7 | Évaluation réponse + classification erreur | SymPy + Claude Sonnet | BF4, BF5 |
| T8 | Génération feedback contrôlé | Claude Sonnet + filtre sortie | BF5, BF6 |
| T9 | Anonymisation | Presidio + spaCy fr_core_news_md | BNF5 |
| T10 | Détection injection prompt | Llama Prompt Guard 2 + règles | BNF6 |
