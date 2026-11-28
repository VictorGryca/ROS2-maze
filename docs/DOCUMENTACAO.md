# Documentação Técnica — Navegação e Mapeamento no Labirinto

Este documento resume a arquitetura em ROS 2, as decisões de posicionamento, mapeamento e planejamento adotadas no pacote `cg_navegacao` e as evidências visuais obtidas nas simulações.

> 🗂️ **Ordem cronológica do que foi construído e bugs resolvidos:** consulte o [DEVLOG.md](../DEVLOG.md).

---

## 1. Arquitetura ROS 2

- **Tópico `/culling_games/robot_sensors` (`RobotSensors`):** publicado continuamente pelo simulador com `qos_profile_sensor_data` (**Best Effort**). O nó `navegador` assina com o mesmo perfil QoS para evitar incompatibilidade de comunicação no DDS.
- **Serviços `/move_command`, `/get_map` e `/reset`:** comunicação síncrona *Request/Response* usada para movimentar 1 célula por vez, consultar o mapa global (no modo `bfs` individual) e reiniciar o tabuleiro.
- **Tópico `/cg_navegacao/hud` (`std_msgs/msg/String`):** envia em JSON a odometria relativa e o dicionário do mapa descoberto para o painel HUD renderizado abaixo do labirinto no Pygame.

---

## 2. Posicionamento, Referencial e Odometria (`posicionamento.py`)

- **Modo sem mapa prévio (`dfs` e `explorar`):** o robô não conhece sua coordenada global no tabuleiro, então define sua **pose inicial como `(0, 0)`** no referencial relativo (`OdometriaDiscreta`). A cada comando confirmado (`response.success == True`), soma o deslocamento ortogonal correspondente (`up: (-1,0)`, `down: (+1,0)`, `left: (0,-1)`, `right: (0,+1)`).
- **Pose final:** descoberta quando o sensor identifica `'t'` em uma célula adjacente, somando o offset do sensor à pose atual do robô.
- **Modo com mapa prévio (`bfs` individual):** localiza `'r'` (pose inicial) e `'t'` (pose final) diretamente na grade retornada por `/get_map`.

---

## 3. Mapeamento e Visualização no Pygame (`mapeamento.py`, `Rastro.py`, `Hud.py`)

- **Grade de Ocupação dinâmica (`MapaOcupacao`):** armazenada como dicionário esparso `{(linha, coluna): estado}` (`'f'` livre, `'b'` parede, `'t'` alvo; chaves ausentes = desconhecido). O dicionário permite crescer em qualquer direção (inclusive coordenadas negativas em relação à origem `(0, 0)`).
- **Sincronismo sensor-movimento:** após cada `/move_command`, `aguardar_sensor_atualizado()` drena mensagens antigas do buffer DDS antes de ler uma publicação nova, impedindo que paredes da célula anterior corrompam a nova posição no mapa.
- **Visualização no Pygame:**
  - `RastroVisitados` colore em verde suave todas as células percorridas pelo robô (com `threading.Lock` para sincronizar a thread do Pygame com a thread do `rclpy.spin`).
  - `PainelHud` exibe abaixo do labirinto a odometria relativa, passos dados, contadores do dicionário e um mini-mapa desenhado diretamente a partir do dicionário `celulas`.
  - A flag `--no-win-screen` permite desligar a imagem de vitória original para manter o trajeto final visível.

### Evidências — Rastro e HUD de Odometria/Mini-mapa

| Rastro colorido no Pygame | HUD durante teleop (meio do caminho) | HUD ao atingir o alvo |
|---|---|---|
| ![Rastro colorido](../photos/rastro.png) | ![HUD meio do caminho](../photos/teleop+odom_meio_caminho.png) | ![HUD final](../photos/teleop+odom_final.png) |

---

## 4. Planejamento e Descarte de Caminhos (`planejamento.py`)

O mapa é modelado como um **grafo não-ponderado** onde células transitáveis são vértices e transições ortogonais (`up`, `down`, `left`, `right`) são arestas de custo `1`.

### Métodos Individuais e Combinado
1. **`executar_dfs()` (`ros2 run cg_navegacao dfs`):** Busca em Profundidade com *backtracking* usando sensores + odometria. Ideal para exploração física em ambiente desconhecido, pois segue um corredor contínuo e recua passo a passo quando fecha.
2. **`executar_bfs()` (`ros2 run cg_navegacao bfs`):** Busca em Largura usando fila (`deque`). Como todas as arestas custam `1`, garante matematicamente o **menor caminho** entre início e alvo.
3. **`executar_explorar()` (`ros2 run cg_navegacao explorar`):** o DFS contorna `'t'` (apenas registrando sua coordenada para não encerrar o jogo antes da hora), mapeia **100% do labirinto** voltando à origem `(0, 0)`, reinicia o tabuleiro (`/reset`) para limpar o rastro dos becos e executa o **BFS** sobre o dicionário construído, percorrendo apenas a rota ótima.

### Critérios de Descarte de Caminhos
- **Obstáculos (`'b'`) e desconhecido:** células bloqueadas ou ainda não observadas não geram arestas.
- **Restrição cinemática (diagonais):** embora `RobotSensors` informe as 8 células adjacentes, diagonais são descartadas pois `/move_command` aceita apenas movimentos cardeais.
- **Células já visitadas:** descartadas para impedir loops/ciclos infinitos.
- **Becos sem saída (*dead-ends*):** no DFS, quando não há vizinhos inéditos, o ramo é desempilhado via *backtracking*; no BFS, todos os desvios e becos são podados na reconstrução do caminho mínimo.

---

## 5. Resultados e Evidências Visuais (DFS vs. BFS)

Nos testes automatizados (`test_navegacao.py`), os 3 fluxos passaram em **100% dos 11 mapas `.csv`** do repositório, com o BFS pós-mapeamento atingindo sempre o mesmo comprimento ótimo do BFS sobre `/get_map`. No mapa `1.csv` (`29×29`), por exemplo:
- **DFS individual:** 138 passos (18 recuos em becos), 299 células mapeadas.
- **Exploração completa (`explorar`):** 841/841 células mapeadas (100%) em 780 passos → rota ótima BFS em **102 passos** (economia de 678 passos).
- **BFS individual (`/get_map`):** **102 passos**.

### Mapa 1 — DFS individual vs. BFS individual
| DFS (`ros2 run cg_navegacao dfs`, `mapear_tudo=False`) | BFS (`ros2 run cg_navegacao bfs`) |
|---|---|
| ![DFS Mapa 1](../photos/DFS_individual.png) | ![BFS Mapa 1](../photos/BFS_individual.png) |

> *Nota:* na execução individual do DFS (`mapear_tudo=False`), o robô encerra a busca assim que alcança o alvo `'t'` (mapeamento parcial do labirinto). Para mapear 100% do grid antes de navegar pela rota ótima, o modo `explorar` chama o mesmo método com `mapear_tudo=True`.

### Mapa 2 e Mapa 3 — Comparação Visual
| Mapa 2 — DFS (`mapear_tudo=False`) | Mapa 2 — BFS | Mapa 3 — BFS |
|---|---|---|
| ![DFS Mapa 2](../photos/mapa2_DFS.png) | ![BFS Mapa 2](../photos/mapa2_BFS.png) | ![BFS Mapa 3](../photos/mapa3_BFS.png) |

---

Para acompanhar o passo a passo exato de cada etapa e as decisões técnicas tomadas durante o desenvolvimento, acesse o [DEVLOG.md](../DEVLOG.md).
