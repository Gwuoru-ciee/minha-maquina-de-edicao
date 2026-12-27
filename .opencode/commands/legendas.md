---
description: Transcreve o vídeo e coloca legenda (.srt e legenda dentro do vídeo)
---
Use a skill `maquina-de-edicao` (fluxo "Legendas").

Pedido do usuário: $ARGUMENTS

Faça a Preparação da skill, rode o fluxo de Legendas e informe os arquivos
gerados em `edit/`. Se o usuário não disse o estilo da legenda, use `padrao`.
Não exporte cortes aqui; se existir `edit/cortes.json` e o usuário pedir
para usar os cortes, use a opção indicada na skill.
