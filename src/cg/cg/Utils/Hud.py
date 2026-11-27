"""Mini-módulo de HUD embaixo do labirinto: exibe odometria e mini-mapa do dicionário."""

import json
import threading
import pygame

# Paleta escura combinando com o Maze.py (Catppuccin)
FUNDO_HUD = (24, 24, 37)
BORDA_HUD = (88, 91, 112)
TEXTO_TITULO = (137, 180, 250)
TEXTO_NORMAL = (205, 214, 244)
TEXTO_SUAVE = (166, 173, 200)

FUNDO_MINIMAPA = (17, 17, 27)
COR_PAREDE = (108, 112, 134)
COR_LIVRE = (166, 227, 161)
COR_ALVO = (230, 69, 83)
COR_ROBO = (114, 135, 253)

HUD_HEIGHT = 175


class PainelHud:
    """Mantém o estado thread-safe da odometria e do dicionário do mapa para desenhar no Pygame."""

    def __init__(self):
        self._lock = threading.Lock()
        self.modo = 'Aguardando nó / Teleop'
        self.pose_odom = (0, 0)
        self.passos = 0
        self.alvo = None
        self.celulas: dict[tuple[int, int], str] = {}
        self._usando_topico_externo = False
        self._fonte_titulo = None
        self._fonte_texto = None
        self._fonte_mini = None

    def _garantir_fontes(self):
        if self._fonte_titulo is None:
            pygame.font.init()
            self._fonte_titulo = pygame.font.SysFont('monospace', 16, bold=True)
            self._fonte_texto = pygame.font.SysFont('monospace', 14)
            self._fonte_mini = pygame.font.SysFont('monospace', 11)

    def resetar(self) -> None:
        """Limpa os dados exibidos quando o tabuleiro reinicia."""
        with self._lock:
            self.modo = 'Aguardando nó / Teleop'
            self.pose_odom = (0, 0)
            self.passos = 0
            self.alvo = None
            self.celulas = {}
            self._usando_topico_externo = False

    def atualizar_teleop(self, direcao: str, sucesso: bool, surroundings: dict[str, str]) -> None:
        """Fallback: atualiza odometria/dicionário local mesmo se o usuário mover via teleop."""
        deltas = {'up': (-1, 0), 'down': (1, 0), 'left': (0, -1), 'right': (0, 1)}
        offsets = {
            'up': (-1, 0), 'down': (1, 0), 'left': (0, -1), 'right': (0, 1),
            'up_left': (-1, -1), 'up_right': (-1, 1),
            'down_left': (1, -1), 'down_right': (1, 1),
        }
        with self._lock:
            if self._usando_topico_externo:
                return
            if sucesso and direcao in deltas:
                dl, dc = deltas[direcao]
                self.pose_odom = (self.pose_odom[0] + dl, self.pose_odom[1] + dc)
                self.passos += 1
                self.modo = 'Manual / Teleop'
            l, c = self.pose_odom
            self.celulas[(l, c)] = 'f'
            for nome, (dl, dc) in offsets.items():
                val = surroundings.get(nome)
                if val == 't':
                    self.alvo = (l + dl, c + dc)
                    self.celulas[(l + dl, c + dc)] = 't'
                elif val in ('f', 'b'):
                    self.celulas[(l + dl, c + dc)] = val

    def atualizar_de_json(self, payload_json: str) -> None:
        """Recebe odometria + dicionário real publicados pelo nó cg_navegacao em /cg_navegacao/hud."""
        try:
            dados = json.loads(payload_json)
        except json.JSONDecodeError:
            return

        novas_celulas: dict[tuple[int, int], str] = {}
        for chave, valor in dados.get('celulas', {}).items():
            partes = chave.split(',')
            if len(partes) == 2:
                novas_celulas[(int(partes[0]), int(partes[1]))] = valor

        pose = dados.get('pose_odom', [0, 0])
        alvo = dados.get('alvo')
        with self._lock:
            self._usando_topico_externo = True
            self.modo = str(dados.get('modo', 'cg_navegacao'))
            self.pose_odom = (int(pose[0]), int(pose[1]))
            self.passos = int(dados.get('passos', 0))
            self.alvo = (int(alvo[0]), int(alvo[1])) if alvo is not None else None
            self.celulas = novas_celulas

    def desenhar(self, screen, y_inicio: int, largura: int) -> None:
        """Desenha o painel inferior: odometria à esquerda e mini-mapa do dicionário à direita."""
        self._garantir_fontes()

        with self._lock:
            modo = self.modo
            pose_odom = self.pose_odom
            passos = self.passos
            alvo = self.alvo
            celulas = dict(self.celulas)

        # Fundo e linha divisória do painel
        pygame.draw.rect(screen, FUNDO_HUD, pygame.Rect(0, y_inicio, largura, HUD_HEIGHT))
        pygame.draw.line(screen, BORDA_HUD, (0, y_inicio), (largura, y_inicio), 2)

        # --- Lado esquerdo: Textos de Odometria e Contadores ---
        livres = sum(1 for v in celulas.values() if v == 'f')
        paredes = sum(1 for v in celulas.values() if v == 'b')
        texto_alvo = str(alvo) if alvo is not None else 'nao encontrado'

        linhas_info = [
            (self._fonte_titulo, f'ODOMETRIA & MAPA ({modo})', TEXTO_TITULO),
            (self._fonte_texto, f'Pose Odom (rel): {pose_odom}', TEXTO_NORMAL),
            (self._fonte_texto, f'Passos dados   : {passos}', TEXTO_NORMAL),
            (self._fonte_texto, f'Alvo no dict   : {texto_alvo}', TEXTO_NORMAL),
            (self._fonte_texto, f'Dict mapeado   : {len(celulas)} cel (f:{livres} | b:{paredes})', TEXTO_SUAVE),
            (self._fonte_mini, 'Mini-mapa: verde=livre cinza=parede azul=robo', TEXTO_SUAVE),
        ]

        y_txt = y_inicio + 14
        for fonte, texto, cor in linhas_info:
            surf = fonte.render(texto, True, cor)
            screen.blit(surf, (16, y_txt))
            y_txt += 25 if fonte is not self._fonte_mini else 20

        # --- Lado direito: Mini-mapa desenhado diretamente do dicionário ---
        caixa_tam = 151
        caixa_x = largura - caixa_tam - 14
        caixa_y = y_inicio + 12
        pygame.draw.rect(screen, FUNDO_MINIMAPA, pygame.Rect(caixa_x, caixa_y, caixa_tam, caixa_tam))
        pygame.draw.rect(screen, BORDA_HUD, pygame.Rect(caixa_x, caixa_y, caixa_tam, caixa_tam), 1)

        if not celulas:
            vazio = self._fonte_mini.render('dict vazio', True, TEXTO_SUAVE)
            screen.blit(vazio, (caixa_x + 40, caixa_y + caixa_tam // 2 - 6))
            return

        linhas_keys = [p[0] for p in celulas] + [pose_odom[0]]
        cols_keys = [p[1] for p in celulas] + [pose_odom[1]]
        min_l, max_l = min(linhas_keys), max(linhas_keys)
        min_c, max_c = min(cols_keys), max(cols_keys)

        span_l = max(1, max_l - min_l + 1)
        span_c = max(1, max_c - min_c + 1)
        margem = 4
        escala = max(2, min((caixa_tam - 2 * margem) // max(span_l, span_c), 8))

        larg_mapa = span_c * escala
        alt_mapa = span_l * escala
        off_x = caixa_x + (caixa_tam - larg_mapa) // 2
        off_y = caixa_y + (caixa_tam - alt_mapa) // 2

        for (l, c), estado in celulas.items():
            if estado == 'b':
                cor = COR_PAREDE
            elif estado == 't':
                cor = COR_ALVO
            else:
                cor = COR_LIVRE
            px = off_x + (c - min_c) * escala
            py = off_y + (l - min_l) * escala
            pygame.draw.rect(screen, cor, pygame.Rect(px, py, escala, escala))

        # Destaca a pose atual do robô no mini-mapa do dicionário
        rx = off_x + (pose_odom[1] - min_c) * escala
        ry = off_y + (pose_odom[0] - min_l) * escala
        pygame.draw.rect(screen, COR_ROBO, pygame.Rect(rx, ry, escala, escala))
