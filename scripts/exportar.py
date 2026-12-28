#!/usr/bin/env python3
"""Exporta o vídeo final: corta, enquadra e coloca legendas.

Uso:
    python exportar.py bruto/gravacao.mp4 --cortes edit/cortes.json --saida edit/final.mp4
    python exportar.py bruto/gravacao.mp4 --cortes edit/cortes.json \
        --formato vertical --legendas --transcricao edit/transcricao.json --saida edit/final.mp4
    python exportar.py bruto/gravacao.mp4 --musica calma --saida edit/final.mp4

Formatos: original (mantém), vertical (1080x1920) ou quadrado (1080x1080).
Gera: edit/final.mp4, edit/legendas.srt e edit/legendas.ass (quando há legenda).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import colagem
import musica
from comum import fmt_ass, fmt_srt, ler_json

TAMANHOS = {"vertical": (1080, 1920), "quadrado": (1080, 1080)}


# ----------------------------------------------------------------------------
# Sondagem do vídeo (ffprobe)
# ----------------------------------------------------------------------------

def sondar(arquivo):
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(arquivo),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError("ffprobe não encontrado. Instale o FFmpeg (que já traz o ffprobe).")
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe não conseguiu ler o vídeo:\n{r.stderr[-500:]}")
    info = json.loads(r.stdout)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if video is None:
        raise RuntimeError(f"O arquivo não tem imagem de vídeo: {arquivo}")
    duracao = info.get("format", {}).get("duration") or video.get("duration")
    largura = int(video.get("width") or 0)
    altura = int(video.get("height") or 0)
    # vídeo de celular em pé às vezes vem "deitado" com rotação: troca largura e altura
    rot = 0
    for lado in video.get("side_data_list", []) or []:
        if "rotation" in lado:
            rot = int(float(lado["rotation"]))
    if abs(rot) % 180 == 90:
        largura, altura = altura, largura
    return {
        "duracao": float(duracao) if duracao else 0.0,
        "largura": largura,
        "altura": altura,
        "tem_audio": audio is not None,
    }


# ----------------------------------------------------------------------------
# Linha do tempo depois dos cortes
# ----------------------------------------------------------------------------

class Mapa:
    """Converte um tempo do vídeo original para o tempo do vídeo cortado."""

    def __init__(self, manter: list[dict]):
        self.manter = manter
        self.desloc = []
        t = 0.0
        for k in manter:
            self.desloc.append(t)
            t += k["fim"] - k["inicio"]
        self.total = t

    def mapear(self, inicio: float, fim: float):
        melhor = None
        for k, off in zip(self.manter, self.desloc):
            a = max(inicio, k["inicio"])
            b = min(fim, k["fim"])
            if b - a > 0.04:
                dur = b - a
                if melhor is None or dur > melhor[2]:
                    melhor = (off + a - k["inicio"], off + b - k["inicio"], dur)
        if melhor is None:
            return None
        return melhor[0], melhor[1]


# ----------------------------------------------------------------------------
# Legendas
# ----------------------------------------------------------------------------

def montar_eventos(transcricao: dict, mapa: Mapa, largura: int, altura: int, max_palavras: int = 4):
    fonte = max(28, round(min(largura, altura) * 0.075))
    max_caracteres = max(10, int(largura * 0.86 / (0.58 * fonte)))
    eventos: list[dict] = []
    atual: list[dict] = []

    def fechar():
        if not atual:
            return
        ini = atual[0]["inicio"]
        fim = atual[-1]["fim"]
        if fim - ini < 0.6:
            fim = ini + 0.6
        eventos.append({
            "inicio": ini,
            "fim": fim,
            "texto": " ".join(w["texto"] for w in atual),
            "palavras": [w["texto"] for w in atual],
        })
        atual.clear()

    for w in transcricao.get("palavras", []):
        texto = (w.get("texto") or "").strip()
        if not any(c.isalnum() for c in texto):
            continue
        novo = mapa.mapear(float(w["inicio"]), float(w["fim"]))
        if not novo:
            continue
        item = {"inicio": novo[0], "fim": max(novo[1], novo[0] + 0.05), "texto": texto}
        if atual:
            gap = item["inicio"] - atual[-1]["fim"]
            junto = " ".join(x["texto"] for x in atual) + " " + texto
            if (gap > 0.8 or len(atual) >= max_palavras or len(junto) > max_caracteres
                    or item["fim"] - atual[0]["inicio"] > 3.8):
                fechar()
        atual.append(item)
    fechar()

    # uma legenda não pode invadir a próxima
    for a, b in zip(eventos, eventos[1:]):
        if a["fim"] > b["inicio"] - 0.02:
            a["fim"] = max(a["inicio"] + 0.2, b["inicio"] - 0.02)
    return eventos


def escrever_srt(caminho: Path, eventos: list[dict]) -> None:
    linhas = []
    for i, ev in enumerate(eventos, start=1):
        linhas += [str(i), f"{fmt_srt(ev['inicio'])} --> {fmt_srt(ev['fim'])}", ev["texto"], ""]
    caminho.write_text("\n".join(linhas), encoding="utf-8")


def _limpar_ass(texto: str) -> str:
    return texto.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _texto_evento(ev: dict, estilo: str) -> str:
    if estilo != "impacto":
        return _limpar_ass(ev["texto"])
    palavras = [_limpar_ass(p).upper() for p in ev["palavras"]]
    if not palavras:
        return ""
    # destaca em amarelo a palavra mais longa da legenda
    idx = max(range(len(palavras)), key=lambda i: len(palavras[i]))
    partes = []
    for i, p in enumerate(palavras):
        if i == idx and len(p) >= 4:
            partes.append(r"{\c&H00FFFF&}" + p + r"{\c&HFFFFFF&}")
        else:
            partes.append(p)
    return " ".join(partes)


def escrever_ass(caminho: Path, eventos: list[dict], largura: int, altura: int, estilo: str,
                 fonte: str = "Arial") -> None:
    if estilo == "documentario":
        # Inter Bold, branca com borda preta, na parte de baixo do vídeo
        tamanho = max(28, round(min(largura, altura) * 0.068))
        contorno = max(3, round(min(largura, altura) * 0.0037))
        margem_v = round(altura * 0.11)
    else:
        fonte = "Arial"
        tamanho = max(28, round(min(largura, altura) * 0.075))
        contorno = 3 if estilo == "padrao" else 5
        margem_v = round(altura * 0.12)
    margem_h = round(largura * 0.07)
    cabecalho = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {largura}\n"
        f"PlayResY: {altura}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Capa,{fonte},{tamanho},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,"
        f"1,{contorno},1,2,{margem_h},{margem_h},{margem_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    linhas = [cabecalho]
    for ev in eventos:
        texto = _texto_evento(ev, estilo)
        if not texto:
            continue
        linhas.append(
            f"Dialogue: 0,{fmt_ass(ev['inicio'])},{fmt_ass(ev['fim'])},Capa,,0,0,0,,{{\\an2}}{texto}\n"
        )
    caminho.write_text("".join(linhas), encoding="utf-8")


# ----------------------------------------------------------------------------
# FFmpeg
# ----------------------------------------------------------------------------

def rodar_ffmpeg(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg falhou:\n{r.stderr[-1500:]}")


def cortar(entrada: Path, manter: list[dict], tem_audio: bool, saida: Path) -> None:
    partes = []
    rotulos = []
    for i, k in enumerate(manter):
        ini, fim = k["inicio"], k["fim"]
        partes.append(f"[0:v]trim=start={ini:.3f}:end={fim:.3f},setpts=PTS-STARTPTS[v{i}]")
        if tem_audio:
            partes.append(f"[0:a]atrim=start={ini:.3f}:end={fim:.3f},asetpts=PTS-STARTPTS[a{i}]")
            rotulos.append(f"[v{i}][a{i}]")
        else:
            rotulos.append(f"[v{i}]")
    n = len(manter)
    if tem_audio:
        partes.append("".join(rotulos) + f"concat=n={n}:v=1:a=1[v][a]")
    else:
        partes.append("".join(rotulos) + f"concat=n={n}:v=1:a=0[v]")
    script = ";".join(partes)

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(entrada),
           "-filter_complex", script, "-map", "[v]"]
    if tem_audio:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(saida)]
    rodar_ffmpeg(cmd)


def main() -> int:
    p = argparse.ArgumentParser(description="Exporta o vídeo final (corte + formato + legenda).")
    p.add_argument("arquivo", help="Vídeo original, ex.: bruto/gravacao.mp4.")
    p.add_argument("--cortes", default=None, help="JSON gerado pelo cortes.py. Sem ele, o vídeo inteiro fica.")
    p.add_argument("--transcricao", default=None, help="JSON gerado pelo transcrever.py (necessário para legendas).")
    p.add_argument("--formato", choices=["original", "vertical", "quadrado"], default="original")
    p.add_argument("--legendas", action="store_true", help="Gera legendas.srt e queima a legenda no vídeo.")
    p.add_argument("--estilo", choices=["padrao", "impacto", "documentario"], default="padrao",
                   help="padrao: branco com contorno. impacto: MAIÚSCULAS com a palavra mais longa em amarelo. "
                        "documentario: Inter Bold, branca com borda preta, na parte de baixo.")
    p.add_argument("--visual", choices=["nenhum", "documentario"], default="nenhum",
                   help="documentario: visual de filme (cor desbotada, vinheta, grão, barras) e colagem de "
                        "papel rasgado animada na abertura e nos capítulos.")
    p.add_argument("--titulo", default="", help="Título da colagem de abertura (com --visual documentario).")
    p.add_argument("--intro", type=float, default=3.0, metavar="SEG",
                   help="Duração da abertura com a colagem, em segundos (padrão: 3; 0 desliga a abertura).")
    p.add_argument("--capitulo", action="append", default=[], metavar="TEXTO@SEG",
                   help="Capítulo em papel rasgado que entra no segundo SEG, ex.: \"PARTE 1@12.5\". Pode repetir.")
    p.add_argument("--sem-barras", action="store_true",
                   help="No visual documentario, não coloca as barras pretas em cima e embaixo.")
    p.add_argument("--musica", default=None, metavar="NOME_OU_ARQUIVO",
                   help="Música de fundo: nome da biblioteca (ex.: calma, epica, alegre, emocional, tensao; "
                        "veja com: python scripts/musica.py --listar) ou caminho de um arquivo de áudio.")
    p.add_argument("--volume-musica", type=float, default=None, metavar="DB",
                   help=f"Volume da música em dB (padrão: {musica.VOLUME_PADRAO:g}; ex.: -12 mais alta, -24 mais baixa). "
                        "Se o vídeo não tem som, a música fica no volume cheio (0 dB).")
    p.add_argument("--musica-fade", type=float, default=musica.FADE_PADRAO, metavar="SEG",
                   help=f"Entrada e saída suaves da música, em segundos (padrão: {musica.FADE_PADRAO:g}).")
    p.add_argument("--so-srt", action="store_true", help="Só gera edit/legendas.srt (não exporta o vídeo).")
    p.add_argument("--saida", default="edit/final.mp4", help="Vídeo final (padrão: edit/final.mp4).")
    args = p.parse_args()

    capitulos: list[tuple[str, float]] = []
    for item in args.capitulo:
        if "@" not in item:
            print(f"ERRO: --capitulo deve ser TEXTO@SEG (ex.: \"PARTE 1@12.5\"): {item}", file=sys.stderr)
            return 2
        texto_cap, seg_txt = item.rsplit("@", 1)
        try:
            seg_cap = float(seg_txt.replace(",", "."))
        except ValueError:
            print(f"ERRO: segundo inválido em --capitulo: {item}", file=sys.stderr)
            return 2
        if not texto_cap.strip() or seg_cap < 0:
            print(f"ERRO: --capitulo inválido: {item}", file=sys.stderr)
            return 2
        capitulos.append((texto_cap.strip(), seg_cap))
    if args.intro < 0:
        print("ERRO: --intro não pode ser negativo.", file=sys.stderr)
        return 2

    entrada = Path(args.arquivo)
    if not entrada.is_file():
        print(f"ERRO: vídeo não encontrado: {entrada}", file=sys.stderr)
        return 2
    try:
        info = sondar(entrada)
    except RuntimeError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    # música de fundo (confere antes de renderizar)
    musica_path = None
    if args.musica is not None:
        if args.musica_fade < 0:
            print("ERRO: --musica-fade não pode ser negativo.", file=sys.stderr)
            return 2
        try:
            musica_path = musica.resolver(args.musica)
        except (ValueError, RuntimeError) as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 2

    # cortes
    duracao = info["duracao"]
    if args.cortes:
        if not Path(args.cortes).is_file():
            print(f"ERRO: lista de cortes não encontrada: {args.cortes}", file=sys.stderr)
            return 2
        dados = ler_json(args.cortes)
        manter = [{"inicio": float(k["inicio"]), "fim": float(k["fim"])} for k in dados.get("manter", [])]
        if not manter:
            print("ERRO: a lista de cortes está vazia.", file=sys.stderr)
            return 2
        duracao = float(dados.get("duracao") or duracao)
    else:
        manter = [{"inicio": 0.0, "fim": duracao}]
    mapa = Mapa(manter)

    # enquadramento
    if args.formato == "original":
        largura, altura = info["largura"], info["altura"]
        largura -= largura % 2
        altura -= altura % 2
    else:
        largura, altura = TAMANHOS[args.formato]

    # legendas (srt e ass)
    eventos: list[dict] = []
    fonte_inter_ok = False
    if args.legendas:
        if not args.transcricao or not Path(args.transcricao).is_file():
            print("ERRO: --legendas precisa de --transcricao (JSON do transcrever.py).", file=sys.stderr)
            return 2
        transcricao = ler_json(args.transcricao)
        eventos = montar_eventos(transcricao, mapa, largura, altura)
        if not eventos:
            print("AVISO: nenhuma fala encontrada nos trechos que ficaram. Nenhuma legenda será gerada.")
        pasta = Path(args.saida).parent
        pasta.mkdir(parents=True, exist_ok=True)
        escrever_srt(pasta / "legendas.srt", eventos)
        if args.estilo == "documentario":
            fonte_inter_ok = colagem.garantir_fontes(pasta)
        fonte_ass = "Inter" if (args.estilo == "documentario" and fonte_inter_ok) else "Arial"
        escrever_ass(pasta / "legendas.ass", eventos, largura, altura, args.estilo, fonte=fonte_ass)
        print(f"Legendas: {len(eventos)} trecho(s) -> {pasta / 'legendas.srt'} e {pasta / 'legendas.ass'}")
        if args.so_srt:
            for extra in (pasta / "_colagem", pasta / "_fontes"):
                if extra.exists():
                    shutil.rmtree(extra, ignore_errors=True)
            return 0

    pasta = Path(args.saida).parent
    pasta.mkdir(parents=True, exist_ok=True)
    saida = Path(args.saida)

    # 1) corta (se precisar)
    corta = not (len(manter) == 1 and manter[0]["inicio"] <= 0.01 and manter[0]["fim"] >= duracao - 0.05)
    base = entrada
    temporario = pasta / "_cortado.mp4"
    if corta:
        print(f"Cortando: {len(manter)} trecho(s) mantido(s), {info['duracao'] - mapa.total:.1f} s a menos.")
        try:
            cortar(entrada, manter, info["tem_audio"], temporario)
        except RuntimeError as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1
        base = temporario

    # 2) enquadra, aplica o visual e queima a legenda
    filtros = []
    if args.formato != "original":
        filtros.append(
            f"scale={largura}:{altura}:force_original_aspect_ratio=decrease,"
            f"pad={largura}:{altura}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
        )
    filtro_legenda = None
    if args.legendas and eventos:
        if args.estilo == "documentario" and fonte_inter_ok:
            filtro_legenda = "ass=legendas.ass:fontsdir=_fontes"
        else:
            filtro_legenda = "ass=legendas.ass"

    quer_colagem = args.visual == "documentario"
    usa_inter = quer_colagem or (filtro_legenda is not None and "_fontes" in filtro_legenda)
    if usa_inter and not fonte_inter_ok:
        fonte_inter_ok = colagem.garantir_fontes(pasta)
    if usa_inter and not fonte_inter_ok:
        filtro_legenda = "ass=legendas.ass" if filtro_legenda else None
        print("AVISO: fonte Inter não encontrada e não consegui baixar (sem internet?). Legendas e títulos vão usar a fonte padrão (Arial).")

    try:
        cmd = None
        if quer_colagem:
            entradas, script = colagem.montar_cadeia(
                largura=largura, altura=altura, duracao=mapa.total, pasta=pasta,
                titulo=args.titulo.strip(), capitulos=capitulos, intro=args.intro,
                barras=not args.sem_barras, filtros_base=filtros,
                filtro_legenda=filtro_legenda,
                fonte="Inter" if fonte_inter_ok else "Arial",
                fontsdir=fonte_inter_ok,
            )
            if script:
                cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                       "-i", str(base.resolve())] + entradas + [
                       "-filter_complex", script, "-map", "[v]"]
        if cmd is None:
            filtros_vis = list(filtros)
            if quer_colagem:
                filtros_vis += colagem.filtros_visual(largura, altura, barras=not args.sem_barras)
            if filtro_legenda:
                filtros_vis.append(filtro_legenda)
            if filtros_vis:
                cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(base.resolve()),
                       "-vf", ",".join(filtros_vis), "-map", "0:v:0"]
        if cmd is None:
            shutil.copyfile(base, saida)
        else:
            if info["tem_audio"]:
                cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k"]
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(saida.resolve())]
            rodar_ffmpeg(cmd, cwd=str(pasta.resolve()))
    except RuntimeError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1
    finally:
        if temporario.exists():
            temporario.unlink()
        for extra in (pasta / "_colagem", pasta / "_fontes"):
            if extra.exists():
                shutil.rmtree(extra, ignore_errors=True)

    # 3) música de fundo por baixo do som do vídeo
    if musica_path is not None:
        temporario_mus = pasta / "_com_musica.mp4"
        print(f"Colocando a música de fundo: {musica.descrever(musica_path)}...")
        try:
            volume_usado = musica.misturar(saida, musica_path, temporario_mus,
                                           volume_db=args.volume_musica, fade=args.musica_fade)
            temporario_mus.replace(saida)
        except (RuntimeError, ValueError) as erro:
            if temporario_mus.exists():
                temporario_mus.unlink()
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1

    print()
    print(f"Vídeo final: {saida}")
    print(f"Formato: {largura}x{altura}")
    print(f"Duração: {mapa.total:.1f} s")
    if args.legendas and eventos:
        print(f"Legenda queimada: sim (estilo {args.estilo})")
    if args.visual == "documentario":
        extra = ""
        if args.titulo.strip():
            extra += f", título \"{args.titulo.strip()}\""
        if capitulos:
            extra += f", {len(capitulos)} capítulo(s)"
        print(f"Visual: documentario (colagem de papel rasgado{extra})")
    if musica_path is not None:
        print(f"Música de fundo: {musica.descrever(musica_path)} (volume {volume_usado:g} dB)")
    print(f"Arquivo gerado com sucesso: {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
