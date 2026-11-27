"""
Módulo de Posicionamento — Pose Relativa e Odometria Discreta.

Quando o robô navega sem /get_map, ele não conhece sua coordenada absoluta
no tabuleiro. Por isso, adota o próprio ponto de partida como origem (0, 0)
no referencial local (odom) e atualiza (linha, coluna) a cada passo confirmado
pelo serviço /move_command.
"""

# As 4 direções aceitas pelo serviço /move_command (movimento estritamente ortogonal)
DIRECOES_CARDEAIS: dict[str, tuple[int, int]] = {
    'up': (-1, 0),
    'down': (1, 0),
    'left': (0, -1),
    'right': (0, 1),
}


def direcao_entre(origem: tuple[int, int], destino: tuple[int, int]) -> str:
    """Converte um passo entre duas células adjacentes na direção ('up', 'down', 'left', 'right')."""
    dl = destino[0] - origem[0]
    dc = destino[1] - origem[1]
    for direcao, (delta_l, delta_c) in DIRECOES_CARDEAIS.items():
        if (dl, dc) == (delta_l, delta_c):
            return direcao
    raise ValueError(f'Células {origem} e {destino} não são vizinhas ortogonais.')


class OdometriaDiscreta:
    """Estima a pose atual (linha, coluna) integrando cada movimento confirmado."""

    def __init__(self, pose_inicial: tuple[int, int] = (0, 0)):
        self.pose_inicial = pose_inicial
        self.pose_atual = pose_inicial
        self.passos_executados = 0

    def atualizar(self, direcao: str, sucesso: bool) -> tuple[int, int]:
        """Soma o deslocamento à pose atual apenas quando o simulador confirma sucesso."""
        if sucesso:
            dl, dc = DIRECOES_CARDEAIS[direcao]
            self.pose_atual = (self.pose_atual[0] + dl, self.pose_atual[1] + dc)
            self.passos_executados += 1
        return self.pose_atual
