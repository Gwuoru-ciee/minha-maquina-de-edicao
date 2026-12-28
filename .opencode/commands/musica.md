---
description: Lista a biblioteca de músicas, baixa as que faltam e coloca uma música de fundo no vídeo
---
Use a skill `maquina-de-edicao` (fluxo "Música de fundo").

Pedido do usuário: $ARGUMENTS

Siga o fluxo "Música de fundo" da skill. Mostre as músicas da biblioteca
(`python ~/.minha-maquina/scripts/musica.py --listar`) e escolha pela vibe que
o usuário pediu. A música entra na exportação (`exportar.py ... --musica NOME`)
ou, se o vídeo já estiver pronto, em `edit/final.mp4` com
`musica.py --video edit/final.mp4 --musica NOME --saida edit/final_com_musica.mp4`.
No fim, informe o nome da música, o volume e onde ficou o vídeo.
