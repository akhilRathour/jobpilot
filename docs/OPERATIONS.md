# Operations, safety and troubleshooting

## Personal data

Use a local NTFS folder only accessible to your account. Setup restricts data to that Windows user and SYSTEM. The database, documents, approved answers, screenshots and exports contain private information and are not individually encrypted. Use Windows device encryption and a protected account. Shut down the server before backing up the entire data directory. Do not upload it. To transfer machines, reauthorize mail and regenerate runtime keys. Keep secrets, client configuration and downloaded personal files outside the project source.

The importer supports the supplied resume layout with a large bold name, international phone, mailto and HTTPS links, Professional Summary, categorized Technical Skills, three-argument project macros with itemized achievements, Education and Leadership sections. Only use trusted PDF and TeX files. The importer reads TeX as data. Other templates need a parser adaptation. The PDF must be text based and match the master. Import again after factual edits. The app is tailored to an India-based candidate.

## Form permissions and recovery

Public feed access grants no submission authority. Use manual application if terms are unclear. For a permitted Greenhouse, Lever or Ashby hosted form, enable its supervised switch in Settings and enter exact question labels and answers as a JSON object. Only save verified values, never inferred visa, salary or experience information. Leave the object empty to require manual input. The bank is shared across sites, so avoid context-dependent answers such as authorization in an unspecified country. Unknowns, custom widgets, legal declarations, CAPTCHA, MFA and assessments require personal action.

After preparing, approve in the job drawer. Start filling only when you accept the upload disclosure. Even an unfinished form can autosave. Confirm uploads and all values in Edge. Navigate each step personally. Do not rely on generic locators for unusual fields. The app never clicks the final button in supervised mode. A confirmation-looking page can trigger a local screenshot. Confirm receipt manually and record supporting evidence in Tracking. If a browser closes after interaction, automation locks that job as Submission unverified. Check the employer portal or email before doing anything else. An unverified record never retries itself. The daily cap counts distinct attempted jobs including uncertain sessions. It cannot stop actions performed independently outside JobPilot.

## Optional OAuth

Neither provider is enabled by default. Use your own desktop client configuration. Never supply passwords or tokens in chat, checked-in files, command arguments or logs. The client ID below is a public identifier. The Google argument is a path. Applications may need provider review or tenant approval. Use only personal accounts or an organization that permits the integration.

* **Gmail** — enable Gmail API in your Google Cloud project, configure consent and your test user if applicable, create a Desktop OAuth client and save its JSON in a private location outside the repository. Run the command below and follow the system browser sign-in. The app requests gmail.readonly. Testing-mode refresh grants can expire. See [desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) and [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes).
* **Outlook** — register a Microsoft public client supporting your account type, enable public client flows and request Microsoft Graph delegated Mail.Read. Run the second command and follow Microsoft's device authorization instructions. See [device flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code) and [Graph messages](https://learn.microsoft.com/en-us/graph/api/user-list-messages?view=graph-rest-1.0). No application secret is needed.

~~~powershell
.\.venv\Scripts\python.exe -m pilot connect gmail "D:\Private\desktop-client.json"
.\.venv\Scripts\python.exe -m pilot connect outlook "YOUR-PUBLIC-CLIENT-ID"
~~~

Enable the appropriate provider in Settings after consent. Credential Manager holds an encryption key for each provider. The refresh material or MSAL cache is encrypted in data. Disable the switch and revoke the grant at the provider to disconnect. Remove the corresponding AIJobPilot entry in Windows Credential Manager and its local encrypted cache when no longer needed.

Recent matching Gmail messages or Outlook inbox previews are classified with rules. The list is bounded. Review the dates and suggested responses against the original message. Link a message to an ID yourself. Check your provider directly for older messages, HTML-only content, attachments and calendar changes. Never assume a draft was sent.

## Troubleshooting

|Symptom|Action|
|---|---|
|Blank or unauthorized tab|Use Open JobPilot.cmd to acquire a fresh session. Close stale tabs. Check port 8765 and the server console.|
|Already running|A Windows lock guards the data directory. Reopen the launcher for a tab. Stop its original console, logon task or identified JobPilot Python process before importing. Never terminate unrelated Python processes.|
|Missing compiler resource|Rerun setup online. Tectonic needs its first-run font cache. A Fontconfig warning appeared on the test laptop even on successful compilations. Verify the PDF and the completed event.|
|No new jobs|Check Logs and board slugs, Internet access and cooldowns. A 429 imposes a delay. Never add evasion or proxies. Manual refresh does not invalidate cooldowns.|
|No local AI evidence|Check selected runtime, RAM, model files, matching skills and Logs. The portable server binds to 127.0.0.1 port 18932. Remove other listeners or use the off setting.|
|Resume validation fails|Check supported sections, PDF links, page limit and metric consistency. Inspect the local compiler log in the version directory. The last verified version remains selected until invalidated.|
|Browser unavailable|Use current Edge, check supported domain, permission, current documents and approval. Use the manual page when redirected, challenged or blocked.|
|Mail fails|Reauthorize, check tenant policy and consent, confirm Windows Credential Manager is available. No password fallback.|
|Cycle interrupted|Restart the launcher. The next due cycle checks stored source cooldowns. Review ambiguous sessions personally. Emergency stop and pause persist until resumed.|

To stop startup registration use register-task.ps1 -Remove. The emergency stop inhibits future activity and requests cancellation at the next safe checkpoint. It cannot undo a prior transfer, immediately abort all native calls or control other browser windows.
