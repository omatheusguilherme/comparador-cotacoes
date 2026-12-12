"""Tela principal: a barra do topo, as cotações adicionadas e a comparação.

Esta tela só cuida de escolher os arquivos. As contas são feitas pelo motor
(leitura, equivalencia, analise, indicadores) e o desenho do resultado fica
em painel_tela.py.
"""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from comparador.motor.analise import analisar
from comparador.motor.equivalencia import casar_itens
from comparador.motor.indicadores import calcular_indicadores, nome_curto
from comparador.motor.leitura import MAXIMO_COTACOES, Cotacao, ErroDeLeitura, ler_cotacao
from comparador.saida.modelo import criar_modelo
from comparador.saida.relatorio import ErroDeExportacao
from comparador.interface.painel_tela import montar_comparacao, texto
from comparador.interface.tela_ajuda import TelaAjuda
from comparador.interface.tela_exportar import TelaExportar
from comparador.interface.usuario import Usuario


def _botao(rotulo: str, nome: str = "") -> QPushButton:
    botao = QPushButton(rotulo)
    botao.setObjectName(nome)
    botao.setCursor(Qt.CursorShape.PointingHandCursor)
    return botao


class TelaPrincipal(QWidget):
    def __init__(self, usuario: Usuario):
        super().__init__()
        self.usuario = usuario
        self.cotacoes: list[Cotacao] = []
        self.resultado = None  # (grupos, analise) da comparação atual
        self.ajuda = None
        self.corpo = None  # o que aparece embaixo: convite ou comparação

        topo = self._montar_topo(usuario)
        ferramentas = self._montar_ferramentas()

        self.aviso = texto("", "caixa_aviso")
        self.aviso.hide()
        em_volta_do_aviso = QVBoxLayout()
        em_volta_do_aviso.setContentsMargins(24, 0, 24, 0)
        em_volta_do_aviso.addWidget(self.aviso)

        self.tudo = QVBoxLayout(self)
        self.tudo.setContentsMargins(0, 0, 0, 0)
        self.tudo.setSpacing(0)
        self.tudo.addWidget(topo)
        self.tudo.addWidget(ferramentas)
        self.tudo.addLayout(em_volta_do_aviso)

        self.botao_adicionar.clicked.connect(self.escolher_arquivos)
        self.botao_exportar.clicked.connect(self.abrir_exportar)
        self.botao_ajuda.clicked.connect(self.abrir_ajuda)
        # A tecla F1 também abre a ajuda, como em quase todo programa.
        QShortcut(QKeySequence(Qt.Key.Key_F1), self, self.abrir_ajuda)
        self.atualizar()
        # Sem isto, o primeiro botão abre com um contorno, como se estivesse escolhido.
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()

    # ------------------------------------------------------------------
    # O alto da tela
    # ------------------------------------------------------------------

    def _montar_topo(self, usuario: Usuario) -> QFrame:
        """Faixa verde: o nome do programa e o que é da pessoa."""
        topo = QFrame()
        topo.setObjectName("topo")
        topo.setFixedHeight(68)

        nomes = QVBoxLayout()
        nomes.setSpacing(0)
        nomes.addStretch()
        nomes.addWidget(texto("Comparador de Cotações", "nome_do_programa", quebrar=False))
        nomes.addWidget(texto("Compare e compre melhor", "lema", quebrar=False))
        nomes.addStretch()

        self.saudacao = texto(f"Olá, {usuario.nome}", "saudacao", quebrar=False)
        self.botao_dados = _botao("Meus dados", "no_topo")
        # O "?" redondo no canto é onde a maioria dos programas coloca a ajuda.
        self.botao_ajuda = _botao("?", "ajuda")
        self.botao_ajuda.setFixedSize(34, 34)
        self.botao_ajuda.setToolTip("Ajuda (F1)")
        self.botao_ajuda.setAccessibleName("Ajuda")  # para leitores de tela

        linha = QHBoxLayout(topo)
        linha.setContentsMargins(24, 0, 24, 0)
        linha.setSpacing(8)
        linha.addLayout(nomes)
        linha.addStretch()  # empurra o resto para a direita
        linha.addWidget(self.saudacao)
        linha.addSpacing(12)
        linha.addWidget(self.botao_dados)
        linha.addWidget(self.botao_ajuda)
        return topo

    def _montar_ferramentas(self) -> QFrame:
        """Faixa branca: as cotações adicionadas e o que fazer com elas."""
        faixa = QFrame()
        faixa.setObjectName("ferramentas")

        self.contador = texto("", "secao", quebrar=False)
        self.botao_adicionar = _botao("+  Adicionar cotações")
        self.botao_exportar = _botao("Exportar", "secundario")
        for botao in (self.botao_adicionar, self.botao_exportar):
            botao.setFixedSize(210, 40)

        em_cima = QHBoxLayout()
        em_cima.setSpacing(10)
        em_cima.addWidget(self.contador)
        em_cima.addStretch()
        em_cima.addWidget(self.botao_exportar)
        em_cima.addWidget(self.botao_adicionar)

        # Uma "ficha" para cada cotação adicionada.
        self.fichas = QHBoxLayout()
        self.fichas.setSpacing(8)

        dentro = QVBoxLayout(faixa)
        dentro.setContentsMargins(24, 12, 24, 12)
        dentro.setSpacing(10)
        dentro.addLayout(em_cima)
        dentro.addLayout(self.fichas)
        return faixa

    def trocar_usuario(self, usuario: Usuario) -> None:
        self.usuario = usuario
        self.saudacao.setText(f"Olá, {usuario.nome}")

    # ------------------------------------------------------------------
    # Exportar e ajuda
    # ------------------------------------------------------------------

    def abrir_exportar(self) -> None:
        TelaExportar(self.cotacoes, *self.resultado, parent=self).exec()

    def abrir_ajuda(self) -> None:
        # Não trava o programa: dá para ler o passo e clicar ao mesmo tempo.
        if self.ajuda is None:
            self.ajuda = TelaAjuda(self.mostrar_onde, parent=self)
        self.ajuda.show()
        self.ajuda.raise_()

    def mostrar_onde(self, alvo) -> bool:
        """A Ajuda chama isto para apontar um botão ou abrir uma aba.

        `alvo` é o nome de um botão ou o número de uma aba. Devolve False se
        aquilo ainda não está disponível.
        """
        if isinstance(alvo, int):
            if not isinstance(self.corpo, QTabWidget):
                return False
            self.corpo.setCurrentIndex(alvo)
            return True

        botao = {
            "adicionar": self.botao_adicionar,
            "exportar": self.botao_exportar,
            "dados": self.botao_dados,
        }[alvo]
        if not botao.isEnabled():
            return False
        # Contorno laranja por 2,5 segundos.
        botao.setStyleSheet("border: 4px solid #E8710A;")
        QTimer.singleShot(2500, botao, lambda: botao.setStyleSheet(""))
        return True

    # ------------------------------------------------------------------
    # Adicionar e remover
    # ------------------------------------------------------------------

    def escolher_arquivos(self) -> None:
        """Abre a janela do Windows para escolher os arquivos."""
        caminhos, _ = QFileDialog.getOpenFileNames(
            self, "Escolha as cotações", "", "Cotações (*.xlsx *.csv)"
        )
        if caminhos:
            self.adicionar_arquivos(caminhos)

    def adicionar_arquivos(self, caminhos: list) -> None:
        """Lê cada arquivo. O que der errado vira aviso, sem travar o resto."""
        avisos = []
        for caminho in map(Path, caminhos):
            if any(c.arquivo.resolve() == caminho.resolve() for c in self.cotacoes):
                avisos.append(f"'{caminho.name}' já foi adicionada.")
                continue
            if len(self.cotacoes) >= MAXIMO_COTACOES:
                avisos.append(
                    f"Cabem no máximo {MAXIMO_COTACOES} cotações. "
                    f"'{caminho.name}' ficou de fora."
                )
                continue
            try:
                cotacao = ler_cotacao(caminho)
            except ErroDeLeitura as erro:
                avisos.append(str(erro))
                continue
            except Exception:
                # Arquivo estranho que a leitura não previu: avisa em vez de falhar calado.
                avisos.append(f"Não consegui ler '{caminho.name}'. Confira o arquivo.")
                continue
            if not cotacao.itens:
                avisos.append(f"'{caminho.name}' não tem nenhum item válido.")
                continue
            self.cotacoes.append(cotacao)

        self.atualizar()
        self.mostrar_avisos(avisos)

    def remover(self, cotacao: Cotacao) -> None:
        self.cotacoes.remove(cotacao)
        self.atualizar()
        self.mostrar_avisos([])

    def baixar_modelo(self) -> None:
        """Salva uma planilha em branco para preencher."""
        documentos = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        sugestao = str(Path(documentos) / "modelo_de_cotacao.xlsx")
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar o modelo", sugestao, "Excel (*.xlsx)"
        )
        if caminho:
            self.salvar_modelo(Path(caminho))

    def salvar_modelo(self, caminho: Path) -> None:
        try:
            salvo = criar_modelo(caminho)
        except ErroDeExportacao as erro:
            self.mostrar_avisos([str(erro)])
        else:
            self.mostrar_avisos([f"Modelo salvo em: {salvo}"])

    def mostrar_avisos(self, avisos: list[str]) -> None:
        self.aviso.setText("\n".join(f"!  {a}" for a in avisos))
        self.aviso.setVisible(bool(avisos))

    # ------------------------------------------------------------------
    # Redesenhar
    # ------------------------------------------------------------------

    def atualizar(self) -> None:
        """Redesenha tudo a partir da lista de cotações."""
        self.contador.setText(
            f"Suas cotações  ({len(self.cotacoes)} de {MAXIMO_COTACOES})"
        )
        self._desenhar_fichas()

        if self.corpo:
            self.tudo.removeWidget(self.corpo)
            self.corpo.setParent(None)
            self.corpo.deleteLater()

        pode_comparar = len(self.cotacoes) >= 2
        self.botao_exportar.setEnabled(pode_comparar)
        self.botao_exportar.setToolTip("" if pode_comparar else "Adicione pelo menos 2 cotações")

        if not pode_comparar:
            self.resultado = None
            self.corpo = self._convite()
        else:
            grupos = casar_itens(self.cotacoes)
            analise = analisar(self.cotacoes, grupos)
            indicadores = calcular_indicadores(self.cotacoes, grupos, analise)
            self.resultado = (grupos, analise)
            self.corpo = montar_comparacao(self.cotacoes, grupos, analise, indicadores)
        self.tudo.addWidget(self.corpo, stretch=1)

    def _desenhar_fichas(self) -> None:
        while self.fichas.count():
            peca = self.fichas.takeAt(0).widget()
            if peca:
                peca.setParent(None)
                peca.deleteLater()

        for cotacao in self.cotacoes:
            # No Qt, um "&" sozinho some do botão; dobrado, ele aparece.
            nome = nome_curto(cotacao.fornecedor).replace("&", "&&")
            ficha = _botao(f"{nome}   ✕", "ficha")
            ficha.setToolTip("Clique para tirar esta cotação")
            ficha.clicked.connect(lambda _=False, c=cotacao: self.remover(c))
            self.fichas.addWidget(ficha)
        self.fichas.addStretch()

    def _convite(self) -> QWidget:
        """O que aparece enquanto não há o que comparar."""
        if self.cotacoes:
            titulo = "Falta pelo menos mais uma cotação"
        else:
            titulo = "Adicione as cotações para comparar"

        convite = QWidget()
        dentro = QVBoxLayout(convite)
        dentro.addStretch()
        for peca in [
            texto(titulo, "medio"),
            texto("Escolha de 2 a 5 arquivos, em Excel (.xlsx) ou CSV.", "suave"),
        ]:
            peca.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dentro.addWidget(peca)
        dentro.addSpacing(16)
        botao = _botao("+  Adicionar cotações")
        botao.clicked.connect(self.escolher_arquivos)
        dentro.addWidget(botao, alignment=Qt.AlignmentFlag.AlignCenter)
        modelo = _botao("Baixar modelo de planilha", "secundario")
        modelo.clicked.connect(self.baixar_modelo)
        dentro.addWidget(modelo, alignment=Qt.AlignmentFlag.AlignCenter)
        dentro.addStretch()
        return convite
