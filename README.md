# AI JobPilot

A single-user, Windows-local job search and application workspace. Public job APIs feed SQLite. The dashboard explains ranking, creates document packets from a checked master, and tracks your decisions. No subscription, Docker, hosted database or external AI API is required.

**No live automatic submission adapter is authorized.** Supervised mode is the default. It requires an approved job, validated documents, platform opt-in and your confirmation of permission to fill. You review and submit personally. No credentials or application data ship in the ZIP.

## Start on Windows 11

Use a private, short local NTFS path, 64-bit Python 3.13 or uv, Microsoft Edge and PowerShell. Allow about 3 GB free disk for optional AI and more for documents and temporary files. Keep the working directory out of cloud sync. From the extracted directory run these commands in PowerShell.

~~~powershell
.\setup.ps1
.\import-resume.ps1 -Tex "$HOME\Downloads\akhil_remote_ai_resume.tex" -Pdf "$HOME\Downloads\akhil_remote_ai_resume.pdf"
.\start.ps1
~~~

The file names above correspond to the supported master. Substitute your actual paths if relocated. If PowerShell blocks local scripts, inspect them and run each with a process-scoped invocation such as `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`. Do not change machine-wide policy. The installer uses a private virtual environment, installs the pinned dependencies, verifies the Tectonic and MiniLM download hashes and primes the TeX cache using non-personal text. First setup requires internet and can take several minutes. A start without a profile still discovers jobs but cannot produce documents.

After setup, double-click **Open JobPilot.cmd** to start or reopen the dashboard. Keep its console open while working. The launcher opens a private session at 127.0.0.1 port 8765. A bare address in another browser lacks the session token. Never share the launch URL. Ctrl+C in the server console shuts it down. Reopening an existing instance only opens a tab.

**Existing configured workspace** — if your local data already contains the checked profile and database, use the launcher directly. Reimporting a master invalidates previous approvals and current unsubmitted document pointers. Stop the server before using maintenance commands. The ZIP is a clean source distribution. It deliberately omits the local database, resumes, answers, generated files, logs, credentials, runtimes and weights.

## Daily workflow

1. Check **Logs** for source errors. Start **Discover jobs** to fetch due feeds. First startup schedules a cycle automatically. The default interval is three hours. Shorter manual refreshes respect source cooldowns.
2. Use **Discovery** to filter, search and sort. Add permitted listing text and an HTTPS URL with **Import job**. The app never fetches arbitrary pasted links. Use manual import for alert emails, LinkedIn, Indeed and unsupported career sites.
3. Open **Queue** and compare the listing with the underlying evidence. A score measures fit, not the likelihood of an offer. Eligibility is provisional. Verify work rights, permitted countries, academic timing, hours and all skills yourself. Unknown eligibility requires review. A recommendation and an application stage are separate fields.
4. Choose **Prepare documents**. Inspect the PDF, plain text, letter, LaTeX source and changes report. The master stays untouched. Check the original listing before applying. **Approve** allows preparation during a later cycle. It never authorizes a site by itself.
5. Use the original application page for manual submission. An approved job pointing directly to a supported ATS host can also offer supervised filling. See [the safety guide](docs/OPERATIONS.md) first. An employer may receive files or autosaved values before the final button. Do not enable filling if permission is uncertain.
6. Record employer confirmation evidence when setting **Submitted**. The tracker includes stage history, notes, interview and follow-up dates. A dismissed record is closed and locked. Check **Overview** for reminders and **Analytics** for outcomes. Export from Discovery or Tracker. CSV and JSON export all job summaries, including notes, regardless of the current filter. Keep exports private.
7. Update watchlists in Settings using employer board slugs, not site URLs. Keywords drive Himalayas searches and title matching. ATS feeds capture full snapshots where possible. Adjust the 80-point threshold, daily limit of 10, page budget and weights. Weights must total 100. Save after active work finishes.

## Local AI

MiniLM semantic matching is enabled when its files are present. For rules only install with `-NoEmbeddings` and disable embeddings in Settings. For optional offline Qwen evidence selection run `.\setup.ps1 -WithModel` while the app is stopped and select **llama** in Settings. It adds about 1.11 GB of model weights plus llama.cpp. AI JobPilot loads the model on demand and releases it after use. A separate `.\model.ps1` console is optional for repeated warm requests. Close it with Ctrl+C. On low memory leave the runtime off.

Alternatively select **ollama** with a locally installed tag such as `qwen3:1.7b`. Use a local-only Ollama configuration with cloud access disabled. The code rejects cloud-labelled and remote entries. Only use trusted loopback services. The model can choose an evidence index. It cannot change eligibility, invent resume facts, answer questions, open a page or call tools. A missing model leaves deterministic matching and preparation available.

## Commands

~~~powershell
.\.venv\Scripts\python.exe -m pilot doctor
.\.venv\Scripts\python.exe -m pilot discover
.\.venv\Scripts\python.exe -m pilot match
.\.venv\Scripts\python.exe -m pilot prepare 42
.\.venv\Scripts\python.exe -m pytest -q tests
.\.venv\Scripts\python.exe benchmark.py
.\package.ps1
~~~

Replace 42 with a real job ID. The discovery command performs a full cycle, including any enabled mailbox sync. The test suite isolates storage and intercepts browser requests. The benchmark uses labelled local descriptions. Neither sends applications. Optional logon scheduling is available through `.\register-task.ps1` and removable with `.\register-task.ps1 -Remove`. The laptop must be awake and the user logged in. Discovery and mailbox updates need connectivity.

## Documentation

* [Architecture and decisions](docs/ARCHITECTURE.md)
* [Research, source permissions and component comparison](docs/RESEARCH.md)
* [Safety, credentials and troubleshooting](docs/OPERATIONS.md)
* [Measured results](docs/TESTING.md)
* [Limitations and support matrix](docs/LIMITATIONS.md)

MIT for the original source. See [LICENSE](LICENSE). Third-party runtimes, model weights and job data remain subject to their respective licenses and terms. Never redistribute provider listings or private application packets in a public portfolio.
