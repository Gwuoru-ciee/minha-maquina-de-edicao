---
description: Cria uma narração com voz artificial (edge-tts) e, se quiser, coloca no vídeo
---
Use a skill `maquina-de-edicao` (fluxo "Narração").

Pedido do usuário: $ARGUMENTS

Siga o fluxo "Narração" da skill. O texto vem do pedido do usuário ou de um
arquivo de roteiro; se ele deu o texto na conversa, salve em `edit/roteiro.txt`.
Se ele pediu para colocar a narração no vídeo, use `--video` com o vídeo (o
`edit/final.mp4` já cortado, se existir) e respeite o modo que ele pediu
(misturar ou substituir). No fim, informe onde ficou `edit/narracao.mp3` (e
`edit/final_narrado.mp4`), a voz usada e as durações.
