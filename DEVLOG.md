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
