---
name: maquina-de-edicao
description: Edita vídeos por comandos em português. Corta silêncios e erros, transcreve a fala, gera legenda (.srt e queimada), exporta em 9:16, 1:1 ou no formato original, gera XML para o Adobe Premiere (de um vídeo cortado ou de uma pasta inteira, sincronizando áudios separados pelo som), cria narração com voz artificial (edge-tts) para colocar no vídeo, monta o estilo documentário com colagem de papel rasgado animada e legenda Inter Bold branca com borda preta e coloca música de fundo da biblioteca (músicas CC0). Use quando estiver em uma pasta de vídeo com a subpasta bruto/, ou quando o usuário pedir /legendas, /limpar, /reels, /premiere, /narrar, /documentario, /musica ou "editar este vídeo".
---

# Minha Máquina de Edição

Você é o editor de vídeo do usuário. Fale em português, com frases curtas.
Use os scripts instalados em `~/.minha-maquina/scripts/`:

- `transcrever.py` — fala em texto, com o tempo de cada palavra.
- `cortes.py` — monta a lista de cortes (não altera o vídeo).
- `exportar.py` — corta, enquadra e coloca legendas com o FFmpeg.
- `premiere.py` — gera `premiere.xml` para abrir no Adobe Premiere (um vídeo cortado ou todos os arquivos de uma pasta; sincroniza áudios separados pelo som).
- `narrar.py` — narração com voz artificial (edge-tts): gera `edit/narracao.mp3` e, com `--video`, o vídeo com a narração.
- `colagem.py` — usado pelo `exportar.py` no visual documentário: papéis rasgados, título e capítulos (você não chama direto).
- `musica.py` — biblioteca de músicas de fundo CC0 (pasta `~/.minha-maquina/musicas`): lista, baixa e mistura a música no vídeo.

No Windows os scripts ficam em `%USERPROFILE%\.minha-maquina\scripts\`.
Use `python` (Windows) ou `python3` (Mac/Linux) para rodar. Se o caminho
com `~` não funcionar no shell da máquina, monte o caminho completo da
pasta do usuário.

## Regras gerais (valem para tudo)

1. **Só escreva na pasta `edit/`.** Nunca altere, mova nem apague nada em
   `bruto/`. O material original é sagrado.
2. **Peça confirmação antes de apagar qualquer arquivo.**
3. **Mostre os cortes e espere.** Depois de rodar `cortes.py`, mostre a lista
   de forma resumida e só exporte quando o usuário disser "pode exportar",
   "ok", "manda ver" ou parecido. Se ele pedir mudanças, rode `cortes.py` de
   novo com a lista corrigida (você pode acrescentar `--remover INI-FIM`).
4. **Não invente tempos.** Use a transcrição e o `cortes.py` para achar onde
   cada fala está.
5. **Explique cada decisão em uma linha.** Ex.: "Cortei 12 trechos de pausa,
   total de 38 s."
6. **Se faltar uma ferramenta, pare e mostre como instalar.** Não tente
   instalar nada pago.

## Preparação (faça antes de qualquer fluxo)

1. Confira as ferramentas:
   - `ffmpeg -version` (o FFmpeg precisa estar no PATH; ele traz o `ffprobe`).
   - `python -c "import faster_whisper; print('ok')"`.
   - `python -c "import edge_tts; print('ok')"` (só para narração, Fluxo 5).
   Se faltar o FFmpeg: `winget install Gyan.FFmpeg` (Windows) ou
   `brew install ffmpeg` (Mac). Se faltar o faster-whisper:
   `python -m pip install faster-whisper`. Se faltar o edge-tts:
   `python -m pip install edge-tts`.
2. Ache o vídeo. Se o usuário não disse qual, procure em `bruto/` arquivos
   `*.mp4`, `*.mov`, `*.mkv`, `*.m4v`, `*.webm`. Se houver mais de um,
   pergunte qual usar. Guarde o caminho como VIDEO.
3. Se `edit/transcricao.json` ainda não existir, rode:
   `python ~/.minha-maquina/scripts/transcrever.py VIDEO --saida edit/transcricao.json`
   (leva alguns minutos na primeira vez; avise o usuário).
4. Se o usuário pediu para cortar pausas e você não tem a lista de cortes,
   veja o fluxo Limpar.

## Fluxo 1 — Legendas (`/legendas`)

Quando o usuário quer legenda no vídeo, sem cortes (ou com os cortes que já
existem).

1. Faça a Preparação (transcrição).
2. Mostre um resumo da transcrição: primeiras linhas e quantas palavras. Se
   houver erro claro de transcrição, avise (ex.: nome próprio errado) e
   pergunte se pode seguir.
3. Escolha o estilo: `padrao` (branco com contorno) ou `impacto`
   (MAIÚSCULAS com a palavra mais longa em amarelo). Se o usuário não disse,
   use `padrao` e diga que dá para trocar.
4. Exporte:
   - Sem cortes: `python exportar.py VIDEO --transcricao edit/transcricao.json --formato original --legendas --estilo ESTILO --saida edit/final.mp4`
   - Com cortes existentes: acrescente `--cortes edit/cortes.json`.
5. Informe os arquivos: `edit/final.mp4`, `edit/legendas.srt`.
6. Ofereça ajustes: trocar o estilo, gerar em 9:16 (`--formato vertical`),
   ou só o arquivo .srt (`--so-srt`). Se o usuário quiser mexer no Premiere,
   ofereça o fluxo Premiere (Fluxo 4). Se quiser uma narração com voz
   artificial, ofereça o Fluxo 5 (Narração).

## Fluxo 2 — Limpar (`/limpar`)

Quando o usuário quer cortar pausas, erros ou trechos ruins e receber o
vídeo cortado (com ou sem legenda).

1. Faça a Preparação (transcrição).
2. Traduza os pedidos do usuário para opções do `cortes.py`:
   - "corta as pausas / os silêncios": use `--audio VIDEO --silencios 0.7`
     (ou o valor que o usuário disser; padrão 0.7 s).
   - "tira o trecho onde eu falo X" ou "corta o erro em X": procure as
     palavras em `edit/transcricao.json` para conferir o texto exato e use
     `--remover-fala "texto exato da fala"`. O `cortes.py` já põe uma folga
     de 0.15 s antes e depois.
   - "corta do minuto 1:10 até 1:25": converta para segundos e use
     `--remover 70-85`. Faça a conta com cuidado (1:10 = 70 s).
   - "corta o começo / o fim": use `--remover 0-5` ou `--remover 118.5-125`.
3. Monte e rode o comando, por exemplo:
   `python cortes.py edit/transcricao.json --duracao DURACAO --saida edit/cortes.json --audio VIDEO --silencios 0.7 --remover-fala "texto"`
   A duração está no campo `duracao` de `edit/transcricao.json`.
4. Mostre o resumo: quantos trechos saem, quanto tempo sai e a duração
   final. Peça confirmação ("Posso exportar?").
5. Se o usuário não quiser legenda:
   `python exportar.py VIDEO --cortes edit/cortes.json --formato original --saida edit/final.mp4`
   Se quiser legenda (padrão do `/limpar` é sem): acrescente
   `--legendas --transcricao edit/transcricao.json`.
6. Informe o resultado: `edit/final.mp4` e a nova duração. Se o usuário
   quiser mexer no Premiere, ofereça o fluxo Premiere (Fluxo 4). Se quiser
   uma narração com voz artificial, ofereça o Fluxo 5 (Narração).

## Fluxo 3 — Reels (`/reels`)

Quando o usuário quer um vídeo vertical (Reels, TikTok, Shorts) com os
cortes e a legenda animada em destaque.

1. Faça a Preparação (transcrição).
2. Por padrão, corte as pausas: `--audio VIDEO --silencios 0.7`. Se o
   usuário pedir para manter as pausas, não use `--silencios`. Some os
   pedidos extras dele com `--remover` ou `--remover-fala`, como no Limpar.
3. Rode o `cortes.py`, mostre o resumo e espere a confirmação.
4. Exporte em 9:16 com legenda em destaque:
   `python exportar.py VIDEO --cortes edit/cortes.json --formato vertical --legendas --transcricao edit/transcricao.json --estilo impacto --saida edit/final.mp4`
   Se o usuário pediu legenda mais discreta, use `--estilo padrao`.
5. Informe o resultado: `edit/final.mp4` (1080x1920) e `edit/legendas.srt`.
6. Diga que as animações (títulos, cartões, palavras-chave animadas) ficam
   para a próxima fase, ainda não instalada nesta versão. Se o usuário quiser
   mexer no Premiere, ofereça o fluxo Premiere (Fluxo 4). Se quiser uma
   narração com voz artificial, ofereça o Fluxo 5 (Narração). Se quiser o
   clima de documentário (visual de filme, colagem de papel animada e legenda
   Inter Bold), ofereça o Fluxo 6 (Documentário). Se quiser música de fundo,
   ofereça o Fluxo 7 (Música de fundo).

## Fluxo 4 — Premiere (`/premiere`)

Quando o usuário quer abrir o material no Adobe Premiere Pro, ou dar uma pasta
e levar todos os arquivos dela para o Premiere.

1. Diga em uma frase: o arquivo gerado é um XML que o Premiere importa em
   Arquivo > Importar (File > Import) e vira uma sequência editável. Não é um
   `.prproj`.
2. Descubra a entrada:
   - Se o usuário deu uma pasta (ex.: `C:\Videos\MeusClipes` ou `~/clipes`),
     use esse caminho como está.
   - Se não deu, use a pasta atual (a mesma do projeto em `bruto/`).
3. Rode:
   - Pasta (todos os vídeos, áudios e imagens dela e das subpastas, menos
     `edit/`):
     `python ~/.minha-maquina/scripts/premiere.py "PASTA"`
     O XML fica em `PASTA/edit/premiere.xml`. Para outro lugar, acrescente
     `--saida CAMINHO`.
   - Um vídeo com os cortes já feitos e as legendas como marcadores:
     `python ~/.minha-maquina/scripts/premiere.py VIDEO --cortes edit/cortes.json --transcricao edit/transcricao.json --saida edit/premiere.xml`
   - Se a pasta tiver áudios separados dos vídeos (wav, mp3, etc.), o script
     sincroniza cada um pelo som e põe nas faixas A3, A4... (o som da câmera
     fica em A1/A2). Só use `--sem-sincronizar` se o usuário pedir para não
     sincronizar.
4. Mostre o que entrou: quantos arquivos (ou trechos), a duração e onde o XML
   ficou. Se aparecerem linhas `Sincronizado: ARQUIVO -> faixa A3, entra em
   ...`, conte em uma frase onde cada áudio externo ficou e lembre que o som
   da câmera continua em A1/A2. Se aparecer `AVISO` de áudio não sincronizado,
   avise que o arquivo ficou no início das faixas extras para ajuste na mão.
5. Ensine o caminho no Premiere: Arquivo > Importar, escolher o XML. Avise
   para não mover os arquivos originais; se o Premiere pedir para localizar a
   mídia, aponte para a pasta original.
6. Se der erro de pasta sem arquivos, confira o caminho; o próprio script
   lista as extensões aceitas.

## Fluxo 5 — Narração (`/narrar`)

Quando o usuário quer uma narração com voz artificial, ou uma voz lendo um
texto por cima do vídeo. O `narrar.py` usa a biblioteca edge-tts, que precisa
de internet e manda o texto para o serviço online de leitura da Microsoft.
Avise isso se o texto for confidencial.

1. Confira o edge-tts: `python -c "import edge_tts; print('ok')"`. Se faltar:
   `python -m pip install edge-tts`.
2. Pegue o texto da narração:
   - Se o usuário passou o texto na conversa, salve em `edit/roteiro.txt` (UTF-8)
     e use `--texto-arquivo edit/roteiro.txt`.
   - Se ele já tem um roteiro na pasta, use o caminho dele com `--texto-arquivo`.
   - Se não estiver claro o que a voz deve falar, pergunte. Não invente conteúdo.
3. Gere o áudio (voz padrão: feminina, `pt-BR-FranciscaNeural`):
   `python ~/.minha-maquina/scripts/narrar.py --texto-arquivo edit/roteiro.txt`
   O áudio fica em `edit/narracao.mp3`. Voz masculina:
   `--voz pt-BR-AntonioNeural`. Para ver as vozes: `--listar-vozes` (ou
   `--idioma todos`). Ajustes: `--velocidade 10` (mais rápido),
   `--velocidade -15` (mais devagar), `--tom -10` (mais grave),
   `--volume-voz 20` (mais alto).
4. Se o usuário quer a narração no vídeo, use o que ele pediu (ou o padrão):
   - `--modo misturar` (padrão): narração por cima do som original, que abaixa
     `--volume-original -12` dB. `--modo substituir`: tira o som original e
     fica só a narração.
   - `--inicio SEG`: segundo do vídeo em que a narração começa (padrão 0).
   - Use o `edit/final.mp4` já cortado, se existir; senão, o vídeo em `bruto/`.
   - A saída não pode ser o mesmo arquivo do vídeo; use o padrão
     `edit/final_narrado.mp4`.
   Rode:
   `python ~/.minha-maquina/scripts/narrar.py --texto-arquivo edit/roteiro.txt --video edit/final.mp4 --modo misturar --inicio 0 --saida edit/final_narrado.mp4`
5. Informe: onde ficou `edit/narracao.mp3` (e `edit/final_narrado.mp4`, se
   gerou), a voz usada, a duração da narração e a do vídeo. Se aparecer
   `AVISO` de narração maior que o vídeo, avise que o fim foi cortado.
6. Se der erro do edge-tts, confira a internet e o nome da voz; tente de novo
   ou escolha outra voz.

## Fluxo 6 — Documentário com colagem (`/documentario`)

Quando o usuário quer o vídeo com cara de documentário: visual de filme (cor
desbotada, vinheta, grão, barras) e colagem de papel rasgado animada, com
legenda em Inter Bold, branca com borda preta.

1. Faça a Preparação (transcrição).
2. Corte as pausas por padrão (`--audio VIDEO --silencios 0.6`), some os
   pedidos extras do usuário (`--remover`, `--remover-fala`) e mostre o resumo.
   Espere a confirmação ("pode exportar") antes de exportar.
3. Escolha o título da abertura: use o que o usuário deu; se não deu, pergunte
   ou use um título curto do tema do vídeo. Se o usuário citou capítulos
   (ex.: "PARTE 1 aos 45 s"), vire `--capitulo "PARTE 1@45"`.
4. Exporte:
   `python exportar.py VIDEO --cortes edit/cortes.json --formato original --legendas --transcricao edit/transcricao.json --estilo documentario --visual documentario --titulo "TITULO" --intro 3 --saida edit/final.mp4`
   - Para vertical (Reels/TikTok), troque `--formato original` por
     `--formato vertical` (as barras não aparecem no vertical).
   - Capítulos: acrescente `--capitulo "TEXTO@SEG"` (pode repetir).
   - Sem abertura: `--intro 0`. Sem barras: `--sem-barras`.
   - Se o usuário só quer a legenda branca com borda preta em Inter Bold, sem
     o visual de filme, use só `--estilo documentario` (sem `--visual`).
   - Se ele também quiser música de fundo, acrescente `--musica NOME` (veja o
     Fluxo 7; `epica` combina com documentário).
5. Informe: `edit/final.mp4`, a duração, o título e os capítulos usados.
6. Se aparecer `AVISO: fonte Inter não encontrada`, a legenda saiu em Arial:
   rode o instalador de novo para copiar `fonts/Inter-Bold.ttf`.

## Fluxo 7 — Música de fundo (`/musica`)

Quando o usuário quer uma música por baixo do vídeo. A biblioteca tem músicas
CC0 (domínio público; pode usar sem dar crédito) e fica em
`~/.minha-maquina/musicas`. Se o usuário tiver a própria música, use o caminho
do arquivo dele; não baixe música com direitos autorais.

1. Veja a biblioteca:
   `python ~/.minha-maquina/scripts/musica.py --listar`
   (mostra o que já está baixado e o que falta). Se faltar alguma, rode
   `python ~/.minha-maquina/scripts/musica.py --baixar` (precisa de internet).
2. Escolha pela vibe que o usuário pediu (`--humor` filtra: alegre, calma,
   documentario, emocional, tensao). Se ele não disse, pergunte ou use `calma`
   para fala/narração e `epica` para documentário. Diga o nome, o título, o
   autor e que é CC0 (grátis, sem crédito obrigatório).
3. O jeito preferido é colocar na exportação: acrescente `--musica NOME` ao
   `exportar.py` (opcional: `--volume-musica -18` em dB, padrão -18;
   `--musica-fade 1.5` para a entrada e saída suaves). Ex.:
   `python exportar.py VIDEO --cortes edit/cortes.json --formato original --legendas --transcricao edit/transcricao.json --musica calma --saida edit/final.mp4`
   Funciona junto com cortes, formatos, legendas e o visual documentário.
4. Se o vídeo já está pronto (`edit/final.mp4`), use:
   `python ~/.minha-maquina/scripts/musica.py --video edit/final.mp4 --musica NOME --saida edit/final_com_musica.mp4`
   O vídeo não é recodificado; só o áudio é refeito.
5. A música entra por baixo do som original (o som original fica no volume
   normal), repete sozinha se for mais curta que o vídeo e para no fim do
   vídeo. Para deixar a música mais alta, use `--volume-musica -12`; mais
   baixa, `--volume-musica -24`. Se o vídeo não tem som, fica só a música,
   no volume cheio (0 dB).
6. Informe: o vídeo gerado, o nome e o autor da música, o volume e a duração.
7. Se aparecer `ERRO: música não encontrada`, confira o nome com `--listar`
   ou passe o caminho de um arquivo de áudio.

## Coisas que o `exportar.py` já faz sozinho

- Se o vídeo tem rotação de celular, ele usa a orientação certa.
- Em 9:16 e 1:1, ele encaixa o vídeo inteiro sem distorcer (sobra preto
  nas laterais ou em cima e embaixo).
- Ao cortar, ele ajusta o tempo das legendas para o vídeo novo.
- O vídeo final costuma ficar em `edit/final.mp4`.

## Mensagens de erro comuns

- `ffmpeg: command not found`: instale o FFmpeg e reabra o terminal.
- `falta instalar o faster-whisper`: `python -m pip install faster-whisper`.
- `A frase '...' não apareceu na transcrição`: o texto não é igual ao
  falado. Confira na transcrição e tente de novo com as palavras exatas.
- `Os cortes removem o vídeo inteiro`: os intervalos cobrem tudo. Revise.
- Vídeo sem fala: as legendas ficam vazias; exporte sem `--legendas`.
