"""Interface desktop em PySide6: abre a janela e escolhe qual tela mostrar.

Para abrir o programa:
    python -m comparador.app
"""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
)

from comparador.interface import usuario as dados_do_usuario
from comparador.interface.estilo import folha_de_estilo
from comparador.interface.tela_boas_vindas import TelaBoasVindas
from comparador.interface.tela_principal import TelaPrincipal
from comparador.interface.usuario import Usuario


NAO_SALVOU = "Não consegui guardar seus dados. Na próxima vez vou perguntar de novo."


class Janela(QMainWindow):
    def __init__(self, arquivo_usuario: Path):
        super().__init__()
        self.arquivo_usuario = arquivo_usuario
        self.setWindowTitle("Comparador de Cotações")
        self.resize(1100, 760)
        self.setStyleSheet(folha_de_estilo())

        # Uma pilha de telas: só a de cima aparece.
        self.telas = QStackedWidget()
        self.telas.setObjectName("fundo")
        self.setCentralWidget(self.telas)

        usuario = dados_do_usuario.carregar(arquivo_usuario)
        if usuario:
            self.abrir_principal(usuario)
        else:
            self.boas_vindas = TelaBoasVindas()
            self.boas_vindas.pronto.connect(self.primeiro_acesso)
            self.telas.addWidget(self.boas_vindas)

    def primeiro_acesso(self, usuario: Usuario) -> None:
        salvou = self.guardar(usuario)
        self.abrir_principal(usuario)
        if not salvou:
            self.principal.mostrar_avisos([NAO_SALVOU])

    def guardar(self, usuario: Usuario) -> bool:
        """Salva no computador. Se não der, o programa funciona mesmo assim."""
        try:
            dados_do_usuario.salvar(usuario, self.arquivo_usuario)
        except OSError:
            return False
        return True

    def editar_dados(self) -> None:
        """Abre a janelinha para mudar nome e e-mail."""
        janelinha = QDialog(self)
        janelinha.setWindowTitle("Meus dados")
        formulario = TelaBoasVindas(self.principal.usuario)
        QVBoxLayout(janelinha).addWidget(formulario)

        def pronto(usuario):
            salvou = self.guardar(usuario)
            self.principal.trocar_usuario(usuario)
            if not salvou:
                self.principal.mostrar_avisos([NAO_SALVOU])
            janelinha.accept()

        formulario.pronto.connect(pronto)
        janelinha.exec()

    def abrir_principal(self, usuario: Usuario) -> None:
        self.principal = TelaPrincipal(usuario)
        self.principal.botao_dados.clicked.connect(self.editar_dados)
        self.telas.addWidget(self.principal)
        self.telas.setCurrentWidget(self.principal)


def main() -> None:
    app = QApplication(sys.argv)
    # Mantém tudo claro, mesmo com o Windows no modo escuro.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    janela = Janela(dados_do_usuario.arquivo_padrao())
    janela.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
