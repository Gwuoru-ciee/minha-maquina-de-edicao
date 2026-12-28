#!/usr/bin/env python3
"""Colagem de papel rasgado para o visual "documentario" (só biblioteca padrão).

Gera pedaços de papel rasgado (PNG com transparência) e um arquivo ASS com o
título e os capítulos. O FFmpeg aplica o visual de filme, anima os papéis
(entram deslizando, balançam e somem) e o libass desenha o texto com a fonte
Inter Bold (ou Arial, se a fonte não estiver instalada).

Usado pelo exportar.py quando o usuário pede --visual documentario.
"""
from __future__ import annotations

import math
import random
import shutil
import struct
import zlib
from pathlib import Path

from comum import fmt_ass

PAD = 34  # margem do PNG para a sombra e a rotação

CORES = {
    "creme": (239, 230, 208),
    "kraft": (201, 168, 122),
    "mostarda": (217, 164, 65),
    "teal": (47, 111, 106),
    "terra": (200, 85, 61),
    "fita": (232, 217, 168),
}
TINTA = "&H00181B1E"  # ASS é BGR: (30, 27, 24)

# visual de filme: contraste, cor mais fria/desbotada, vinheta e grão animado
FILTRO_LOOK = (
    "eq=contrast=1.07:brightness=-0.02:saturation=0.80",
    "colorbalance=rs=0.04:gs=0.02:bs=-0.04:rm=0.03:bm=-0.03",
    "vignette=angle=PI/4.5",
    "noise=alls=6:allf=t+u",
)

DIR_FONTES = Path(__file__).resolve().parent.parent / "fonts"
FONTE_INTER = DIR_FONTES / "Inter-Bold.ttf"


# ----------------------------------------------------------------------------
# Fonte e visual
# ----------------------------------------------------------------------------

FONTE_URLS = (
    "https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-700-normal.ttf",
)


def fonte_inter_disponivel() -> bool:
    return FONTE_INTER.is_file()


def _baixar_fonte() -> bool:
    """Baixa a Inter Bold (subconjunto latino, ~67 KB) para a pasta fonts do app."""
    import urllib.request
    for url in FONTE_URLS:
        try:
            with urllib.request.urlopen(url, timeout=8) as resp:
                dados = resp.read()
            if len(dados) > 20000 and dados[:4] == b"\x00\x01\x00\x00":
                FONTE_INTER.parent.mkdir(parents=True, exist_ok=True)
                FONTE_INTER.write_bytes(dados)
                return True
        except Exception:
            continue
    return False


def copiar_fontes(pasta: Path) -> bool:
    """Copia a Inter Bold para pasta/_fontes (o libass lê de lá pelo fontsdir)."""
    if not FONTE_INTER.is_file():
        return False
    destino = pasta / "_fontes"
    destino.mkdir(parents=True, exist_ok=True)
    copia = destino / FONTE_INTER.name
    try:
        if not copia.is_file() or copia.stat().st_size != FONTE_INTER.stat().st_size:
            shutil.copyfile(FONTE_INTER, copia)
    except OSError:
        return False
    return True


def garantir_fontes(pasta: Path) -> bool:
    """Devolve True se a Inter Bold está em pasta/_fontes (copia a local ou baixa)."""
    if not FONTE_INTER.is_file():
        _baixar_fonte()
    if not FONTE_INTER.is_file():
        return False
    return copiar_fontes(pasta)


def filtros_visual(largura: int, altura: int, barras: bool = True) -> list[str]:
    """Filtros do visual documentario: look de filme e, se horizontal, barras."""
    filtros = list(FILTRO_LOOK)
    if barras and largura > 0 and altura > 0 and largura / altura > 1.4:
        barra = int(round((altura - largura / 2.0) / 2.0))
        if barra >= 8:
            filtros.append(f"drawbox=x=0:y=0:w=iw:h={barra}:color=black:t=fill")
            filtros.append(f"drawbox=x=0:y=ih-{barra}:w=iw:h={barra}:color=black:t=fill")
    return filtros


# ----------------------------------------------------------------------------
# PNG (RGBA) escrito com zlib/struct
# ----------------------------------------------------------------------------

def _bloco_png(tipo: bytes, dados: bytes) -> bytes:
    return (struct.pack(">I", len(dados)) + tipo + dados
            + struct.pack(">I", zlib.crc32(tipo + dados) & 0xffffffff))


def escrever_png(caminho: Path, largura: int, altura: int, rgba: bytearray) -> None:
    linhas = bytearray()
    passo = largura * 4
    for y in range(altura):
        linhas.append(0)
        linhas += rgba[y * passo:(y + 1) * passo]
    png = b"\x89PNG\r\n\x1a\n"
    png += _bloco_png(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 6, 0, 0, 0))
    png += _bloco_png(b"IDAT", zlib.compress(bytes(linhas), 6))
    png += _bloco_png(b"IEND", b"")
    caminho.write_bytes(png)


# ----------------------------------------------------------------------------
# Polígonos, máscara e desfoque
# ----------------------------------------------------------------------------

def _poligono_rasgado(rnd, x0, y0, x1, y1, jitter=3.0, passo=10.0):
    """Retângulo com as bordas rasgadas (pontos irregulares)."""
    pts = []

    def aresta(ax, ay, bx, by, nx, ny):
        comp = math.hypot(bx - ax, by - ay)
        n = max(3, int(comp // passo))
        for i in range(n):
            t = i / n
            j = rnd.uniform(-jitter, jitter) if i else rnd.uniform(-0.4 * jitter, 0.4 * jitter)
            pts.append((ax + (bx - ax) * t + nx * j, ay + (by - ay) * t + ny * j))

    aresta(x0, y0, x1, y0, 0.0, -1.0)
    aresta(x1, y0, x1, y1, 1.0, 0.0)
    aresta(x1, y1, x0, y1, 0.0, 1.0)
    aresta(x0, y1, x0, y0, -1.0, 0.0)
    return pts


def _poligono_fita(rnd, x0, y0, x1, y1):
    """Fita adesiva: retângulo com as pontas em zigue-zague."""
    pts = [(x0, y0), (x1, y0)]
    n = max(3, int((y1 - y0) // 6))
    for i in range(1, n):
        t = i / n
        pts.append((x1 + (8 if i % 2 else -8) * rnd.uniform(0.6, 1.0), y0 + (y1 - y0) * t))
    pts.append((x1, y1))
    pts.append((x0, y1))
    for i in range(1, n):
        t = 1 - i / n
        pts.append((x0 + (8 if i % 2 else -8) * rnd.uniform(0.6, 1.0), y0 + (y1 - y0) * t))
    return pts


def _preencher(largura: int, altura: int, poligono) -> bytearray:
    """Pinta o interior do polígono numa máscara (0/255), por linha."""
    mask = bytearray(largura * altura)
    n = len(poligono)
    ys = [p[1] for p in poligono]
    ymin = max(0, int(min(ys)))
    ymax = min(altura - 1, int(max(ys)))
    for y in range(ymin, ymax + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1 = poligono[i]
            x2, y2 = poligono[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for a, b in zip(xs[0::2], xs[1::2]):
            ia = max(0, int(math.ceil(a - 0.5)))
            ib = min(largura - 1, int(math.floor(b - 0.5)))
            if ib >= ia:
                base = y * largura
                mask[base + ia:base + ib + 1] = b"\xff" * (ib - ia + 1)
    return mask


def _borrar(mask: bytearray, largura: int, altura: int, raio: int) -> list[float]:
    """Desfoque de caixa (duas passadas) numa máscara; devolve floats 0..255."""
    horiz = [0.0] * (largura * altura)
    for y in range(altura):
        base = y * largura
        pref = [0.0] * (largura + 1)
        s = 0.0
        for x in range(largura):
            s += mask[base + x]
            pref[x + 1] = s
        for x in range(largura):
            a = x - raio
            if a < 0:
                a = 0
            b = x + raio + 1
            if b > largura:
                b = largura
            horiz[base + x] = (pref[b] - pref[a]) / (b - a)
    saida = [0.0] * (largura * altura)
    for x in range(largura):
        pref = [0.0] * (altura + 1)
        s = 0.0
        for y in range(altura):
            s += horiz[y * largura + x]
            pref[y + 1] = s
        for y in range(altura):
            a = y - raio
            if a < 0:
                a = 0
            b = y + raio + 1
            if b > altura:
                b = altura
            saida[y * largura + x] = (pref[b] - pref[a]) / (b - a)
    return saida


# ----------------------------------------------------------------------------
# Papel rasgado
# ----------------------------------------------------------------------------

def gerar_papel(caminho: Path, largura: int, altura: int, cor, *, semente: int = 1,
                rotacao: float = 0.0, fita: bool = False, opacidade: float = 1.0) -> None:
    """Cria um PNG RGBA com um pedaço de papel rasgado (ou uma fita adesiva)."""
    rnd = random.Random(semente)
    cw, ch = largura + 2 * PAD, altura + 2 * PAD
    if fita:
        pts = _poligono_fita(rnd, PAD, PAD, PAD + largura, PAD + altura)
    else:
        pts = _poligono_rasgado(rnd, PAD, PAD, PAD + largura, PAD + altura)
    if rotacao:
        cx, cy = cw / 2.0, ch / 2.0
        a = math.radians(rotacao)
        ca, sa = math.cos(a), math.sin(a)
        pts = [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)
               for x, y in pts]
    pts = [(min(max(x, 0.6), cw - 0.6), min(max(y, 0.6), ch - 0.6)) for x, y in pts]
    mask = _preencher(cw, ch, pts)
    if not any(mask):
        mask = bytearray(b"\xff" * (cw * ch))

    suave = _borrar(mask, cw, ch, 2)     # para escurecer a borda do papel
    sombra = _borrar(mask, cw, ch, 6)    # sombra projetada
    dx, dy = 6, 8
    br, bg, bb = cor
    alpha_papel = max(0, min(255, int(round(255 * opacidade))))

    rgba = bytearray(cw * ch * 4)

    # 1) sombra projetada (camada de baixo), deslocada para baixo e para a direita
    for y in range(ch):
        sy = y - dy
        if sy < 0 or sy >= ch:
            continue
        base_dst = y * cw
        base_src = sy * cw
        for x in range(cw):
            sx = x - dx
            if sx < 0 or sx >= cw:
                continue
            s_sh = sombra[base_src + sx] / 255.0 * 0.42
            if s_sh > 0.004:
                o = (base_dst + x) * 4
                rgba[o] = 22
                rgba[o + 1] = 19
                rgba[o + 2] = 16
                rgba[o + 3] = min(255, int(s_sh * 255))

    # 2) papel por cima da sombra (textura de fibra + borda mais escura)
    s = (semente * 2654435761 + 12345) & 0xffffffff
    af = alpha_papel / 255.0
    for y in range(ch):
        base = y * cw
        fibra = 1.0 + 0.022 * rnd.uniform(-1.0, 1.0)  # faixa de fibra do papel
        for x in range(cw):
            i = base + x
            if not mask[i]:
                continue
            s = (s * 1664525 + 1013904223) & 0xffffffff
            ruido = ((s >> 16) & 0xff) / 127.5 - 1.0
            f = fibra + 0.05 * ruido
            borda = (255.0 - suave[i]) / 255.0
            f *= 1.0 - 0.28 * borda
            pr = min(255, max(0, int(br * f)))
            pg = min(255, max(0, int(bg * f)))
            pb = min(255, max(0, int(bb * f)))
            o = i * 4
            if alpha_papel >= 255:
                rgba[o] = pr
                rgba[o + 1] = pg
                rgba[o + 2] = pb
                rgba[o + 3] = 255
            else:
                da = rgba[o + 3] / 255.0
                out_a = af + da * (1.0 - af)
                if out_a > 0.0:
                    rgba[o] = min(255, max(0, int((pr * af + rgba[o] * da * (1.0 - af)) / out_a)))
                    rgba[o + 1] = min(255, max(0, int((pg * af + rgba[o + 1] * da * (1.0 - af)) / out_a)))
                    rgba[o + 2] = min(255, max(0, int((pb * af + rgba[o + 2] * da * (1.0 - af)) / out_a)))
                    rgba[o + 3] = min(255, max(0, int(out_a * 255)))
    escrever_png(caminho, cw, ch, rgba)


# ----------------------------------------------------------------------------
# Cadeia do FFmpeg + ASS do título/capítulos
# ----------------------------------------------------------------------------

def _limpar_ass(texto: str) -> str:
    return (texto.replace("\\", "/").replace("{", "(").replace("}", ")")
            .replace("\n", " ").replace("\r", " ").strip())


def _expr(base: float, delta0: float, tin: float, dur: float, amp: float, per: float, fase: float) -> str:
    """Expressão do FFmpeg: desliza de base+delta0 até base e depois balança."""
    return (
        f"if(lt(t,{tin + dur:.3f}),"
        f"{base + delta0:.1f}+({-delta0:.1f})*(t-{tin:.3f})/{dur:.3f},"
        f"{base:.1f}+{amp:.1f}*sin(2*PI*(t-{tin:.3f})/{per:.2f}+{fase:.2f}))"
    )


def _limitar_centro(cx: int, cy: int, cw: int, ch: int, largura: int, altura: int) -> tuple[int, int]:
    mx = int(cw / 2) + 6
    my = int(ch / 2) + 6
    if 2 * mx <= largura:
        cx = min(max(cx, mx), largura - mx)
    else:
        cx = largura // 2
    if 2 * my <= altura:
        cy = min(max(cy, my), altura - my)
    else:
        cy = altura // 2
    return int(cx), int(cy)


def montar_cadeia(*, largura: int, altura: int, duracao: float, pasta: Path,
                  titulo: str = "", capitulos=None, intro: float = 3.0, barras: bool = True,
                  filtros_base=None, filtro_legenda: str | None = None,
                  fonte: str = "Inter", fontsdir: bool = True):
    """Cria pasta/_colagem (PNGs + colagem.ass) e devolve (entradas, filter_complex).

    Devolve (None, None) quando não há nada para animar (sem título/intro nem capítulos).
    """
    col = pasta / "_colagem"
    if col.exists():
        shutil.rmtree(col, ignore_errors=True)
    col.mkdir(parents=True, exist_ok=True)

    lista_cap = []
    for texto, seg in (capitulos or []):
        texto = _limpar_ass(texto)
        if texto and 0 <= seg < duracao - 0.5:
            lista_cap.append((texto, float(seg)))

    intro = float(intro or 0.0)
    tem_intro = intro > 0.05 and duracao > 1.0
    if not tem_intro and not lista_cap:
        return None, None

    hm = min(largura, altura)
    vertical = altura > largura
    pecas: list[dict] = []
    eventos_ass: list[str] = []
    num = 0

    def nova_peca(cor: str, w: int, h: int, cx: int, cy: int, rot: float, *, fita: bool = False,
                  opacidade: float = 1.0, delta0: tuple[float, float], tin: float, dur_entrada: float,
                  tout: float, fase: float) -> None:
        nonlocal num
        num += 1
        caminho = col / f"p{num}.png"
        gerar_papel(caminho, w, h, CORES[cor], semente=100 + num, rotacao=rot,
                    fita=fita, opacidade=opacidade)
        cw, ch = w + 2 * PAD, h + 2 * PAD
        cx, cy = _limitar_centro(cx, cy, cw, ch, largura, altura)
        pecas.append({
            "png": caminho.resolve(), "cx": cx, "cy": cy, "cw": cw, "ch": ch,
            "base_x": cx - cw / 2.0, "base_y": cy - ch / 2.0,
            "dx0": delta0[0], "dy0": delta0[1],
            "tin": tin, "tout": tout, "dur": dur_entrada,
            "amp_x": 4.0, "amp_y": 3.0, "per_x": 2.6, "per_y": 2.1, "fase": fase,
        })

    def de_esquerda(cw: int, cx: int) -> tuple[float, float]:
        return (-(cx + cw / 2.0 + 12.0), 0.0)

    def de_direita(cw: int, cx: int) -> tuple[float, float]:
        return ((largura + cw / 2.0 + 12.0 - cx), 0.0)

    def de_baixo(ch: int, cy: int) -> tuple[float, float]:
        return (0.0, (altura + ch / 2.0 + 12.0 - cy))

    def de_cima(ch: int, cy: int) -> tuple[float, float]:
        return (0.0, (-(cy + ch / 2.0 + 12.0)))

    if tem_intro:
        T = min(intro, duracao - 0.4)
        if lista_cap:
            primeiro = min(seg for _, seg in lista_cap)
            if primeiro >= 0.7:
                T = min(T, max(0.9, primeiro - 0.25))
        T = max(0.9, T)
        tout_acc = max(0.40, T - 0.72)
        tout_tit = max(0.45, T - 0.55)

        cy_t = int(altura * (0.36 if vertical else 0.43))
        cx_t = int(largura * 0.50)

        # papéis de trás (mostarda e teal)
        w1 = int(largura * (0.34 if vertical else 0.30))
        h1 = int(hm * 0.070)
        cx1 = cx_t - int(largura * (0.16 if vertical else 0.21))
        cy1 = cy_t - int(altura * (0.095 if vertical else 0.135))
        cw1, ch1 = w1 + 2 * PAD, h1 + 2 * PAD
        nova_peca("mostarda", w1, h1, cx1, cy1, 5.0, delta0=de_esquerda(cw1, cx1),
                  tin=0.00, dur_entrada=0.50, tout=tout_acc, fase=0.4)

        w2 = int(largura * (0.36 if vertical else 0.32))
        h2 = int(hm * 0.060)
        cx2 = cx_t + int(largura * (0.15 if vertical else 0.19))
        cy2 = cy_t + int(altura * (0.095 if vertical else 0.125))
        cw2, ch2 = w2 + 2 * PAD, h2 + 2 * PAD
        nova_peca("teal", w2, h2, cx2, cy2, -6.0, delta0=de_direita(cw2, cx2),
                  tin=0.10, dur_entrada=0.50, tout=tout_acc, fase=2.1)

        # papel principal (creme) com o título
        fs_t = int(round(hm * 0.085))
        max_w = int(largura * 0.80)
        if titulo:
            largura_est = len(titulo) * 0.60 * fs_t
            if largura_est + 130 > max_w:
                fs_t = max(28, int((max_w - 130) / (0.60 * max(1, len(titulo)))))
                largura_est = len(titulo) * 0.60 * fs_t
            papel_w = int(min(max_w, max(largura_est + 130, largura * 0.44)))
        else:
            papel_w = int(min(max_w, largura * 0.52))
        papel_h = int(round(fs_t * 1.85 + 20))
        cw3, ch3 = papel_w + 2 * PAD, papel_h + 2 * PAD
        nova_peca("creme", papel_w, papel_h, cx_t, cy_t, -2.0, delta0=de_baixo(ch3, cy_t),
                  tin=0.18, dur_entrada=0.55, tout=tout_tit, fase=1.2)
        # posição real depois de limitar (pode ter sido ajustada)
        cx_t, cy_t = pecas[-1]["cx"], pecas[-1]["cy"]

        # fitas adesivas nos cantos de cima do papel principal
        w4 = int(largura * 0.155)
        h4 = max(26, int(hm * 0.052))
        cx4 = cx_t - int(papel_w * 0.43)
        cy4 = cy_t - int(papel_h * 0.50)
        cw4, ch4 = w4 + 2 * PAD, h4 + 2 * PAD
        nova_peca("fita", w4, h4, cx4, cy4, -33.0, fita=True, opacidade=0.80,
                  delta0=de_cima(ch4, cy4), tin=0.62, dur_entrada=0.35, tout=tout_tit, fase=0.9)
        cx5 = cx_t + int(papel_w * 0.41)
        cy5 = cy_t - int(papel_h * 0.48)
        nova_peca("fita", w4, h4, cx5, cy5, 29.0, fita=True, opacidade=0.80,
                  delta0=de_cima(ch4, cy5), tin=0.70, dur_entrada=0.35, tout=tout_tit, fase=2.8)

        if titulo:
            texto = _limpar_ass(titulo)
            ini = 0.16
            fim = max(ini + 0.4, T - 0.06)
            eventos_ass.append(
                f"Dialogue: 1,{fmt_ass(ini)},{fmt_ass(fim)},Titulo,,0,0,0,,"
                f"{{\\an5\\pos({cx_t},{cy_t})\\frz-2.2\\fscx92\\fscy92"
                f"\\t(0,260,\\fscx100\\fscy100)\\fad(320,380)}}{texto}"
            )

    for i, (texto, seg) in enumerate(lista_cap):
        fs_c = int(round(hm * 0.052))
        max_w = int(largura * 0.66)
        largura_est = len(texto) * 0.60 * fs_c
        if largura_est + 100 > max_w:
            fs_c = max(24, int((max_w - 100) / (0.60 * max(1, len(texto)))))
            largura_est = len(texto) * 0.60 * fs_c
        w = int(min(max_w, max(largura_est + 100, largura * 0.34)))
        h = int(round(fs_c * 1.8))
        cor = "mostarda" if i % 2 == 0 else "creme"
        rot = -1.8 if i % 2 == 0 else 1.6
        cx = int(largura * (0.40 if vertical else 0.34))
        cy = int(altura * (0.62 if vertical else 0.66))
        cw, ch = w + 2 * PAD, h + 2 * PAD
        tin = seg
        tout = min(duracao - 0.5, tin + 2.05)
        nova_peca(cor, w, h, cx, cy, rot, delta0=de_esquerda(cw, cx),
                  tin=tin, dur_entrada=0.45, tout=tout, fase=0.7 + i)
        cx, cy = pecas[-1]["cx"], pecas[-1]["cy"]
        ini = tin + 0.04
        fim = max(ini + 0.4, tout + 0.42)
        eventos_ass.append(
            f"Dialogue: 1,{fmt_ass(ini)},{fmt_ass(fim)},Capitulo,,0,0,0,,"
            f"{{\\an5\\pos({cx},{cy})\\fs{fs_c}\\frz{rot + 0.2:.1f}\\fad(260,420)}}{texto}"
        )

    # arquivo ASS do título/capítulos
    if eventos_ass:
        fs_tit = int(round(hm * 0.085))
        fs_cap = int(round(hm * 0.052))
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
            f"Style: Titulo,{fonte},{fs_tit},{TINTA},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
            f"Style: Capitulo,{fonte},{fs_cap},{TINTA},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n"
            "\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        (col / "colagem.ass").write_text(cabecalho + "\n".join(eventos_ass) + "\n", encoding="utf-8")

    # cadeia do FFmpeg
    cadeia = []
    base_filtros = list(filtros_base or []) + filtros_visual(largura, altura, barras)
    cadeia.append("[0:v]" + ",".join(base_filtros) + "[vb0]")
    entradas: list[str] = []
    for k, p in enumerate(pecas, start=1):
        entradas += ["-loop", "1", "-framerate", "30", "-t", f"{p['tout'] + 0.9:.2f}",
                     "-i", str(p["png"])]
        cadeia.append(
            f"[{k}:v]format=rgba,fade=t=in:st={p['tin']:.3f}:d=0.35:alpha=1,"
            f"fade=t=out:st={p['tout']:.3f}:d=0.45:alpha=1[s{k}]"
        )
    for k, p in enumerate(pecas, start=1):
        antes = "vb0" if k == 1 else f"vb{k - 1}"
        xe = _expr(p["base_x"], p["dx0"], p["tin"], p["dur"], p["amp_x"], p["per_x"], p["fase"])
        ye = _expr(p["base_y"], p["dy0"], p["tin"], p["dur"], p["amp_y"], p["per_y"], p["fase"] + 1.3)
        enable = f"between(t,{p['tin']:.3f},{p['tout'] + 0.45:.3f})"
        cadeia.append(f"[{antes}][s{k}]overlay=x='{xe}':y='{ye}':enable='{enable}'[vb{k}]")

    atual = f"vb{len(pecas)}"
    fontes_op = ":fontsdir=_fontes" if fontsdir else ""
    if eventos_ass:
        cadeia.append(f"[{atual}]ass=_colagem/colagem.ass{fontes_op}[va]")
        atual = "va"
    if filtro_legenda:
        cadeia.append(f"[{atual}]{filtro_legenda}[v]")
    else:
        cadeia.append(f"[{atual}]null[v]")
    return entradas, ";".join(cadeia)
