#!/usr/bin/env python3
"""Cria uma narração com voz artificial (edge-tts) e, se quiser, coloca no vídeo.

Uso:
    python narrar.py "Texto da narração."
    python narrar.py --texto-arquivo edit/roteiro.txt --voz pt-BR-AntonioNeural
    python narrar.py --texto-arquivo edit/roteiro.txt --video edit/final.mp4 \
        --modo misturar --saida edit/final_narrado.mp4

Precisa de internet e da biblioteca edge-tts: python -m pip install edge-tts
Gera: edit/narracao.mp3 e, com --video, edit/final_narrado.mp4.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path

from comum import fmt_tempo

VOZ_PADRAO = "pt-BR-FranciscaNeural"
ROTEIRO_PADRAO = "edit/roteiro.txt"


# ----------------------------------------------------------------------------
# Sondagem (ffprobe)
# ----------------------------------------------------------------------------

def sondar_arquivo(arquivo) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(arquivo),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError("ffprobe não encontrado. Instale o FFmpeg (que já traz o ffprobe).")
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe não conseguiu ler o arquivo {arquivo}:\n{r.stderr[-400:]}")
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duracao = info.get("format", {}).get("duration")
    if not duracao and video:
        duracao = video.get("duration")
    if not duracao and audio:
        duracao = audio.get("duration")
    return {
        "duracao": float(duracao) if duracao else 0.0,
        "tem_video": video is not None,
        "tem_audio": audio is not None,
        "video_codec": (video or {}).get("codec_name") or "",
    }


# ----------------------------------------------------------------------------
# edge-tts
# ----------------------------------------------------------------------------

def carregar_edge_tts():
    try:
        import edge_tts
    except ImportError:
        return None
    return edge_tts


def listar_vozes(edge_tts, idioma: str | None) -> int:
    try:
        vozes = asyncio.run(edge_tts.list_voices())
    except Exception as erro:
        print(f"ERRO ao buscar as vozes (precisa de internet): {erro}", file=sys.stderr)
        return 1
    alvo = (idioma or "").lower()
    mostrar = [v for v in vozes if not alvo or str(v.get("Locale", "")).lower().startswith(alvo)]
    genero = {"Female": "feminina", "Male": "masculina"}
    if not mostrar:
        print(f"Nenhuma voz encontrada para o idioma '{idioma}'. Use --idioma todos para listar todas.")
        return 1
    print(f"Vozes disponíveis ({len(mostrar)}):")
    for v in sorted(mostrar, key=lambda x: (x.get("Locale", ""), x.get("ShortName", ""))):
        g = genero.get(v.get("Gender", ""), v.get("Gender", ""))
        print(f"  {v.get('ShortName', '')}  ({g}, {v.get('Locale', '')})")
    print()
    print("Use com: --voz NOME_DA_VOZ")
    return 0


def gerar_narracao(edge_tts, texto: str, voz: str, velocidade: int, tom: int,
                   volume_voz: int, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    comunicar = edge_tts.Communicate(
        texto,
        voz,
        rate=f"{velocidade:+d}%",
        pitch=f"{tom:+d}Hz",
        volume=f"{volume_voz:+d}%",
    )
    asyncio.run(comunicar.save(str(destino)))


# ----------------------------------------------------------------------------
# FFmpeg: colocar a narração no vídeo
# ----------------------------------------------------------------------------

def colocar_no_video(video: Path, info_video: dict, narracao: Path, dur_narracao: float,
                     inicio: float, modo: str, volume_original: float, saida: Path) -> None:
    dur_video = info_video["duracao"]
    if inicio >= dur_video - 0.05:
        raise ValueError(
            f"--inicio ({inicio:g} s) passa do fim do vídeo ({dur_video:.1f} s)."
        )
    if inicio + dur_narracao > dur_video + 0.05:
        print(
            f"AVISO: a narração tem {dur_narracao:.1f} s e começa em {inicio:.1f} s; "
            f"passa do fim do vídeo ({dur_video:.1f} s). O que passar será cortado."
        )

    ms = int(round(max(0.0, inicio) * 1000))
    partes = []
    if info_video["tem_audio"] and modo == "misturar":
        partes.append(f"[0:a:0]aresample=48000,volume={volume_original:g}dB[orig]")
        partes.append(f"[1:a:0]aresample=48000,adelay={ms}:all=1[nar]")
        partes.append(
            "[orig][nar]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95,atrim=end={dur_video:.3f}[a]"
        )
    else:
        # substituir (ou vídeo sem som): fica só a narração, cortada no fim do vídeo
        partes.append(f"[1:a:0]aresample=48000,adelay={ms}:all=1,atrim=end={dur_video:.3f}[a]")
    script = ";".join(partes)

    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video), "-i", str(narracao),
        "-filter_complex", script,
        "-map", "0:v:0", "-map", "[a]",
    ]
    copiar_video = (
        video.suffix.lower() in (".mp4", ".mov", ".m4v")
        and info_video["video_codec"] in ("h264", "hevc", "mpeg4")
    )
    if copiar_video:
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(saida)]

    saida.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg falhou:\n{r.stderr[-1200:]}")


# ----------------------------------------------------------------------------
# Entrada de texto
# ----------------------------------------------------------------------------

def obter_texto(args) -> tuple[str | None, str | None]:
    """Devolve (texto, erro)."""
    if args.texto and args.texto_arquivo:
        return None, "use o texto na linha de comando ou --texto-arquivo, não os dois."
    if args.texto_arquivo:
        caminho = Path(args.texto_arquivo)
        if not caminho.is_file():
            return None, f"arquivo de texto não encontrado: {caminho}"
        texto = caminho.read_text(encoding="utf-8").strip()
    elif args.texto:
        texto = args.texto.strip()
    elif Path(ROTEIRO_PADRAO).is_file():
        texto = Path(ROTEIRO_PADRAO).read_text(encoding="utf-8").strip()
        print(f"Usando o texto de {ROTEIRO_PADRAO}.")
    else:
        return None, (
            "informe o texto da narração entre aspas, ou use --texto-arquivo ARQUIVO, "
            f"ou crie {ROTEIRO_PADRAO} com o texto."
        )
    texto = " ".join(texto.split())
    if not texto:
        return None, "o texto da narração está vazio."
    return texto, None


def main() -> int:
    p = argparse.ArgumentParser(
        description="Cria uma narração com voz artificial (edge-tts) e, se quiser, coloca no vídeo."
    )
    p.add_argument("texto", nargs="?", default=None,
                   help="Texto que a voz vai falar. Sem ele, usa --texto-arquivo ou edit/roteiro.txt.")
    p.add_argument("--texto-arquivo", default=None, metavar="ARQUIVO",
                   help="Arquivo de texto (UTF-8) com o roteiro da narração.")
    p.add_argument("--voz", default=VOZ_PADRAO,
                   help=f"Voz do edge-tts (padrão: {VOZ_PADRAO}). Use --listar-vozes para ver as opções.")
    p.add_argument("--velocidade", type=int, default=0, metavar="PCT",
                   help="Velocidade da fala em %% (padrão: 0; ex.: 10 = 10%% mais rápido, -15 = mais devagar).")
    p.add_argument("--tom", type=int, default=0, metavar="HZ",
                   help="Tom da voz em Hz (padrão: 0; ex.: -10 = mais grave, 10 = mais agudo).")
    p.add_argument("--volume-voz", type=int, default=0, metavar="PCT",
                   help="Volume da voz em %% (padrão: 0; ex.: 20 = mais alto).")
    p.add_argument("--audio", default="edit/narracao.mp3",
                   help="Arquivo de áudio da narração (padrão: edit/narracao.mp3).")
    p.add_argument("--video", default=None,
                   help="Vídeo onde a narração entra (ex.: edit/final.mp4). Sem ele, só gera o áudio.")
    p.add_argument("--modo", choices=["misturar", "substituir"], default="misturar",
                   help="misturar: narração por cima do som original (padrão). "
                        "substituir: tira o som original e fica só a narração.")
    p.add_argument("--inicio", type=float, default=0.0, metavar="SEG",
                   help="Segundo do vídeo em que a narração começa (padrão: 0).")
    p.add_argument("--volume-original", type=float, default=-12.0, metavar="DB",
                   help="No modo misturar, quanto o som original abaixa, em dB (padrão: -12).")
    p.add_argument("--saida", default="edit/final_narrado.mp4",
                   help="Vídeo final com a narração (padrão: edit/final_narrado.mp4).")
    p.add_argument("--listar-vozes", action="store_true",
                   help="Lista as vozes do edge-tts e sai.")
    p.add_argument("--idioma", default="pt-BR", metavar="IDIOMA",
                   help="Filtro de idioma para --listar-vozes (padrão: pt-BR; use todos para ver todas).")
    args = p.parse_args()

    edge_tts = carregar_edge_tts()
    if edge_tts is None:
        print("ERRO: falta instalar o edge-tts.", file=sys.stderr)
        print("Rode: python -m pip install edge-tts", file=sys.stderr)
        return 2

    if args.listar_vozes:
        idioma = None if args.idioma.lower() == "todos" else args.idioma
        return listar_vozes(edge_tts, idioma)

    texto, erro = obter_texto(args)
    if erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2

    # valida o vídeo antes de gerar a narração (para não gastar tempo à toa)
    info_video = None
    video = None
    if args.video:
        video = Path(args.video)
        if not video.is_file():
            print(f"ERRO: vídeo não encontrado: {video}", file=sys.stderr)
            return 2
        try:
            info_video = sondar_arquivo(video)
        except RuntimeError as erro2:
            print(f"ERRO: {erro2}", file=sys.stderr)
            return 1
        if not info_video["tem_video"]:
            print(f"ERRO: o arquivo não tem imagem de vídeo: {video}", file=sys.stderr)
            return 2
        if Path(args.saida).resolve() == video.resolve():
            print("ERRO: --saida não pode ser o mesmo arquivo do --video. Escolha outro nome (ex.: edit/final_narrado.mp4).", file=sys.stderr)
            return 2
        if args.inicio >= info_video["duracao"] - 0.05:
            print(f"ERRO: --inicio ({args.inicio:g} s) passa do fim do vídeo ({info_video['duracao']:.1f} s).", file=sys.stderr)
            return 2

    audio = Path(args.audio)
    print(f"Gerando narração com a voz '{args.voz}' (precisa de internet)...")
    try:
        gerar_narracao(edge_tts, texto, args.voz, args.velocidade, args.tom, args.volume_voz, audio)
    except Exception as erro2:
        print(f"ERRO ao gerar a narração: {erro2}", file=sys.stderr)
        print("Confira a internet e o nome da voz (veja com --listar-vozes).", file=sys.stderr)
        return 1
    if not audio.is_file() or audio.stat().st_size == 0:
        print("ERRO: o edge-tts não devolveu áudio. Confira a internet e o nome da voz (veja com --listar-vozes).", file=sys.stderr)
        return 1

    try:
        dur_narracao = sondar_arquivo(audio)["duracao"]
    except RuntimeError as erro2:
        print(f"ERRO: {erro2}", file=sys.stderr)
        return 1

    print()
    print(f"Narração: {audio}")
    print(f"Voz: {args.voz}")
    print(f"Duração da narração: {dur_narracao:.1f} s ({fmt_tempo(dur_narracao)})")
    print(f"Palavras: {len(texto.split())}")

    if not video:
        print()
        print("Dica: para colocar no vídeo, rode de novo com --video ARQUIVO (ex.: edit/final.mp4).")
        print(f"Arquivo gerado com sucesso: {audio}")
        return 0

    saida = Path(args.saida)
    try:
        colocar_no_video(video, info_video, audio, dur_narracao, args.inicio,
                         args.modo, args.volume_original, saida)
    except (ValueError, RuntimeError) as erro2:
        print(f"ERRO: {erro2}", file=sys.stderr)
        return 1

    print()
    print(f"Vídeo com narração: {saida}")
    print(f"Modo: {args.modo}" + (" (som original abaixado em %g dB)" % args.volume_original
                               if args.modo == "misturar" and info_video["tem_audio"] else ""))
    print(f"Narração começa em: {args.inicio:.1f} s")
    print(f"Duração do vídeo: {info_video['duracao']:.1f} s")
    print(f"Arquivo gerado com sucesso: {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
