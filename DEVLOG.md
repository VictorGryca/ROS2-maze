# Devlog — Navegação e Mapeamento no Labirinto (Culling Games)

Registro cronológico das decisões e etapas de implementação da atividade.

---

## Etapa 0 — Setup do Repositório Base e Pacote ROS 2
- Clonado o repositório base `rmnicola/culling_games` contendo os pacotes `cg` (simulador Pygame), `cg_interfaces` (mensagens e serviços) e `cg_teleop` (controle manual).
- Validada a comunicação ROS 2 com o simulador via `/move_command` e leitura do tópico `/culling_games/robot_sensors`.
- Criado o pacote Python `cg_navegacao` em `src/cg_navegacao` com dependências `rclpy` e `cg_interfaces`.

## Etapa 1 — Visualização de Blocos Visitados no Pygame e Remoção da Tela de Vitória
- **Problema:** o simulador original não mostrava por quais células o robô já havia passado e, ao atingir o alvo (`'t'`), cobria o labirinto com uma imagem de vitória (`maze.win()`), impedindo a visualização do caminho final percorrido.
- **Decisão:**
  - Criado o mini-módulo `src/cg/cg/Utils/Rastro.py` (`RastroVisitados`) para registrar cada célula `(linha, coluna)` percorrida pelo robô, limpá-la no `/reset` e colori-la em verde suave no Pygame (sem sobrescrever o robô azul ou o alvo vermelho).
  - Integrado `RastroVisitados` em `Maze.py` e `Game.py`.
  - Adicionado `threading.Lock` + cópia (`snapshot`) em `RastroVisitados` para evitar `RuntimeError: Set changed size during iteration`, já que o loop do Pygame roda na thread principal enquanto o `rclpy.spin` processa `/move_command` em thread secundária.
  - Adicionada a flag opcional `--no-win-screen` em `cg/main.py` e `show_win_screen` em `Game.py`: sem a flag mantém a tela de vitória original do repositório; com `--no-win-screen` mantém o labirinto e o trajeto colorido visíveis ao concluir o percurso.

## Etapa 2 — Módulos de Posicionamento e Mapeamento (`cg_navegacao`)
- Criado `src/cg_navegacao/cg_navegacao/posicionamento.py` (`OdometriaDiscreta` e `direcao_entre`): define o referencial relativo do robô partindo da pose inicial `(0, 0)` e integra cada passo confirmado pelo `/move_command` apenas nas 4 direções cardeais (`up`, `down`, `left`, `right`).
- Criado `src/cg_navegacao/cg_navegacao/mapeamento.py` (`MapaOcupacao`): implementa uma Grade de Ocupação dinâmica em dicionário `{(linha, coluna): estado}` que projeta as 8 leituras do tópico `/culling_games/robot_sensors` no mapa usando a pose atual e detecta automaticamente a pose final `'t'`, além de suportar carregamento direto via `/get_map` para comparação.
- Optou-se por não imprimir mapa ASCII no terminal, mantendo os logs enxutos com métricas numéricas (`resumo()`) e delegando a visualização para o rastro colorido no Pygame.
- Criado o mini-módulo `src/cg/cg/Utils/Hud.py` (`PainelHud`) embaixo do labirinto no Pygame: exibe em tempo real a odometria relativa, passos dados, contadores do dicionário e um mini-mapa desenhado diretamente a partir do dicionário `celulas` (recebido via tópico ROS 2 `/cg_navegacao/hud` em JSON, com fallback automático para movimentos manuais via teleop).

## Etapa 3 — Planejamento (DFS e BFS Separados), Nó ROS 2 e Validação nos Mapas
- Criado `src/cg_navegacao/cg_navegacao/planejamento.py` separando:
  - `decidir_passo_dfs`: Busca em Profundidade com *backtracking* para exploração física descartando paredes, diagonais, células visitadas e becos sem saída.
  - `calcular_caminho_bfs`: Busca em Largura garantindo o menor caminho em grafo não-ponderado (custo 1 por passo).
- Finalizado o nó `Navegador` em `src/cg_navegacao/cg_navegacao/navegacao.py` com métodos individuais `executar_dfs()` e `executar_bfs()`, além do fluxo combinado `executar_explorar()` (DFS mapeia 100% -> `/reset` limpa rastro de becos -> BFS percorre apenas a rota ótima).
- Implementado sincronismo de percepção (`aguardar_sensor_atualizado`) drenando mensagens antigas do buffer DDS antes de aguardar uma nova leitura do tópico `/culling_games/robot_sensors` (QoS `BEST_EFFORT`) pós-movimento, além de proteção na pilha do DFS caso `/move_command` retorne `success=False`.
- Registrados os executáveis `dfs`, `bfs` e `explorar` em `setup.py` e validados todos os 11 mapas `.csv` via `pytest` (`test_navegacao.py`).

## Etapa 4 — Simulações, Evidências Visuais e Documentação
- Executados os modos `teleop`, `dfs`, `bfs` e `explorar` em diferentes mapas (`1.csv`, `2.csv`, `3.csv`) com a flag `--no-win-screen`, capturando os prints do rastro colorido, do HUD de odometria/mini-mapa e da comparação entre caminhos explorados (DFS) e rotas ótimas (BFS) em `photos/`.
- Criada a documentação técnica em `docs/DOCUMENTACAO.md` (conectando arquitetura ROS 2, posicionamento, mapeamento, planejamento, evidências visuais e referência ao `DEVLOG.md`).
- Atualizado o `README.md` na raiz do repositório com instruções diretas de build/execução e link para `docs/DOCUMENTACAO.md`.
