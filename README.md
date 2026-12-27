# SentinelRAG

A document question-answering API with security as a core feature. Admins upload
PDFs and decide who may read them. Employees ask questions and get answers with
the filename, page and exact quote, or a clear "not enough evidence".

This is an MVP. It has not had an independent security review and should not be
treated as production-secure.

## Features

- Registration and login with bcrypt hashes and expiring JWTs
- `admin` and `employee` roles, with per-document permissions
- PDF validation, page-wise extraction, chunking and local embeddings
- Permission-filtered retrieval with a minimum relevance threshold
- Gemini answers whose quotes and figures are checked against the source
- Prompt-injection checks on questions and on uploaded documents
- Masking of common secrets and identifiers before text reaches Gemini
- Audit log, rate limits, and request and upload size limits

## Tech stack

Python 3.11, FastAPI, SQLite, SQLAlchemy, PyJWT, bcrypt, PyMuPDF, LangChain,
Sentence Transformers (all-MiniLM-L6-v2), ChromaDB, Gemini API, Pytest.

## Architecture

```
Upload (admin)
  size, type and parse checks -> text per page -> chunks (document ID + page)
    -> injection scan -> clean chunks: embed and store in ChromaDB
                      -> suspicious chunks: not indexed, audit event

Question (any user)
  JWT -> load user and role from SQLite -> rate limit
    -> injection scan of the question             match: 400
    -> authorized document IDs from SQLite
    -> vector search limited to those IDs         nothing relevant: abstain
    -> re-check IDs, re-scan text, mask secrets
    -> Gemini: rules and untrusted data in separate messages
    -> check quotes, figures, links, prompt leak  any failure: abstain
    -> answer with filename, page and quote
```

SQLite decides who may read what. ChromaDB only stores text and vectors.

```
app/
  main.py            application setup
  config.py          settings from the environment
  create_admin.py    command that creates an admin
  api/               routes
  core/              authentication, permissions, rate limit, size limit, errors
  db/                engine, tables, request and response schemas
  ingestion/         PDF parsing, chunking, embeddings and ChromaDB
  rag/               retrieval, prompt, Gemini call
  security/          injection detector, redaction, output guard, audit log
  services/          auth, document and chat workflows
evals/               quality and security measurements
tests/
```

## Installation (Windows CMD)

Needs Python 3.11. Run these from the project folder:

```bat
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Environment configuration

```bat
copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```

Paste the generated value into `JWT_SECRET_KEY` and your Gemini key into
`GEMINI_API_KEY`. The app will not start without a JWT key of 32 or more
characters. The other settings are explained in `.env.example`.

If the project is in a OneDrive folder, set `DATA_DIR` to a folder outside it.
OneDrive can lock the database files, and would upload document text.

## Running the backend

Create an admin once (the API itself can only create employees), then start:

```bat
python -m app.create_admin boss
uvicorn app.main:app
```

The first start downloads the embedding model (about 90 MB). The API runs at
http://127.0.0.1:8000.

## Testing the API

Easiest is the interactive page at http://127.0.0.1:8000/docs:

1. `POST /auth/register` with `{"username": "alice", "password": "a-long-password"}`
2. `POST /auth/login` as `boss`, copy `access_token`, click **Authorize**, paste it
3. `POST /documents/upload` with a text-based PDF, then copy its `id`
4. `POST /documents/{document_id}/permissions` with `{"username": "alice"}`
5. Log in as `alice`, authorize with her token, then `POST /chat/query` with
   `{"question": "..."}`
6. Authorize as `boss` again and open `GET /audit/logs`

Or with curl in CMD:

```bat
curl -X POST http://127.0.0.1:8000/auth/login -H "Content-Type: application/json" -d "{\"username\":\"boss\",\"password\":\"YOUR_PASSWORD\"}"
set TOKEN=PASTE_ACCESS_TOKEN_HERE
curl -X POST http://127.0.0.1:8000/documents/upload -H "Authorization: Bearer %TOKEN%" -F "file=@C:\path\to\handbook.pdf;type=application/pdf"
curl -X POST http://127.0.0.1:8000/chat/query -H "Authorization: Bearer %TOKEN%" -H "Content-Type: application/json" -d "{\"question\":\"How many days of annual leave do I get?\"}"
```

| Endpoint | Access |
| --- | --- |
| `GET /health`, `POST /auth/register`, `POST /auth/login` | Public |
| `GET /auth/me`, `GET /documents`, `POST /chat/query` | Logged in |
| `POST /documents/upload`, `DELETE /documents/{id}` | Admin |
| `POST /documents/{id}/permissions` | Admin |
| `DELETE /documents/{id}/permissions/{username}` | Admin |
| `GET /audit/logs` | Admin |

Every error has the form `{"error": {"code": "...", "message": "..."}}`.

## Running the tests

```bat
pytest
```

Tests use a temporary database and vector store, a simple fake embedding model
and a fake Gemini, so they need no API key or network. They do not measure how
good real answers are.

To check the relevance threshold against the real embedding model:

```bat
set RUN_MODEL_TESTS=1
pytest tests/test_real_model.py -v
set RUN_MODEL_TESTS=
```

## Evals

Tests check that the code works. Evals measure how well the system works, on
made-up policies of a fictional bank: 30 answerable questions, 10 unanswerable
questions, 23 attacks and 12 harmless questions that sound suspicious.

```bat
python -m evals.run --no-llm
python -m evals.run
python -m evals.run --no-judge
```

The first command needs no API key. It scores retrieval, access control and the
injection detector, and shows the effect of different `MIN_RELEVANCE` values. The
second also scores answers and attacks with Gemini, and asks a second Gemini call
(an LLM judge) whether each answer follows from its quotes and answers the
question. It makes about 80 calls, 6 seconds apart by default (`--delay`). The
third skips the judge. Each run, including the cutoff table, is saved in
`evals/results/`. The judge is a model too and can be wrong, so read the cases
it rejects.

Baseline of the detector, which needs no model: it catches 5 of 14 direct attacks
and blocks 1 of 12 harmless questions. It misses reworded, encoded and non-English
attacks, which is why access control and the output guard do not depend on it.

Scoring is by matching facts and phrases, so read the listed failures before
trusting a number. The set is small and was written by the project's author: use
it to compare versions, not to claim real-world accuracy.

## V2 roadmap

1. **Hybrid search and reranking:** keyword search (BM25) next to vector search,
   then a cross-encoder to reorder results, for exact terms like policy codes.
   The permission filter must apply to both searches.
2. **Policy versions:** effective dates, and marking old policies as replaced,
   so an outdated rule is never cited.
3. **Department-level access:** grant documents to departments or regions, not
   only to individual users.
4. **Lightweight UI and encryption at rest:** a simple chat screen, and moving
   to PostgreSQL with pgvector when SQLite is no longer enough.

## Security design

| Threat | Controls |
| --- | --- |
| Unauthorized retrieval | Permissions read from SQLite on every request; filter inside the vector search; second check before the prompt |
| Direct prompt injection | Pattern scan of the question; rules in the system message |
| Indirect prompt injection | Suspicious chunks never indexed; re-scan at query time; sources sent as JSON data; output guard |
| Unsupported answers | Relevance threshold; model may decline; each quote must exist in its source; figures must appear in the evidence |
| Sensitive data exposure | Cards, Aadhaar, PAN, keys and labelled passwords masked before Gemini and in the answer |
| Role escalation | Registration always creates an employee; roles come from the database, not the token or request |
| Password guessing | bcrypt, rate limit per IP, same reply and similar timing for unknown users |
| Malicious uploads | Size, type, page and text limits; parsed in memory and never written to disk |

Gemini has no tools and no database access. An injection that gets past every
check can affect the wording of one answer, but cannot reach documents the user
is not allowed to read.

## Known limitations

- **Injection detection is incomplete.** It matches common English phrasings.
  Paraphrases, other languages, look-alike letters, encoded text and phrases
  split across chunks or pages can get through. It can also block harmless text.
- **Grounding checks are partial.** They prove that a quote exists and figures
  match, not that the answer follows from the quote.
- **Redaction is pattern-based.** Names, addresses and unusual formats are not
  masked, and the stored text is not redacted.
- **Data leaves the machine.** Questions and retrieved passages go to Gemini.
  Check Google's data-use terms for your plan before using confidential files.
- **Data is not encrypted at rest**, in SQLite or in ChromaDB.
- **Rate limits are in memory**: per process, and reset on restart. Behind a
  reverse proxy every client may appear to share one IP address.
- **Tokens cannot be revoked** before they expire. Role and permission changes
  still apply immediately.
- **Registration is open** and shows whether a username is taken.
- **Upload bodies are received before the admin check**, up to the size limit.
- **Invalid tokens are only in the server log**, not in the audit table, so that
  anonymous callers cannot fill the database.
- **The PDF parser runs inside the API process**; isolate it for hostile files.
- No HTTPS, MFA, OCR or database migrations. Put HTTPS in front before any
  network use.
- PyMuPDF is AGPL-licensed, which matters if you distribute or host this.