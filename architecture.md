# Architecture Technique â€” Tuteur PÃ©dagogique Intelligent

## Vue d'ensemble

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  COUCHE 1 Â· INTERFACES                                  â”‚
â”‚  Next.js 14 + React + Tailwind CSS + KaTeX + MathLive  â”‚
â”‚  Application Ã©lÃ¨ve  â”‚  Tableau de bord enseignant       â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           â”‚ HTTPS / SSE
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  COUCHE 2 Â· API                                         â”‚
â”‚  FastAPI + Pydantic + JWT               â”‚
â”‚  /auth  /student  /teacher  /chat  /exercises  /courses â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           â”‚
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  COUCHE 3 Â· ORCHESTRATEUR PÃ‰DAGOGIQUE                   â”‚
â”‚  â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”  â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”  â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”  â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â” â”‚
â”‚  â”‚Garde-fousâ”‚  â”‚ Routeur  â”‚  â”‚ Modules  â”‚  â”‚ ModÃ¨le â”‚ â”‚
â”‚  â”‚ entrÃ©e   â”‚  â”‚ T1 Â· T2  â”‚  â”‚ T4 â†’ T8  â”‚  â”‚apprena â”‚ â”‚
â”‚  â”‚ T9 Â· T10 â”‚  â”‚          â”‚  â”‚          â”‚  â”‚  nt    â”‚ â”‚
â”‚  â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜  â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜  â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜  â””â”€â”€â”€â”€â”€â”€â”€â”€â”˜ â”‚
â”‚       Garde-fous sortie (T8 Â· BF6)                      â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           â”‚
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  COUCHE 4 Â· SERVICES IA                                 â”‚
  LiteLLM -> Gemini / OpenRouter (free-first); optional Claude / GPT / Ollama
â”‚  Moteur RAG : BGE-M3 â†’ pgvector â†’ bge-reranker-v2-m3   â”‚
â”‚  SymPy (vÃ©rificateur symbolique)                        â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           â”‚
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  COUCHE 5 Â· DONNÃ‰ES                                     â”‚
â”‚  PostgreSQL 16 + pgvector                               â”‚
â”‚  Comptes pseudonymes Â· Progression Â· Exercices validÃ©s  â”‚
â”‚  Index vectoriel des cours Â· Ingestion documentaire     â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

## Structure des rÃ©pertoires

```
tuteur/
â”œâ”€â”€ frontend/               # Next.js 14 (App Router)
â”‚   â”œâ”€â”€ src/
â”‚   â”‚   â”œâ”€â”€ app/            # Pages (route groups)
â”‚   â”‚   â”‚   â”œâ”€â”€ (public)/   # Landing, login, register
â”‚   â”‚   â”‚   â”œâ”€â”€ (student)/  # Dashboard Ã©lÃ¨ve
â”‚   â”‚   â”‚   â””â”€â”€ (teacher)/  # Dashboard enseignant
â”‚   â”‚   â”œâ”€â”€ components/     # Composants rÃ©utilisables
â”‚   â”‚   â”œâ”€â”€ lib/            # Utilitaires, API client
â”‚   â”‚   â”œâ”€â”€ hooks/          # Custom React hooks
â”‚   â”‚   â””â”€â”€ types/          # Types TypeScript
â”‚   â”œâ”€â”€ public/
â”‚   â”œâ”€â”€ tailwind.config.ts
â”‚   â””â”€â”€ package.json
â”‚
â”œâ”€â”€ backend/                # FastAPI
â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”œâ”€â”€ api/            # Routes FastAPI
â”‚   â”‚   â”œâ”€â”€ core/           # Config, security, database
â”‚   â”‚   â”œâ”€â”€ models/         # SQLAlchemy models
â”‚   â”‚   â”œâ”€â”€ schemas/        # Pydantic schemas
â”‚   â”‚   â”œâ”€â”€ services/       # Business logic
â”‚   â”‚   â”‚   â”œâ”€â”€ nlp/        # T1â€“T10 modules
â”‚   â”‚   â”‚   â”œâ”€â”€ rag/        # RAG pipeline
â”‚   â”‚   â”‚   â””â”€â”€ pedagogy/   # Orchestrateur
â”‚   â”‚   â”œâ”€â”€ prompts/        # Prompts stockÃ©s hors du code
â”‚   â”‚   â””â”€â”€ tests/
â”‚   â”œâ”€â”€ alembic/            # Migrations
â”‚   â”œâ”€â”€ requirements.txt
â”‚   â””â”€â”€ Dockerfile
â”‚
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ .env.example
â””â”€â”€ README.md
```

## Flux de donnÃ©es principal (correction d'une rÃ©ponse)

```
Ã‰lÃ¨ve soumet rÃ©ponse
       â†“
API reÃ§oit (JWT vÃ©rifiÃ©, identifiant pseudonyme)
       â†“
T9 anonymisation (Presidio + spaCy)
       â†“
T10 dÃ©tection injection (Prompt Guard + rÃ¨gles)
       â†“
T1 classification â†’ "rÃ©ponse Ã  corriger"
       â†“
Chargement exercice + solution depuis BDD
       â†“
T6 LLM â†’ texte Ã©lÃ¨ve converti en Ã©tapes SymPy
       â†“
T7 SymPy â†’ localise premiÃ¨re Ã©tape fausse
       â†“
T7 LLM few-shot â†’ type d'erreur (calcul/mÃ©thode/comprÃ©hension/inattention)
       â†“
T8 LLM â†’ commentaire adaptÃ© au palier actuel
       â†“
Filtre sortie â†’ bloque solution prÃ©maturÃ©e (si palier < 4)
       â†“
Mise Ã  jour progression (BF7)
       â†“
RÃ©ponse streamÃ©e (SSE) â†’ frontend
```
