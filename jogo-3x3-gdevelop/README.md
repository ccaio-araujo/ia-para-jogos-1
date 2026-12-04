# Jogo em malha 3x3 (GDevelop)

Atividade prática de **representação do mundo** de um jogo simples, feita na engine GDevelop (aula 2.1).

## O que a atividade pedia
Implementar um nível de jogo com 9 áreas organizadas em uma malha, com inimigos (NPCs) e itens coletáveis de saúde e munição:
- A janela de visualização (viewport) é independente da malha.
- Nem todas as áreas ficam ativas: uma área vizinha só é ativada quando o personagem chega perto da borda, com no máximo 4 áreas ativas.
- Só os NPCs das áreas ativas são atualizados: eles vão em direção ao jogador e, enquanto houver sobreposição, causam dano.
- Itens de saúde recuperam a vida do jogador; itens de munição causam dano nos inimigos ao redor.
- Quem fica com saúde não positiva morre. Objetivo do nível: sobreviver por um tempo determinado.

## O que foi implementado
- Mapa de 2880x1620 px dividido em células de 960x540 px (malha 3x3); a câmera segue o jogador e só as 4 áreas visíveis ficam ativas.
- Inimigos que perseguem o jogador (25 de dano por contato) e geração de itens apenas na área visível.
- Corações que recuperam 20 de vida e uma arma que elimina os inimigos próximos.
- Derrota com vida 0 e vitória ao sobreviver 60 segundos.

## Conteúdo
- [`relatorio.pdf`](relatorio.pdf) — relatório com os eventos do GDevelop e a explicação da solução

## Jogo
Download no Google Drive: https://drive.google.com/file/d/18P6JbviMiWq7MFO6nPIh6QrNScy1z0sG/view?usp=drive_link
