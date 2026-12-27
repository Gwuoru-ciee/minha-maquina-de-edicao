#!/usr/bin/env python3
"""Gera um arquivo XML para importar no Adobe Premiere Pro (Final Cut Pro 7 XML / xmeml).

Uso:
    python premiere.py "C:/Videos/MeusClipes"
    python premiere.py bruto/gravacao.mp4 --saida edit/premiere.xml
    python premiere.py bruto/gravacao.mp4 --cortes edit/cortes.json \
        --transcricao edit/transcricao.json --saida edit/premiere.xml

Entrada: um vídeo ou uma pasta. Com uma pasta, todos os vídeos, áudios e
imagens dela (e das subpastas, menos a pasta edit/) entram numa sequência só,
na ordem do nome. Com um vídeo e --cortes, a sequência já sai cortada, e as
legendas (--transcricao) viram marcadores na linha do tempo.

O arquivo gerado é um XML, não um .prproj: no Premiere, use
Arquivo > Importar (File > Import) e escolha o XML.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from comum import fmt_tempo, ler_json
from exportar import Mapa, montar_eventos

EXTS_VIDEO = {"mp4", "mov", "mkv", "m4v", "webm", "avi", "mts", "mxf", "mpg", "mpeg", "wmv"}
EXTS_AUDIO = {"mp3", "wav", "m4a", "aac", "flac", "ogg"}
EXTS_IMAGEM = {"png", "jpg", "jpeg"}
EXTS = EXTS_VIDEO | EXTS_AUDIO | EXTS_IMAGEM
PASTAS_IGNORADAS = {"edit", "node_modules", "__pycache__"}
TAXA_PADRAO = (30, False, 30.0)


# ----------------------------------------------------------------------------
# Leitura dos arquivos (ffprobe)
# ----------------------------------------------------------------------------

def ler_taxa(texto):
    """'30000/1001' -> (timebase, ntsc, fps_real). Devolve None se não der."""
    if not texto:
        return None
    num, _, den = str(texto).partition("/")
    try:
        n = float(num)
        d = float(den) if den else 1.0
    except ValueError:
        return None
    if n <= 0 or d <= 0:
        return None
    fps = n / d
    timebase = int(round(fps))
    if timebase <= 0:
        return None
    ntsc = abs(fps - timebase) > 0.01
    real = timebase / 1.001 if ntsc else float(timebase)
    return timebase, ntsc, real


def sondar(arquivo: Path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-print_format", "json",
           "-show_streams", "-show_format", str(arquivo)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError("ffprobe não encontrado. Instale o FFmpeg (que já traz o ffprobe).")
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe não conseguiu ler {arquivo.name}: {r.stderr.strip()[-300:]}")
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    imagem = arquivo.suffix.lower().lstrip(".") in EXTS_IMAGEM
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not (s.get("disposition") or {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None and audio is None:
        raise RuntimeError(f"o arquivo não tem imagem nem som: {arquivo.name}")

    duracao = (info.get("format", {}) or {}).get("duration") \
        or (video or {}).get("duration") or (audio or {}).get("duration")
    largura = int((video or {}).get("width") or 0)
    altura = int((video or {}).get("height") or 0)
    # vídeo de celular em pé às vezes vem "deitado" com rotação: troca largura e altura
    rot = 0
    for lado in (video or {}).get("side_data_list", []) or []:
        if "rotation" in lado:
            rot = int(float(lado["rotation"]))
    if not imagem and abs(rot) % 180 == 90:
        largura, altura = altura, largura

    taxa = None
    if video is not None and not imagem:
        taxa = ler_taxa(video.get("r_frame_rate")) or ler_taxa(video.get("avg_frame_rate"))

    return {
        "caminho": arquivo.resolve(),
        "nome": arquivo.name,
        "duracao": float(duracao) if duracao else 0.0,
        "largura": largura,
        "altura": altura,
        "taxa": taxa,
        "tem_video": video is not None,
        "canais": int((audio or {}).get("channels") or 0),
        "taxa_amostra": int((audio or {}).get("sample_rate") or 48000),
        "imagem": imagem,
    }


def listar_midia(pasta: Path) -> list[Path]:
    """Todos os vídeos, áudios e imagens da pasta e das subpastas (menos edit/)."""
    itens: list[Path] = []
    for base, pastas, arquivos in os.walk(pasta):
        pastas[:] = sorted(d for d in pastas if not d.startswith(".") and d.lower() not in PASTAS_IGNORADAS)
        for nome in arquivos:
            if nome.startswith("."):
                continue
            p = Path(base) / nome
            if p.suffix.lower().lstrip(".") in EXTS:
                itens.append(p)

    def chave(p: Path):
        rel = p.relative_to(pasta).as_posix().lower()
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", rel)]

    return sorted(itens, key=chave)


# ----------------------------------------------------------------------------
# Caminho para o Premiere (pathurl)
# ----------------------------------------------------------------------------

def pathurl(caminho) -> str:
    s = str(caminho).replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", s):          # Windows: C:/Users/...
        return "file://localhost/" + quote(s, safe="/")
    if s.startswith("//"):                   # rede: //servidor/pasta
        return "file:" + quote(s, safe="/")
    if not s.startswith("/"):                # Mac/Linux: /Users/...
        s = "/" + s
    return "file://" + quote(s, safe="/")


# ----------------------------------------------------------------------------
# Linha do tempo em quadros (frames)
# ----------------------------------------------------------------------------

def calcular_frames(fontes: list[dict], clipes: list[dict], taxa, duracao_imagem: float) -> list[dict]:
    _, _, real = taxa

    def fr(seg: float) -> int:
        return int(round(max(0.0, seg) * real))

    saida = []
    for c in clipes:
        info = fontes[c["fonte"]]
        if info["imagem"]:
            dur_f = max(1, fr(duracao_imagem))
            in_f, out_f = 0, dur_f
        else:
            dur_f = max(1, fr(info["duracao"]))
            in_f = min(fr(c["inicio"]), dur_f - 1)
            out_f = min(fr(c["fim"]), dur_f)
            if out_f <= in_f:
                continue
            if in_f < 0:
                in_f = 0
        saida.append({"fonte": c["fonte"], "in_f": in_f, "out_f": out_f, "dur_f": dur_f})
    return saida


# ----------------------------------------------------------------------------
# XML (xmeml v4)
# ----------------------------------------------------------------------------

def montar_xml(nome_seq, fontes, clipes_f, largura, altura, taxa, marcadores):
    tb, ntsc, _ = taxa
    ntsc_txt = "TRUE" if ntsc else "FALSE"

    def add_rate(pai):
        r = ET.SubElement(pai, "rate")
        ET.SubElement(r, "timebase").text = str(tb)
        ET.SubElement(r, "ntsc").text = ntsc_txt

    xmeml = ET.Element("xmeml", version="4")
    seq = ET.SubElement(xmeml, "sequence", id="sequence-1")
    ET.SubElement(seq, "name").text = nome_seq
    total = sum(c["out_f"] - c["in_f"] for c in clipes_f)
    ET.SubElement(seq, "duration").text = str(total)
    add_rate(seq)
    tc = ET.SubElement(seq, "timecode")
    add_rate(tc)
    ET.SubElement(tc, "string").text = "00:00:00:00"
    ET.SubElement(tc, "frame").text = "0"
    ET.SubElement(tc, "displayformat").text = "NDF"

    # grupos: cada trecho vira um item de vídeo e itens de áudio (um por canal)
    grupos = []
    rec = 0
    for i, c in enumerate(clipes_f):
        info = fontes[c["fonte"]]
        dur = c["out_f"] - c["in_f"]
        membros = []
        if info["tem_video"]:
            pos = sum(1 for g in grupos if g["video"]) + 1
            membros.append({"id": f"clipitem-v{i}", "mediatype": "video",
                            "trackindex": 1, "clipindex": pos, "canais": 0})
        for ch in range(1, info["canais"] + 1):
            pos = sum(1 for g in grupos if g["canais"] >= ch) + 1
            membros.append({"id": f"clipitem-a{i}-{ch}", "mediatype": "audio",
                            "trackindex": ch, "clipindex": pos, "canais": ch})
        grupos.append({"clip": c, "info": info, "rec_ini": rec, "rec_fim": rec + dur,
                       "video": info["tem_video"], "canais": info["canais"], "membros": membros})
        rec += dur

    canais_seq = max([g["canais"] for g in grupos] + [0])
    tem_video = any(g["video"] for g in grupos)
    media = ET.SubElement(seq, "media")

    trilha_video = None
    if tem_video:
        video_el = ET.SubElement(media, "video")
        fmt = ET.SubElement(video_el, "format")
        sc = ET.SubElement(fmt, "samplecharacteristics")
        add_rate(sc)
        ET.SubElement(sc, "width").text = str(largura)
        ET.SubElement(sc, "height").text = str(altura)
        ET.SubElement(sc, "pixelaspectratio").text = "square"
        trilha_video = ET.SubElement(video_el, "track")

    trilhas_audio = []
    if canais_seq > 0:
        audio_el = ET.SubElement(media, "audio")
        trilhas_audio = [ET.SubElement(audio_el, "track") for _ in range(canais_seq)]

    ids_arquivo: dict[int, str] = {}
    usados: set[int] = set()

    def add_clipitem(track, g, tipo, ch, cid):
        c = g["clip"]
        info = g["info"]
        ci = ET.SubElement(track, "clipitem", id=cid)
        ET.SubElement(ci, "name").text = info["nome"]
        ET.SubElement(ci, "duration").text = str(c["dur_f"])
        add_rate(ci)
        ET.SubElement(ci, "start").text = str(g["rec_ini"])
        ET.SubElement(ci, "end").text = str(g["rec_fim"])
        ET.SubElement(ci, "in").text = str(c["in_f"])
        ET.SubElement(ci, "out").text = str(c["out_f"])
        if info["imagem"] and tipo == "video":
            ET.SubElement(ci, "stillframe").text = "TRUE"

        f = c["fonte"]
        if f not in ids_arquivo:
            ids_arquivo[f] = f"file-{len(ids_arquivo) + 1}"
        if f not in usados:
            usados.add(f)
            fe = ET.SubElement(ci, "file", id=ids_arquivo[f])
            ET.SubElement(fe, "name").text = info["nome"]
            ET.SubElement(fe, "pathurl").text = pathurl(info["caminho"])
            add_rate(fe)
            ET.SubElement(fe, "duration").text = str(c["dur_f"])
            if info["imagem"]:
                ET.SubElement(fe, "stillframe").text = "TRUE"
            fmedia = ET.SubElement(fe, "media")
            if info["tem_video"]:
                fv = ET.SubElement(fmedia, "video")
                fsc = ET.SubElement(fv, "samplecharacteristics")
                ET.SubElement(fsc, "width").text = str(info["largura"] or largura)
                ET.SubElement(fsc, "height").text = str(info["altura"] or altura)
            if info["canais"] > 0:
                fa = ET.SubElement(fmedia, "audio")
                asc = ET.SubElement(fa, "samplecharacteristics")
                ET.SubElement(asc, "depth").text = "16"
                ET.SubElement(asc, "samplerate").text = str(info["taxa_amostra"] or 48000)
                ET.SubElement(fa, "channelcount").text = str(info["canais"])
        else:
            ET.SubElement(ci, "file", id=ids_arquivo[f])

        if tipo == "audio":
            st = ET.SubElement(ci, "sourcetrack")
            ET.SubElement(st, "mediatype").text = "audio"
            ET.SubElement(st, "trackindex").text = str(ch)

        for m in g["membros"]:
            link = ET.SubElement(ci, "link")
            ET.SubElement(link, "linkclipref").text = m["id"]
            ET.SubElement(link, "mediatype").text = m["mediatype"]
            ET.SubElement(link, "trackindex").text = str(m["trackindex"])
            ET.SubElement(link, "clipindex").text = str(m["clipindex"])

    for g in grupos:
        if g["video"]:
            add_clipitem(trilha_video, g, "video", 1, g["membros"][0]["id"])
        for m in g["membros"]:
            if m["mediatype"] == "audio":
                add_clipitem(trilhas_audio[m["canais"] - 1], g, "audio", m["canais"], m["id"])

    for m in marcadores:
        me = ET.SubElement(seq, "marker")
        ET.SubElement(me, "name").text = m["nome"]
        ET.SubElement(me, "comment").text = m["comentario"]
        ET.SubElement(me, "in").text = str(m["in"])
        ET.SubElement(me, "out").text = str(m["out"])

    ET.indent(xmeml, space="  ")
    corpo = ET.tostring(xmeml, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + corpo + "\n", total


# ----------------------------------------------------------------------------
# Programa
# ----------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(description="Gera um XML (Final Cut Pro 7) para importar no Adobe Premiere Pro.")
    p.add_argument("entrada", help="Um vídeo ou uma pasta com os arquivos que vão entrar na sequência.")
    p.add_argument("--cortes", default=None, help="JSON do cortes.py (só com um vídeo). A sequência sai já cortada.")
    p.add_argument("--transcricao", default=None, help="JSON do transcrever.py (só com um vídeo). As legendas viram marcadores.")
    p.add_argument("--saida", default=None, help="XML de saída (padrão: edit/premiere.xml; com pasta: PASTA/edit/premiere.xml).")
    p.add_argument("--nome", default=None, help="Nome da sequência (padrão: nome da pasta ou do vídeo).")
    p.add_argument("--duracao-imagem", type=float, default=5.0, help="Segundos que cada foto fica na sequência (padrão: 5).")
    args = p.parse_args()

    entrada = Path(args.entrada).expanduser()
    e_pasta = entrada.is_dir()
    if not e_pasta and not entrada.is_file():
        print(f"ERRO: não encontrei o vídeo nem a pasta: {entrada}", file=sys.stderr)
        return 2

    cortes = None
    if args.cortes:
        if not Path(args.cortes).is_file():
            print(f"ERRO: lista de cortes não encontrada: {args.cortes}", file=sys.stderr)
            return 2
        cortes = ler_json(args.cortes)
        if not cortes.get("manter"):
            print("ERRO: a lista de cortes está vazia.", file=sys.stderr)
            return 2

    fontes: list[dict] = []
    clipes: list[dict] = []

    if e_pasta:
        midia = listar_midia(entrada)
        if not midia:
            print(f"ERRO: nenhum vídeo, áudio ou imagem encontrado em {entrada}.", file=sys.stderr)
            print("Extensões aceitas: " + ", ".join(sorted(EXTS)), file=sys.stderr)
            return 2
        print(f"Arquivos encontrados na pasta ({len(midia)}):")
        for i, m in enumerate(midia, start=1):
            if i <= 15:
                print(f"  {i}. {m.relative_to(entrada).as_posix()}")
        if len(midia) > 15:
            print(f"  ... e mais {len(midia) - 15}")
        print()
        if cortes is not None and len(midia) > 1:
            print("ERRO: --cortes só funciona com um vídeo. Sem ele, a pasta inteira entra na sequência.", file=sys.stderr)
            return 2
        for m in midia:
            try:
                info = sondar(m)
            except RuntimeError as erro:
                print(f"AVISO: {erro}. Arquivo ignorado.")
                continue
            fontes.append(info)
            dur = args.duracao_imagem if info["imagem"] else info["duracao"]
            clipes.append({"fonte": len(fontes) - 1, "inicio": 0.0, "fim": dur})
        if not fontes:
            print("ERRO: nenhum arquivo da pasta pôde ser lido.", file=sys.stderr)
            return 1
        if cortes is not None:
            info = fontes[0]
            if not info["tem_video"] or info["imagem"]:
                print("ERRO: --cortes precisa de um vídeo.", file=sys.stderr)
                return 2
            clipes = [{"fonte": 0, "inicio": float(k["inicio"]), "fim": min(float(k["fim"]), info["duracao"])}
                      for k in cortes["manter"]]
    else:
        try:
            info = sondar(entrada)
        except RuntimeError as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1
        fontes.append(info)
        if cortes is not None:
            if not info["tem_video"] or info["imagem"]:
                print("ERRO: --cortes precisa de um vídeo.", file=sys.stderr)
                return 2
            clipes = [{"fonte": 0, "inicio": float(k["inicio"]), "fim": min(float(k["fim"]), info["duracao"])}
                      for k in cortes["manter"]]
        else:
            dur = args.duracao_imagem if info["imagem"] else info["duracao"]
            clipes = [{"fonte": 0, "inicio": 0.0, "fim": dur}]

    # formato da sequência: o do primeiro vídeo (ou 1920x1080 a 30 fps)
    primeiro_video = next((f for f in fontes if f["tem_video"] and not f["imagem"]
                           and f["largura"] and f["altura"]), None)
    if primeiro_video:
        largura, altura = primeiro_video["largura"], primeiro_video["altura"]
        taxa = primeiro_video["taxa"] or TAXA_PADRAO
    else:
        largura, altura = 1920, 1080
        taxa = TAXA_PADRAO

    nome_seq = (args.nome or (entrada.name if e_pasta else entrada.stem) or "Sequencia").strip()

    clipes_f = calcular_frames(fontes, clipes, taxa, args.duracao_imagem)
    if not clipes_f:
        print("ERRO: os cortes não deixaram nenhum trecho.", file=sys.stderr)
        return 2

    # marcadores: cada legenda vira um marcador com o texto
    marcadores = []
    if args.transcricao:
        if len(fontes) == 1 and fontes[0]["tem_video"] and not fontes[0]["imagem"]:
            tp = Path(args.transcricao)
            if not tp.is_file():
                print(f"AVISO: transcrição não encontrada em {tp}. Nenhum marcador será criado.")
            else:
                transcricao = ler_json(tp)
                mapa = Mapa([{"inicio": c["inicio"], "fim": c["fim"]} for c in clipes])
                eventos = montar_eventos(transcricao, mapa, largura, altura)
                _, _, real = taxa
                total_f = sum(c["out_f"] - c["in_f"] for c in clipes_f)
                for ev in eventos:
                    ini = min(int(round(max(0.0, ev["inicio"]) * real)), max(0, total_f - 1))
                    fim = max(ini + 1, min(int(round(ev["fim"] * real)), total_f))
                    marcadores.append({
                        "nome": ev["texto"][:100],
                        "comentario": "Legenda",
                        "in": ini,
                        "out": fim,
                    })
        else:
            print("AVISO: --transcricao só é usada com um vídeo. Nenhum marcador será criado.")

    if args.saida:
        saida = Path(args.saida)
    elif e_pasta:
        saida = entrada / "edit" / "premiere.xml"
    else:
        saida = Path("edit") / "premiere.xml"

    xml, total = montar_xml(nome_seq, fontes, clipes_f, largura, altura, taxa, marcadores)
    try:
        saida.parent.mkdir(parents=True, exist_ok=True)
        saida.write_text(xml, encoding="utf-8")
    except OSError as erro:
        print(f"ERRO: não consegui salvar {saida}: {erro}", file=sys.stderr)
        return 1

    tb, ntsc, real = taxa
    print(f"Sequência: {nome_seq} ({largura}x{altura}, {tb} fps{', NTSC' if ntsc else ''})")
    print(f"Trechos na linha do tempo: {len(clipes_f)}")
    if marcadores:
        print(f"Marcadores de legenda: {len(marcadores)}")
    print(f"Duração da sequência: {fmt_tempo(total / real)}")
    print()
    print(f"Arquivo para o Premiere: {saida}")
    print(f"No Premiere: Arquivo > Importar (File > Import) e escolha {saida.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
