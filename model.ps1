$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path '.models\qwen.gguf')) {throw 'Run setup.ps1 -WithModel first.'}
if (!(Test-Path 'data\model.key')) { & .venv\Scripts\python.exe -c "from pathlib import Path;import secrets;Path('data/model.key').write_text(secrets.token_hex(32))" }
& .tools\llama\llama-server.exe -m .models/qwen.gguf -c 3072 -t 5 --host 127.0.0.1 --port 18932 --no-webui --offline --parallel 1 --reasoning off --api-key-file data/model.key
