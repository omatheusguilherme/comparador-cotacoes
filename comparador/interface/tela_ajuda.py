"""Janela de Ajuda: passo a passo e contato.

À esquerda ficam os assuntos. À direita, um passo de cada vez, mostrando em
qual botão apertar. O botão "Mostrar onde fica" aponta o lugar na tela.
"""

from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from comparador import __version__
from comparador.interface.painel_tela import texto

EMAIL_DE_CONTATO = "matheusaragaoti17@gmail.com"

# Cada passo: (o que fazer, nome do botão, onde mostrar na tela)
# "onde mostrar" é o nome de um botão, o número de uma aba, ou None.
ASSUNTOS = {
    "Comparar cotações": [
        ("Clique no botão verde no alto da tela.", "+  Adicionar cotações", "adicionar"),
        ("Escolha os arquivos dos fornecedores. Para pegar vários de uma vez, "
         "segure a tecla Ctrl e clique em cada um. Depois clique em Abrir.", "Abrir", None),
        ("Pronto! Com 2 cotações ou mais, a comparação aparece sozinha. "
         "Cabem até 5.", "", None),
    ],
    "Entender o resultado": [
        ("No Resumo, o quadro verde mostra onde vale mais a pena comprar.", "Resumo", 0),
        ("Em Produto por produto, ✔ é o menor preço, ✖ é quem não cotou e "
         "? é para você confirmar se é o mesmo produto.", "Produto por produto", 1),
        ("Antes de fechar a compra, volte ao Resumo e leia a parte "
         "\"Antes de fechar, confira\".", "Resumo", 0),
    ],
    "Comparar dois fornecedores": [
        ("Abra a terceira aba.", "Fornecedor x fornecedor", 2),
        ("Escolha um nome em cada caixa. A tela mostra quem sai mais em conta "
         "e a diferença em cada produto.", "", 2),
    ],
    "Baixar a planilha ou o PDF": [
        ("Depois de adicionar as cotações, clique em Exportar.", "Exportar", "exportar"),
        ("Escolha o que quer: relatório completo, item por item ou fornecedor x "
         "fornecedor.", "", None),
        ("Escolha o formato: Excel, PDF ou CSV.", "", None),
        ("Clique em Baixar, escolha a pasta e clique em Salvar. "
         "Depois é só clicar em Abrir o arquivo.", "Baixar", None),
    ],
    "Tirar uma cotação": [
        ("No alto da tela, em Suas cotações, aparece o nome de cada fornecedor. "
         "Clique no ✕ ao lado do nome que quer tirar.", "Fornecedor  ✕", None),
    ],
    "Preparar o arquivo": [
        ("Antes de adicionar qualquer cotação, clique no botão do meio da tela para "
         "salvar uma planilha em branco.", "Baixar modelo de planilha", None),
        ("Abra o modelo no Excel. Na aba itens, escreva um produto por linha.",
         "", None),
        ("Na aba condicoes, preencha a coluna valor: fornecedor, prazo, frete e "
         "pagamento.", "", None),
        ("Se souber, preencha também: validade, tipo de frete, impostos, desconto, "
         "pedido mínimo e garantia. A aba \"como preencher\" explica cada um.", "", None),
        ("Salve o arquivo, um para cada fornecedor. O programa só lê, nunca altera.",
         "", None),
    ],
    "Mudar nome ou e-mail": [
        ("Seus dados ficam salvos: você só digita uma vez. Para mudar, clique em "
         "Meus dados.", "Meus dados", "dados"),
        ("Corrija o que quiser e clique em Salvar.", "Salvar", None),
    ],
}
CONTATO = "Fale comigo"

MOTIVOS = [
    ("Tirar uma dúvida", "Dúvida sobre o Comparador de Cotações"),
    ("Mandar uma dica", "Dica para o Comparador de Cotações"),
    ("Sugerir uma novidade", "Sugestão para o Comparador de Cotações"),
]


def _botao(rotulo: str, nome: str = "") -> QPushButton:
    botao = QPushButton(rotulo)
    botao.setObjectName(nome)
    botao.setCursor(Qt.CursorShape.PointingHandCursor)
    botao.setAutoDefault(False)
    return botao


def link_de_email(assunto: str) -> str:
    """Um link que abre o programa de e-mail com destinatário e assunto prontos."""
    return f"mailto:{EMAIL_DE_CONTATO}?subject={quote(assunto)}"


class TelaAjuda(QDialog):
    def __init__(self, mostrar_onde, parent=None):
        super().__init__(parent)
        self.mostrar_onde = mostrar_onde  # função da tela principal
        self.passos, self.numero = [], 0
        self.setWindowTitle("Ajuda")
        self.resize(760, 460)

        self.assuntos = QListWidget()
        self.assuntos.addItems(list(ASSUNTOS) + [CONTATO])
        self.assuntos.setFixedWidth(240)

        self.paginas = QStackedWidget()
        self.paginas.addWidget(self._pagina_de_passos())
        self.paginas.addWidget(self._pagina_de_contato())

        lado_a_lado = QHBoxLayout(self)
        lado_a_lado.setContentsMargins(16, 16, 16, 16)
        lado_a_lado.setSpacing(20)
        lado_a_lado.addWidget(self.assuntos)
        lado_a_lado.addWidget(self.paginas, stretch=1)

        self.assuntos.currentTextChanged.connect(self.abrir_assunto)
        self.assuntos.setCurrentRow(0)

    def _pagina_de_passos(self) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        self.titulo = texto("", "titulo")
        self.contador = texto("", "destaque")
        self.explicacao = texto("", "medio")
        self.rotulo_onde = texto("Onde apertar:", "suave")
        self.onde = texto("", "onde_apertar", quebrar=False)
        self.botao_mostrar = _botao("Mostrar onde fica", "secundario")
        self.dica = texto("", "caixa_aviso")
        self.botao_voltar = _botao("←  Voltar", "secundario")
        self.botao_proximo = _botao("Próximo  →")

        coluna.addWidget(self.titulo)
        coluna.addWidget(self.contador)
        coluna.addSpacing(8)
        coluna.addWidget(self.explicacao)
        coluna.addSpacing(16)
        coluna.addWidget(self.rotulo_onde)
        coluna.addWidget(self.onde, alignment=Qt.AlignmentFlag.AlignLeft)
        coluna.addWidget(self.botao_mostrar, alignment=Qt.AlignmentFlag.AlignLeft)
        coluna.addWidget(self.dica)
        coluna.addStretch()
        navegacao = QHBoxLayout()
        navegacao.addWidget(self.botao_voltar)
        navegacao.addStretch()
        navegacao.addWidget(self.botao_proximo)
        coluna.addLayout(navegacao)

        self.botao_voltar.clicked.connect(lambda: self.ir_para(self.numero - 1))
        self.botao_proximo.clicked.connect(lambda: self.ir_para(self.numero + 1))
        self.botao_mostrar.clicked.connect(self.mostrar)
        return pagina

    def _pagina_de_contato(self) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.addWidget(texto("Fale comigo", "titulo"))
        coluna.addWidget(texto(
            "Ficou com dúvida, tem uma dica ou quer sugerir algo novo? Me escreva!"
        ))
        coluna.addSpacing(8)
        email = texto(EMAIL_DE_CONTATO, "medio")
        email.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        coluna.addWidget(email)
        coluna.addSpacing(8)
        for rotulo, assunto in MOTIVOS:
            botao = _botao(rotulo)
            botao.clicked.connect(
                lambda _=False, a=assunto: QDesktopServices.openUrl(QUrl(link_de_email(a)))
            )
            coluna.addWidget(botao)
        self.botao_copiar = _botao("Copiar e-mail", "secundario")
        self.botao_copiar.clicked.connect(self.copiar_email)
        coluna.addWidget(self.botao_copiar)
        coluna.addStretch()
        coluna.addWidget(texto(f"Versão {__version__}", "suave"))
        return pagina

    def copiar_email(self) -> None:
        QGuiApplication.clipboard().setText(EMAIL_DE_CONTATO)
        self.botao_copiar.setText("✔  E-mail copiado")

    def abrir_assunto(self, assunto: str) -> None:
        if assunto == CONTATO:
            self.paginas.setCurrentIndex(1)
            return
        self.paginas.setCurrentIndex(0)
        self.titulo.setText(assunto)
        self.passos = ASSUNTOS[assunto]
        self.ir_para(0)

    def ir_para(self, numero: int) -> None:
        self.numero = max(0, min(numero, len(self.passos) - 1))
        explicacao, botao, alvo = self.passos[self.numero]
        self.contador.setText(f"Passo {self.numero + 1} de {len(self.passos)}")
        self.explicacao.setText(explicacao)
        self.onde.setText(botao)
        self.onde.setVisible(bool(botao))
        self.rotulo_onde.setVisible(bool(botao))
        self.botao_mostrar.setVisible(alvo is not None)
        self.dica.hide()
        self.botao_voltar.setEnabled(self.numero > 0)
        self.botao_proximo.setEnabled(self.numero < len(self.passos) - 1)

    def mostrar(self) -> None:
        alvo = self.passos[self.numero][2]
        if self.mostrar_onde(alvo):
            self.dica.setText("✔  Olhe a tela principal: está marcado lá.")
        else:
            self.dica.setText("!  Primeiro adicione pelo menos 2 cotações.")
        self.dica.show()
