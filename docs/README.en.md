<p align="center"><img src="../logo.png" width="128" alt="Cinemist logo" /></p>
<h1 align="center">Cinemist</h1>

<p align="center">Cine + Mist — Dual-mode AI short-film directing workflow, multi-issue repertoire hall, and DI screening studio.</p>

<p align="center">
  <a href="https://cinemist.hexly.ai">Website</a> ·
  <a href="https://hexly.ai/projects/cinemist">Hexly directory</a> ·
  <a href="../README.md">简体中文</a>
</p>

## What it does

Cinemist is an end-to-end production toolkit and dynamic DI screening console for AI short films. It turns the complete cinema pipeline — story development, shot-by-shot keyframes, lookdev plates, voice casting auditions, dailies shooting, 24fps fine cut & 48 kHz stem mixing, theatrical 3:4 poster packaging, and mastering delivery — into a reproducible JSON-driven workflow supporting both **one-shot auto assembly** and **semi-auto six-phase DI review**.

Each film issue lives in an isolated directory and is rendered dynamically from a single `project.json` by a lightweight Vite 7 + TypeScript (MVVM) screening studio, eliminating hand-maintained static HTML per issue. Mastered issues can be classified and published manually to Cloudflare Workers + D1 + R2 via the pinned `cf` CLI. This repository contains no personal accounts, credentials, or private raw footage; all model authentication is handled locally through user environment variables or CLI profiles.

![Still frame from The Emerald Maiden (90s, 12-shot silent short): warm candlelit calligraphy on rice paper and an emerald wasp flying toward a cold moonlit temple](../assets/showcase_lvyinv.jpg)

Open the Repertoire Hall to browse mastered theatrical posters and technical specs, then click any poster to enter its six-phase DI Screening Room and export Markdown revision sheets.

## Features

- **Multi-Issue Repertoire Hall**: Automatically discovers independent `<issue>/project.json` folders under a film library, showcasing each issue with a 3:4 theatrical poster, issue number, date, status, runtime, aspect/fps, color script, models, and production ledger, with Showcase / Poster Wall views, status filtering, and search.
- **Six-Phase DI Screening Room (`studio/`)**:
  - **01 Storyboard & Keyframes (`PRE-PROD // STORYBOARD`)**: Lock text storyboards and physical hero prop specifications (`hero_props[]`) before generating dedicated 16:9 keyframes per shot, with Console / Wall / Table layouts and inline editing.
  - **02 Lookdev (`ART // LOOKDEV`)**: Three-pane DI monitor for character turnarounds and empty-set anchor plates, featuring `2.39:1` scope & rule-of-thirds optical guides, fullscreen lightbox, and plate wall.
  - **03 Voice Casting (`AUDIO // VOICE CASTING`)**: Audition character voices with WAV playback, cross-shot `voice_lock`, and polyphone checks; silent pure-audiovisual issues are marked exempt automatically.
  - **04 Dailies (`PROD // DAILIES`)**: Proportional optical filmstrip continuous playback, SMPTE timecode, side-by-side keyframe and lookdev plate comparison, `↑/↓` shot switching, `←/→` 1s/frame stepping, and trim adjustment.
  - **05 Fine Cut & Mix (`POST // FINE CUT & MIX`)**: 24fps assembled cut screening, mutually exclusive 48 kHz lossless stem soloing (`mix / dialogue / score / foley`), and 4×4 QA contact sheet inspection.
  - **06 Mastering (`DI // MASTERING`)**: Final master verification, 3:4 theatrical poster review, EBU R128 loudness & frame-rate checks, production ledger audit, and release sign-off.
- **Multi-Model Orchestrator & Credit Ledger (`scripts/movie.py`)**: Offline frame-accurate timeline compiler supporting multi-reference `r2v`, start/end two-frame interpolation, checkpointed resume, and Flow credit accounting across Google Flow (`gflow-cli`), Gemini API (Nano Banana 3 / Omni 1.2 Flash / Veo 3.1 Lite / Lyria 4 / Gemini 3.8 Flash TTS), and GPT Image posters.
- **Issue Scaffolder & Isolation Validator (`init_issue.py` / `validate_issue.py`)**: Scaffolds numbered isolated issue folders and validates `project.json` Schema v1.0, asset cross-references, path-traversal isolation, `ffprobe` media integrity, and privacy hygiene.
- **Cloudflare R2 + D1 + Workers Publisher (`publish_cf.py`)**: Classifies library files automatically from `project.json` — heavy media and Retina-ready responsive WebP derivatives (`w480` / `w1200` / `w2560`) sync incrementally to R2 by SHA-256; issue catalogs and details upsert into D1; SPA assets and read-only `/api/*` routes (`405` on writes) deploy to Workers; `--only-mastered` skips WIP issues while local scripts and raw intermediates stay excluded.

## Usage

Explore the public live showcase at [cinemist.hexly.ai](https://cinemist.hexly.ai) (read-only online screening; visitors can freely test edits in browser memory and copy Markdown revision sheets without writing to remote storage).

Create and review your own local film library:

```bash
# 1. Scaffold an isolated new issue (auto-numbered + Schema v1.0 template)
python3.11 -B scripts/init_issue.py /path/to/films --slug snow-bridge --title "Snow Bridge"

# 2. Validate the bundled sanitized example or your local multi-issue library
python3.11 -B scripts/validate_issue.py examples/lvyinv-90s --skip-media
python3.11 -B scripts/validate_issue.py /path/to/films

# 3. Launch the local multi-issue Repertoire Hall & DI Screening Studio (HMR + HTTP Range streaming)
python3.11 -B scripts/review.py /path/to/films --open

# 4. Plan an offline timeline and run generation jobs
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json --generate
```

Publish a self-hosted library manually to Cloudflare (always preview with `--dry-run` before writing remotely):

```bash
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run \
  --bucket <r2-bucket> --cdn-base https://<cdn-domain> \
  --d1-id <d1-uuid> --domain <studio-domain> --only-mastered
```

## Development

Prerequisites:

- Python `3.11+`, `ffmpeg`, `ffprobe` (`cwebp` recommended for responsive WebP thumbnails)
- [Bun](https://bun.sh/) `1.5+` (`studio/package.json` pins `bun@1.5.0`)
- Optional local `gflow-cli` session, `GEMINI_API_KEY`, and Cloudflare `cf` CLI authentication as needed

Install dependencies and start the local studio:

```bash
git clone https://github.com/nocoo/cinemist.git
cd cinemist
cd studio && bun install --frozen-lockfile && cd ..

# Start Vite 7 DI Screening Studio against your local films library (dark/light themes + HMR)
MOVIE_LIBRARY=/path/to/films bun --cwd studio run dev
```

Common `studio/` build and Cloudflare scripts:

```bash
bun --cwd studio run check         # Format check + zero-warning lint + client & worker typecheck
bun --cwd studio run build         # Build static frontend bundle
bun --cwd studio run cf:types      # Generate Cloudflare Workers environment types
bun --cwd studio run cf:build      # Build production Build Output v1 artifact
bun --cwd studio run cf:deploy:dry # Dry-run Worker deployment (no remote writes)
```

Repository layout:

| Directory | Purpose |
| --- | --- |
| `studio/` | Vite 7 + TypeScript (MVVM) Repertoire Hall, DI Screening Room, Worker API, and D1 migrations |
| `scripts/` | Orchestrator (`movie.py`), validator (`validate_issue.py`), scaffolder, launcher, and Cloudflare publisher |
| `references/` | Guides for directing, sound, posters, post-production, generation commands, Schema v1.0, and Cloudflare publishing |
| `examples/` | Sanitized *The Emerald Maiden* 90s Schema v1.0 storyboard and `project.json` template |
| `tests/` | Unit tests for the orchestrator, multi-issue validator, and Cloudflare classifier |

## Tests

All automated tests run offline or in isolated temporary directories without touching production Cloudflare resources or paid generation APIs:

| Layer | Command | Coverage |
| --- | --- | --- |
| Python unit tests | `python3.11 -B -m unittest discover -s tests -p 'test_*.py' -v` | Timeline compiler, `r2v`/two-frame rules, local stems assembly, issue isolation validator, Cloudflare classifier & `only_mastered` filter |
| Studio unit tests | `bun --cwd studio test` | Multi-issue discovery, traversal blocking, hash routing, film terminology, and Markdown revision sheet export |
| Studio static checks | `bun --cwd studio run check` | `bun fmt --check`, `bun lint --max-warnings=0`, and client + Worker TypeScript checks |

## Stack

| Layer | Technology & Role |
| --- | --- |
| Frontend Studio | Vite 7, TypeScript (MVVM), vanilla CSS (WE3-GRID dark/blueprint themes & full-bleed responsive layout) |
| Edge API & Storage | Cloudflare Workers (Static Assets + read-only `/api/*`), D1 (SQLite issue catalog), R2 (media & WebP thumbnail CDN) |
| Tooling & Deploy | Bun 1.5+, pinned Cloudflare `cf` CLI (`1.4.0`), `@cloudflare/vite-plugin` |
| Production Pipeline | Python 3.11+, `ffmpeg` / `ffprobe`, `cwebp`, Google Flow (`gflow-cli`), Gemini API |

## Documentation

- [Dual-Mode Directing Workflow & Six-Phase Protocol (SKILL.md)](../SKILL.md)
- [Multi-Issue Isolation & Schema v1.0 Specification](../references/workflow-modes.md)
- [End-to-End Generation Command Reference](../references/generation-commands.md)
- [Cloudflare R2 + D1 + Workers Manual Publishing Guide](../references/cloudflare-publish.md)
- [Directing, Storyboarding & Continuity Rules](../references/direction.md)
- [Voice Casting, Lyria 4 Scoring & Five-Stem Mixing](../references/sound.md)
- [Screen Replacements, Theatrical Posters & End Cards](../references/screens-and-covers.md)
- [Fine Cut, Upscaling & Mastering Acceptance](../references/post.md)
- [Orchestrator Manifest Format (film.json)](../references/manifest.md)
- [Sanitized Storyboard Example (*The Emerald Maiden*, 90s)](../examples/lvyinv-90s/project.json)
- [Incident Retrospective (Retrospective.md)](../Retrospective.md)

Credits & references: [@DDJCXX's Google Flow + Omni short-film production write-up](https://x.com/DDJCXX/status/2138123396580041179) and the MIT-licensed [`history-epic-cinema-studio`](https://github.com/10291124jcjc-dotcom/history-epic-cinema-studio).

## License

Released under the [MIT License](../LICENSE).
