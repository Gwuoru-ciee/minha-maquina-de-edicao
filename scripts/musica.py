#!/usr/bin/env python3
"""Biblioteca de músicas de fundo (CC0) e mistura no vídeo.

Uso:
    python musica.py --listar
    python musica.py --listar --humor documentario
    python musica.py --baixar
    python musica.py --video edit/final.mp4 --musica calma --saida edit/final_com_musica.mp4

As músicas ficam na pasta "musicas" ao lado de "scripts" (no projeto) ou em
~/.minha-maquina/musicas (instalado). O catálogo é musicas/catalogo.json.
Gera: o vídeo com a música por baixo do som original (volume abaixado, com
entrada e saída suaves).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

from comum import normalizar

PASTA = Path(__file__).resolve().parent.parent / "musicas"
CATALOGO = PASTA / "catalogo.json"
EXTENSOES = (".mp3", ".ogg", ".m4a", ".wav", ".flac", ".aac")
VOLUME_PADRAO = -18.0
VOLUME_SEM_SOM = 0.0
FADE_PADRAO = 1.5


# ----------------------------------------------------------------------------
# Catálogo e biblioteca
# ----------------------------------------------------------------------------

def ler_catalogo() -> list[dict]:
    if not CATALOGO.is_file():
        return []
    try:
        dados = json.loads(CATALOGO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [m for m in dados.get("musicas", []) if m.get("arquivo") and m.get("fonte")]


def _etiquetas(item: dict) -> list[str]:
    nomes = [
        item.get("nome", ""), item.get("titulo", ""), item.get("humor", ""),
        item.get("arquivo", ""), Path(item.get("arquivo", "")).stem,
    ] + list(item.get("apelidos", []))
    return [normalizar(x) for x in nomes if x]


def _procurar_item(nome: str) -> dict | None:
    alvo = normalizar(nome)
    if not alvo:
        return None
    for item in ler_catalogo():
        if alvo in _etiquetas(item):
            return item
    return None


def _baixar_item(item: dict) -> Path:
    PASTA.mkdir(parents=True, exist_ok=True)
    destino = PASTA / item["arquivo"]
    pedido = urllib.request.Request(
        item["fonte"], headers={"User-Agent": "Mozilla/5.0 (minha-maquina-de-edicao)"}
    )
    with urllib.request.urlopen(pedido, timeout=90) as resposta:
        dados = resposta.read()
    if len(dados) < 5000:
        raise RuntimeError("o arquivo baixado é pequeno demais")
    parcial = destino.with_name(destino.name + ".parcial")
    parcial.write_bytes(dados)
    parcial.replace(destino)
    return destino


def baixar(nomes: list[str] | None = None) -> tuple[int, list[str]]:
    """Baixa as músicas do catálogo que faltam. Devolve (quantas ok, nomes que falharam)."""
    catalogo = ler_catalogo()
    if not catalogo:
        print(f"AVISO: catálogo de músicas não encontrado em {CATALOGO}.")
        return 0, []
    if nomes:
        itens = []
        for nome in nomes:
            item = _procurar_item(nome)
            if item is None:
                print(f"AVISO: música '{nome}' não está no catálogo.")
            else:
                itens.append(item)
    else:
        itens = catalogo
    ok, falhas = 0, []
    for item in itens:
        destino = PASTA / item["arquivo"]
        if destino.is_file() and destino.stat().st_size > 0:
            ok += 1
            print(f"  [ok] {item['nome']} (já estava na pasta)")
            continue
        try:
            _baixar_item(item)
            ok += 1
            print(f"  [ok] {item['nome']} ({item['titulo']} - {item['autor']})")
        except Exception as erro:
            falhas.append(item["nome"])
            print(f"  [falha] {item['nome']}: {erro}")
    return ok, falhas


def descrever(caminho) -> str:
    caminho = Path(caminho)
    for item in ler_catalogo():
        if item["arquivo"] == caminho.name or (PASTA / item["arquivo"]).resolve() == caminho.resolve():
            return f"{item['nome']} - {item['titulo']} ({item['autor']})"
    return caminho.stem


def resolver(nome: str) -> Path:
    """Aceita nome da biblioteca (ex.: calma), apelido (ex.: documentario) ou caminho de arquivo."""
    texto = (nome or "").strip().strip('"').strip("'")
    if not texto:
        raise ValueError("informe o nome da música (veja com: python musica.py --listar) ou o caminho de um arquivo.")
    caminho = Path(texto).expanduser()
    if caminho.is_file():
        return caminho.resolve()
    item = _procurar_item(texto)
    if item is not None:
        destino = PASTA / item["arquivo"]
        if destino.is_file() and destino.stat().st_size > 0:
            return destino.resolve()
        print(f"Baixando a música '{item['nome']}' (CC0, precisa de internet)...")
        try:
            return _baixar_item(item).resolve()
        except Exception as erro:
            raise RuntimeError(f"não consegui baixar a música '{item['nome']}' (precisa de internet): {erro}")
    if PASTA.is_dir():
        for arq in sorted(PASTA.iterdir()):
            if arq.is_file() and arq.suffix.lower() in EXTENSOES and normalizar(arq.stem) == normalizar(texto):
                return arq.resolve()
    nomes = ", ".join(item.get("nome", "?") for item in ler_catalogo()) or "(nenhuma)"
    raise ValueError(
        f"música não encontrada: '{nome}'. Disponíveis na biblioteca: {nomes}. "
        "Você também pode passar o caminho de um arquivo de áudio (ex.: musicas/minha-musica.mp3)."
    )


def listar(humor: str | None = None) -> None:
    catalogo = ler_catalogo()
    print(f"Biblioteca de músicas: {PASTA}")
    if not catalogo:
        print("  (catálogo não encontrado; coloque arquivos de áudio na pasta acima)")
    filtro = normalizar(humor) if humor else None
    achou = 0
    for item in catalogo:
        if filtro and not any(filtro in e for e in _etiquetas(item)):
            continue
        achou += 1
        arq = PASTA / item["arquivo"]
        estado = "baixada" if arq.is_file() and arq.stat().st_size > 0 else "falta baixar"
        dur = item.get("duracao")
        dur_txt = f"{int(dur) // 60}:{int(dur) % 60:02d}" if dur else "?:??"
        print(f"  {item['nome']:<10} {dur_txt:>5}  {item['titulo']} - {item['autor']}  [{estado}]")
        print(f"             humor: {item.get('humor', '')}")
    if filtro and not achou:
        print(f"  Nenhuma música com '{humor}'. Use --listar para ver todas.")
    conhecidos = {item["arquivo"] for item in catalogo}
    extras = []
    if PASTA.is_dir():
        for arq in sorted(PASTA.iterdir()):
            if arq.is_file() and arq.suffix.lower() in EXTENSOES and arq.name not in conhecidos:
                extras.append(arq)
    if extras and not filtro:
        print("Outras músicas na pasta (adicionadas por você):")
        for arq in extras:
            print(f"  {arq.name}")
    print()
    print("Para usar: exportar.py ... --musica NOME  ou  musica.py --video VIDEO --musica NOME")
    print("Para baixar as que faltam: python musica.py --baixar")


# ----------------------------------------------------------------------------
# FFmpeg: música de fundo no vídeo
# ----------------------------------------------------------------------------

def _sondar(arquivo: Path) -> tuple[dict | None, dict | None, float]:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(arquivo),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe não conseguiu ler o vídeo {arquivo}:\n{r.stderr[-400:]}")
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration") or 0.0)
    return video, audio, dur


def _para_estereo(info: dict) -> str:
    """Filtro que deixa o áudio em estéreo sem mudar o volume (mono vai inteiro nos dois lados)."""
    canais = int(info.get("channels") or 2)
    layout = str(info.get("channel_layout") or "").lower()
    if canais == 1 or layout == "mono":
        return "pan=stereo|c0=c0|c1=c0"
    return "aformat=channel_layouts=stereo"


def misturar(video, musica, saida, volume_db: float | None = None, fade: float = FADE_PADRAO) -> float:
    """Coloca a música por baixo do som do vídeo (ou sozinha, se o vídeo não tem som).

    A música repete se for mais curta que o vídeo, entra e sai com fade e para no
    fim do vídeo. O vídeo não é recodificado quando o formato permite.
    volume_db=None usa o padrão: -18 dB por baixo do som original, ou 0 dB (volume
    cheio) quando o vídeo não tem som. Devolve o volume usado, em dB.
    """
    video, musica, saida = Path(video), Path(musica), Path(saida)
    if not video.is_file():
        raise ValueError(f"vídeo não encontrado: {video}")
    if not musica.is_file():
        raise ValueError(f"música não encontrada: {musica}")
    if fade < 0:
        raise ValueError("--musica-fade não pode ser negativo.")
    try:
        info_video, info_audio, dur = _sondar(video)
    except FileNotFoundError:
        raise RuntimeError("ffprobe não encontrado. Instale o FFmpeg (que já traz o ffprobe).")
    if info_video is None:
        raise ValueError(f"o arquivo não tem imagem de vídeo: {video}")
    if dur <= 0.1:
        raise ValueError(f"não consegui ler a duração do vídeo: {video}")
    if saida.resolve() == video.resolve():
        raise ValueError("--saida não pode ser o mesmo arquivo do vídeo. Escolha outro nome (ex.: edit/final_com_musica.mp4).")

    try:
        _, info_musica, _ = _sondar(musica)
    except RuntimeError as erro:
        raise ValueError(f"não consegui ler a música {musica}: {erro}")
    if info_musica is None:
        raise ValueError(f"o arquivo não tem áudio: {musica}")

    if volume_db is None:
        volume = VOLUME_PADRAO if info_audio is not None else VOLUME_SEM_SOM
    else:
        volume = float(volume_db)
    dur = round(dur, 3)
    fade_in = min(max(fade, 0.0), dur / 3.0)
    fade_out = min(max(fade, 0.0), dur / 2.0)
    cadeia = [
        "aresample=48000",
        _para_estereo(info_musica),
        f"volume={volume:g}dB",
        f"atrim=end={dur:.3f}",
        "asetpts=PTS-STARTPTS",
    ]
    if fade_in > 0:
        cadeia.append(f"afade=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0:
        cadeia.append(f"afade=t=out:st={dur - fade_out:.3f}:d={fade_out:.3f}")
    partes = [f"[1:a:0]{','.join(cadeia)}[mus]"]
    if info_audio is not None:
        # o som original mantém o volume: o mono vira estéreo sem baixar 3 dB
        partes.append(f"[0:a:0]aresample=48000,{_para_estereo(info_audio)}[orig]")
        partes.append(
            f"[orig][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95,atrim=end={dur:.3f}[a]"
        )
    else:
        partes.append(f"[mus]alimiter=limit=0.95,atrim=end={dur:.3f}[a]")
    script = ";".join(partes)

    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video), "-stream_loop", "-1", "-i", str(musica),
        "-filter_complex", script, "-map", "0:v:0", "-map", "[a]",
    ]
    copiar_video = (
        video.suffix.lower() in (".mp4", ".mov", ".m4v")
        and (info_video.get("codec_name") or "") in ("h264", "hevc", "mpeg4")
    )
    if copiar_video:
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(saida)]

    saida.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg falhou ao colocar a música:\n{r.stderr[-1200:]}")
    return volume


# ----------------------------------------------------------------------------
# Linha de comando
# ----------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(
        description="Biblioteca de músicas de fundo (CC0) e mistura no vídeo."
    )
    p.add_argument("--listar", action="store_true", help="Lista as músicas da biblioteca e sai.")
    p.add_argument("--humor", default=None, metavar="PALAVRA",
                   help="Filtro para --listar (ex.: calma, documentario, alegre).")
    p.add_argument("--baixar", nargs="*", default=None, metavar="NOME",
                   help="Baixa as músicas que faltam (todas, ou só as indicadas).")
    p.add_argument("--video", default=None,
                   help="Vídeo onde a música entra (ex.: edit/final.mp4).")
    p.add_argument("--musica", default=None, metavar="NOME_OU_ARQUIVO",
                   help="Nome da música da biblioteca (ex.: calma) ou caminho de um arquivo.")
    p.add_argument("--volume", type=float, default=None, metavar="DB",
                   help=f"Volume da música em dB (padrão: {VOLUME_PADRAO:g}; ex.: -12 mais alta, -24 mais baixa). "
                        "Se o vídeo não tem som, a música fica no volume cheio (0 dB).")
    p.add_argument("--fade", type=float, default=FADE_PADRAO, metavar="SEG",
                   help=f"Entrada e saída suaves da música, em segundos (padrão: {FADE_PADRAO:g}).")
    p.add_argument("--saida", default=None,
                   help="Vídeo final com a música (padrão: edit/final_com_musica.mp4 ou o nome do vídeo + _com_musica).")
    args = p.parse_args()

    if args.baixar is not None:
        print(f"Baixando músicas para {PASTA} (CC0, precisa de internet)...")
        ok, falhas = baixar(args.baixar or None)
        if falhas:
            print(f"Não consegui baixar: {', '.join(falhas)}. Confira a internet e rode de novo.")
            return 1
        print(f"Pronto: {ok} música(s) na biblioteca.")
        return 0

    if args.listar:
        listar(args.humor)
        return 0

    if args.video:
        if not args.musica:
            print("ERRO: informe a música com --musica NOME (veja as opções com --listar).", file=sys.stderr)
            return 2
        video = Path(args.video)
        saida = Path(args.saida) if args.saida else video.with_name(video.stem + "_com_musica" + video.suffix)
        try:
            caminho_musica = resolver(args.musica)
            print(f"Colocando a música de fundo: {descrever(caminho_musica)}...")
            volume_usado = misturar(video, caminho_musica, saida, volume_db=args.volume, fade=args.fade)
        except (ValueError, RuntimeError) as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1
        try:
            _, _, dur = _sondar(saida)
        except RuntimeError:
            dur = 0.0
        print()
        print(f"Vídeo com música: {saida}")
        print(f"Música: {descrever(caminho_musica)}")
        print(f"Volume da música: {volume_usado:g} dB")
        if dur:
            print(f"Duração do vídeo: {dur:.1f} s")
        print(f"Arquivo gerado com sucesso: {saida}")
        return 0

    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
