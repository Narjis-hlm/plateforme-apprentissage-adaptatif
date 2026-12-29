# Plateforme d’apprentissage adaptatif (IA générative)

Projet fédérateur de **Ghizlane CHTIBI** et **Narjis HLIMI**.

Une plateforme web qui transforme les supports de cours (PDF) en contenus de révision personnalisés : quiz (QCM) et fiches générés par un LLM à partir des passages du cours, avec **la source (document, page) de chaque contenu**. Le parcours de chaque étudiant s’adapte à ses résultats.

## Fonctionnalités

- **Étudiant** : test de positionnement, quiz avec correction et explications, fiches de révision, parcours personnalisé, ressources recommandées, tableau de bord de progression.
- **Enseignant** : création des modules et des notions (avec prérequis), dépôt, consultation et suppression des documents de cours.
- **Administrateur** : gestion des comptes et des rôles (création, changement de rôle, désactivation).

## Architecture

Deux microservices REST, une interface Streamlit et deux bases de données, lancés par Docker Compose.

| Conteneur | Rôle | Port |
|---|---|---|
| `frontend` | Interface Streamlit (étudiant, enseignant, administrateur) | 8501 |
| `core-service` | FastAPI : authentification, rôles, notions, quiz, tentatives, maîtrise, parcours, tableau de bord | 8000 |
| `ai-service` | FastAPI : ingestion des PDF, RAG, génération de quiz et de fiches, recommandation | 8001 |
| `postgres` | PostgreSQL + pgvector : utilisateurs, notions, maîtrise, passages et embeddings | 5433 |
| `mongo` | MongoDB : quiz, fiches, tentatives, journal de génération | 27017 |

Le contrat d’interface est décrit en OpenAPI dans `docs/`, avec les schémas des bases de données.

## Prérequis

- Git et Docker Desktop (ou Docker Engine avec le plugin Compose).
- Une clé d’API Gemini (Google AI Studio).

## Lancement

1. Cloner le dépôt, puis copier le fichier de configuration :
   ```
   cp .env.example .env
   ```
2. Renseigner dans `.env` : `LLM_API_KEY`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` et `JWT_SECRET`. Pour générer un secret :
   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   Le fichier `.env` ne doit jamais être envoyé sur GitHub (il est ignoré par Git).
3. Lancer toute la plateforme en une commande :
   ```
   docker compose up --build
   ```
4. Créer le premier compte administrateur :
   ```
   docker compose exec core-service python create_admin.py admin@exemple.com MotDePasse123 "Administrateur"
   ```
5. Ouvrir **http://localhost:8501** et se connecter. L’administrateur crée ensuite les comptes enseignants depuis la page « Comptes ». Les étudiants peuvent créer eux-mêmes leur compte.

Les documentations interactives des API sont disponibles sur `http://localhost:8000/docs` (core-service) et `http://localhost:8001/docs` (ai-service) depuis la machine qui exécute Docker.

## Tests

```
cd core-service && pip install -r requirements.txt && pytest
cd ai-service   && pip install -r requirements.txt && pytest
```

Les tests sont exécutés automatiquement par GitHub Actions (`.github/workflows/ci.yml`) à chaque envoi sur `main` et à chaque pull request.

## Organisation du dépôt

```
core-service/   service métier (FastAPI)
ai-service/     service d’intelligence artificielle (FastAPI)
frontend/       interface Streamlit
docs/           contrat OpenAPI et schémas de données
docker-compose.yml
.env.example    modèle de configuration
```

## Notes

- Les PDF déposés doivent contenir du texte (les documents scannés ne sont pas pris en charge).
- Seul le port 8501 est exposé en dehors de la machine ; les autres ports ne sont accessibles que localement.
- Aucun modèle n’est entraîné : la plateforme appelle l’API d’un LLM existant, avec une sortie validée avant enregistrement.
