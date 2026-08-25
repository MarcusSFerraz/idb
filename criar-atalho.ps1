# ══════════════════════════════════════════════════════════════════════════════
# criar-atalho.ps1  —  cria um atalho do idb para fixar na barra de tarefas
# ══════════════════════════════════════════════════════════════════════════════
# Gera um atalho (.lnk) na Área de Trabalho que abre o idb (Git Bash + idb.sh)
# já como administrador. Depois, clique com o botão direito no atalho e escolha
# "Fixar na barra de tarefas" (Windows 11: "Mostrar mais opções" primeiro).
#
# Uso (no PowerShell ou pelo Git Bash com  ! powershell -File criar-atalho.ps1 ):
#   powershell -NoProfile -ExecutionPolicy Bypass -File "C:\idb\criar-atalho.ps1"
# ══════════════════════════════════════════════════════════════════════════════
$ErrorActionPreference = 'Stop'

# ── idb.sh fica na mesma pasta deste script
$RepoDir = $PSScriptRoot
$IdbSh   = Join-Path $RepoDir 'idb.sh'
if (-not (Test-Path -LiteralPath $IdbSh)) { throw "idb.sh nao encontrado em $RepoDir" }

# ── Localiza a instalacao do Git for Windows
$gitRoot = $null
$cmd = Get-Command git -ErrorAction SilentlyContinue
if ($cmd) { $gitRoot = Split-Path (Split-Path $cmd.Source -Parent) -Parent }  # ...\Git\cmd\git.exe -> ...\Git
if (-not $gitRoot -or -not (Test-Path (Join-Path $gitRoot 'git-bash.exe'))) {
    foreach ($c in @("$env:ProgramFiles\Git", "${env:ProgramFiles(x86)}\Git", "$env:LOCALAPPDATA\Programs\Git")) {
        if ($c -and (Test-Path (Join-Path $c 'git-bash.exe'))) { $gitRoot = $c; break }
    }
}
if (-not $gitRoot) { throw "Git for Windows nao encontrado. Instale o Git ou ajuste o caminho." }

$Mintty  = Join-Path $gitRoot 'usr\bin\mintty.exe'
$GitBash = Join-Path $gitRoot 'git-bash.exe'
if (-not (Test-Path $Mintty)) { throw "mintty.exe nao encontrado em $Mintty" }

# ── Converte C:\idb\idb.sh -> /c/idb/idb.sh (caminho MSYS que o bash entende)
function To-Msys([string]$p) {
    $p = $p -replace '\\','/'
    if ($p -match '^([A-Za-z]):/(.*)$') { return '/' + $Matches[1].ToLower() + '/' + $Matches[2] }
    return $p
}
$IdbMsys = To-Msys $IdbSh

# ── Cria o atalho na Area de Trabalho
$Desktop = [Environment]::GetFolderPath('Desktop')
$LnkPath = Join-Path $Desktop 'idb.lnk'

$sh  = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut($LnkPath)
$lnk.TargetPath       = $Mintty
$lnk.Arguments        = "/usr/bin/bash --login `"$IdbMsys`""
$lnk.WorkingDirectory = $RepoDir
$lnk.IconLocation     = "$GitBash,0"
$lnk.Description       = 'idb - Instanciar/Gerenciar banco'
$lnk.WindowStyle      = 1
$lnk.Save()

# ── Marca "Executar como administrador" (idb.sh exige admin; evita janela dupla)
$bytes = [System.IO.File]::ReadAllBytes($LnkPath)
$bytes[0x15] = $bytes[0x15] -bor 0x20
[System.IO.File]::WriteAllBytes($LnkPath, $bytes)

Write-Host ""
Write-Host "Atalho criado em: $LnkPath" -ForegroundColor Green
Write-Host ""
Write-Host "Para fixar na barra de tarefas:" -ForegroundColor Cyan
Write-Host "  1. Clique com o botao direito no atalho 'idb' na Area de Trabalho."
Write-Host "  2. (Windows 11) Escolha 'Mostrar mais opcoes'."
Write-Host "  3. Clique em 'Fixar na barra de tarefas'."
Write-Host ""
Write-Host "Depois disso, basta clicar no icone da barra para abrir o idb (o UAC vai pedir confirmacao)."
