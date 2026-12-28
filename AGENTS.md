# AGENTS.md — Minha Máquina de Edição

Guia curto para agentes de IA que forem mexer neste repositório.

## O que é

Conjunto de comandos e uma skill para o OpenCode (e Claude Code) que editam
vídeo com FFmpeg. Seis comandos: `/legendas`, `/limpar`, `/reels`,
`/premiere`, `/narrar` e `/documentario`.

## Regras do projeto

- Textos de comandos, skill e mensagens dos scripts são em português.
- Nada de dependências pagas. Python: só biblioteca padrão + faster-whisper
  + edge-tts (este só para narração; usa o serviço online de leitura da
  Microsoft e precisa de internet). FFmpeg faz o trabalho pesado.
- Os scripts são independentes e usam só a linha de comando (`argparse`).
  `comum.py` guarda funções de tempo/formatação e JSON.
- Os scripts **nunca** escrevem fora da pasta `edit/`. Não apague arquivos
  do usuário sem pedir.
- Saída de código: evite caracteres fora do cp1252 (como `→` ou `•`) em
  `print`, porque o terminal do Windows pode não mostrar.
- O assistente na skill precisa: mostrar os cortes, esperar a confirmação
  ("pode exportar") e só então chamar `exportar.py`.

## Contrato dos arquivos

- `edit/transcricao.json`: `{duracao, idioma, palavras: [{inicio, fim, texto}], segmentos: [{inicio, fim, texto}]}`
  (tempos em segundos, do vídeo original).
- `edit/cortes.json`: `{duracao, manter: [{inicio, fim}], removido: [{inicio, fim}], total_manter, total_remover}`
- `exportar.py` gera: `edit/final.mp4`, `edit/legendas.srt`, `edit/legendas.ass`.
  `--estilo documentario`: legenda Inter Bold, branca com borda preta (contorno
  ~0,37% do lado menor). `--visual documentario`: filtros `FILTRO_LOOK` (eq,
  colorbalance, vignette, noise), barras 2:1 em vídeo deitado (`--sem-barras`
  desliga) e colagem: `colagem.py` gera `edit/_colagem/*.png` (papel rasgado,
  RGBA escrito com zlib/struct, sombra e textura) e `edit/_colagem/colagem.ass`
  (título/capítulos com `\fad` e `\frz`); o FFmpeg anima os papéis com `overlay`
  (expressões `if`/`sin`) e `fade` alpha. Opções: `--titulo`, `--intro SEG`,
  `--capitulo "TEXTO@SEG"` (pode repetir). A fonte Inter Bold não fica no Git
  (binário): `colagem.garantir_fontes` usa `fonts/Inter-Bold.ttf` (ao lado de
  `scripts/`, em `~/.minha-maquina/fonts` quando instalado) ou baixa o
  subconjunto latino (~67 KB) de `FONTE_URLS` (Fontsource/jsDelivr); copia para
  `edit/_fontes` e usa `fontsdir=_fontes` (relativo à pasta `edit`, que é o cwd
  do FFmpeg). `edit/_colagem` e `edit/_fontes` são apagados no fim. Sem internet
  e sem a fonte, avisa e usa Arial.
- `premiere.py` gera: `edit/premiere.xml` (ou `PASTA/edit/premiere.xml` quando a
  entrada é uma pasta). É Final Cut Pro 7 XML (`xmeml` v4), que o Premiere
  importa em Arquivo > Importar. Não é um `.prproj`. Com um vídeo e
  `--cortes`, usa os trechos de `manter`; com `--transcricao`, cada legenda
  vira um `<marker>` da sequência. Sem `--cortes`, todos os arquivos de mídia
  da pasta (e subpastas, menos `edit/`) entram um depois do outro, em ordem de
  nome. Áudios sem vídeo são sincronizados com o som dos vídeos (correlação
  normalizada das ondas, via numpy, 2–8 kHz) e vão para faixas extras depois
  das da câmera (`canais_offset`); cada trecho tem `rec_ini_f` explícito em
  quadros no XML. `--sem-sincronizar` desliga isso e volta ao modo sequencial.
- `narrar.py` gera `edit/narracao.mp3` com o edge-tts. O texto vem do
  argumento, de `--texto-arquivo` ou de `edit/roteiro.txt`. Voz padrão:
  `pt-BR-FranciscaNeural` (`--listar-vozes` mostra as opções). Com `--video`,
  gera `edit/final_narrado.mp4`: `--modo misturar` (padrão) abaixa o som
  original (`--volume-original -12` dB) e põe a narração por cima (`amix` +
  `alimiter`); `--modo substituir` troca o som pela narração; `--inicio`
  atrasa o começo da narração; o áudio é cortado no fim do vídeo. O vídeo é
  copiado (`-c:v copy`) quando o contêiner e o codec permitem; senão, é
  recodificado em h264. `--saida` não pode ser o mesmo arquivo do `--video`.

## Como testar

Precisa de FFmpeg e Python 3.10+.

```bash
# 1. vídeo de teste: 6 s com um bipe e dois silêncios, mais fala se houver espeak-ng
ffmpeg -y -f lavfi -i color=c=blue:s=768x432:d=6 -f lavfi -i "sine=frequency=440:duration=0.6" \
  -filter_complex "[1:a]adelay=1000|1000[a]" -map 0:v -map "[a]" -t 6 -c:v libx264 -pix_fmt yuv420p -c:a aac /tmp/teste.mp4

# 2. transcrição (pode usar um transcricao.json de exemplo)
python3 scripts/transcrever.py /tmp/teste.mp4 --saida /tmp/out/transcricao.json --modelo tiny

# 3. cortes e exportação
python3 scripts/cortes.py /tmp/out/transcricao.json --saida /tmp/out/cortes.json --audio /tmp/teste.mp4 --silencios 0.7
python3 scripts/exportar.py /tmp/teste.mp4 --cortes /tmp/out/cortes.json --formato vertical --saida /tmp/out/final.mp4
```

Confira o resultado com `ffprobe` (duração e resolução).

Para o Premiere, dá para testar sem o Premiere: gere o XML e confira as
regras do formato (end - start == out - in, in/out dentro da duração do
arquivo, sequência sem sobreposição, links dos clipitems simétricos):

```bash
python3 scripts/premiere.py /tmp/out --saida /tmp/out/premiere.xml
python3 scripts/premiere.py /tmp/teste.mp4 --cortes /tmp/out/cortes.json --saida /tmp/out/premiere.xml
```

A sincronia precisa do numpy (vem com o faster-whisper). Para testar, ponha
numa pasta um vídeo com som e um áudio separado com o mesmo som (deslocado):
o relatório deve mostrar `Sincronizado: ... entra em ...` e o clipitem de áudio
deve começar no quadro correspondente, em A3/A4...

A narração precisa do edge-tts e de internet (o texto vai para o serviço
online da Microsoft). Para testar:

```bash
python3 scripts/narrar.py "Teste de narração." --audio /tmp/out/narracao.mp3
python3 scripts/narrar.py "Teste de narração." --audio /tmp/out/narracao.mp3 \
  --video /tmp/teste.mp4 --modo misturar --saida /tmp/out/final_narrado.mp4
python3 scripts/narrar.py --listar-vozes
```

Confira com `ffprobe` (o vídeo mantém a duração; o áudio tem a narração). Sem
edge-tts o script deve sair com código 2 e mostrar `python -m pip install edge-tts`.

O visual documentario não precisa de internet:

```bash
python3 scripts/exportar.py /tmp/teste.mp4 --transcricao /tmp/out/transcricao.json \
  --legendas --estilo documentario --visual documentario \
  --titulo "A HISTORIA DO CAFE" --capitulo "PARTE 1@2.0" --intro 2 \
  --saida /tmp/out/doc.mp4
```

Tire quadros (`ffmpeg -ss 1.5 -i /tmp/out/doc.mp4 -frames:v 1 /tmp/out/q.png`) e
confira a colagem (papéis com sombra, fitas, título), as barras e a legenda
Inter Bold branca com borda preta. Teste também `--formato vertical`. Sem
internet e sem `fonts/Inter-Bold.ttf`, deve avisar e usar Arial.

## Instalação para o usuário

`instalar.sh` (Mac/Linux) e `instalar.ps1` (Windows) copiam:

- `scripts/*.py` → `~/.minha-maquina/scripts/`
- `.opencode/skills/maquina-de-edicao/` → `~/.config/opencode/skills/` (e `~/.claude/skills/` se existir)
- `.opencode/commands/*.md` → `~/.config/opencode/commands/` (e `~/.claude/commands/` se existir)
- fonte Inter Bold → `~/.minha-maquina/fonts/` (copia `fonts/Inter-Bold.ttf` se existir; senão baixa)

Os instaladores copiam todos os `.md` de `commands/` e todos os `.py` de
`scripts/`; não precisa mudar nada neles ao acrescentar um comando ou script.

Se mudar o nome ou o caminho de um script, atualize a skill e o README junto.

## Próximas fases (não instaladas)

1. Títulos e palavras-chave animadas com HyperFrames.
2. Efeitos sonoros.
3. Mais formatos (tela dividida, imagens na frente do apresentador).
