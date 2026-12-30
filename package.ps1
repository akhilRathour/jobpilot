$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive=Join-Path $PSScriptRoot 'AI-JobPilot.zip'
$items=@('.gitignore','README.md','LICENSE','requirements.txt','benchmark.py','setup.ps1','start.ps1','import-resume.ps1','model.ps1','register-task.ps1','package.ps1','Open JobPilot.cmd')
foreach ($dir in 'docs','pilot','static','templates','tests') {
    foreach ($f in Get-ChildItem -File -LiteralPath $dir) {
        if ($f.Extension -in '.py','.md','.sql','.json','.csv','.html','.js','.css','.tex') { $items+="$dir/$($f.Name)" }
    }
}
$zip=[IO.Compression.ZipFile]::Open("$archive.new",[IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($name in $items) {
        $file=Join-Path $PSScriptRoot $name
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,$file,"AI-JobPilot/$name") | Out-Null
    }
} finally { $zip.Dispose() }
Move-Item -LiteralPath "$archive.new" -Destination $archive -Force
Get-FileHash -LiteralPath $archive
