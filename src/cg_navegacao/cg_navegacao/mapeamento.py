"""
Módulo de Mapeamento — Grade de Ocupação (Occupancy Grid) Dinâmica.

Funde a pose atual do robô com as 8 leituras do tópico /culling_games/robot_sensors
(referencial local do robô) para construir o mapa em memória sem depender do /get_map.
"""

# Deslocamentos das 8 células adjacentes publicadas em cg_interfaces/msg/RobotSensors
SENSORES_OFFSET: dict[str, tuple[int, int]] = {
    'up': (-1, 0),
    'down': (1, 0),
    'left': (0, -1),
    'right': (0, 1),
    'up_left': (-1, -1),
    'up_right': (-1, 1),
    'down_left': (1, -1),
    'down_right': (1, 1),
}


class MapaOcupacao:
    """
    Representa o mapa descoberto como dicionário esparso {(linha, coluna): estado}:
      - 'f': célula livre (transitável)
      - 'b': parede / obstáculo (bloqueado)
      - 't': alvo final (target)
    Células ausentes do dicionário representam áreas ainda desconhecidas.
    """

    def __init__(self):
        self.celulas: dict[tuple[int, int], str] = {}
        self.pose_inicial: tuple[int, int] = (0, 0)
        self.pose_alvo: tuple[int, int] | None = None

    def atualizar_com_sensores(self, pose_robo: tuple[int, int], msg_sensor) -> None:
        """Projeta as 8 leituras locais do sensor no referencial do mapa usando a pose atual."""
        if self.celulas.get(pose_robo) != 't':
            self.celulas[pose_robo] = 'f'

        linha_robo, col_robo = pose_robo
        for campo, (dl, dc) in SENSORES_OFFSET.items():
            valor = getattr(msg_sensor, campo)
            pos_vizinha = (linha_robo + dl, col_robo + dc)

            if valor == 't':
                self.pose_alvo = pos_vizinha
                self.celulas[pos_vizinha] = 't'
            elif valor in ('f', 'b'):
                self.celulas[pos_vizinha] = valor
            elif valor == 'r':
                self.celulas[pos_vizinha] = 'f'

    @classmethod
    def a_partir_do_get_map(cls, flattened: list[str], shape: list[int]) -> 'MapaOcupacao':
        """Carrega o mapa diretamente da resposta do serviço /get_map (modo mapa global)."""
        _, colunas = int(shape[0]), int(shape[1])
        mapa = cls()
        for idx, valor in enumerate(flattened):
            pos = (idx // colunas, idx % colunas)
            if valor == 'r':
                mapa.pose_inicial = pos
                mapa.celulas[pos] = 'f'
            elif valor == 't':
                mapa.pose_alvo = pos
                mapa.celulas[pos] = 't'
            else:
                mapa.celulas[pos] = valor
        return mapa

    def resumo(self) -> dict[str, int | bool]:
        """Retorna métricas simples do mapa construído para exibir nos logs."""
        livres = sum(1 for v in self.celulas.values() if v == 'f')
        paredes = sum(1 for v in self.celulas.values() if v == 'b')
        return {
            'total_celulas': len(self.celulas),
            'livres': livres,
            'paredes': paredes,
            'alvo_encontrado': self.pose_alvo is not None,
        }
