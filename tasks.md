# Plan de dÃ©veloppement â€” Tuteur PÃ©dagogique Intelligent

## Verification status (2026-11-24)

- Local VS Code launch: backend Uvicorn startup and `/health` smoke check passed with temporary SQLite. Frontend production build passed in the prior verification run.
- Backend suite: 59 tests passed, including free-provider fallback, course access isolation, injection blocking, and fail-fast database startup.
- Free LLM: Gemini key is present and the backend reports Gemini configured. A live request timed out after 25 seconds in this environment; no provider response was verified. OpenRouter fallback is not configured.
- Local PostgreSQL: Windows PostgreSQL 18 is running on port 5433, but rejects the configured `tuteur` password. The PostgreSQL 18 server also lacks `vector.control` and `vector.dll`; install pgvector and reset/create the app role from pgAdmin before starting the full app.
- BGE-M3, its reranker, and neural Prompt Guard: optional code paths exist; model packages/weights are not installed and their real inference is not verified here.
- Langfuse: LiteLLM success tracing is wired when both Langfuse keys are set. A live trace is not verified because keys are absent.
- O1-O5 and the under-five-second target: require real learner/teacher data and latency measurements; no claim of passing these targets.

## Statut des phases

### Phase 1 â€” Analyse âœ…
- [x] Lecture complÃ¨te des deux PDF
- [x] Inspection du dÃ©pÃ´t existant
- [x] Matrice de traÃ§abilitÃ© BF/BNF/T/O (requirements.md)
- [x] Architecture cible dÃ©finie (architecture.md)

### Phase 2 â€” Conception âœ…
- [x] Architecture technique (architecture.md)
- [x] Structure du projet
- [x] SchÃ©ma de base de donnÃ©es (14 entitÃ©s)
- [x] Contrats API (FastAPI avec Pydantic)
- [x] Plan de dÃ©veloppement (tasks.md)

### Phase 3 â€” Fondations âœ…
- [x] Next.js 14 configurÃ©
- [x] FastAPI configurÃ©
- [x] Docker Compose (PostgreSQL + pgvector + backend + frontend)
- [x] Variables d'environnement (.env.example)

### Phase 4 â€” Authentification et donnÃ©es âœ…
- [x] ModÃ¨les SQLAlchemy (User, StudentProfile, TeacherProfile, Class, etc.)
- [x] JWT avec hashage bcrypt
- [x] ContrÃ´le d'accÃ¨s par rÃ´le
- [x] Comptes pseudonymes (BNF5)
- [x] Comptes de dÃ©monstration (is_demo=true)
- [x] Routes /auth/register, /auth/login, /auth/me

### Phase 5 â€” Interfaces âœ…
- [x] Landing page (page.tsx)
- [x] Page connexion (/login)
- [x] Page inscription (/register)
- [x] Dashboard Ã©lÃ¨ve
- [x] Assistant (chat SSE)
- [x] Exercices (gÃ©nÃ©ration + soumission)
- [x] Progression (visualisation BF7)
- [x] Dashboard enseignant
- [x] Gestion des cours (import documents)
- [x] Navbar responsive
- [x] Design system (Button, Input, Card, ChatMessage, ChatInput)

### Phase 6 â€” FonctionnalitÃ©s pÃ©dagogiques âœ…
- [x] BF1 : Explication en 4 parties (T4)
- [x] BF2 : Reformulation (T4)
- [x] BF3 : GÃ©nÃ©ration exercices 4 niveaux (T5)
- [x] BF4 : Ã‰valuation rÃ©ponse (T6 + T7)
- [x] BF5 : Classification erreur + commentaire Hattie (T8)
- [x] BF6 : Aide progressive 4 paliers (T8 + orchestrateur)
- [x] BF7 : Suivi progression avec RÃ¨gles 1 et 2
- [x] BF8 : Espace enseignant + dashboard classe

### Phase 7 â€” Intelligence artificielle âœ…
- [x] Passerelle LiteLLM (llm_gateway.py)
- [x] ModÃ¨les : Claude Sonnet (T4-T8), Haiku (T1-T2), Mistral (repli)
- [x] Routage T1 (classification) + T2 (entitÃ©s)
- [x] Orchestrateur pÃ©dagogique
- [x] Sortie JSON validÃ©e
- [x] Message LLM non configurÃ© explicite (jamais silencieux)

### Phase 8 â€” RAG âœ…
- [x] Import documents PDF (PyMuPDF)
- [x] Import documents DOCX (python-docx)
- [x] Extraction texte avec structure (titres)
- [x] DÃ©coupage ~300 mots
- [x] Embeddings BGE-M3
- [x] Stockage pgvector
- [x] Recherche sÃ©mantique (top 20)
- [x] Reranking (bge-reranker-v2-m3, top 4)
- [x] Isolation par classe (BNF5)

### Phase 9 â€” Correction avancÃ©e âœ…
- [x] T6 : Analyse sÃ©mantique (texte â†’ Ã©tapes SymPy)
- [x] T7 : VÃ©rification SymPy (premiÃ¨re Ã©tape incorrecte)
- [x] T7 : Classification erreur (few-shot)
- [x] T8 : Feedback par palier
- [x] Filtre de sortie (O4 : â‰¥95% rÃ©ponses â†’ indice d'abord)
- [x] ScÃ©nario 7x+2=3x+18 : erreur de mÃ©thode correctement identifiÃ©e

### Phase 10 â€” SÃ©curitÃ© âœ…
- [x] T9 : Anonymisation (Presidio + fallback regex)
- [x] T10 : DÃ©tection injection (rÃ¨gles dÃ©terministes + patterns)
- [x] Sanitisation entrÃ©es Ã©lÃ¨ve (balises <reponse_eleve>)
- [x] Rate limiting (Ã  configurer en production)
- [x] Validation fichiers uploadÃ©s
- [x] ClÃ©s API uniquement dans .env (jamais dans le code)

### Phase 11 â€” Finalisation âœ…
- [x] Tests unitaires (NLP, SymPy, rÃ¨gles de progression, filtre)
- [x] Tests d'intÃ©gration API
- [x] README complet
- [x] requirements.md, architecture.md, tasks.md
- [x] Docker Compose opÃ©rationnel
- [x] Comptes dÃ©mo + scÃ©nario de dÃ©monstration documentÃ©

## TÃ¢ches restantes (amÃ©liorations post-rendu)

- [ ] Cache des explications par notion/niveau (BNF2)
- [ ] RÃ©serve d'exercices prÃ©-gÃ©nÃ©rÃ©s (BNF2)
- [ ] MathLive pour la saisie de formules (BNF3)
- [ ] Llama Prompt Guard 2 neuronal (T10, nÃ©cessite GPU)
- [ ] Module d'Ã©valuation O1-O5 avec donnÃ©es rÃ©elles
- [ ] Langfuse pour le suivi LLM en production
- [ ] Tests complets de bout en bout (Playwright)
- [ ] Tests de charge
