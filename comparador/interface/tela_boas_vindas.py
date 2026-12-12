"""Tela de boas-vindas: aparece só na primeira vez.

Pede nome e e-mail, confere se estão preenchidos e avisa o resto do
programa com o sinal `pronto`. A mesma tela serve para mudar os dados depois.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from comparador.interface.usuario import Usuario, email_valido


def _rotulo(texto: str, nome: str = "") -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setObjectName(nome)
    rotulo.setWordWrap(True)
    return rotulo


class TelaBoasVindas(QWidget):
    # Um "sinal" é um recado que a tela dispara. Quem quiser, escuta.
    pronto = Signal(Usuario)

    def __init__(self, atual: Usuario | None = None):
        super().__init__()

        cartao = QFrame()
        cartao.setObjectName("cartao")
        cartao.setFixedWidth(480)

        self.nome = QLineEdit()
        self.nome.setPlaceholderText("Como podemos chamar você?")
        self.email = QLineEdit()
        self.email.setPlaceholderText("voce@exemplo.com")

        if atual:  # mudando os dados: já vem preenchido
            self.nome.setText(atual.nome)
            self.email.setText(atual.email)

        self.aviso = _rotulo("", "aviso")
        self.aviso.hide()

        self.botao = QPushButton("Salvar" if atual else "Começar  →")
        self.botao.setCursor(Qt.CursorShape.PointingHandCursor)

        # As peças entram de cima para baixo.
        dentro = QVBoxLayout(cartao)
        dentro.setContentsMargins(40, 36, 40, 32)
        dentro.setSpacing(8)
        dentro.addWidget(_rotulo("COMPARADOR DE COTAÇÕES", "titulo"))
        dentro.addWidget(
            _rotulo("Compare até 5 fornecedores e descubra onde vale mais a pena comprar.", "suave")
        )
        dentro.addSpacing(20)
        dentro.addWidget(_rotulo("Seu nome"))
        dentro.addWidget(self.nome)
        dentro.addSpacing(8)
        dentro.addWidget(_rotulo("Seu e-mail"))
        dentro.addWidget(self.email)
        dentro.addWidget(self.aviso)
        dentro.addSpacing(16)
        dentro.addWidget(self.botao)
        dentro.addSpacing(12)
        privacidade = _rotulo(
            "✔  Seus dados ficam só neste computador.\nVocê só precisa preencher uma vez.", "suave"
        )
        privacidade.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dentro.addWidget(privacidade)

        # O cartão fica no meio da janela, mesmo se ela for maximizada.
        fora = QVBoxLayout(self)
        fora.addWidget(cartao, alignment=Qt.AlignmentFlag.AlignCenter)

        # Clicar no botão ou apertar Enter faz a mesma coisa.
        self.botao.clicked.connect(self.comecar)
        self.nome.returnPressed.connect(self.comecar)
        self.email.returnPressed.connect(self.comecar)

    def comecar(self) -> None:
        nome = self.nome.text().strip()
        email = self.email.text().strip()

        if not nome:
            self.mostrar_aviso("Escreva o seu nome.", self.nome)
        elif not email_valido(email):
            self.mostrar_aviso("Confira o e-mail. Exemplo: voce@exemplo.com", self.email)
        else:
            self.aviso.hide()
            self.pronto.emit(Usuario(nome, email))

    def mostrar_aviso(self, texto: str, campo: QLineEdit | None = None) -> None:
        self.aviso.setText(f"!  {texto}")
        self.aviso.show()
        if campo:
            campo.setFocus()
