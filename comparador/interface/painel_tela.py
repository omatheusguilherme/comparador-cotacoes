"""Desenha o resultado da comparação na tela.

Tem três abas:
- "Resumo": o mesmo conteúdo do painel da planilha, com a resposta primeiro.
- "Produto por produto": a tabela com um fornecedor ao lado do outro.
- "Fornecedor x fornecedor": escolhe dois e vê quem ganha, produto por produto.

Aqui não se faz conta nenhuma: tudo já chega calculado.
"""

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from comparador.interface import estilo
from comparador.motor.analise import Analise, precos_comparaveis, reais, referencia
from comparador.motor.equivalencia import PENDENTE, Grupo
from comparador.motor.indicadores import (
    PESOS,
    Indicadores,
    condicoes_comerciais,
    confrontar,
    destaques,
    nome_curto,
    o_que_conferir,
)
from comparador.motor.leitura import Cotacao

# ---------------------------------------------------------------------------
# 1. Peças pequenas
# ---------------------------------------------------------------------------


def texto(conteudo: str, nome: str = "", quebrar: bool = True) -> QLabel:
    """Um pedaço de texto. `nome` escolhe o visual em estilo.py."""
    rotulo = QLabel()
    # Os textos vêm dos arquivos dos fornecedores: mostra como estão, sem formatar.
    rotulo.setTextFormat(Qt.TextFormat.PlainText)
    rotulo.setText(conteudo)
    rotulo.setObjectName(nome)
    rotulo.setWordWrap(quebrar)
    return rotulo


def _cartao(nome: str = "cartao") -> tuple[QFrame, QVBoxLayout]:
    """Um bloco branco com borda."""
    cartao = QFrame()
    cartao.setObjectName(nome)
    dentro = QVBoxLayout(cartao)
    dentro.setContentsMargins(20, 16, 20, 16)
    dentro.setSpacing(8)
    return cartao, dentro


def _secao(titulo: str) -> tuple[QFrame, QVBoxLayout]:
    cartao, dentro = _cartao()
    dentro.addWidget(texto(titulo, "secao"))
    return cartao, dentro


def _tabela(titulos: list[str], linhas: list[list], larguras: list[int]) -> QGridLayout:
    """Uma tabela simples. Cada célula pode ser um texto ou uma peça pronta.

    `larguras` diz a proporção de cada coluna.
    """
    grade = QGridLayout()
    grade.setHorizontalSpacing(16)
    grade.setVerticalSpacing(10)
    for coluna, (titulo, largura) in enumerate(zip(titulos, larguras)):
        grade.addWidget(texto(titulo, "suave"), 0, coluna)
        grade.setColumnStretch(coluna, largura)
    for numero, linha in enumerate(linhas, start=1):
        for coluna, celula in enumerate(linha):
            peca = texto(celula) if isinstance(celula, str) else celula
            grade.addWidget(peca, numero, coluna, Qt.AlignmentFlag.AlignVCenter)
    return grade


# ---------------------------------------------------------------------------
# 2. As partes do resumo
# ---------------------------------------------------------------------------


def _sugestao(analise: Analise, indicadores: Indicadores) -> QWidget:
    """O quadro grande: onde comprar."""
    if not indicadores.notas:
        return texto("!  Não dá para sugerir: nenhum produto foi cotado por todos.", "caixa_aviso")

    nota = indicadores.notas[0]
    cartao, dentro = _cartao("sugestao")
    lado_a_lado = QHBoxLayout()

    esquerda = QVBoxLayout()
    esquerda.addWidget(texto("★  MELHOR CUSTO-BENEFÍCIO", "destaque"))
    esquerda.addWidget(texto(analise.fornecedores[nota.cotacao].fornecedor, "grande"))
    motivos = indicadores.avaliacoes[nota.cotacao].fortes
    esquerda.addWidget(texto("     ".join(f"✔ {m}" for m in motivos)))
    lado_a_lado.addLayout(esquerda, stretch=1)

    direita = QVBoxLayout()
    direita.setSpacing(0)
    for conteudo, nome in [("NOTA", "suave"), (str(nota.total), "nota"), ("de 100", "suave")]:
        peca = texto(conteudo, nome)
        peca.setAlignment(Qt.AlignmentFlag.AlignCenter)
        direita.addWidget(peca)
    lado_a_lado.addLayout(direita)

    dentro.addLayout(lado_a_lado)
    if indicadores.ressalva:
        dentro.addWidget(texto("!  " + indicadores.ressalva, "caixa_aviso"))
    return cartao


def _respostas_rapidas(analise: Analise, indicadores: Indicadores) -> QWidget:
    """Quatro cartões lado a lado."""
    fileira = QWidget()
    dentro_da_fileira = QHBoxLayout(fileira)
    dentro_da_fileira.setContentsMargins(0, 0, 0, 0)
    dentro_da_fileira.setSpacing(12)
    for pergunta, resposta, detalhe in destaques(analise, indicadores):
        cartao, dentro = _cartao()
        for conteudo, nome in [(pergunta, "suave"), (resposta, "medio"), (detalhe, "destaque")]:
            peca = texto(conteudo, nome)
            peca.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dentro.addWidget(peca)
        dentro_da_fileira.addWidget(cartao, stretch=1)
    return fileira


def _ranking(analise: Analise, indicadores: Indicadores) -> QWidget:
    cartao, dentro = _secao("Ranking")
    total_de_itens = len(indicadores.produtos)
    linhas = []
    for lugar, nota in enumerate(indicadores.notas, start=1):
        resumo = analise.fornecedores[nota.cotacao]

        barra = QProgressBar()
        barra.setRange(0, 100)
        barra.setValue(nota.total)
        barra.setTextVisible(False)
        barra.setFixedHeight(8)
        nota_com_barra = QWidget()
        junto = QHBoxLayout(nota_com_barra)
        junto.setContentsMargins(0, 0, 0, 0)
        junto.addWidget(barra, stretch=1)
        junto.addWidget(texto(str(nota.total), "destaque", quebrar=False))

        prazo = resumo.prazo_entrega_dias
        linhas.append([
            f"{lugar}º  {nome_curto(resumo.fornecedor)}",
            nota_com_barra,
            reais(resumo.total_para_comparar),
            f"{total_de_itens - len(resumo.faltando)} de {total_de_itens}",
            "?" if prazo is None else f"{prazo} dias",
            indicadores.pagamentos[nota.cotacao] or "?",
        ])
    dentro.addLayout(_tabela(
        ["Fornecedor", "Nota", "Preço com frete *", "Itens", "Entrega", "Pagamento"],
        linhas,
        [3, 3, 2, 1, 1, 2],
    ))
    dentro.addWidget(texto(
        "* Soma só dos produtos que todos cotaram, mais o frete. "
        "Assim quem cota menos coisas não parece mais barato.",
        "suave",
    ))
    return cartao


def _pontos(analise: Analise, indicadores: Indicadores) -> QWidget:
    cartao, dentro = _secao("Pontos fortes e cuidados")
    ordem = [n.cotacao for n in indicadores.notas] or range(len(analise.fornecedores))
    linhas = []
    for i in ordem:
        avaliacao = indicadores.avaliacoes[i]
        linhas.append([
            nome_curto(analise.fornecedores[i].fornecedor),
            texto("\n".join(f"✔ {p}" for p in avaliacao.fortes) or "—", "bom"),
            texto("\n".join(f"! {p}" for p in avaliacao.cuidados) or "—", "aviso"),
        ])
    dentro.addLayout(_tabela(["Fornecedor", "Pontos fortes", "Cuidados"], linhas, [2, 3, 4]))
    return cartao


def _condicoes(cotacoes: list[Cotacao], analise: Analise) -> QWidget:
    """Validade, frete, impostos, desconto, pedido mínimo e garantia."""
    cartao, dentro = _secao("Condições de cada fornecedor")
    por_fornecedor = [condicoes_comerciais(c) for c in cotacoes]
    linhas = [
        [texto(rotulo, "suave")] + [condicoes[numero][1] for condicoes in por_fornecedor]
        for numero, (rotulo, _) in enumerate(por_fornecedor[0])
    ]
    nomes = [nome_curto(r.fornecedor) for r in analise.fornecedores]
    dentro.addLayout(_tabela([""] + nomes, linhas, [2] + [2] * len(nomes)))
    return cartao


def _divisao(analise: Analise, indicadores: Indicadores) -> QWidget:
    cartao, dentro = _secao("Vale a pena dividir a compra?")
    plano = indicadores.plano

    def nomes(compra):
        return " + ".join(nome_curto(analise.fornecedores[i].fornecedor) for i in compra.produtos)

    if plano.melhor is None:
        dentro.addWidget(texto("Não dá para montar a compra: confira os pedidos mínimos dos fornecedores."))
        return cartao

    if plano.um_so and plano.economia <= 0:
        dentro.addWidget(texto(
            f"Não. Comprar tudo de {nomes(plano.um_so)} ({reais(plano.um_so.total)}) "
            "é o jeito mais barato."
        ))
        return cartao

    if plano.um_so:
        percentual = f"{100 * plano.economia / plano.um_so.total:.1f}".replace(".", ",")
        dentro.addWidget(texto(
            f"Sim. Você economiza {reais(plano.economia)} ({percentual}%).", "medio"
        ))
        dentro.addWidget(texto(
            f"Tudo em {nomes(plano.um_so)}: {reais(plano.um_so.total)}.     "
            f"Dividindo: {reais(plano.melhor.total)}."
        ))
    else:
        dentro.addWidget(texto(
            "Precisa dividir: nenhum fornecedor tem tudo. "
            f"O jeito mais barato custa {reais(plano.melhor.total)}."
        ))

    linhas = [
        [f"Comprar de {nome_curto(analise.fornecedores[i].fornecedor)}", "  •  ".join(produtos)]
        for i, produtos in plano.melhor.produtos.items()
    ]
    dentro.addLayout(_tabela(["", ""], linhas, [1, 3]))
    dentro.addWidget(texto("Os valores já incluem o frete de cada fornecedor usado.", "suave"))
    return cartao


def _conferir(cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise) -> QWidget:
    cartao, dentro = _secao("Antes de fechar, confira")
    avisos = o_que_conferir(grupos, analise)
    # Também os problemas encontrados dentro dos arquivos.
    for cotacao in cotacoes:
        for problema in cotacao.problemas:
            linha = f", linha {problema.linha}" if problema.linha else ""
            avisos.append(f"!  Arquivo {cotacao.arquivo.name}{linha}: {problema.mensagem}")
    for aviso in avisos:
        dentro.addWidget(texto(aviso, "aviso"))
    if not avisos:
        dentro.addWidget(texto("✔  Nada para conferir.", "bom"))
    return cartao


def _como_a_nota_e_feita(analise: Analise, indicadores: Indicadores) -> QWidget:
    cartao, dentro = _secao("Como a nota é calculada")
    rotulos = {"preço": "Preço", "itens": "Itens", "prazo": "Entrega", "pagamento": "Pagamento"}
    titulos = ["Fornecedor"] + [f"{rotulos[c]} (até {PESOS[c]})" for c in PESOS] + ["Nota"]
    linhas = [
        [nome_curto(analise.fornecedores[n.cotacao].fornecedor)]
        + [f"{n.pontos[c]:.0f}" for c in PESOS]
        + [texto(str(n.total), "destaque")]
        for n in indicadores.notas
    ]
    dentro.addLayout(_tabela(titulos, linhas, [3, 2, 2, 2, 2, 1]))
    return cartao


def _resumo(cotacoes, grupos, analise, indicadores) -> QScrollArea:
    pagina = QWidget()
    pagina.setObjectName("fundo")
    coluna = QVBoxLayout(pagina)
    coluna.setContentsMargins(24, 16, 24, 24)
    coluna.setSpacing(14)

    coluna.addWidget(_sugestao(analise, indicadores))
    coluna.addWidget(_respostas_rapidas(analise, indicadores))
    if indicadores.notas:
        coluna.addWidget(_ranking(analise, indicadores))
    coluna.addWidget(_pontos(analise, indicadores))
    coluna.addWidget(_condicoes(cotacoes, analise))
    coluna.addWidget(_divisao(analise, indicadores))
    coluna.addWidget(_conferir(cotacoes, grupos, analise))
    if indicadores.notas:
        coluna.addWidget(_como_a_nota_e_feita(analise, indicadores))
    coluna.addStretch()

    rolagem = QScrollArea()
    rolagem.setWidgetResizable(True)
    rolagem.setWidget(pagina)
    return rolagem


# ---------------------------------------------------------------------------
# 3. A tabela produto por produto
# ---------------------------------------------------------------------------


def _celula(conteudo: str, fundo: str = "", cor: str = "", dica: str = "") -> QTableWidgetItem:
    celula = QTableWidgetItem(conteudo)
    if fundo:
        celula.setBackground(QBrush(QColor(fundo)))
    if cor:
        celula.setForeground(QBrush(QColor(cor)))
    if dica:
        celula.setToolTip(f"<qt>{escape(dica)}</qt>")
    return celula


def tabela_de_produtos(grupos: list[Grupo], analise: Analise) -> QTableWidget:
    """Um produto por linha, um fornecedor por coluna, com o preço unitário."""
    nomes = [nome_curto(r.fornecedor) for r in analise.fornecedores]
    tabela = QTableWidget(len(grupos), 1 + len(nomes))
    tabela.setHorizontalHeaderLabels(["Produto"] + nomes)
    tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tabela.verticalHeader().hide()

    for linha, grupo in enumerate(grupos):
        pendente = grupo.situacao == PENDENTE
        nome = f"?  {grupo.descricao}" if pendente else grupo.descricao
        tabela.setItem(linha, 0, _celula(nome, dica=grupo.descricao))

        precos = precos_comparaveis(grupo)
        menor = min(precos.values()) if len(precos) > 1 else None
        for posicao in range(len(nomes)):
            item = grupo.itens.get(posicao)
            if item is None:
                celula = _celula("✖  Não cotou", estilo.VERMELHO_CLARO, estilo.VERMELHO)
            else:
                preco = f"{reais(item.preco_final)} / {item.unidade}"
                dica = f"O fornecedor escreveu: {item.descricao} ({item.quantidade:g} {item.unidade})"
                if item.marca:
                    dica += f" | Marca: {item.marca}"
                if item.fator != 1:
                    dica += (
                        f" | Preço no arquivo: {reais(item.preco_unitario)}. "
                        "Aqui já com desconto e impostos."
                    )
                if pendente:
                    celula = _celula(f"?  {preco}", estilo.AMARELO_CLARO, estilo.AMARELO, dica)
                elif menor is not None and precos.get(posicao) == menor:
                    celula = _celula(f"✔  {preco}", estilo.VERDE_CLARO, estilo.VERDE_ESCURO, dica)
                else:
                    celula = _celula(preco, dica=dica)
            tabela.setItem(linha, posicao + 1, celula)

    cabecalho = tabela.horizontalHeader()
    cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    # A coluna do produto é mais larga, e a pessoa pode arrastar para ajustar.
    cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
    cabecalho.resizeSection(0, 360)
    tabela.verticalHeader().setDefaultSectionSize(36)
    return tabela


def _produtos(grupos: list[Grupo], analise: Analise) -> QWidget:
    pagina = QWidget()
    coluna = QVBoxLayout(pagina)
    coluna.setContentsMargins(24, 16, 24, 16)
    coluna.addWidget(tabela_de_produtos(grupos, analise))
    coluna.addWidget(texto(
        "✔ menor preço     ✖ não cotou     ? confirmar se é o mesmo produto     "
        "(passe o mouse sobre um preço para ver como o fornecedor escreveu)",
        "suave",
    ))
    return pagina


# ---------------------------------------------------------------------------
# 4. Fornecedor x fornecedor
# ---------------------------------------------------------------------------


class Duelo(QWidget):
    """Dois fornecedores frente a frente. Troque os nomes e a tabela muda."""

    def __init__(self, grupos: list[Grupo], analise: Analise):
        super().__init__()
        self.grupos, self.analise = grupos, analise
        self.nomes = [nome_curto(r.fornecedor) for r in analise.fornecedores]

        self.a, self.b = QComboBox(), QComboBox()
        for caixa, inicial in [(self.a, 0), (self.b, 1)]:
            caixa.addItems(self.nomes)
            caixa.setCurrentIndex(inicial)
            caixa.setMinimumWidth(220)
            caixa.currentIndexChanged.connect(self.atualizar)

        escolha = QHBoxLayout()
        escolha.addWidget(texto("Comparar", quebrar=False))
        escolha.addWidget(self.a)
        escolha.addWidget(texto("com", quebrar=False))
        escolha.addWidget(self.b)
        escolha.addStretch()

        self.resposta = texto("", "medio")
        self.detalhe = texto("", "suave")
        self.tabela = QTableWidget(0, 4)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        self.tabela.verticalHeader().setDefaultSectionSize(36)
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        cabecalho.resizeSection(0, 360)

        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(24, 16, 24, 16)
        coluna.addLayout(escolha)
        coluna.addWidget(self.resposta)
        coluna.addWidget(self.detalhe)
        coluna.addWidget(self.tabela, stretch=1)
        self.atualizar()

    def atualizar(self) -> None:
        a, b = self.a.currentIndex(), self.b.currentIndex()
        self.tabela.setHorizontalHeaderLabels(
            ["Produto", self.nomes[a], self.nomes[b], "Diferença no total"]
        )
        if a == b:
            self.resposta.setText("Escolha dois fornecedores diferentes.")
            self.detalhe.setText("")
            self.tabela.setRowCount(0)
            return

        c = confrontar(a, b, self.grupos, self.analise)
        if not c.produtos_em_comum:
            self.resposta.setText("Esses dois não cotaram nenhum produto em comum.")
        elif c.mais_barato is None:
            self.resposta.setText("Empate: os dois saem pelo mesmo preço.")
        else:
            self.resposta.setText(
                f"✔  {self.nomes[c.mais_barato]} sai {reais(c.diferenca)} mais em conta."
            )
        self.detalhe.setText(
            f"Nos {c.produtos_em_comum} produtos que os dois cotaram, com frete: "
            f"{self.nomes[a]} {reais(c.total_a)}  |  {self.nomes[b]} {reais(c.total_b)}"
        )

        self.tabela.setRowCount(len(self.grupos))
        for linha, grupo in enumerate(self.grupos):
            # "?" = ainda falta confirmar se é o mesmo produto.
            nome = f"?  {grupo.descricao}" if grupo.situacao == PENDENTE else grupo.descricao
            self.tabela.setItem(linha, 0, _celula(nome, dica=grupo.descricao))
            precos = precos_comparaveis(grupo)
            comparavel = a in precos and b in precos
            for coluna, eu, outro in [(1, a, b), (2, b, a)]:
                item = grupo.itens.get(eu)
                if item is None:
                    celula = _celula("✖  Não cotou", estilo.VERMELHO_CLARO, estilo.VERMELHO)
                elif comparavel and precos[eu] < precos[outro]:
                    celula = _celula(
                        f"✔  {reais(item.preco_final)} / {item.unidade}",
                        estilo.VERDE_CLARO, estilo.VERDE_ESCURO,
                    )
                else:
                    celula = _celula(f"{reais(item.preco_final)} / {item.unidade}")
                self.tabela.setItem(linha, coluna, celula)
            if comparavel:
                quantidade = referencia(grupo)[1]
                diferenca = reais(abs(precos[a] - precos[b]) * quantidade)
            else:
                diferenca = "—"
            self.tabela.setItem(linha, 3, _celula(diferenca))


# ---------------------------------------------------------------------------
# 5. Função que a tela principal usa
# ---------------------------------------------------------------------------


def montar_comparacao(
    cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise, indicadores: Indicadores
) -> QTabWidget:
    abas = QTabWidget()
    abas.addTab(_resumo(cotacoes, grupos, analise, indicadores), "Resumo")
    abas.addTab(_produtos(grupos, analise), "Produto por produto")
    abas.addTab(Duelo(grupos, analise), "Fornecedor x fornecedor")
    return abas
