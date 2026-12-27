# Minha Máquina de Edição

Edite vídeos dando comandos em português para um assistente de IA no terminal.
Cortar pausas e erros, transcrever a fala, colocar legenda e exportar em
9:16 (Reels, TikTok, Shorts), 1:1 ou no formato original.

É uma versão própria, feita do zero e para uso pessoal. A ideia é parecida
com a "Máquina de Edição com IA", mas o texto, as regras e os scripts são
originais. O projeto não copia arquivos nem instruções de terceiros.

## Comandos

| Comando | O que faz | Resultado |
| --- | --- | --- |
| `/legendas` | Transcreve a fala e coloca legenda no vídeo. | `edit/final.mp4` e `edit/legendas.srt` |
| `/limpar` | Corta pausas, erros e trechos ruins. Sem legenda, a não ser que você peça. | `edit/final.mp4` cortado |
| `/reels` | Corta as pausas e gera um vídeo vertical 1080x1920 com legenda em destaque. | `edit/final.mp4` (9:16) |

Você também pode pedir em texto normal: "corta as pausas desse vídeo",
"tira o trecho onde eu erro a palavra X", "corta do minuto 1:10 até 1:25".

## O que ainda não faz

- Animações, títulos e cartões sobre o vídeo (próxima fase, com HyperFrames).
- Efeitos sonoros e música.
- Tela dividida, imagens na frente, palavras atrás da cabeça.

## Requisitos

- **FFmpeg** (Windows: `winget install Gyan.FFmpeg` · Mac: `brew install ffmpeg`)
- **Python 3.10 ou mais novo** (Windows: `winget install Python.Python.3.12` · Mac: `brew install python`)
- **faster-whisper** (o instalador tenta instalar sozinho; se não der: `python -m pip install faster-whisper`)
- **[OpenCode](https://opencode.ai)** para ser o assistente. Também funciona com o Claude Code, se você já usa.
- Um modelo de IA no OpenCode. Há opção grátis: o **DeepSeek V4.1 Flash 1214** em
  OpenCode Zen (`deepseek-v4.1-flash-free`) ou em OrcaRouter
  (`deepseek/deepseek-v4.1-flash-1214-free`). No terminal, rode `opencode auth login`
  e escolha o provedor, seguindo as instruções do site.

O que é grátis tem limite de pedidos e pode mudar sem aviso. Em planos
gratuitos, o conteúdo enviado pode ser guardado pelo provedor. Não use
material confidencial.

## Instalação

```bash
git clone https://github.com/Gwuoru-ciee/minha-maquina-de-edicao.git
cd minha-maquina-de-edicao
```

No Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

No Mac ou Linux:

```bash
bash instalar.sh
```

O instalador:

1. Confere o FFmpeg, o Python e o faster-whisper (e tenta instalar o que falta).
2. Copia os scripts para `~/.minha-maquina/scripts` (Windows: `%USERPROFILE%\.minha-maquina\scripts`).
3. Copia os comandos `/legendas`, `/limpar` e `/reels` e a skill
   `maquina-de-edicao` para `~/.config/opencode/` (o assistente acha essa pasta
   sozinho em qualquer pasta de vídeo).
4. Se existir a pasta `~/.claude`, instala lá também, para o Claude Code.

Para atualizar, rode `git pull` e o instalador de novo.

## Como usar

1. Crie uma pasta para cada vídeo, por exemplo `Videos/MeuReels`, e coloque a
   gravação dentro dela na pasta `bruto/`.
2. Abra o terminal nessa pasta e rode `opencode`.
3. Digite `/reels`, `/legendas` ou `/limpar`. Exemplos:
   - `/reels`
   - `/legendas bruto/gravacao.mp4`
   - `/limpar corta as pausas e tira o trecho que eu falo "então né"`
4. O assistente transcreve, mostra os cortes e espera a sua confirmação.
   Depois de dizer "pode exportar", ele gera `edit/final.mp4`.

A primeira transcrição baixa o modelo do whisper (algumas centenas de MB) e
demora mais. As próximas são mais rápidas.

## Estrutura de pastas

Cada vídeo:

```
MeuReels/
  bruto/gravacao.mp4        <- original, nunca é alterado
  edit/                     <- tudo que o assistente cria fica aqui
    transcricao.json
    cortes.json
    legendas.srt
    legendas.ass
    final.mp4
```

Este repositório:

```
.opencode/
  commands/legendas.md      <- /legendas
  commands/limpar.md        <- /limpar
  commands/reels.md         <- /reels
  skills/maquina-de-edicao/SKILL.md   <- regras e passo a passo do assistente
scripts/
  comum.py                  <- funções de tempo e JSON
  transcrever.py            <- fala -> texto com tempos de cada palavra
  cortes.py                 <- monta a lista de cortes
  exportar.py               <- FFmpeg: cortar, enquadrar, legendar, exportar
instalar.sh / instalar.ps1  <- instalação para o seu usuário
AGENTS.md                   <- guia curto para quem for mexer no código
```

## Como funciona por dentro

1. `transcrever.py` usa o faster-whisper e grava `edit/transcricao.json` com
   o tempo de cada palavra.
2. `cortes.py` transforma seus pedidos em intervalos removidos: silêncios
   achados pelo `silencedetect` do FFmpeg, falas achadas na transcrição e
   tempos que você informar. O complemento vira a lista `manter`.
3. `exportar.py` corta o vídeo e o áudio nos trechos que ficam, encaixa no
   formato pedido sem distorcer (sobra preto, se precisar), gera
   `edit/legendas.srt` e queima a legenda no vídeo com o filtro `ass` do
   FFmpeg. O tempo das legendas é ajustado ao vídeo cortado.

Os scripts também funcionam sozinhos, sem IA. Exemplo:

```bash
python scripts/transcrever.py bruto/gravacao.mp4 --saida edit/transcricao.json
python scripts/cortes.py edit/transcricao.json --saida edit/cortes.json \
  --audio bruto/gravacao.mp4 --silencios 0.7
python scripts/exportar.py bruto/gravacao.mp4 --cortes edit/cortes.json \
  --formato vertical --legendas --transcricao edit/transcricao.json --estilo impacto \
  --saida edit/final.mp4
```

Use `--help` em cada script para ver todas as opções.

## Problemas comuns

- **`ffmpeg: command not found`**: instale o FFmpeg e reabra o terminal.
- **`falta instalar o faster-whisper`**: rode `python -m pip install faster-whisper`.
- **`A frase '...' não apareceu na transcrição`**: o texto não é igual ao
  falado. Confira em `edit/transcricao.json` e use as palavras exatas.
- **`Os cortes removem o vídeo inteiro`**: os intervalos cobrem tudo. Revise.
- **Vídeo não aparece em `bruto/`**: confira a extensão (mp4, mov, mkv, m4v, webm).
- **Legenda fora do centro ou cortada**: use o formato vertical ou quadrado
  do próprio script; ele calcula o tamanho da fonte pela largura do vídeo.
- **Nada de fala no vídeo**: as legendas ficam vazias; exporte sem legenda.

## Créditos e licença

Feito para uso pessoal. Licença MIT (veja `LICENSE`).

Usa por baixo: [FFmpeg](https://ffmpeg.org/), [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[OpenCode](https://opencode.ai) e o modelo DeepSeek V4.1 Flash 1214 da DeepSeek.
Esses projetos e o modelo têm suas próprias licenças e termos.
