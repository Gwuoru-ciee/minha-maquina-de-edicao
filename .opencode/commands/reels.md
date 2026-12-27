---
description: Cria um vídeo vertical 9:16 com cortes e legenda em destaque (Reels, TikTok, Shorts)
---
Use a skill `maquina-de-edicao` (fluxo "Reels").

Pedido do usuário: $ARGUMENTS

Faça a Preparação da skill. Corte as pausas por padrão (`--silencios 0.7`),
some os pedidos extras do usuário, mostre o resumo dos cortes e espere a
confirmação antes de rodar o `exportar.py` com `--formato vertical --legendas
--estilo impacto`. No fim, informe `edit/final.mp4` e a duração.
