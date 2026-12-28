# AI JobPilot • selection record, 28 December 2026

Decision before implementation — build a small Python workflow. Reuse the browser driver and local inference libraries. Avoid importing another applicant's conventions, session handling or eligibility assumptions. A successful fill on an example form does not establish permission or successful delivery to an employer.

## Repository audit

GitHub REST metadata on this workstation. Dates are last push (2026 unless noted), release is latest returned by the releases endpoint, open counts include pull requests. A dash means no release observed. These are change signals, not proof of quality. Links point to mutable upstreams. No application source was vendored.

|Candidate and evidence|Push · release · open|License|Fit and decision|
|---|---|---|---|
|[JobSpy](https://github.com/speedyapply/JobSpy) |Dec 25 · v1.5.0 · 50|MIT|Installed python-jobspy 1.5.0 on Windows in an isolated Python 3.13 environment. Import and signature passed. Its scraper registry dispatches through pandas, curl and site-specific collectors including LinkedIn and Indeed. Did not run restricted searches. No ATS board trio in that registry.|
|[AIHawk](https://github.com/feder-cr/Jobs_Applier_AI_Agent)|Dec 28 · v2026.12.28-471e4d12 · 0|MIT metadata|Current review-before-send positioning is helpful. Did not verify local-only inference, offline installer or US-independent answers.|
|[Auto Jobs Applier fork](https://github.com/Ajudev/Auto_Jobs_Applier_AI_Agent)|Nov 2024 · – · 0|unclassified|Older lineage, permission and maintenance concerns.|
|[Agentic Job Hunter](https://github.com/tanner-k/agentic-job-hunter)|Apr 15 · – · 0|MIT|CrewAI, Ollama and Supabase add setup and state outside the proposed single database.|
|[Personal JobPilot](https://github.com/TheCromazone/Personal-JobPilot)|indexed, direct REST lookup 404|unconfirmed|Search described a 27B local workflow. Availability and rights could not be established.|
|[JobAgent](https://github.com/TammineniTanay/JobAgent/blob/HEAD/stage3_apply.py)|Jul 20 · – · 0|none detected|Read application code. Embedded applicant-specific pay and US eligibility assumptions make it unsuitable even though the Python/Ollama design looks close.|
|[JobSync](https://github.com/Gsync/jobsync)|Dec 22 · v1.3.0 · 41|MIT|Useful wiki, tracking and optional Ollama. Broader account and provider surface. No verified India/TeX workflow.|
|[JobRollo](https://github.com/Partth101/jobrollo/blob/HEAD/jobrollo/adapters/greenhouse.py)|Aug 30 · – · 0|MIT metadata|Inspected basic selectors, React selects and ASK_HUMAN branching. Substring domain matching is too permissive. Retain the review principle.|
|[JobPilot](https://github.com/anthonyturner/jobpilot/blob/HEAD/server/src/services/apply/field-matcher.ts)|Nov 1 · – · 12|MIT|Inspected TypeScript field rules. Tri-state authorization is US-specific. [Closed work](https://github.com/anthonyturner/jobpilot/issues?q=is%3Aissue+is%3Aclosed) includes preparation and approval flow.|
|[Job Ops](https://github.com/DaKheera47/job-ops)|Dec 24 · v0.15.0 · 92|unclassified by API|Good extractor documentation. More services, some scraper dependencies. [Relative application link report](https://github.com/DaKheera47/job-ops/issues?q=relative+apply+links) reinforces absolute URL validation.|
|[Browser Use](https://github.com/browser-use/browser-use/issues)|Dec 26 · 1.0.12 · 529|MIT|Python agent, local models possible. Windows timing and telemetry reports warrant independent testing. No need to delegate web actions to a model.|
|[Skyvern](https://github.com/Skyvern-AI/skyvern)|Dec 28 · v1.0.59 · 344|AGPL-3.0|Vision plus DOM can adapt to changing screens, but entails inference and service overhead. Screens can contain private identifiers.|
|[Stagehand](https://github.com/browserbase/stagehand)|Dec 24 · 3.7.5 · 534|MIT|Useful hybrid browser primitives. JS tooling and provider management add cost in complexity.|
|[Playwright Python](https://github.com/microsoft/playwright-python)|Dec 28 · v1.66.1 · 3|Apache-2.0|Installed and filled a labelled input on Edge 159 on Windows. [Native locators, files and radio controls](https://playwright.dev/python/docs/input) are sufficient for bounded adapters. Prefer over Selenium driver management.|

Only JobSpy and Playwright were installed for this comparison. No controlled comparative success rates or independently audited hire counts were found. Issue reports are user feedback, not reproduced defects. No full transitive security audit or Windows validation of other stacks. Treat ambiguous names as the specific linked projects only.

## Feed and permission register

* [Greenhouse](https://developers.greenhouse.io/job-board.html) allows public board GETs. Canonical returned 319 and Elastic 315. Limits may apply. POST requires employer Basic credentials.
* [Lever](https://github.com/lever/postings-api) explicitly publishes public postings, skip/limit and an employer key for POST. CI&T returned 65, Appen zero. Never infer a key or permission from a public form.
* [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) publishes board data. Respect isListed. Mercor returned 97. Hugging Face and Deel names did not yield usable JSON in the probe. No general submission permission established.
* [Himalayas](https://himalayas.app/docs/remote-jobs-api) keyless shared allowance, 20 per search page, 60/minute and 10k/day are for keyed clients. India ML search returned 20 on page one. Preserve attribution and link.
* [Remotive](https://github.com/remotive-com/remote-jobs-api) software feed returned 10. Delayed 24h, link and attribute, no redistribution, advisory max four fetches/day. [Remote OK](https://remoteok.com/api) returned terms plus 100 jobs, requires source link and attribution. [Arbeitnow](https://www.arbeitnow.com/blog/job-board-api) returned 300, no API key, Europe-heavy. No fixed GET quota assumed for APIs without a documented number. Back off on failure.
* [LinkedIn](https://www.linkedin.com/legal/user-agreement) and [Indeed](https://www.indeed.com/legal) stay manual. Also use pasted alerts/URLs for Wellfound, Work at a Startup, unsupported company pages and Adzuna (keys required). No automated login, scraping, challenges or employer POSTs. Public data access is distinct from permission to automate a specific form.

## Inference and orchestration

|Model card|Context advertised / terms|Engineering assessment|
|---|---|---|
|[Qwen3 1.7B](https://huggingface.co/Qwen/Qwen3-1.7B)|32K, Apache 2|First trial, [Q4_K_M](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) 1.11 GB file, constrain to short extraction and evidence selection.|
|[Qwen3.5 2B](https://huggingface.co/Qwen/Qwen3.5-2B)|262K, Apache 2|Alternative with more runtime complexity and context than needed.|
|[Llama 3.2 3B](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct)|128K, community license|Additional license and weight budget.|
|[Gemma 3 4B](https://huggingface.co/google/gemma-3-4b-it)|128K, Gemma terms|Gated distribution and little spare memory.|
|[Ministral 3 3B](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512)|256K, Apache 2|Candidate for more RAM, tool support unnecessary.|
|[Phi 4 mini](https://huggingface.co/microsoft/Phi-4-mini-instruct)|128K, MIT|Useful instruction model, larger footprint.|

Actual free RAM about 2.7 GiB, Ryzen 7 5800H, 4 GiB RTX 3050. File size excludes KV cache, runtime, and GPU overhead. Limit context and concurrency. [llama.cpp](https://github.com/ggml-org/llama.cpp) supports portable GGUF and local constrained decoding. [Ollama](https://docs.ollama.com/capabilities/structured-outputs) is easier to operate if already installed. Avoid cloud models and external tools. [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) quantized ONNX avoids a full PyTorch install. No assumptions about hallucination rates or cross-model speed from model cards. Validate short schema responses against literal evidence and keep errors out of decisions.

[FastAPI](https://fastapi.tiangolo.com/advanced/templates/) with a local frontend separates long-running operations from view refreshes. SQLite transactions, a single worker and a Windows logon trigger cover local recovery without PostgreSQL, Redis, LangGraph, AutoGen, CrewAI or Docker. A small candidate vector set needs no vector service. HTTPX and HTML text extraction support fixed-origin fetches. Prefer [Gmail readonly](https://developers.google.com/workspace/gmail/api/auth/scopes) with [desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) and [Graph delegated Mail.Read](https://learn.microsoft.com/en-us/graph/api/user-list-messages?view=graph-rest-1.0) via [device code](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code) for body access over broad IMAP grants. No sending scope.
