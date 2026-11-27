"""Mini-módulo visual para colorir as células já visitadas pelo robô no Pygame."""

import threading
import pygame

# Verde suave (paleta Catppuccin, combinando com as cores originais do Maze.py)
COR_VISITADO = (166, 227, 161)


class RastroVisitados:
    """Armazena as coordenadas (linha, coluna) percorridas e as pinta no grid."""

    def __init__(self, cor=COR_VISITADO):
        self.cor = cor
        self.visitados: set[tuple[int, int]] = set()
        self._lock = threading.Lock()

    def registrar(self, pos: tuple[int, int]) -> None:
        """Marca uma célula como visitada (thread-safe entre ROS spin e Pygame)."""
        if pos is not None:
            with self._lock:
                self.visitados.add((int(pos[0]), int(pos[1])))

    def limpar(self) -> None:
        """Apaga o rastro (usado ao reiniciar o labirinto)."""
        with self._lock:
            self.visitados.clear()

    def desenhar(self, screen, cell_size: int, occupancy_grid) -> None:
        """Pinta apenas as células livres já visitadas, preservando robô ('r') e alvo ('t')."""
        linhas = len(occupancy_grid)
        colunas = len(occupancy_grid[0]) if linhas > 0 else 0

        with self._lock:
            snapshot = list(self.visitados)

        for linha, coluna in snapshot:
            if 0 <= linha < linhas and 0 <= coluna < colunas:
                if occupancy_grid[linha][coluna] == 'f':
                    pygame.draw.rect(
                        screen,
                        self.cor,
                        pygame.Rect(
                            coluna * cell_size,
                            linha * cell_size,
                            cell_size,
                            cell_size,
                        ),
                    )
