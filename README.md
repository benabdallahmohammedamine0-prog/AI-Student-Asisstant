# AI Study Assistant

[![CI](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml/badge.svg)](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml)

**English** · [Français](README.fr.md)

Upload a course PDF, get a clear summary, diagrams, a quiz and flashcards — in six
languages — where **every idea points back to the page it came from**. Click a page
number and the exact passage lights up in the PDF.

![A summary block cites "p. 1": one click and the passage lights up in the PDF; the AI tutor's answers work the same way](docs/screenshots/demo.gif)

## Why it is different

Most AI study tools paraphrase a course and ask you to trust them. This one is built so
a student can check every line:

- **Sourced summaries.** Each block says whether it comes *from the course* (with its
  pages) or is an *AI supplement* (an explanation not found in the PDF). Page numbers and
  highlight boxes come from the PDF extraction, never from the model, so they cannot be
  hallucinated.
- **Checked diagrams.** Diagrams and mind maps are Mermaid code written by the AI, then
  compiled by the server before they are shown. A broken diagram is never displayed.
- **Practice that teaches.** Quiz corrections and flashcards link to the course page
  that holds the answer.
- **Spaced repetition.** Flashcards are scheduled with FSRS: answer "again", "hard",
  "good" or "easy" and each card comes back when you are about to forget it. "Today's
  review" gathers the due cards from every course. With enough reviews, the schedule
  adapts to your own memory. Decks also export to Anki.
- **An AI tutor that shows its sources.** Ask a question about a course: each answer
  block from the course links to its page, and the tutor says plainly when the course
  does not answer. "Simpler" and "An example" rework the same passages. Ask about one
  PDF or the whole course: each page then names the PDF it comes from.
- **Six languages,** including Arabic with a full right-to-left interface; French,
  English, German, Italian and Spanish. The choice follows your account from one device
  to the next.
- **Scanned PDFs work too,** thanks to OCR.

| Quiz with correction and source page | Flashcards |
|---|---|
| ![Quiz: wrong answer in red, right one in green, explanation and course page](docs/screenshots/quiz.png) | ![Flashcard showing the answer and its course page](docs/screenshots/flashcards.png) |

| Diagram checked before display | Arabic, right-to-left |
|---|---|
| ![TCP three-way handshake sequence diagram, based on page 1](docs/screenshots/diagram.png) | ![The same summary page with the Arabic interface](docs/screenshots/summary-arabic.png) |

**AI tutor.** Answers from the course cite their page; the explanation the AI adds is
marked apart. Click a page and the PDF opens on the passage.

![AI tutor: a question about TCP and UDP, answer blocks from the course with their page, an AI supplement, and the PDF with the passage highlighted](docs/screenshots/tutor.png)

### Mobile app

The iOS/Android app (Expo) uses the same API: courses, summaries, quiz, flashcards and
the tutor. Every page number opens the built-in PDF viewer on the highlighted passage,
with pinch and button zoom.

<p>
  <img src="docs/screenshots/mobile-tutor.png" width="280" alt="Mobile tutor: answer blocks from the course with their page, and an AI supplement">
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-pdf.png" width="280" alt="Mobile PDF viewer: page 1 with the cited passage highlighted, page and zoom controls">
</p>

Also included: **PDF export** of summaries, inline editing and error reporting on each
block.

## How it works

```mermaid
flowchart LR
    U[Student<br/>web or mobile] --> W[Next.js 16<br/>web app]
    U --> M[Expo app]
    W -- /api/v1 --> A[FastAPI]
    M -- Bearer token --> A
    A --> P[(PostgreSQL 17<br/>+ pgvector)]
    A --> R[(Redis)]
    R --> C[Celery workers]
    C --> D[Docling + RapidOCR<br/>text, pages, boxes]
    C --> E[BGE-M3<br/>local embeddings]
    C --> G[Gemini<br/>summary, quiz, diagrams]
    C --> X[Chromium<br/>Mermaid check, PDF export]
    C --> S[(Files: disk or<br/>Cloudflare R2)]
```

1. **Extraction.** Docling reads the PDF (RapidOCR for scans) and keeps, for every chunk
   of text, its page and its position on the page.
2. **Retrieval.** Chunks are embedded locally with BGE-M3 and stored in pgvector.
3. **Generation.** Gemini receives the relevant chunks and must answer in a strict JSON
   schema, quoting the passage behind each "from the course" block. The server keeps a
   citation only if that quote really appears in a chunk it sent, then attaches the real
   page and box from step 1. A block left without proof is relabelled *AI supplement*.
4. **Shared cache.** The same course, language and options are generated once, then
   reused — the free AI quota goes further.

## Engineering highlights

- **240+ automated tests** (pytest + PostgreSQL), plus rendering tests in Chromium and an
  evaluation set of 5 reference PDFs (including an Arabic scan).
- **End-to-end tests** (Playwright) on the whole stack in CI: sign up, import a PDF read
  by Docling, generate a summary and check that "p. 1" highlights the passage, take the
  quiz, review a flashcard, ask the tutor; plus Arabic right-to-left and sign-in checks.
- **CI on every push** (GitHub Actions): backend lint, migrations check, tests; web
  types, lint and build; mobile types and lint; the end-to-end tests.
- **Security by default:** server-side sessions in `HttpOnly` cookies, origin checks
  against cross-site requests, login rate limiting, strict security headers, and a
  production guard that refuses to start with unsafe settings (plain HTTP, dev
  passwords, mock AI, local storage…).
- **No secret in the front end:** the browser and the app never call the AI provider.
- **Privacy:** users' PDFs are never used to train a model without explicit consent; on
  the free AI tier, a notice asks before anything is sent.
- **Production-ready setup:** Docker Compose with Caddy (automatic HTTPS), private
  Cloudflare R2 storage, nightly database backups — rehearsed end to end.
- **18 architecture decision records** in [docs/decisions](docs/decisions/).

## Tech stack

| Area | Tools |
|---|---|
| Web | Next.js 16 (App Router), React 19, Tailwind CSS 4, shadcn/ui |
| Mobile | Expo SDK 58, Expo Router, React Native |
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Jobs | Celery, Redis |
| Data | PostgreSQL 17, pgvector |
| AI | Google Gemini, BGE-M3 (local), Docling, RapidOCR, Mermaid, FSRS |
| Ops | Docker, Caddy, GitHub Actions, uv, Playwright |

## Try it with friends

No server, no domain, no cost: the app runs on your PC and a free
[Cloudflare Quick Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)
gives you an `https://….trycloudflare.com` link to share.

1. Do the one-time setup in [docs/development.md](docs/development.md) (Docker Desktop,
   Node.js, Python with uv, `backend/.env`).
2. Install the tunnel tool once:
   ```powershell
   winget install --id Cloudflare.cloudflared
   ```
3. Start everything and get the link:
   ```powershell
   .\scripts\demo.ps1
   ```
4. Stop it all:
   ```powershell
   .\scripts\demo-stop.ps1
   ```

The link works while your PC is on, and changes at each start. `-Local` skips the tunnel
(just `http://localhost:3000`), `-SkipBuild` reuses the last build, and `-Mobile` also
opens the mobile app in the browser at `http://localhost:8081` (on your PC only). With the free
Gemini tier, the daily AI quota is shared by everyone using your link.

## Project status

Version 1 is complete: all eight phases of the
[specification](docs/cahier-des-charges-v1.1.md) are built and tested. It is a personal
project, run locally and shared with friends; it is not hosted publicly. The
[deployment guide](docs/deployment.md) covers what a public launch would need.

## Documentation

- [Local development](docs/development.md) · [Deployment](docs/deployment.md) ·
  [Legal notes](docs/legal.md)
- [Specification](docs/cahier-des-charges-v1.1.md) · [Requirements](docs/requirements.md) ·
  [Architecture](docs/architecture.md) · [Database](docs/database.md) ·
  [Roadmap](docs/development-roadmap.md) · [Decisions](docs/decisions/)

Most project documents are written in French.
