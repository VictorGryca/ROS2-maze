"""
Módulo de Planejamento em Grafo — DFS (Exploração) e BFS (Menor Caminho).

Cada célula livre ('f') ou alvo ('t') é um vértice, e as 4 direções cardeais
são arestas de custo uniforme 1.
Critérios de descarte de caminhos:
  1. Paredes ('b') e células desconhecidas não geram arestas.
  2. Diagonais são descartadas (restrição cinemática do /move_command).
  3. Células já visitadas são descartadas (evita ciclos infinitos).
  4. Becos sem saída são descartados via backtracking (DFS) e podados na rota final (BFS).
"""

from collections import deque
from .posicionamento import DIRECOES_CARDEAIS, direcao_entre


def vizinhos_transitaveis(
    celulas: dict[tuple[int, int], str],
    pos: tuple[int, int],
    permitir_alvo: bool = True,
) -> list[tuple[int, int]]:
    """Retorna os vizinhos cardeais livres ('f' e opcionalmente 't')."""
    aceitos = ('f', 't') if permitir_alvo else ('f',)
    vizinhos = []
    for dl, dc in DIRECOES_CARDEAIS.values():
        candidato = (pos[0] + dl, pos[1] + dc)
        if celulas.get(candidato) in aceitos:
            vizinhos.append(candidato)
    return vizinhos


def decidir_passo_dfs(
    pose_atual: tuple[int, int],
    celulas: dict[tuple[int, int], str],
    visitados: set[tuple[int, int]],
    pilha_caminho: list[tuple[int, int]],
    parar_ao_ver_alvo: bool = False,
) -> tuple[str, tuple[int, int] | None]:
    """
    Executa um passo de Busca em Profundidade (DFS) com backtracking:
      - Se parar_ao_ver_alvo=True e o alvo 't' está adjacente, entra direto em 't'.
      - Se existe vizinho 'f' inédito, empilha e avança ('avancar').
      - Se todos os vizinhos são paredes ou visitados (beco sem saída), desempilha
        e recua um passo ('voltar').
      - Quando a pilha esvazia, o labirinto alcançável foi mapeado ('concluido').
    """
    visitados.add(pose_atual)

    if parar_ao_ver_alvo:
        for dl, dc in DIRECOES_CARDEAIS.values():
            viz = (pose_atual[0] + dl, pose_atual[1] + dc)
            if celulas.get(viz) == 't':
                pilha_caminho.append(viz)
                return ('alvo', viz)

    for viz in vizinhos_transitaveis(celulas, pose_atual, permitir_alvo=False):
        if viz not in visitados:
            pilha_caminho.append(viz)
            return ('avancar', viz)

    # Beco sem saída: descarta célula atual do caminho ativo e faz backtracking
    if len(pilha_caminho) > 1:
        pilha_caminho.pop()
        return ('voltar', pilha_caminho[-1])

    return ('concluido', None)


def calcular_caminho_bfs(
    celulas: dict[tuple[int, int], str],
    inicio: tuple[int, int],
    alvo: tuple[int, int],
) -> list[str]:
    """
    Busca em Largura (BFS) no grafo do mapa.
    Como cada passo tem peso 1, garante o menor caminho entre 'inicio' e 'alvo'.
    Retorna a lista de comandos ['down', 'right', ...].
    """
    fila = deque([inicio])
    veio_de: dict[tuple[int, int], tuple[int, int] | None] = {inicio: None}

    while fila:
        atual = fila.popleft()
        if atual == alvo:
            break

        for viz in vizinhos_transitaveis(celulas, atual, permitir_alvo=True):
            if viz not in veio_de:
                veio_de[viz] = atual
                fila.append(viz)

    if alvo not in veio_de:
        return []

    caminho_posicoes = []
    cursor: tuple[int, int] | None = alvo
    while cursor is not None:
        caminho_posicoes.append(cursor)
        cursor = veio_de[cursor]
    caminho_posicoes.reverse()

    return [
        direcao_entre(caminho_posicoes[i], caminho_posicoes[i + 1])
        for i in range(len(caminho_posicoes) - 1)
    ]
