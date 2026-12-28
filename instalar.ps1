# Instala a Minha Maquina de Edicao para o seu usuario (Windows).
# Uso: powershell -ExecutionPolicy Bypass -File .\instalar.ps1
$ErrorActionPreference = "Continue"

$Origem = Split-Path -Parent $MyInvocation.MyCommand.Path
$Destino = Join-Path $HOME ".minha-maquina"
$ConfigOpencode = Join-Path $HOME ".config\opencode"
$script:falhas = 0

function Ok($msg) { Write-Host "  [ok] $msg" -ForegroundColor Green }
function Falta($msg) { Write-Host "  [falta] $msg" -ForegroundColor Yellow; $script:falhas++ }

Write-Host "== Minha Maquina de Edicao: instalacao =="

# 1) Ferramentas
if ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
  Ok "FFmpeg"
} else {
  Falta "FFmpeg. Instale com: winget install Gyan.FFmpeg (e reabra o terminal)"
}

$py = Get-Command python -ErrorAction SilentlyContinue
$pyOk = $false
if (-not $py) {
  Falta "Python 3.10 ou mais novo. Instale com: winget install Python.Python.3.12 (e reabra o terminal)"
} else {
  $ver = (& python -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null)
  if ($LASTEXITCODE -eq 0 -and $ver -and ([version]$ver -ge [version]"3.10")) {
    Ok "Python $ver"
    $pyOk = $true
  } else {
    Falta "Python 3.10 ou mais novo (encontrado: $ver). Instale com: winget install Python.Python.3.12"
  }
}

if ($pyOk) {
  & python -c "import faster_whisper" 2>$null
  if ($LASTEXITCODE -eq 0) {
    Ok "faster-whisper"
  } else {
    Write-Host "  [falta] faster-whisper. Tentando instalar para o seu usuario..."
    & python -m pip install --user faster-whisper *> $null
    & python -c "import faster_whisper" 2>$null
    if ($LASTEXITCODE -eq 0) {
      Ok "faster-whisper (instalado agora)"
    } else {
      Write-Host "  Nao consegui instalar sozinho. Rode: python -m pip install faster-whisper"
      $script:falhas++
    }
  }
}

if ($pyOk) {
  & python -c "import edge_tts" 2>$null
  if ($LASTEXITCODE -eq 0) {
    Ok "edge-tts"
  } else {
    Write-Host "  [falta] edge-tts (so para narracao). Tentando instalar para o seu usuario..."
    & python -m pip install --user edge-tts *> $null
    & python -c "import edge_tts" 2>$null
    if ($LASTEXITCODE -eq 0) {
      Ok "edge-tts (instalado agora)"
    } else {
      Write-Host "  Nao consegui instalar sozinho. Rode: python -m pip install edge-tts"
      $script:falhas++
    }
  }
}

# 2) Scripts
New-Item -ItemType Directory -Force -Path (Join-Path $Destino "scripts") | Out-Null
Copy-Item (Join-Path $Origem "scripts\*.py") (Join-Path $Destino "scripts") -Force
Ok "Scripts copiados para $Destino\scripts"
$fontsDest = Join-Path $Destino "fonts"
New-Item -ItemType Directory -Force -Path $fontsDest | Out-Null
$fonteOrigem = Join-Path $Origem "fonts\Inter-Bold.ttf"
if (Test-Path $fonteOrigem) { Copy-Item $fonteOrigem (Join-Path $fontsDest "Inter-Bold.ttf") -Force }
$fonteDest = Join-Path $fontsDest "Inter-Bold.ttf"
if (-not (Test-Path $fonteDest) -and $pyOk) {
  & python -c "import sys, urllib.request; d = urllib.request.urlopen('https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-700-normal.ttf', timeout=20).read(); assert d[:4] == b'\x00\x01\x00\x00' and len(d) > 20000; open(sys.argv[1], 'wb').write(d)" $fonteDest *> $null
}
if (Test-Path $fonteDest) {
  Ok "Fonte Inter Bold em $fontsDest"
} else {
  Write-Host "  [aviso] Nao consegui baixar a fonte Inter Bold. O estilo documentario usa Arial ate a fonte existir (o exportar tenta baixar de novo)."
}

# 2b) Biblioteca de musicas (CC0)
$musicasDest = Join-Path $Destino "musicas"
New-Item -ItemType Directory -Force -Path $musicasDest | Out-Null
if (Test-Path (Join-Path $Origem "musicas\catalogo.json")) {
  Copy-Item (Join-Path $Origem "musicas\catalogo.json") $musicasDest -Force
  if (Test-Path (Join-Path $Origem "musicas\LEIA-ME.txt")) { Copy-Item (Join-Path $Origem "musicas\LEIA-ME.txt") $musicasDest -Force }
  $musicasOk = $false
  if ($pyOk) {
    & python (Join-Path $Destino "scripts\musica.py") --baixar *> $null
    $musicasOk = ($LASTEXITCODE -eq 0)
  }
  if ($musicasOk) {
    Ok "Biblioteca de musicas em $musicasDest (5 musicas CC0)"
  } else {
    Write-Host "  [aviso] Nao consegui baixar as musicas da biblioteca agora. Com internet, rode: python $Destino\scripts\musica.py --baixar"
  }
}

# 3) Comandos e skill do OpenCode
New-Item -ItemType Directory -Force -Path (Join-Path $ConfigOpencode "commands"), (Join-Path $ConfigOpencode "skills") | Out-Null
$skillDest = Join-Path $ConfigOpencode "skills\maquina-de-edicao"
if (Test-Path $skillDest) { Remove-Item -Recurse -Force $skillDest }
Copy-Item -Recurse (Join-Path $Origem ".opencode\skills\maquina-de-edicao") $skillDest
Copy-Item (Join-Path $Origem ".opencode\commands\*.md") (Join-Path $ConfigOpencode "commands") -Force
Ok "Comandos /legendas, /limpar, /reels, /premiere, /narrar, /documentario e /musica instalados para o OpenCode"

# 4) Claude Code, se existir na maquina
$claude = Join-Path $HOME ".claude"
if (Test-Path $claude) {
  New-Item -ItemType Directory -Force -Path (Join-Path $claude "skills"), (Join-Path $claude "commands") | Out-Null
  $skillClaude = Join-Path $claude "skills\maquina-de-edicao"
  if (Test-Path $skillClaude) { Remove-Item -Recurse -Force $skillClaude }
  Copy-Item -Recurse (Join-Path $Origem ".opencode\skills\maquina-de-edicao") $skillClaude
  Copy-Item (Join-Path $Origem ".opencode\commands\*.md") (Join-Path $claude "commands") -Force
  Ok "Tambem instalei para o Claude Code"
}

Write-Host ""
if ($script:falhas -gt 0) {
  Write-Host "Atencao: $($script:falhas) ferramenta(s) faltando. Resolva os itens [falta] acima e rode o instalador de novo."
} else {
  Write-Host "Tudo pronto."
}
Write-Host ""
Write-Host "Como usar:"
Write-Host "  1. Crie uma pasta para o video e coloque a gravacao dentro dela em bruto\"
Write-Host "  2. Abra o terminal nessa pasta e rode: opencode"
Write-Host "  3. Digite /reels, /legendas, /limpar, /premiere, /narrar, /documentario ou /musica"
