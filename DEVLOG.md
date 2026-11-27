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
