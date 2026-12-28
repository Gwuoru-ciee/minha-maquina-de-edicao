# AGENTS.md — Minha Máquina de Edição

Guia curto para agentes de IA que forem mexer neste repositório.

## O que é

Conjunto de comandos e uma skill para o OpenCode (e Claude Code) que editam
vídeo com FFmpeg. Quatro comandos: `/legendas`, `/limpar`, `/reels` e
`/premiere`.

## Regras do projeto

- Textos de comandos, skill e mensagens dos scripts são em português.
- Nada de dependências pagas. Python: só biblioteca padrão + faster-whisper.
  FFmpeg faz o trabalho pesado.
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

## Instalação para o usuário

`instalar.sh` (Mac/Linux) e `instalar.ps1` (Windows) copiam:

- `scripts/*.py` → `~/.minha-maquina/scripts/`
- `.opencode/skills/maquina-de-edicao/` → `~/.config/opencode/skills/` (e `~/.claude/skills/` se existir)
- `.opencode/commands/*.md` → `~/.config/opencode/commands/` (e `~/.claude/commands/` se existir)

Os instaladores copiam todos os `.md` de `commands/` e todos os `.py` de
`scripts/`; não precisa mudar nada neles ao acrescentar um comando ou script.

Se mudar o nome ou o caminho de um script, atualize a skill e o README junto.

## Próximas fases (não instaladas)

1. Títulos e palavras-chave animadas com HyperFrames.
2. Efeitos sonoros.
3. Mais formatos (tela dividida, imagens na frente do apresentador).
