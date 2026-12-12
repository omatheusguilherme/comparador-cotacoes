"""Janela "Exportar": escolher o que e em que formato salvar."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from comparador.saida.exportar import COMPLETO, FORNECEDORES, ITENS, exportar
from comparador.interface.painel_tela import texto
from comparador.saida.relatorio import ErroDeExportacao

CONTEUDOS = [
    (COMPLETO, "Relatório completo (tudo)"),
    (ITENS, "Item por item (cada produto, com os preços de todos)"),
    (FORNECEDORES, "Fornecedor x fornecedor (totais, prazos e quem ganha de quem)"),
]
FORMATOS = [
    (".xlsx", "Excel: para editar e fazer contas"),
    (".pdf", "PDF: para enviar ou imprimir"),
    (".csv", "CSV: para importar em outro sistema"),
]
NOMES = {COMPLETO: "comparacao_completa", ITENS: "item_por_item",
         FORNECEDORES: "fornecedor_x_fornecedor"}


class TelaExportar(QDialog):
    def __init__(self, cotacoes, grupos, analise, parent=None):
        super().__init__(parent)
        self.dados = (cotacoes, grupos, analise)
        self.arquivo_salvo: Path | None = None
        self.setWindowTitle("Exportar")
        self.setMinimumWidth(540)

        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(24, 20, 24, 20)
        coluna.setSpacing(8)

        coluna.addWidget(texto("1. O que você quer exportar?", "secao"))
        self.conteudo = self._opcoes(coluna, CONTEUDOS)
        coluna.addSpacing(12)
        coluna.addWidget(texto("2. Em que formato?", "secao"))
        self.formato = self._opcoes(coluna, FORMATOS)
        coluna.addSpacing(12)

        self.mensagem = texto("", "caixa_aviso")
        self.mensagem.hide()
        coluna.addWidget(self.mensagem)

        self.botao_baixar = QPushButton("Baixar")
        self.botao_abrir = QPushButton("Abrir o arquivo")
        self.botao_abrir.setObjectName("secundario")
        self.botao_abrir.hide()
        coluna.addWidget(self.botao_baixar)
        coluna.addWidget(self.botao_abrir)

        self.botao_baixar.clicked.connect(self.escolher_destino)
        self.botao_abrir.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.arquivo_salvo)))
        )

    def _opcoes(self, coluna, opcoes) -> QButtonGroup:
        """Bolinhas de escolha. A primeira já vem marcada."""
        grupo = QButtonGroup(self)
        for numero, (valor, rotulo) in enumerate(opcoes):
            botao = QRadioButton(rotulo)
            botao.setProperty("valor", valor)
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            botao.setChecked(numero == 0)
            grupo.addButton(botao)
            coluna.addWidget(botao)
        return grupo

    def escolher_destino(self) -> None:
        """Pergunta onde salvar, já sugerindo um nome."""
        conteudo = self.conteudo.checkedButton().property("valor")
        formato = self.formato.checkedButton().property("valor")
        documentos = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        sugestao = str(Path(documentos) / (NOMES[conteudo] + formato))
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar como", sugestao, f"Arquivo (*{formato})"
        )
        if not caminho:
            return
        if not caminho.lower().endswith(formato):
            caminho += formato
        self.salvar_em(Path(caminho))

    def salvar_em(self, caminho: Path) -> None:
        conteudo = self.conteudo.checkedButton().property("valor")
        try:
            self.arquivo_salvo = exportar(*self.dados, caminho, conteudo)
        except ErroDeExportacao as erro:
            self.mensagem.setText(f"!  {erro}")
            self.botao_abrir.hide()
        else:
            self.mensagem.setText(f"✔  Salvo em: {self.arquivo_salvo}")
            self.botao_abrir.show()
        self.mensagem.show()
