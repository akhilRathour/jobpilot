param([switch]$WithModel,[switch]$NoEmbeddings)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
function Get-CheckedDownload([string]$Url,[string]$Target,[string]$Hash) {
    if ((Test-Path -LiteralPath $Target) -and (Get-FileHash -LiteralPath $Target).Hash -eq $Hash) { return }
    & curl.exe -fLsS --retry 3 --connect-timeout 20 --proto '=https' --proto-redir '=https' $Url -o "$Target.part"
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath "$Target.part").Hash -ne $Hash) { throw "Download or checksum failed for $Target" }
    Move-Item -LiteralPath "$Target.part" -Destination $Target -Force
}
foreach ($dir in '.tools','.models','data') { New-Item -Type Directory -Force -Path $dir | Out-Null }
$who=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
& icacls.exe data /inheritance:r /grant:r "*$($who):(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE) { throw 'Use a private local NTFS folder.' }
if (!(Test-Path .venv\Scripts\python.exe)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { & uv venv .venv --python 3.13 }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { & py -3.13 -m venv .venv }
    else { & python -m venv .venv }
    if ($LASTEXITCODE) { throw 'Install 64-bit Python 3.13 or uv first.' }
}
$python = '.venv\Scripts\python.exe'
& $python -c "import sys; assert sys.version_info[:2]==(3,13) and sys.maxsize>2**32"
if ($LASTEXITCODE) { throw 'Python 3.13 x64 is required.' }
if (Get-Command uv -ErrorAction SilentlyContinue) { & uv pip install --python $python --link-mode copy -r requirements.txt }
else { & $python -m pip install -r requirements.txt }
if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
Get-CheckedDownload 'https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%400.17.0/tectonic-0.17.0-x86_64-pc-windows-msvc.zip' '.tools\tex.zip' 'f61ce51f0b0ade1015b7de7ef368541c5424e9756ecbd0d7af97d6d48030845f'
Expand-Archive -LiteralPath .tools\tex.zip -DestinationPath .tools -Force
Write-Host 'Preparing TeX packages. First run can take several minutes.'
& .tools\tectonic.exe --untrusted -o .tools templates\warm.tex
if ($LASTEXITCODE) { throw 'TeX resource setup failed. Check internet connectivity and rerun setup.' }
if (!$NoEmbeddings) {
    $repo='https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
    Get-CheckedDownload "$repo/tokenizer.json" '.models\tokenizer.json' 'be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037'
    Get-CheckedDownload "$repo/onnx/model_quint8_avx2.onnx" '.models\mini.onnx' 'b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21'
}
if ($WithModel) {
    Get-CheckedDownload 'https://github.com/ggml-org/llama.cpp/releases/download/b13747/llama-b13747-bin-win-cpu-x64.zip' '.tools\llama.zip' '35421f4353be56745c2e6465d765b7551fcab62389ef39ce38bd83eceea3e19c'
    Expand-Archive -LiteralPath .tools\llama.zip -DestinationPath .tools\llama -Force
    Get-CheckedDownload 'https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/Qwen3-1.7B-Q4_K_M.gguf' '.models\qwen.gguf' 'b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897'
}
& $python -m pilot doctor
if ($LASTEXITCODE) { throw 'Hardware check failed.' }
Write-Host 'Ready. Use import-resume.ps1 and then start.ps1.'
