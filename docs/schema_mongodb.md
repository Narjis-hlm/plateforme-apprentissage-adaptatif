#Collection quizzes (contenus générés)
{
  "_id": "…",
  "notion_id": 3,
  "difficulty": "medium",
  "created_at": "2026-…",
  "questions": [
    {
      "question": "…",
      "options": ["A", "B", "C", "D"],
      "correct_index": 1,
      "explanation": "…",
      "source": { "document": "cours_reseaux.pdf", "page": 12 }
    }
  ]
}

#Collection fiches (fiches de révision, et résumés en option)
{
  "_id": "…",
  "notion_id": 3,
  "type": "fiche",
  "content": {
    "definitions": ["…"],
    "key_points": ["…"],
    "common_mistakes": ["…"]
  },
  "sources": [{ "document": "cours_reseaux.pdf", "page": 12 }],
  "created_at": "2026-…"
}

#Collection attempts (tentatives)
{
  "_id": "…",
  "user_id": 7,
  "quiz_id": "…",
  "notion_id": 3,
  "is_placement": true,
  "answers": [{ "question_index": 0, "chosen_index": 2, "correct": false }],
  "score": 0.6,
  "created_at": "2026-…"
}

#Collection events (journal d'apprentissage pour le Learning Analytics)
{ "user_id": 7, "type": "quiz_started", "payload": { "notion_id": 3 }, "timestamp": "2026-…" }

#Collection generation_logs (indispensable pour mesurer le critère « 90 % de format valide »)
{
  "type": "quiz",
  "notion_id": 3,
  "valid_format": true,
  "retries": 1,
  "duration_ms": 12400,
  "model": "…",
  "created_at": "2026-…"
}

