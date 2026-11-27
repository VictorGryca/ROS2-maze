"""Valida DFS individual, DFS completo (mapeamento) e BFS ótimo nos 11 mapas CSV."""

import csv
from pathlib import Path

from cg_navegacao.posicionamento import DIRECOES_CARDEAIS, OdometriaDiscreta, direcao_entre
from cg_navegacao.mapeamento import MapaOcupacao, SENSORES_OFFSET
from cg_navegacao.planejamento import calcular_caminho_bfs, decidir_passo_dfs


class SensorSimulado:
    def __init__(self, grid: list[list[str]], pos: tuple[int, int]):
        l, c = pos
        for campo, (dl, dc) in SENSORES_OFFSET.items():
            val = grid[l + dl][c + dc]
            setattr(self, campo, 'f' if val == 'r' else val)


def ler_csv(caminho: Path):
    with open(caminho, newline='') as f:
        grid = list(csv.reader(f))
    inicio = alvo = (0, 0)
    for l, linha in enumerate(grid):
        for c, cel in enumerate(linha):
            if cel == 'r':
                inicio = (l, c)
            elif cel == 't':
                alvo = (l, c)
    return grid, inicio, alvo


def simular_dfs(grid, inicio_real, mapear_tudo: bool):
    odom = OdometriaDiscreta((0, 0))
    mapa = MapaOcupacao()
    visitados = set()
    pilha = [odom.pose_atual]
    pos_real = inicio_real

    while True:
        mapa.atualizar_com_sensores(odom.pose_atual, SensorSimulado(grid, pos_real))
        acao, destino = decidir_passo_dfs(
            odom.pose_atual, mapa.celulas, visitados, pilha, parar_ao_ver_alvo=not mapear_tudo
        )
        if acao == 'concluido':
            break
        direcao = direcao_entre(odom.pose_atual, destino)
        dl, dc = DIRECOES_CARDEAIS[direcao]
        nova_real = (pos_real[0] + dl, pos_real[1] + dc)
        assert grid[nova_real[0]][nova_real[1]] != 'b', 'Colidiu com parede!'
        pos_real = nova_real
        odom.atualizar(direcao, True)
        if acao == 'alvo':
            break
    return mapa, odom, pos_real


def test_dfs_e_bfs_em_todos_os_mapas():
    mapas_dir = Path(__file__).resolve().parents[2] / 'cg' / 'maps'
    arquivos = sorted(mapas_dir.glob('*.csv'))
    assert len(arquivos) == 11

    for arq in arquivos:
        grid, inicio_real, alvo_real = ler_csv(arq)
        flattened = [cel for linha in grid for cel in linha]

        # 1) BFS individual sobre /get_map
        mapa_global = MapaOcupacao.a_partir_do_get_map(flattened, [len(grid), len(grid[0])])
        rota_global = calcular_caminho_bfs(
            mapa_global.celulas, mapa_global.pose_inicial, mapa_global.pose_alvo
        )
        assert len(rota_global) > 0, f'BFS global falhou em {arq.name}'

        # 2) DFS individual (para ao atingir alvo)
        _, _, pos_final_dfs = simular_dfs(grid, inicio_real, mapear_tudo=False)
        assert pos_final_dfs == alvo_real, f'DFS individual nao atingiu alvo em {arq.name}'

        # 3) DFS completo (mapeia tudo e volta a origem) + BFS otimo no mapa construido
        mapa_local, odom_local, pos_retorno = simular_dfs(grid, inicio_real, mapear_tudo=True)
        assert odom_local.pose_atual == (0, 0)
        assert pos_retorno == inicio_real
        assert mapa_local.pose_alvo is not None

        rota_pos_dfs = calcular_caminho_bfs(mapa_local.celulas, (0, 0), mapa_local.pose_alvo)
        assert len(rota_pos_dfs) == len(rota_global), (
            f'Em {arq.name}: BFS pos-DFS ({len(rota_pos_dfs)}) != BFS global ({len(rota_global)})'
        )
