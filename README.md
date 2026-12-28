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
| `/premiere` | Gera um XML para abrir no Adobe Premiere com todos os arquivos de uma pasta (ou um vídeo já cortado). Sincroniza áudios separados pelo som. | `edit/premiere.xml` ou `PASTA/edit/premiere.xml` |
| `/narrar` | Cria uma narração com voz artificial (edge-tts) e, se quiser, coloca no vídeo. | `edit/narracao.mp3` e `edit/final_narrado.mp4` |
| `/documentario` | Corta as pausas e deixa o vídeo com cara de documentário: visual de filme, colagem de papel rasgado animada na abertura e nos capítulos, legenda Inter Bold branca com borda preta. | `edit/final.mp4` |
| `/musica` | Coloca uma música de fundo no vídeo, escolhida da biblioteca de músicas livres (CC0). | `edit/final_com_musica.mp4` ou o vídeo exportado com música |

Você também pode pedir em texto normal: "corta as pausas desse vídeo",
"tira o trecho onde eu erro a palavra X", "corta do minuto 1:10 até 1:25".

## O que ainda não faz

- Animações, títulos e cartões sobre o vídeo (próxima fase, com HyperFrames).
- Efeitos sonoros.
- Tela dividida, imagens na frente, palavras atrás da cabeça.
- Projeto `.prproj` do Premiere (a máquina gera um XML que o Premiere importa; veja abaixo).

## Requisitos

- **FFmpeg** (Windows: `winget install Gyan.FFmpeg` · Mac: `brew install ffmpeg`)
- **Python 3.10 ou mais novo** (Windows: `winget install Python.Python.3.12` · Mac: `brew install python`)
- **faster-whisper** (o instalador tenta instalar sozinho; se não der: `python -m pip install faster-whisper`)
- **edge-tts**, só para narração (o instalador tenta instalar sozinho; se não der: `python -m pip install edge-tts`). Precisa de internet e manda o texto para o serviço online de leitura da Microsoft.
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

1. Confere o FFmpeg, o Python, o faster-whisper e o edge-tts (e tenta instalar o que falta).
2. Copia os scripts para `~/.minha-maquina/scripts` (Windows: `%USERPROFILE%\.minha-maquina\scripts`), baixa a fonte Inter Bold (67 KB) para `~/.minha-maquina/fonts` e a biblioteca de músicas CC0 (~17 MB, 5 músicas) para `~/.minha-maquina/musicas`.
3. Copia os comandos `/legendas`, `/limpar`, `/reels`, `/premiere`, `/narrar`,
   `/documentario` e `/musica` e a skill `maquina-de-edicao` para `~/.config/opencode/` (o
   assistente acha essa pasta sozinho em qualquer pasta de vídeo).
4. Se existir a pasta `~/.claude`, instala lá também, para o Claude Code.

Para atualizar, rode `git pull` e o instalador de novo.

## Como usar

1. Crie uma pasta para cada vídeo, por exemplo `Videos/MeuReels`, e coloque a
   gravação dentro dela na pasta `bruto/`.
2. Abra o terminal nessa pasta e rode `opencode`.
3. Digite `/reels`, `/legendas`, `/limpar`, `/premiere`, `/narrar`, `/documentario` ou `/musica`. Exemplos:
   - `/reels`
   - `/legendas bruto/gravacao.mp4`
   - `/limpar corta as pausas e tira o trecho que eu falo "então né"`
   - `/premiere C:\Videos\MeusClipes`
   - `/narrar leia este texto por cima do vídeo: "Hoje eu vou mostrar três dicas..."`
   - `/documentario o título é "A história do café" e o capítulo "PARTE 1" entra em 0:45`
   - `/musica coloca uma música calma no vídeo`
4. O assistente transcreve, mostra os cortes e espera a sua confirmação.
   Depois de dizer "pode exportar", ele gera `edit/final.mp4`.

A primeira transcrição baixa o modelo do whisper (algumas centenas de MB) e
demora mais. As próximas são mais rápidas.

## Abrir no Adobe Premiere Pro

O `/premiere` gera um arquivo `premiere.xml` (Final Cut Pro 7 XML). Ele não é
um projeto `.prproj`: o Premiere não abre XML com duplo clique. O jeito certo
é **Arquivo > Importar** (`File > Import`) e escolher o XML. O Premiere monta
uma sequência editável, com os cortes já feitos.

- **Pasta inteira**: você dá o caminho de uma pasta e o script pega todos os
  vídeos, áudios e imagens dela e das subpastas (menos a pasta `edit/`), em
  ordem de nome. Tudo entra numa sequência só, um arquivo depois do outro. O
  XML fica em `PASTA/edit/premiere.xml`. Fotos ficam 5 s cada (dá para mudar
  com `--duracao-imagem`).
- **Sincronizar áudio automático**: se a pasta tiver gravações de áudio
  separadas (microfone lapela, gravador, etc.), o script compara o som de
  cada uma com o som dos vídeos e coloca cada áudio no ponto certo da linha
  do tempo, em faixas novas (A3, A4...). O som da câmera fica em A1/A2. No
  Premiere, deixe ligado só o som que você quer ouvir (ou mute A1/A2). Se
  não achar o som de algum áudio, ele avisa e põe o arquivo no início das
  faixas extras para você mover na mão. O alinhamento fica no quadro mais
  próximo (até 1 quadro de diferença). Para desligar, use
  `--sem-sincronizar`.
- **Um vídeo já cortado**: com `--cortes edit/cortes.json`, a sequência sai
  cortada. Com `--transcricao edit/transcricao.json`, cada legenda vira um
  marcador na linha do tempo. O XML fica em `edit/premiere.xml`.
- O XML guarda o caminho dos arquivos originais. Não mova nem renomeie os
  arquivos antes de importar. Se o Premiere pedir para localizar a mídia,
  aponte para os arquivos originais.
- Extensões que entram: mp4, mov, mkv, m4v, webm, avi, mts, mxf, mpg, wmv,
  mp3, wav, m4a, aac, flac, ogg, png, jpg.

No terminal, sem o assistente:

```bash
python scripts/premiere.py "C:/Videos/MeusClipes"
python scripts/premiere.py bruto/gravacao.mp4 --cortes edit/cortes.json \
  --transcricao edit/transcricao.json --saida edit/premiere.xml
```

## Narração com voz artificial (edge-tts)

O `/narrar` usa a biblioteca **edge-tts**, que transforma texto em voz pelo
serviço online de leitura da Microsoft (o mesmo do navegador Edge). É grátis
e não precisa de chave, mas **precisa de internet** e envia o texto para esse
serviço. Não use texto confidencial. O edge-tts não é oficial da Microsoft e
pode mudar ou parar sem aviso.

- **Só o áudio**: `python scripts/narrar.py "Texto da narração."` gera
  `edit/narracao.mp3`. Se existir `edit/roteiro.txt`, dá para rodar sem
  escrever o texto na linha de comando (`--texto-arquivo` também aceita outro
  arquivo).
- **Dentro do vídeo**: acrescente `--video edit/final.mp4 --saida edit/final_narrado.mp4`.
  No modo padrão (`--modo misturar`), a narração entra por cima do som
  original, que fica mais baixo (`--volume-original -12`, em dB). Com
  `--modo substituir`, o som original sai e fica só a narração. `--inicio 2.5`
  faz a narração começar em 2,5 s. Se a narração passar do fim do vídeo, o
  script avisa e corta o resto. A imagem não é recodificada quando o formato
  permite; só o áudio é refeito.
- **Vozes**: `pt-BR-FranciscaNeural` (feminina, padrão) e
  `pt-BR-AntonioNeural` (masculina). Veja todas com `--listar-vozes` (ou
  `--idioma todos`). `--velocidade 10` fala 10% mais rápido, `--velocidade -15`
  mais devagar; `--tom -10` deixa mais grave; `--volume-voz 20` deixa a voz
  mais alta.
- Se você cortou o vídeo antes, narre o `edit/final.mp4` já cortado.

No terminal, sem o assistente:

```bash
python scripts/narrar.py --texto-arquivo edit/roteiro.txt
python scripts/narrar.py --texto-arquivo edit/roteiro.txt --voz pt-BR-AntonioNeural \
  --video edit/final.mp4 --modo misturar --inicio 0 --saida edit/final_narrado.mp4
```

## Estilo documentário com colagem

O `/documentario` (ou as opções `--visual documentario` e `--estilo documentario`
do `exportar.py`) deixam a edição com cara de documentário:

- **Visual de filme**: cor um pouco desbotada e mais quente, contraste maior,
  vinheta nos cantos, grão de filme animado e barras pretas em cima e embaixo
  (só em vídeo deitado; dá para tirar com `--sem-barras`).
- **Colagem animada**: na abertura (padrão: 3 s) entram pedaços de papel
  rasgado (creme, mostarda, teal) e fitas adesivas, com sombra, que deslizam,
  balançam e somem. O título (`--titulo "..."`) fica no papel principal.
  Capítulos (`--capitulo "PARTE 1@12.5"`) viram tiras de papel rasgado com o
  texto, no segundo indicado. `--intro 0` tira a abertura.
- **Legenda**: o estilo `documentario` usa a fonte **Inter Bold** (fonte livre,
  licença Open Font License; o instalador baixa uma vez, 67 KB, e o script
  também baixa sozinho se faltar), branca com borda preta, na parte de baixo
  do vídeo.
- Funciona no formato original e no vertical (9:16). No vertical as barras
  não aparecem.
- Os papéis são desenhados pelo próprio Python; não precisa instalar nada novo.
- Sem internet e sem a fonte, o script avisa e usa Arial.

No terminal, sem o assistente:

```bash
python scripts/exportar.py bruto/gravacao.mp4 --legendas --transcricao edit/transcricao.json \
  --estilo documentario --visual documentario --titulo "A HISTORIA DO CAFE" \
  --capitulo "PARTE 1@12.5" --capitulo "PARTE 2@40" --saida edit/final.mp4
```

## Música de fundo (biblioteca)

O projeto traz uma biblioteca de músicas de fundo livres, com licença CC0
(domínio público: pode usar em qualquer vídeo, inclusive comercial, sem dar
crédito). Os arquivos de áudio não ficam no GitHub; o instalador baixa
(~17 MB) para `~/.minha-maquina/musicas`. O catálogo fica em
`musicas/catalogo.json`.

| Nome | Música | Autor | Duração | Bom para |
| --- | --- | --- | --- | --- |
| `alegre` | Bedazzled | Kistol | 1:25 | vídeos animados, tutoriais |
| `calma` | Calm Track | pmiller | 4:09 | conversa, narração, fundo |
| `epica` | Eternal Light | vitalezzz | 3:12 | documentário, cinema, história |
| `emocional` | Emotional Piano | Centurion_of_war | 1:17 | momentos tristes, lembranças |
| `tensao` | Suspense | wipics | 0:27 | suspense, mistério |

- **Na exportação**: acrescente `--musica NOME` ao `exportar.py` (funciona
  junto com cortes, formatos, legendas e o visual documentário). A música
  entra por baixo do som original, repete se for mais curta que o vídeo, tem
  entrada e saída suaves e para no fim do vídeo. `--volume-musica -18` muda o
  volume em dB (padrão -18; -12 mais alta, -24 mais baixa). `--musica-fade 1.5`
  muda o tempo da entrada e da saída. Se o vídeo não tem som, fica só a música,
  no volume cheio (0 dB).
- **Num vídeo já pronto**: `python scripts/musica.py --video edit/final.mp4 --musica calma`
  gera `edit/final_com_musica.mp4` sem recodificar a imagem.
- **Ver a biblioteca**: `python scripts/musica.py --listar` (ou
  `--listar --humor documentario`). **Baixar as que faltam**:
  `python scripts/musica.py --baixar`.
- **Suas músicas**: copie o arquivo (mp3, ogg, m4a, wav ou flac) para
  `~/.minha-maquina/musicas` (ou `musicas/` no projeto) e use
  `--musica "nome-do-arquivo.mp3"`.
- As músicas são do OpenGameArt.org; o endereço da página de cada uma está em
  `musicas/catalogo.json`.

No terminal, sem o assistente:

```bash
python scripts/exportar.py bruto/gravacao.mp4 --cortes edit/cortes.json \
  --formato vertical --musica calma --saida edit/final.mp4
python scripts/musica.py --video edit/final.mp4 --musica epica --saida edit/final_com_musica.mp4
```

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
    premiere.xml            <- XML para importar no Adobe Premiere
    roteiro.txt             <- texto da narração (opcional)
    narracao.mp3            <- voz artificial gerada pelo edge-tts
    final_narrado.mp4       <- vídeo com a narração
    final_com_musica.mp4    <- vídeo com a música de fundo
```

Este repositório:

```
.opencode/
  commands/legendas.md      <- /legendas
  commands/limpar.md        <- /limpar
  commands/reels.md         <- /reels
  commands/premiere.md      <- /premiere
  commands/narrar.md        <- /narrar
  commands/documentario.md  <- /documentario
  commands/musica.md        <- /musica
  skills/maquina-de-edicao/SKILL.md   <- regras e passo a passo do assistente
scripts/
  comum.py                  <- funções de tempo e JSON
  transcrever.py            <- fala -> texto com tempos de cada palavra
  cortes.py                 <- monta a lista de cortes
  exportar.py               <- FFmpeg: cortar, enquadrar, legendar, exportar
  premiere.py               <- XML para o Adobe Premiere (vídeo ou pasta, com sincronia de áudio)
  narrar.py                 <- narração com voz artificial (edge-tts) e vídeo com narração
  colagem.py                <- papéis rasgados e título/capítulos do visual documentário
  musica.py                 <- biblioteca de músicas CC0 e mistura da música no vídeo
fonts/LEIA-ME.txt           <- explica a fonte Inter (baixada pelo instalador/script)
musicas/catalogo.json       <- lista das músicas da biblioteca (nome, autor, link, licença)
musicas/LEIA-ME.txt         <- explica a biblioteca de músicas e como usar as suas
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
4. `premiere.py` monta o XML do Premiere (Final Cut Pro 7 XML). Com uma pasta,
   ele lê todos os arquivos de mídia e coloca um depois do outro. Áudios sem
   vídeo são comparados com o som dos vídeos (correlação das ondas) e entram
   na posição em que o som bate, em faixas extras. Com um vídeo e `--cortes`,
   ele usa os mesmos trechos que ficam e transforma cada legenda em marcador.
5. `narrar.py` gera a narração em MP3 com o edge-tts e, com `--video`, junta a
   voz ao vídeo com o FFmpeg (misturando com o som original ou trocando por
   ela).
6. `colagem.py` (usado pelo `exportar.py` com `--visual documentario`) desenha
   os papéis rasgados em PNG e o título/capítulos em ASS; o FFmpeg aplica o
   visual de filme e anima os papéis por cima do vídeo.
7. `musica.py` guarda a biblioteca de músicas CC0 e mistura a música escolhida
   no vídeo com o FFmpeg (volume em dB, `afade`, `amix`, repetindo a música se
   ela for mais curta que o vídeo). O `exportar.py` chama esse módulo quando
   você usa `--musica`.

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
- **O Premiere não abriu o `premiere.xml` com duplo clique**: ele não é um
  `.prproj`. Use Arquivo > Importar (`File > Import`).
- **O Premiere não achou a mídia do XML**: os arquivos saíram do lugar ou
  foram renomeados. Deixe-os onde estavam ou aponte para eles quando o
  Premiere pedir.
- **O áudio separado não sincronizou**: aparece um `AVISO` com o nome do
  arquivo; o script põe o áudio no início das faixas extras (A3, A4...) para
  você mover na mão no Premiere. Costuma acontecer quando o som da câmera
  está muito baixo ou o áudio não corresponde a nenhum vídeo da pasta.
- **`falta o numpy`**: rode `python -m pip install numpy` (ele já vem com o
  faster-whisper). Sem ele, os áudios entram em sequência, sem sincronia.
- **`falta instalar o edge-tts`**: rode `python -m pip install edge-tts`.
- **`ERRO ao gerar a narração`**: o edge-tts não conseguiu falar. Confira a
  internet e o nome da voz (`--listar-vozes`). Se estiver tudo certo, o
  serviço da Microsoft pode estar fora do ar ou limitando os pedidos; tente
  de novo ou escolha outra voz.
- **`--saida não pode ser o mesmo arquivo do --video`**: escolha outro nome
  para o vídeo com narração (ex.: `edit/final_narrado.mp4`).
- **A narração passou do fim do vídeo**: o script avisa e corta o resto. Se
  quiser a fala inteira, diminua `--velocidade` (ex.: `--velocidade -10`),
  comece antes (`--inicio 0`) ou use um vídeo mais longo.
- **A legenda do estilo documentário saiu em Arial**: a fonte Inter não estava
  disponível e não deu para baixar (sem internet?). Conecte-se e exporte de
  novo, ou rode o instalador de novo. Sem a fonte, o script usa Arial.
- **`--capitulo` deu erro**: use o formato `TEXTO@SEG`, por exemplo
  `"PARTE 1@12.5"`.
- **`ERRO: música não encontrada`**: veja os nomes com
  `python scripts/musica.py --listar` ou passe o caminho de um arquivo de áudio.
- **As músicas da biblioteca não foram baixadas**: com internet, rode
  `python scripts/musica.py --baixar` (ou rode o instalador de novo).
- **A música ficou alta ou baixa demais**: use `--volume-musica -12` (mais
  alta) ou `--volume-musica -24` (mais baixa).

## Créditos e licença

Feito para uso pessoal. Licença MIT (veja `LICENSE`).

Usa por baixo: [FFmpeg](https://ffmpeg.org/), [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[edge-tts](https://github.com/rany2/edge-tts), [OpenCode](https://opencode.ai), a fonte
[Inter](https://rsms.me/inter/) (fonte livre, licença SIL Open Font License),
as músicas da biblioteca (OpenGameArt.org: Kistol, pmiller, vitalezzz,
Centurion_of_war e wipics; licença CC0) e o modelo
DeepSeek V4.1 Flash 1214 da DeepSeek.
Esses projetos e o modelo têm suas próprias licenças e termos.
