# Verification report • 28 December 2026

Windows 11 Home Single Language, Ryzen 7 5800H, RTX 3050 Laptop GPU with 4 GiB, 13.9 GiB visible RAM. Initial free RAM was 2.7 GiB. CPython 3.13.9, Playwright 1.66.1 and installed Edge 159.0.4402.78. Models ran on CPU. No live applications, assessment responses, email sends or employer form uploads took place.

## Phase checks

1. **Research.** Read the linked official API documentation and selected repository source. Isolated JobSpy import and Playwright native input smoke passed. See RESEARCH.md.
2. **Environment.** Windows inventory, hardware fallback and schema initialization ran. Tectonic 0.17.0, portable llama.cpp b13747, Qwen3 1.7B Q4_K_M and MiniLM AVX2 downloads matched their selected hashes. Tectonic required extra first-use fonts, now covered by the warm-up document.
3. **Public discovery.** Live read-only configured run returned Greenhouse Canonical 319, Greenhouse Elastic 315, Lever CI&T 65, Ashby Mercor 97, Himalayas 181, Remote OK 100, Remotive 10 and Arbeitnow 572 unique records per feed. Earlier probes and this refresh produced 1,660 distinct canonical records in total, 1,659 marked active at the check. The configured run alone reported 1,659 across the feeds. These counts include unsuitable and non-remote jobs. No synthetic records were added to the user database.
4. **Matching.** Processing all 1,660 stored jobs with the selected profile took 43.60 seconds on the last full rescore. Two shortlisted, 72 review recommendations, seven low fit and 1,579 skipped. Sixty active postings passed geography and hard-filter checks. Human review still applies. Preparing five packets moved three review records into the Resume generated stage, leaving 69 in the Awaiting review stage. Recommendation and workflow counts measure different things.
5. **Documents.** Five actual job-specific packets compiled with one page each. All 40 project bullet instances remained verbatim in plain text. PDF extraction and URI, contact, section, GPA, percentage and overflow checks passed. The initial thin rule crossed a heading in a rendered PDF. Fixed the template and inspected a new render before recompiling. Public GitHub profile and three project links returned HTTP 200 to HEAD. LinkedIn and mailto targets were checked as annotations only. Master contents remained outside the package.
6. **Browser.** Three of three local native forms completed supported controls in Edge. These were representative fixtures with network requests intercepted. Also checked an unknown mandatory field, five challenge types, a confirmation view and approved-answer radio and select controls. No live fill rate or real submission success is known. Automatic routing was exercised against an in-memory receiver covering confirmation, ambiguous timeout, challenge, unverified answers, stop, daily limit and dry run.
7. **Tracking and mail.** All eight classification examples, uncertain association, confirmed thread linkage and interrupted-session recovery passed locally. No live mailbox or OAuth tenant tested.
8. **UI and scheduling.** Opened all eight views in Edge at 1370 px, checked mobile at 390 px, inspected a job and ran a restart check. Application state retained 1,660 listings. Verified PDF blob preview, Kanban, filtered search, and non-empty JSON and CSV downloads. No JavaScript exceptions in that pass. Worker lock, cancellation and scheduling checkpoint tested. No persistent Windows task registered.
9. **Reliability.** A concurrent insert race initially produced an integrity error. Acquiring the write transaction before lookup fixed it. Missing Arbeitnow dates became optional. Static undefined-name/import checks passed. SQLite integrity check returned ok. The four-case duplicate test covers tracking parameters, equivalent cross-source listings, distinct roles and edits, all correct. It does not estimate recall on loosely paraphrased reposts.
10. **Packaging.** Ran setup in a fresh project directory and new virtual environment on this same laptop, using the existing user-level TeX cache. Verified model-free defaults and warm-up. Offline installation on a second laptop was not tested.

## Quantitative evaluation

Run the commands in README from the project root. The 64-test local suite passed with no skips. Tests run in separate temporary storage. The manually labelled 24 English examples in tests/benchmark.csv are synthetic test inputs isolated from discovery. The benchmark profile is a small in-memory fixture. A positive means ready for a shortlist under the stated constraints, not merely worth reading.

|Measure|Initial run|After working-hours correction|
|---|---:|---:|
|Shortlist precision|8/9 (88.9%)|8/8|
|Shortlist recall|8/8|8/8|
|Geographic category|23/24|24/24|
|Mandatory minimum years|24/24|24/24|

The final measured benchmark took 0.746 seconds, mean 30.96 ms per item including encoder startup, peak process working set 130.6 MiB. Results are on a development set reused for correction. They cannot establish out-of-sample accuracy. The years measure excludes degree and other requirements. A separate manual read of real postings caught split-line experience, regional restrictions, flexible project alternatives and missing framework evidence. These informed rule changes. No independent held-out accuracy is claimed.

**Structured model output.** The initial unconstrained quote design produced two rejected attempts on one posting. It was replaced with validated selection from a bounded list. The final five stored evidence selections resolved to existing project, skill and posting text, five of five. Recorded selection latencies in milliseconds were 3,352, 1,745, 2,332, 3,140 and 1,237, averaging 2,361.2 ms excluding model launch. One cold end-to-end call took 5.93 s. The observed portable server peak working set was approximately 2.18 GiB. The observed evidence validity rate is not a general hallucination rate or a measure of semantic correctness. No competing LLM or remote provider was benchmarked.

Live source totals, posting availability, hashes of newly generated documents and latency can change. See LIMITATIONS.md for unverified features.
