---
description: Gera um XML para abrir no Adobe Premiere com todos os vídeos de uma pasta (sincronizando áudios separados) ou um vídeo já cortado
---
Use a skill `maquina-de-edicao` (fluxo "Premiere").

Pedido do usuário: $ARGUMENTS

Siga o fluxo "Premiere" da skill. Se o usuário deu uma pasta, rode o `premiere.py`
com essa pasta como entrada. Se ele não deu pasta, use a pasta atual. O arquivo
gerado é um XML que o Premiere importa em Arquivo > Importar (File > Import);
não é um arquivo .prproj. No fim, informe onde o XML ficou, quantos arquivos
entraram e a duração da sequência.
