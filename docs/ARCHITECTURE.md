# Architecture and decision log

## Execution and trust boundaries

A FastAPI process serves static HTML, CSS and JavaScript. No frontend build, CDN, cookies or remote analytics. A random session key passes via URL fragment into session storage and an application header. Requests must use the loopback host and expected origin. A Windows file lock keeps maintenance commands and the normal launcher mutually exclusive. The single background worker serializes scheduled and manual work. A persistent pause and emergency stop are distinct from cancelling the current task. Tasks check between operations. No network request or upload already sent can be withdrawn.

SQLite in WAL mode stores normalized job bodies and structured analyses, source identities, events, mailbox excerpts, source status, settings and scheduling checkpoints. The initial migration is pilot/001.sql. Run migrations before reading or writing jobs. The database uses transactions for status changes and uniqueness on canonical URLs and source identities. Current files live in data/documents/job-id/random-version. Content digests bind versions to the imported profile. Raw master inputs are read-only. The local profile and answer bank are separate JSON files. No submitted receipt is inferred from a button click.

## Decision record

|Decision|Why and consequence|
|---|---|
|Use direct adapters in pilot/feeds.py|Fixed hosts and HTTP GET minimize access and simplify terms compliance. Full ATS snapshots can retire missing jobs. Partial feeds cannot safely prove disappearance.|
|Use SQLite and a Python worker|One laptop and one user need transactional state, one writer and predictable checkpoints. A message broker or agent framework adds installation overhead. An interrupted browser session becomes submission unverified on restart.|
|Use rules first in pilot/matching.py|Role, remote scope, geography, seniority, years and degree checks are inspectable. Synonyms and technical overlap are inexpensive. MiniLM compares the first part of a posting to each project. Hard exclusions cap the displayed score at 49. Review reasons take priority over threshold.|
|Default weights|Role 30, skills 30, project evidence 15, experience 15, education 10. Preferred skill hits count 0.35 in the coverage ratio. Project score combines direct overlap with cosine similarity. Confidence is a heuristic reduced by ambiguity. It is uncalibrated.|
|Constrain model output|pilot/ai.py builds a list of project, skill and verbatim text choices. A schema-constrained model selects an index, with one retry for malformed content. No AI-generated prose enters browser controls or LaTeX. Top shortlisted jobs can receive evidence during a cycle.|
|Preserve facts|pilot/profile.py reads a specific master grammar and compares extracted facts, metrics and destinations with the PDF. pilot/documents.py reorders existing content in a fixed template. Tectonic runs without shell escape, offline, in untrusted mode. Page count, overflow, selectable text, numerical expressions and URI annotations are tested before promotion.|
|Keep browser authority narrow|pilot/browser.py checks exact ATS hosts, visible native input types and approved labels. A disposable Edge context has no saved account sessions. You navigate steps and submit personally. pilot/dispatch.py enforces the separate automatic boundary. Both adapter and permission registries are empty for live sites.|
|Read mail conservatively|pilot/mail.py stores short excerpts and candidate associations. Only a user can link communications. Stage updates are manual. No message becomes an LLM instruction.|
|Prefer a Windows logon task|The local timer uses the last completed cycle, recovers due work at restart and needs no always-on service. Task registration is opt-in.|

## Data flow

1. Fetch due snapshots with timeouts, bounded retry and per-source cooldown. Normalize HTML to text, preserve provenance and reject malformed links.
2. Look up source identity, canonical application URL, then a normalized employer/title/location fingerprint paired with identical normalized description. Preserve separate origin links. Recheck changed postings and invalidate previous document selections. Do not replace the original content of locked records.
3. Score changed inputs only. A profile/settings signature invalidates old analyses. Jobs may be filtered, shortlisted or awaiting review. An application can have prepared documents while its fit still requires review.
4. Compile approved jobs or explicitly requested drafts. The browser requires a current digest-checked version. A transaction claims the job before any browser window opens. A previous uncertain attempt locks further processing. Confirmation and history survive restarts.
5. Refresh inbox candidates and dashboard reminders. No outgoing messages. Analytics use persisted status history to count outcomes after later transitions.

## Extension points

Add a feed by extending Settings, the fixed URL collector, normalization and tests. Record permission evidence, pagination semantics, retention and attribution. Add matching synonyms with labelled negative cases. A live submission adapter would need employer authorization, per-site configuration, a bounded preflight, a reliable receipt verifier, revalidation immediately before sending, explicit registration and isolated failure tests. Never enable a generic click fallback. Keep selectors separate from job text. No such adapter is included.

The public package includes example settings, an empty profile schema and an intentionally empty answer bank under templates. The running UI writes SQLite settings. The templates are reference files, not startup overrides.
