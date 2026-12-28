#!/usr/bin/env bash
# Instala a Minha Máquina de Edição para o seu usuário (Mac e Linux).
# Uso: bash instalar.sh
set -uo pipefail

ORIGEM="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESTINO="$HOME/.minha-maquina"
CONFIG_OPENCODE="$HOME/.config/opencode"
falhas=0

ok()    { printf '  [ok] %s\n' "$1"; }
falta() { printf '  [falta] %s\n' "$1"; falhas=$((falhas + 1)); }

echo "== Minha Maquina de Edicao: instalacao =="

# 1) Ferramentas
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  ok "FFmpeg ($(ffmpeg -version 2>/dev/null | head -1 | cut -d' ' -f1-3))"
else
  falta "FFmpeg. Instale com: brew install ffmpeg (Mac) ou pelo gerenciador de pacotes da sua distribuicao (Linux)"
fi

PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  falta "Python 3.10 ou mais novo. Instale com: brew install python (Mac)"
else
  if "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    ok "Python $("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  else
    falta "Python 3.10 ou mais novo (encontrado: $("$PY" --version 2>&1)). Instale com: brew install python (Mac)"
  fi
fi

if [ -n "$PY" ] && "$PY" -c 'import faster_whisper' >/dev/null 2>&1; then
  ok "faster-whisper"
elif [ -n "$PY" ]; then
  echo "  [falta] faster-whisper. Tentando instalar para o seu usuario..."
  if "$PY" -m pip install --user faster-whisper >/dev/null 2>&1 && "$PY" -c 'import faster_whisper' >/dev/null 2>&1; then
    ok "faster-whisper (instalado agora)"
  else
    echo "  Nao consegui instalar sozinho. Rode: $PY -m pip install faster-whisper"
    echo "  (Se o sistema bloquear, crie um ambiente: $PY -m venv ~/.minha-maquina/venv && ~/.minha-maquina/venv/bin/pip install faster-whisper)"
    falhas=$((falhas + 1))
  fi
fi

if [ -n "$PY" ] && "$PY" -c 'import edge_tts' >/dev/null 2>&1; then
  ok "edge-tts"
elif [ -n "$PY" ]; then
  echo "  [falta] edge-tts (so para narracao). Tentando instalar para o seu usuario..."
  if "$PY" -m pip install --user edge-tts >/dev/null 2>&1 && "$PY" -c 'import edge_tts' >/dev/null 2>&1; then
    ok "edge-tts (instalado agora)"
  else
    echo "  Nao consegui instalar sozinho. Rode: $PY -m pip install edge-tts"
    falhas=$((falhas + 1))
  fi
fi

# 2) Scripts
mkdir -p "$DESTINO/scripts"
cp "$ORIGEM/scripts/"*.py "$DESTINO/scripts/"
chmod +x "$DESTINO/scripts/"*.py
ok "Scripts copiados para $DESTINO/scripts"
mkdir -p "$DESTINO/fonts"
if [ -s "$ORIGEM/fonts/Inter-Bold.ttf" ]; then
  cp "$ORIGEM/fonts/Inter-Bold.ttf" "$DESTINO/fonts/"
fi
if [ -s "$DESTINO/fonts/Inter-Bold.ttf" ]; then
  ok "Fonte Inter Bold em $DESTINO/fonts"
elif [ -n "$PY" ]; then
  if "$PY" - "$DESTINO/fonts/Inter-Bold.ttf" >/dev/null 2>&1 <<'PYEOF'
import sys, urllib.request
d = urllib.request.urlopen("https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-700-normal.ttf", timeout=20).read()
assert d[:4] == b"\x00\x01\x00\x00" and len(d) > 20000
open(sys.argv[1], "wb").write(d)
PYEOF
  then
    ok "Fonte Inter Bold baixada para $DESTINO/fonts"
  else
    echo "  [aviso] Nao consegui baixar a fonte Inter Bold. O estilo documentario usa Arial ate a fonte existir (o exportar tenta baixar de novo)."
  fi
fi

# 2b) Biblioteca de musicas (CC0)
mkdir -p "$DESTINO/musicas"
if [ -f "$ORIGEM/musicas/catalogo.json" ]; then
  cp "$ORIGEM/musicas/catalogo.json" "$DESTINO/musicas/"
  if [ -f "$ORIGEM/musicas/LEIA-ME.txt" ]; then
    cp "$ORIGEM/musicas/LEIA-ME.txt" "$DESTINO/musicas/"
  fi
  if [ -n "$PY" ] && "$PY" "$DESTINO/scripts/musica.py" --baixar >/dev/null 2>&1; then
    ok "Biblioteca de musicas em $DESTINO/musicas (5 musicas CC0)"
  else
    echo "  [aviso] Nao consegui baixar as musicas da biblioteca agora. Com internet, rode: $PY $DESTINO/scripts/musica.py --baixar"
  fi
fi

# 3) Comandos e skill do OpenCode
mkdir -p "$CONFIG_OPENCODE/commands" "$CONFIG_OPENCODE/skills"
rm -rf "$CONFIG_OPENCODE/skills/maquina-de-edicao"
cp -R "$ORIGEM/.opencode/skills/maquina-de-edicao" "$CONFIG_OPENCODE/skills/"
cp "$ORIGEM/.opencode/commands/"*.md "$CONFIG_OPENCODE/commands/"
ok "Comandos /legendas, /limpar, /reels, /premiere, /narrar, /documentario e /musica instalados para o OpenCode"

# 4) Claude Code, se existir na maquina
if [ -d "$HOME/.claude" ]; then
  mkdir -p "$HOME/.claude/skills" "$HOME/.claude/commands"
  rm -rf "$HOME/.claude/skills/maquina-de-edicao"
  cp -R "$ORIGEM/.opencode/skills/maquina-de-edicao" "$HOME/.claude/skills/"
  cp "$ORIGEM/.opencode/commands/"*.md "$HOME/.claude/commands/"
  ok "Tambem instalei para o Claude Code"
fi

echo
if [ "$falhas" -gt 0 ]; then
  echo "Atencao: $falhas ferramenta(s) faltando. Resolva os itens [falta] acima e rode o instalador de novo."
else
  echo "Tudo pronto."
fi
echo
echo "Como usar:"
echo "  1. Crie uma pasta para o video e coloque a gravacao dentro dela em bruto/"
echo "  2. Abra o terminal nessa pasta e rode: opencode"
echo "  3. Digite /reels, /legendas, /limpar, /premiere, /narrar, /documentario ou /musica"
