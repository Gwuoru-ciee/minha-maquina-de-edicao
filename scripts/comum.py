"""Funções compartilhadas pelos scripts da Minha Máquina de Edição."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path


def ler_json(caminho) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def gravar_json(caminho, dados: dict) -> None:
    p = Path(caminho)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e sem pontuação. Serve para comparar falas."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return " ".join(t.split())


def fmt_tempo(seg: float) -> str:
    """hh:mm:ss.mmm (para ler na tela)."""
    seg = max(0.0, float(seg))
    h = int(seg // 3600)
    m = int(seg % 3600 // 60)
    s = seg % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def fmt_srt(seg: float) -> str:
    """hh:mm:ss,mmm (formato do arquivo .srt)."""
    ms = int(round(max(0.0, float(seg)) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_ass(seg: float) -> str:
    """h:mm:ss.cc (formato do arquivo .ass)."""
    cs = int(round(max(0.0, float(seg)) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"
