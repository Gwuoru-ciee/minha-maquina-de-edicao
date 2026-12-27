#!/usr/bin/env python3
"""Monta a lista de cortes: os trechos do vídeo que ficam e os que saem.

Uso:
    python cortes.py edit/transcricao.json --duracao 125.4 --saida edit/cortes.json \
        --audio bruto/gravacao.mp4 --silencios 0.7 \
        --remover 12.5-18.0 --remover-fala "aqui eu erro a palavra"

O script NÃO altera o vídeo. Ele só grava edit/cortes.json.
Quem exporta o vídeo cortado é o exportar.py.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from comum import fmt_tempo, gravar_json, ler_json, normalizar

MINIMO_MANTER = 0.40   # trecho que fica com menos que isso vira corte
MINIMO_FINAL = 0.25    # depois de aplicar a folga, descarta sobras menores


def achar_fala(transcricao: dict, frase: str):
    """Devolve (inicio, fim) da primeira vez que a frase aparece na fala."""
    alvo = normalizar(frase).split()
    if not alvo:
        return None
    palavras = transcricao.get("palavras", [])
    tokens = [normalizar(w.get("texto", "")) for w in palavras]
    for i in range(len(tokens) - len(alvo) + 1):
        if all(tokens[i + j] == alvo[j] for j in range(len(alvo))):
            return (palavras[i]["inicio"], palavras[i + len(alvo) - 1]["fim"])
    return None


def detectar_silencios(audio, limiar_db: float, duracao_min: float, duracao: float):
    """Acha silêncios com o silencedetect do FFmpeg."""
    filtro = f"silencedetect=noise={limiar_db}dB:d={duracao_min}"
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio), "-af", filtro, "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError("FFmpeg não encontrado. Instale o FFmpeg e tente de novo.")
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg falhou ao procurar silêncios:\n{r.stderr[-800:]}")
    silencios = []
    inicio = None
    for linha in r.stderr.splitlines():
        m = re.search(r"silence_start:\s*(-?[\d.]+)", linha)
        if m:
            inicio = max(0.0, float(m.group(1)))
            continue
        m = re.search(r"silence_end:\s*([\d.]+)", linha)
        if m and inicio is not None:
            silencios.append((inicio, min(duracao, float(m.group(1)))))
            inicio = None
    if inicio is not None:  # silêncio que vai até o fim do arquivo
        silencios.append((inicio, duracao))
    return silencios


def juntar(intervalos):
    """Junta intervalos que se tocam ou se sobrepõem."""
    saida = []
    for a, b in sorted(intervalos):
        if b <= a:
            continue
        if saida and a <= saida[-1][1] + 0.02:
            saida[-1] = (saida[-1][0], max(saida[-1][1], b))
        else:
            saida.append((a, b))
    return saida


def complemento(removidos, duracao: float):
    """O que sobra do vídeo depois de tirar os trechos removidos."""
    manter = []
    t = 0.0
    for a, b in removidos:
        if a > t + 0.001:
            manter.append((t, a))
        t = max(t, b)
    if t < duracao - 0.001:
        manter.append((t, duracao))
    return manter


def ler_intervalo(texto: str):
    m = re.fullmatch(r"\s*([\d.,]+)\s*[-a:]\s*([\d.,]+)\s*", texto)
    if not m:
        raise ValueError(f"intervalo inválido: '{texto}' (use INICIO-FIM em segundos, ex.: 12.5-18)")
    a = float(m.group(1).replace(",", "."))
    b = float(m.group(2).replace(",", "."))
    if a < 0 or b <= a:
        raise ValueError(f"intervalo inválido: '{texto}'")
    return a, b


def main() -> int:
    p = argparse.ArgumentParser(description="Monta a lista de cortes sem alterar o vídeo.")
    p.add_argument("transcricao", nargs="?", default="edit/transcricao.json",
                   help="JSON gerado pelo transcrever.py (padrão: edit/transcricao.json).")
    p.add_argument("--saida", default="edit/cortes.json", help="JSON de saída (padrão: edit/cortes.json).")
    p.add_argument("--duracao", type=float, default=None, help="Duração do vídeo em segundos (padrão: usa a da transcrição).")
    p.add_argument("--audio", default=None, help="Arquivo de vídeo/áudio para achar silêncios.")
    p.add_argument("--silencios", type=float, default=None, metavar="SEG",
                   help="Remover pausas maiores que SEG segundos (ex.: 0.7). Exige --audio.")
    p.add_argument("--limiar", type=float, default=-35.0, help="Volume que conta como silêncio, em dB (padrão: -35).")
    p.add_argument("--remover", action="append", default=[], metavar="INI-FIM",
                   help="Remover o trecho INI-FIM, em segundos. Pode repetir.")
    p.add_argument("--remover-fala", action="append", default=[], metavar="FRASE",
                   help="Remover o trecho onde a FRASE é falada. Pode repetir.")
    p.add_argument("--folga", type=float, default=0.15, help="Segundos a mais antes e depois de cada --remover-fala (padrão: 0.15).")
    p.add_argument("--margem", type=float, default=0.08, help="Folga nas bordas de cada corte, em segundos (padrão: 0.08).")
    args = p.parse_args()

    transcricao_path = Path(args.transcricao)
    transcricao = ler_json(transcricao_path) if transcricao_path.is_file() else {"palavras": []}
    if not transcricao_path.is_file():
        print(f"AVISO: transcrição não encontrada em {transcricao_path}. Só os intervalos e silêncios serão usados.")

    duracao = args.duracao or transcricao.get("duracao")
    if not duracao:
        print("ERRO: informe a duração com --duracao (segundos).", file=sys.stderr)
        return 2
    duracao = float(duracao)

    remover: list[tuple[float, float]] = []
    pedidos: list[tuple[str, float, float]] = []  # (rótulo, inicio, fim) para o relatório

    for texto in args.remover:
        try:
            a, b = ler_intervalo(texto)
        except ValueError as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 2
        b = min(b, duracao)
        remover.append((a, b))
        pedidos.append((f"intervalo {texto}", a, b))

    for frase in args.remover_fala:
        achado = achar_fala(transcricao, frase)
        if not achado:
            print(f"AVISO: a frase '{frase}' não apareceu na transcrição. Nada foi cortado para ela.")
            continue
        a = max(0.0, achado[0] - args.folga)
        b = min(duracao, achado[1] + args.folga)
        remover.append((a, b))
        pedidos.append((f"fala '{frase}'", a, b))

    if args.silencios is not None:
        if not args.audio:
            print("ERRO: --silencios precisa de --audio (o vídeo ou áudio original).", file=sys.stderr)
            return 2
        try:
            silencios = detectar_silencios(args.audio, args.limiar, args.silencios, duracao)
        except RuntimeError as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1
        for a, b in silencios:
            remover.append((a, b))
        print(f"Silêncios com mais de {args.silencios:g} s: {len(silencios)}")
        if not silencios:
            print("Dica: aumente a duração mínima (--silencios) ou o limiar (ex.: --limiar -30).")

    removidos = juntar([(max(0.0, a), min(duracao, b)) for a, b in remover])
    manter = complemento(removidos, duracao)

    # trecho que sobra muito curto também sai
    curtos = [(a, b) for a, b in manter if (b - a) < MINIMO_MANTER]
    if curtos:
        removidos = juntar(removidos + curtos)
        manter = complemento(removidos, duracao)

    # folga nas bordas: começa um pouco depois do corte e termina um pouco antes
    ajustado = []
    for a, b in manter:
        if a > 0.001:
            a += args.margem
        if b < duracao - 0.001:
            b -= args.margem
        if b - a >= MINIMO_FINAL:
            ajustado.append((a, b))
    manter = ajustado

    if not manter:
        print("ERRO: os cortes removem o vídeo inteiro. Revise os intervalos.", file=sys.stderr)
        return 2

    total_manter = sum(b - a for a, b in manter)
    dados = {
        "duracao": round(duracao, 3),
        "manter": [{"inicio": round(a, 3), "fim": round(b, 3)} for a, b in manter],
        "removido": [{"inicio": round(a, 3), "fim": round(b, 3)} for a, b in removidos],
        "total_manter": round(total_manter, 3),
        "total_remover": round(duracao - total_manter, 3),
        "folga": args.folga,
        "margem": args.margem,
    }
    gravar_json(args.saida, dados)

    print()
    if pedidos:
        print("Pedidos (o que você mandou tirar):")
        for rotulo, a, b in pedidos:
            print(f"  - {rotulo}: {fmt_tempo(a)} -> {fmt_tempo(b)} ({b - a:.1f} s)")
        print()
    print(f"Vão sair {len(removidos)} trecho(s), total de {duracao - total_manter:.1f} s:")
    for a, b in removidos:
        print(f"  REMOVER  {fmt_tempo(a)} -> {fmt_tempo(b)}  ({b - a:.1f} s)")
    print(f"Vão ficar {len(manter)} trecho(s), total de {total_manter:.1f} s:")
    for a, b in manter:
        print(f"  MANTER   {fmt_tempo(a)} -> {fmt_tempo(b)}  ({b - a:.1f} s)")
    print()
    print(f"Lista salva em: {args.saida}")
    print(f"Duração final: {fmt_tempo(total_manter)} (era {fmt_tempo(duracao)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
