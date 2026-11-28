# Navegação e Mapeamento de Labirinto em ROS 2 (Culling Games)

Implementação de um nó autônomo em **ROS 2 (Jazzy)** sobre o simulador base `culling_games` para **posicionamento por odometria discreta**, **mapeamento por sensores** e **planejamento em grafo** usando **DFS** e **BFS** (individuais e combinados), além de visualização do rastro visitado e painel HUD de odometria + mini-mapa no Pygame.

> 📄 **Documentação técnica completa (arquitetura, algoritmos, decisões e prints):** acesse [docs/DOCUMENTACAO.md](docs/DOCUMENTACAO.md).

---

## Estrutura do Workspace

| Pacote / Pasta | Responsabilidade |
|---|---|
| `src/cg_interfaces` | Mensagens (`RobotSensors.msg`) e serviços (`MoveCmd.srv`, `GetMap.srv`, `Reset.srv`). |
| `src/cg` | Simulador Pygame do labirinto + mini-módulos adicionados de rastro colorido (`Utils/Rastro.py`), HUD de odometria/mini-mapa (`Utils/Hud.py`) e flag `--no-win-screen`. |
| `src/cg_teleop` | Teleoperação manual via teclado (`w/a/s/d`, `r`, `n`). |
| `src/cg_navegacao` | **Pacote desenvolvido:** `posicionamento.py`, `mapeamento.py`, `planejamento.py`, `navegacao.py` e testes automatizados (`test/test_navegacao.py`). |
| `docs/` | Documentação da solução ([docs/DOCUMENTACAO.md](docs/DOCUMENTACAO.md)). |
| `photos/` | Evidências visuais das execuções no Pygame. |
| `DEVLOG.md` | Histórico cronológico das etapas de desenvolvimento. |

---

## Como Compilar e Executar

### 1. Compilar o Workspace
```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

### 2. Terminal 1 — Subir o Simulador
```bash
source /opt/ros/jazzy/setup.bash && source install/setup.bash

# Com tela de vitória original:
ros2 run cg maze -- --map 1.csv

# Sem tela de vitória (mantém o labirinto e o rastro verde visíveis no final):
ros2 run cg maze -- --map 1.csv --no-win-screen

# Ou gerando um labirinto aleatório inédito:
ros2 run cg maze -- --generate --no-win-screen
```

### 3. Terminal 2 — Executar a Navegação Autônoma (`cg_navegacao`)
```bash
source /opt/ros/jazzy/setup.bash && source install/setup.bash

# 1) Apenas DFS (exploração por sensores + odometria até encontrar o alvo):
ros2 run cg_navegacao dfs

# 2) Apenas BFS (menor caminho ótimo usando /get_map):
ros2 run cg_navegacao bfs

# 3) Fluxo completo (DFS mapeia 100% -> /reset -> BFS percorre apenas a rota ótima):
ros2 run cg_navegacao explorar
```

Para reiniciar o mesmo tabuleiro entre testes:
```bash
ros2 service call /reset cg_interfaces/srv/Reset "{is_random: false}"
```

### 4. Rodar os Testes Automatizados (11 mapas `.csv`)
```bash
source /opt/ros/jazzy/setup.bash && source install/setup.bash
python3 -m pytest src/cg_navegacao/test/test_navegacao.py -v
```

---

Para entender em detalhes a arquitetura ROS 2, as decisões de posicionamento, mapeamento, planejamento, descarte de caminhos e ver os prints das execuções, consulte [docs/DOCUMENTACAO.md](docs/DOCUMENTACAO.md).
