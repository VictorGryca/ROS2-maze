"""
Nó ROS 2 de Navegação e Mapeamento no Culling Games (cg_navegacao).

Métodos individuais disponíveis na classe Navegador:
  - executar_dfs(): exploração e mapeamento usando /culling_games/robot_sensors + odometria.
  - executar_bfs(): menor caminho em largura (no mapa via /get_map ou no mapa do DFS).
  - executar_explorar(): combina DFS (mapeia 100%) -> /reset -> BFS (rota ótima).

Comandos no terminal:
  ros2 run cg_navegacao dfs
  ros2 run cg_navegacao bfs
  ros2 run cg_navegacao explorar
"""

import json
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String

from cg_interfaces.msg import RobotSensors
from cg_interfaces.srv import GetMap, MoveCmd, Reset

from .posicionamento import OdometriaDiscreta, direcao_entre
from .mapeamento import MapaOcupacao
from .planejamento import calcular_caminho_bfs, decidir_passo_dfs


class Navegador(Node):
    def __init__(self):
        super().__init__('navegador')

        # Clientes de serviço do simulador Culling Games
        self.move_cli = self.create_client(MoveCmd, '/move_command')
        self.map_cli = self.create_client(GetMap, '/get_map')
        self.reset_cli = self.create_client(Reset, '/reset')

        while not self.move_cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Aguardando serviço /move_command...')
        while not self.reset_cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Aguardando serviço /reset...')

        # Subscriber de sensores com qos_profile_sensor_data (BEST_EFFORT igual ao Game.py)
        self.ultimo_sensor: RobotSensors | None = None
        self.contador_leituras = 0
        self.sensor_sub = self.create_subscription(
            RobotSensors,
            '/culling_games/robot_sensors',
            self.callback_sensor,
            qos_profile_sensor_data,
        )

        # Publisher que envia odometria + dicionário do mapa pro painel HUD do Pygame
        self.hud_pub = self.create_publisher(String, '/cg_navegacao/hud', 10)

    def callback_sensor(self, msg: RobotSensors) -> None:
        self.ultimo_sensor = msg
        self.contador_leituras += 1

    def aguardar_sensor_atualizado(self) -> RobotSensors:
        """Drena mensagens antigas do buffer DDS e espera uma leitura nova pós-movimento."""
        while rclpy.ok():
            antes = self.contador_leituras
            rclpy.spin_once(self, timeout_sec=0.0)
            if self.contador_leituras == antes:
                break

        time.sleep(0.02)
        alvo = self.contador_leituras + 1
        while rclpy.ok() and self.contador_leituras < alvo:
            rclpy.spin_once(self, timeout_sec=0.05)
        return self.ultimo_sensor

    def publicar_hud(self, modo: str, odom: OdometriaDiscreta, mapa: MapaOcupacao) -> None:
        """Publica estado atual da odometria e do dicionário celulas no tópico /cg_navegacao/hud."""
        payload = {
            'modo': modo,
            'pose_odom': [odom.pose_atual[0], odom.pose_atual[1]],
            'passos': odom.passos_executados,
            'alvo': [mapa.pose_alvo[0], mapa.pose_alvo[1]] if mapa.pose_alvo is not None else None,
            'celulas': {f'{l},{c}': v for (l, c), v in mapa.celulas.items()},
        }
        msg = String()
        msg.data = json.dumps(payload)
        self.hud_pub.publish(msg)

    def send_move_request(self, direction: str) -> MoveCmd.Response:
        req = MoveCmd.Request()
        req.direction = direction
        future = self.move_cli.call_async(req)
        rclpy.spin_until_future_complete(self, future)
        return future.result()

    def send_reset_request(self, is_random: bool = False) -> Reset.Response:
        req = Reset.Request()
        req.is_random = is_random
        future = self.reset_cli.call_async(req)
        rclpy.spin_until_future_complete(self, future)
        return future.result()

    def obter_mapa_global(self) -> MapaOcupacao:
        while not self.map_cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Aguardando serviço /get_map...')
        future = self.map_cli.call_async(GetMap.Request())
        rclpy.spin_until_future_complete(self, future)
        resp = future.result()
        return MapaOcupacao.a_partir_do_get_map(
            resp.occupancy_grid_flattened,
            resp.occupancy_grid_shape,
        )

    # ------------------------------------------------------------------
    # MÉTODO 1: DFS (Exploração e Mapeamento por Sensores + Odometria)
    # ------------------------------------------------------------------
    def executar_dfs(
        self,
        mapear_tudo: bool = False,
        pausa_s: float = 0.01,
    ) -> tuple[MapaOcupacao, OdometriaDiscreta]:
        """
        Navega/mapeia usando apenas sensores locais e odometria relativa (0, 0).
          - mapear_tudo=False (chamada individual 'dfs'): para assim que alcança o alvo 't'.
          - mapear_tudo=True  (usado no 'explorar'): mapeia 100% do labirinto sem pisar em 't'
            e retorna à origem (0, 0) com o mapa completo no dicionário.
        """
        rotulo = 'DFS (Mapeamento Completo)' if mapear_tudo else 'DFS (Individual)'
        self.get_logger().info(f'=== Iniciando {rotulo} ===')

        odom = OdometriaDiscreta(pose_inicial=(0, 0))
        mapa = MapaOcupacao()
        visitados: set[tuple[int, int]] = set()
        pilha_caminho: list[tuple[int, int]] = [odom.pose_atual]
        recuos_becos = 0

        while rclpy.ok():
            leitura = self.aguardar_sensor_atualizado()
            mapa.atualizar_com_sensores(odom.pose_atual, leitura)
            self.publicar_hud(rotulo, odom, mapa)

            acao, destino = decidir_passo_dfs(
                odom.pose_atual,
                mapa.celulas,
                visitados,
                pilha_caminho,
                parar_ao_ver_alvo=not mapear_tudo,
            )

            if acao == 'concluido':
                break
            if acao == 'voltar':
                recuos_becos += 1

            direcao = direcao_entre(odom.pose_atual, destino)
            pose_anterior = odom.pose_atual
            resp = self.send_move_request(direcao)
            if resp.success:
                odom.atualizar(direcao, True)
            else:
                # Invariante defensiva: se o simulador recusar o passo, desfaz alteração na pilha
                if acao in ('avancar', 'alvo'):
                    pilha_caminho.pop()
                    mapa.celulas[destino] = 'b'
                elif acao == 'voltar':
                    pilha_caminho.append(pose_anterior)
                continue

            self.publicar_hud(rotulo, odom, mapa)

            if acao == 'alvo':
                break
            if pausa_s > 0:
                time.sleep(pausa_s)

        info = mapa.resumo()
        self.get_logger().info(
            f'{rotulo} finalizado! Passos={odom.passos_executados} | '
            f'Recuos em becos={recuos_becos} | '
            f'Dict={info["total_celulas"]} cel (livres={info["livres"]}, paredes={info["paredes"]}) | '
            f'Pose final odom={odom.pose_atual} | Alvo={mapa.pose_alvo}'
        )
        return mapa, odom

    # ------------------------------------------------------------------
    # MÉTODO 2: BFS (Rota Ótima / Menor Caminho)
    # ------------------------------------------------------------------
    def executar_bfs(
        self,
        mapa: MapaOcupacao | None = None,
        pausa_s: float = 0.04,
    ) -> list[str]:
        """
        Calcula e percorre o menor caminho usando Busca em Largura (BFS).
          - Se 'mapa' for None (chamada individual 'bfs'): obtém o mapa global via /get_map.
          - Se 'mapa' for passado (pós-DFS): usa o dicionário construído pelos sensores!
        """
        if mapa is None:
            rotulo = 'BFS (Individual /get_map)'
            self.get_logger().info(f'=== Iniciando {rotulo} ===')
            mapa = self.obter_mapa_global()
            inicio = mapa.pose_inicial
        else:
            rotulo = 'BFS (Rota Otima pos-DFS)'
            self.get_logger().info(f'=== Iniciando {rotulo} ===')
            inicio = (0, 0)

        if mapa.pose_alvo is None:
            self.get_logger().error('Alvo não encontrado no mapa; impossível planejar com BFS.')
            return []

        comandos = calcular_caminho_bfs(mapa.celulas, inicio, mapa.pose_alvo)
        if not comandos:
            self.get_logger().error('BFS não encontrou caminho válido até o alvo!')
            return []

        self.get_logger().info(
            f'{rotulo}: inicio={inicio} -> alvo={mapa.pose_alvo} | '
            f'Menor caminho = {len(comandos)} passos.'
        )

        odom = OdometriaDiscreta(pose_inicial=inicio)
        self.publicar_hud(rotulo, odom, mapa)

        for direcao in comandos:
            resp = self.send_move_request(direcao)
            odom.atualizar(direcao, resp.success)
            self.publicar_hud(rotulo, odom, mapa)
            if pausa_s > 0:
                time.sleep(pausa_s)

        self.get_logger().info(
            f'{rotulo} concluído! Chegou ao alvo em {odom.passos_executados} passos.'
        )
        return comandos

    # ------------------------------------------------------------------
    # MODO COMBINADO: Mapeamento completo (DFS) + Rota ótima (BFS)
    # ------------------------------------------------------------------
    def executar_explorar(self) -> None:
        mapa_construido, odom_dfs = self.executar_dfs(mapear_tudo=True, pausa_s=0.005)
        if mapa_construido.pose_alvo is None:
            self.get_logger().error('Alvo não foi detectado durante a exploração.')
            return

        # Reinicia o tabuleiro (mesmo labirinto) para limpar o rastro dos becos sem saída
        # antes de percorrer apenas o menor caminho ótimo calculado pelo BFS
        self.get_logger().info('Reiniciando tabuleiro para percorrer apenas a rota ótima (BFS)...')
        self.send_reset_request(is_random=False)
        time.sleep(0.3)

        comandos = self.executar_bfs(mapa=mapa_construido, pausa_s=0.04)
        self.get_logger().info(
            f'Resumo final -> Exploração DFS: {odom_dfs.passos_executados} passos | '
            f'Rota ótima BFS: {len(comandos)} passos '
            f'(economia de {odom_dfs.passos_executados - len(comandos)} passos).'
        )


def main_dfs(args=None):
    rclpy.init(args=args)
    node = Navegador()
    try:
        node.executar_dfs(mapear_tudo=False)
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main_bfs(args=None):
    rclpy.init(args=args)
    node = Navegador()
    try:
        node.executar_bfs(mapa=None)
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main_explorar(args=None):
    rclpy.init(args=args)
    node = Navegador()
    try:
        node.executar_explorar()
    finally:
        node.destroy_node()
        rclpy.shutdown()
