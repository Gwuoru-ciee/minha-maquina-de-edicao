---
description: Corta pausas e monta o vídeo com estilo documentário (colagem de papel animada, visual de filme e legenda Inter Bold branca com borda preta)
---
Use a skill `maquina-de-edicao` (fluxo "Documentário").

Pedido do usuário: $ARGUMENTS

Siga o fluxo "Documentário" da skill. Corte as pausas por padrão, monte a
colagem de abertura com o título (pergunte se não estiver claro) e os
capítulos que o usuário pedir (`--capitulo "TEXTO@SEG"`). Use
`--estilo documentario --visual documentario` e exporte `edit/final.mp4`. Se o
usuário pedir vertical (Reels/TikTok), use `--formato vertical`. No fim,
informe o arquivo, a duração, o título e os capítulos.
