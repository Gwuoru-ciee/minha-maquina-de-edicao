#!/usr/bin/env python3
"""Transcreve um vídeo ou áudio e grava os tempos de cada palavra.

Uso:
    python transcrever.py bruto/gravacao.mp4
    python transcrever.py bruto/gravacao.mp4 --saida edit/transcricao.json --modelo small --idioma pt

Saída: JSON com "duracao", "idioma", "palavras" (inicio, fim, texto) e "segmentos".
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from comum import fmt_tempo, gravar_json


def carregar_audio(caminho: Path, taxa: int = 16000):
    """Extrai o áudio em 16 kHz, mono, como números (float32), usando o FFmpeg.

    Fazemos assim em vez de deixar o faster-whisper abrir o arquivo, porque
    algumas versões da biblioteca que ele usa internamente (PyAV) quebram
    com arquivos comuns. O FFmpeg já é necessário para o resto da máquina.
    """
    import numpy as np

    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(caminho),
        "-vn", "-ac", "1", "-ar", str(taxa), "-f", "f32le", "-",
    ]
    try:
        r = subprocess.run(cmd, capture_output=True)
    except FileNotFoundError:
        raise RuntimeError("FFmpeg não encontrado. Instale o FFmpeg e tente de novo.")
    if r.returncode != 0 or not r.stdout:
        detalhe = r.stderr.decode("utf-8", errors="ignore").strip()[-300:]
        raise RuntimeError(f"O FFmpeg não conseguiu ler o áudio de {caminho}. {detalhe}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def main() -> int:
    p = argparse.ArgumentParser(description="Transcreve vídeo ou áudio com faster-whisper.")
    p.add_argument("arquivo", help="Vídeo ou áudio de entrada.")
    p.add_argument("--saida", default="edit/transcricao.json", help="JSON de saída (padrão: edit/transcricao.json).")
    p.add_argument("--modelo", default="small", help="tiny, base, small, medium ou large-v3 (padrão: small).")
    p.add_argument("--idioma", default="pt", help="Idioma da fala: pt, en, es... Use 'auto' para detectar (padrão: pt).")
    p.add_argument("--dispositivo", default="auto", help="auto, cpu ou cuda (padrão: auto).")
    args = p.parse_args()

    entrada = Path(args.arquivo)
    if not entrada.is_file():
        print(f"ERRO: arquivo não encontrado: {entrada}", file=sys.stderr)
        return 2

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("ERRO: falta instalar o faster-whisper.", file=sys.stderr)
        print("Rode: python -m pip install faster-whisper", file=sys.stderr)
        return 2

    print(f"Transcrevendo {entrada.name} com o modelo '{args.modelo}'.")
    print("Na primeira vez, o modelo é baixado (pode levar alguns minutos).")
    try:
        modelo = WhisperModel(args.modelo, device=args.dispositivo, compute_type="default")
    except Exception as erro:  # modelo inexistente, sem internet, etc.
        print(f"ERRO ao carregar o modelo: {erro}", file=sys.stderr)
        return 1

    try:
        audio = carregar_audio(entrada)
    except RuntimeError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    idioma = None if args.idioma.lower() == "auto" else args.idioma
    try:
        segmentos_iter, info = modelo.transcribe(
            audio,
            language=idioma,
            word_timestamps=True,
            beam_size=5,
        )
        palavras: list[dict] = []
        segmentos: list[dict] = []
        for seg in segmentos_iter:
            texto = seg.text.strip()
            if texto:
                segmentos.append({"inicio": round(seg.start, 3), "fim": round(seg.end, 3), "texto": texto})
                print(f"  [{fmt_tempo(seg.start)}] {texto}")
            for w in seg.words or []:
                limpo = w.word.strip()
                if limpo:
                    palavras.append({"inicio": round(w.start, 3), "fim": round(w.end, 3), "texto": limpo})
    except Exception as erro:
        print(f"ERRO na transcrição: {erro}", file=sys.stderr)
        return 1

    dados = {
        "arquivo": str(entrada),
        "idioma": info.language,
        "duracao": round(info.duration, 3),
        "palavras": palavras,
        "segmentos": segmentos,
    }
    gravar_json(args.saida, dados)

    print()
    print(f"Idioma detectado: {info.language}")
    print(f"Duração: {fmt_tempo(info.duration)}")
    print(f"Palavras: {len(palavras)}")
    print(f"Transcrição salva em: {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
