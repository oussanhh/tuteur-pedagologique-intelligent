# Tuteur Pédagogique Intelligent

Tuteur IA pour les mathématiques — expliquer, pratiquer, progresser.

Projet académique NLP · Binôme : Soufiane Kelmous & Abdellah Elmir · Groupe 5ia G8/1 · 2026

---

## Outils du cahier des charges et lancement local

| Outil | Usage |
|-------|-------|
| Python 3.12 | Serveur FastAPI, orchestration NLP et SymPy (Partie 2, p. 11) |
| Node.js 20+ | Interface Next.js |
| PostgreSQL 16 + pgvector | Comptes, cours, progression et index RAG |
| Docker Compose | Empaquetage/deploiement portable facultatif ; non requis pour lancer le projet dans VS Code |

### 1. Configurer la base et les cles

A la racine du projet, copier `.env.example` vers `.env`, puis renseigner `GEMINI_API_KEY`. OpenRouter est un repli facultatif. Installer PostgreSQL 16 et pgvector sur la machine, demarrer PostgreSQL, puis creer la base et son extension :

```sql
CREATE ROLE tuteur WITH LOGIN PASSWORD 'tuteur_secret_changeme';
CREATE DATABASE tuteur_db OWNER tuteur;
\connect tuteur_db
CREATE EXTENSION vector;
```

Les identifiants de la base doivent correspondre a `POSTGRES_USER`, `POSTGRES_PASSWORD` et `POSTGRES_DB` dans `.env`.

Important : l'extension pgvector doit etre installee dans le serveur PostgreSQL avant `CREATE EXTENSION vector`; le paquet Python `pgvector` ne l'installe pas dans le serveur. Sur Windows, suivre les [instructions officielles pgvector pour Windows](https://github.com/pgvector/pgvector#installation-notes---windows). Si PostgreSQL n'ecoute pas sur le port 5432, ajuster le port dans `DATABASE_URL` et `DATABASE_URL_SYNC` dans `.env`.

Sur Windows, cette compilation demande Visual Studio 2022 C++ Build Tools et un terminal administrateur **x64 Native Tools Command Prompt**. Adapter le chemin `BuildTools` si Visual Studio utilise une autre edition :

```bat
call "C:\Program Files\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
set "PGROOT=C:\Program Files\PostgreSQL\18"
git clone --branch v0.8.7 https://github.com/pgvector/pgvector.git
cd pgvector
nmake /F Makefile.win
nmake /F Makefile.win install
```

Pour un compte `tuteur` deja present, se connecter avec un compte administrateur dans pgAdmin et executer `ALTER ROLE tuteur WITH LOGIN PASSWORD 'votre_mot_de_passe';`, puis `ALTER DATABASE tuteur_db OWNER TO tuteur;`. Mettre le meme mot de passe dans `POSTGRES_PASSWORD`, `DATABASE_URL` et `DATABASE_URL_SYNC` dans `.env`. Apres installation des fichiers serveur pgvector, activer l'extension dans `tuteur_db` avec `CREATE EXTENSION vector;`.

### 2. Lancer le backend dans un terminal VS Code

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m spacy download fr_core_news_md
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 3. Lancer le frontend dans un second terminal VS Code

```powershell
cd frontend
npm install
npm run dev
```

Interface : http://localhost:3000
API : http://localhost:8000
Documentation : http://localhost:8000/docs

Le chemin normal de developpement est donc PostgreSQL local, Uvicorn pour le backend Python et `npm run dev` pour le frontend. Docker Compose reste une option d empaquetage et de transfert. Il nest pas necessaire au lancement local.

---

## Variables d'environnement

Copiez `.env.example` → `.env` et renseignez les valeurs obligatoires.

| Variable | Obligatoire | Description |
|----------|-------------|-------------|
| `GEMINI_API_KEY` | Recommandée pour la démo | Clé Google AI Studio ; quota gratuit selon le modèle et le compte |
| `OPENROUTER_API_KEY` | Repli facultatif | Clé OpenRouter pour `openrouter/free` |
| `LLM_REQUEST_TIMEOUT_SECONDS` | Facultatif | Délai maximum d'un appel LLM avant de tenter le fournisseur suivant (30 secondes par défaut) |
| `SECRET_KEY` | Oui | Clé secrète JWT (min 32 caractères) |
| `POSTGRES_PASSWORD` | Oui | Mot de passe base de données |

**Sans clé API LLM**, l'application fonctionne mais les fonctionnalités IA affichent un message de configuration. Les tests unitaires, l'authentification, la base de données et l'interface restent entièrement opérationnels.

---

## Configuration des LLM

### Option gratuite recommandée : Gemini puis OpenRouter
Créer une clé dans [Google AI Studio](https://aistudio.google.com/app/apikey), puis l'ajouter à `.env` :
```
GEMINI_API_KEY=votre_cle
GEMINI_MAIN_MODEL=gemini/gemini-3.8-flash
GEMINI_FAST_MODEL=gemini/gemini-3.8-flash
LLM_PROVIDER_ORDER=gemini,openrouter,ollama
```
OpenRouter est un repli facultatif à configurer via OPENROUTER_API_KEY. Les quotas gratuits varient. Google peut utiliser les requêtes du niveau gratuit pour améliorer ses produits : utiliser des données de démonstration anonymisées.

### Fournisseurs payants facultatifs : Claude (hors ordre par défaut)
```
ANTHROPIC_API_KEY=sk-ant-...
LLM_MAIN_MODEL=claude-sonnet-4-5
LLM_FAST_MODEL=claude-haiku-4-5
```

### OpenAI GPT (hors ordre gratuit par défaut)
```
OPENAI_API_KEY=sk-...
OPENAI_MAIN_MODEL=gpt-4o
OPENAI_FAST_MODEL=gpt-4o-mini
```

### Option 4 : Mistral local via Ollama (gratuit, sans quota API)
```bash
# Installer Ollama : https://ollama.ai
ollama pull mistral
# Dans .env :
LLM_LOCAL_MODEL=ollama/mistral
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_ENABLED=true
```

## Traces des appels IA (optionnel)

LiteLLM envoie les appels reussis a Langfuse lorsque `LANGFUSE_PUBLIC_KEY` et `LANGFUSE_SECRET_KEY` sont toutes deux definies dans `.env`. `LANGFUSE_HOST` permet d'indiquer une instance auto-hebergee. Les traces enregistrent les prompts et les reponses.

## Apprentissage du modèle et classement

Conformément à la Partie 2, cette version utilise des consignes (prompts), la recherche dans les cours (RAG) et des outils comme SymPy ; elle ne fait pas de fine-tuning. Le modèle ne modifie donc pas ses poids à partir des conversations. La progression de l'élève peut toutefois ajuster la difficulté des exercices selon les réussites sans aide et les erreurs enregistrées.

Le reranker sert à ordonner les passages de cours récupérés par le RAG. Il ne classe pas les réponses générées par le LLM.

---

## Empaquetage Docker facultatif

Docker Compose peut servir a empaqueter et transporter les conteneurs pour une autre machine. Pour developper ou lancer l application, ouvrir le projet dans VS Code et utiliser PostgreSQL local, Uvicorn et `npm run dev` avec les commandes ci-dessus.
## Lancer les tests

### Tests unitaires (sans base de données, sans LLM)

```bash
cd backend

# Installer les dépendances de test
pip install pytest pytest-asyncio pytest-cov sympy

# Tests NLP, SymPy, règles de progression, filtre de sortie
pytest tests/test_nlp.py -v

# Tests API d'intégration (nécessite aiosqlite)
pip install aiosqlite
pytest tests/test_api.py -v

# Tous les tests avec couverture
pytest --cov=app --cov-report=html -v
```

---

## Comptes de démonstration

Ces comptes sont créés automatiquement au premier démarrage (`DEMO_MODE=true`).

| Rôle | Email | Mot de passe | Description |
|------|-------|--------------|-------------|
| Élève (collège) | `demo_eleve@tuteur.demo` | `Demo1234!` | Élève 1, 3ème — Classe 1 |
| Élève (lycée) | `demo_lycee@tuteur.demo` | `Demo1234!` | Élève 2, Terminale — Classe 2 |
| Enseignant | `demo_enseignant@tuteur.demo` | `Demo1234!` | Professeur 2 |

> ⚠️ Ces comptes sont clairement identifiés comme démo (`is_demo=true`). Ne les utilisez pas pour des données réelles.

---

## Scénario de démonstration (jury)

Ce parcours est entièrement fonctionnel avec une clé API LLM configurée.

1. **Connexion élève** : `demo_eleve@tuteur.demo` / `Demo1234!`
2. **Tableau de bord** : statistiques de progression, exercices récents
3. **Assistant** : taper *"Explique-moi les équations du premier degré"*
   → Le tuteur répond en 4 parties : définition, exemple, erreur fréquente, question
4. **Exercice** : naviguer vers Exercices → choisir "équations du premier degré", Niveau 1
   → L'exercice est généré et vérifié par SymPy
5. **Réponse incorrecte** : taper `10x = 16, donc x = 1.6`
   → Le système identifie l'erreur de méthode (3x changé de membre sans changer de signe)
   → Feedback au Palier 1 (indice) : ne révèle pas x = 4
6. **Deuxième tentative** : même erreur → Palier 2 (piste)
7. **Troisième tentative** : → Palier 3 (étape guidée)
8. **Connexion enseignant** : `demo_enseignant@tuteur.demo`
   → Tableau de bord : notions travaillées, erreurs fréquentes de la classe

---

## Fonctionnalités opérationnelles

### Avec LLM configuré ✅
- Explication en 4 parties (BF1) + reformulation (BF2)
- Génération d'exercices avec vérification SymPy (BF3, BNF1)
- Analyse sémantique de la réponse élève (T6)
- Identification de la première étape incorrecte par SymPy (T7)
- Classification de l'erreur en 4 catégories (T7)
- Feedback selon les 3 questions Hattie-Timperley (T8)
- Aide progressive sur 4 paliers avec filtre de sortie (BF6, O4)
- Anonymisation des données (T9)
- Détection d'injection de prompt (T10)

### Toujours opérationnel ✅
- Authentification JWT sécurisée
- Contrôle d'accès par rôle (élève/enseignant)
- Suivi de progression en base de données (BF7, Règles 1 et 2)
- Import de documents PDF/Word (extraction + découpage)
- Interface complète responsive (PWA)
- Tableau de bord enseignant
- Toutes les routes API (voir /docs)

### NLP local demande par la Partie 2

Le mode de base garde la recherche lexicale et les regles T10 pour eviter les telechargements automatiques. Pour activer la chaine prescrite BGE-M3 + reranker et le classifieur Meta Prompt Guard 2-86M dans le venv local :

```powershell
cd backend
.venv\Scripts\python.exe -m pip install torch==2.6.0+cpu --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python.exe -m pip install -r requirements-nlp-models.txt
```

Les poids BGE sont telecharges lors de la premiere indexation/recherche et les poids Prompt Guard a la premiere verification T10. Le modele Meta peut exiger l acceptation de sa licence Hugging Face. Ces telechargements sont separes de Docker et peuvent etre omis sur une machine aux ressources limitees, avec les replis documentes.

## Limitations restantes

- Cache T4 actif : 256 entrées maximum, six heures, en mémoire du processus ; il est perdu au redémarrage et non partagé entre plusieurs workers.
- La réserve d’exercices validés se réapprovisionne en arrière-plan après une génération, mais elle n’est pas pré-remplie au démarrage ; `EXERCISE_POOL_TARGET=0` désactive ce réapprovisionnement.
- Langfuse trace les appels LiteLLM lorsque `LANGFUSE_PUBLIC_KEY` et `LANGFUSE_SECRET_KEY` sont renseignées. Les traces contiennent les prompts et réponses ; garde des données de démonstration anonymisées ou utilise une instance Langfuse auto-hébergée.
- Llama Prompt Guard 2 est integre en option ; ses dependances et poids doivent etre installes pour activer le classifieur.
- MathLive est intégré à la page exercices.
- Les tests O1-O5 nécessitent des données réelles d'apprenants.

---

## Architecture

Voir `architecture.md` pour le schéma complet en 5 couches.

```
Couche 1 : Next.js 14 (React, Tailwind, KaTeX)
Couche 2 : FastAPI + JWT + SSE
Couche 3 : Orchestrateur pédagogique (T1-T10)
Couche 4 : LiteLLM + BGE-M3 + SymPy
Couche 5 : PostgreSQL 16 + pgvector
```

---

## Exigences couvertes

| Réf. | Exigence | Statut |
|------|----------|--------|
| BF1 | Expliquer une notion | ✅ |
| BF2 | Reformuler | ✅ |
| BF3 | Générer des exercices | ✅ |
| BF4 | Évaluer la réponse | ✅ |
| BF5 | Expliquer l'erreur | ✅ |
| BF6 | Aide progressive (4 paliers) | ✅ |
| BF7 | Suivi de progression | ✅ |
| BF8 | Espace enseignant | ✅ |
| T1-T10 | 10 sous-taches NLP | Partiel : T10 neuronal et T3 vectoriel optionnels, O1-O5 a mesurer |
| BNF1 | Fiabilite (SymPy + contexte de cours) | Partiel : BGE-M3 optionnel |
| BNF2 | Rapidite (SSE, cache, reserve) | Partiel : delai < 5 s non mesure, reserve non prechauffee au demarrage |
| BNF3 | Simplicité (PWA) | ✅ |
| BNF4 | Langue française | ✅ |
| BNF5 | Confidentialité | ✅ |
| BNF6 | Securite | Partiel : regles actives, Prompt Guard 2 optionnel |
| BNF7 | Évolutivité | ✅ |
