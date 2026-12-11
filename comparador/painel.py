"""A aba "Painel" da planilha: a resposta primeiro, os detalhes depois.

De cima para baixo, ela responde às perguntas de quem vai comprar:
1. Onde vale mais a pena comprar?
2. Quem ganha em cada coisa?
3. Como os fornecedores se saem, lado a lado?
4. Vale a pena dividir a compra?
5. O que preciso conferir antes de fechar?

Acessibilidade: letras claras em fundo escuro, frases simples e símbolos
(✔ ! ?) junto das cores, para quem não distingue bem as cores.
"""

from math import ceil

from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.hyperlink import Hyperlink

from comparador.analise import Analise, reais
from comparador.equivalencia import PENDENTE, Grupo
from comparador.indicadores import PESOS, Indicadores, nome_curto
from comparador.temas import Tema

PRIMEIRA = 2  # coluna B (a coluna A é só uma margem)
LARGURA = 12  # quantas colunas o conteúdo ocupa
LETRAS_POR_COLUNA = 11
BRANCO = "FFFFFF"
SUAVE = "A9C2BB"  # texto secundário
AMARELO = "FFD166"  # cuidados


# ---------------------------------------------------------------------------
# 1. Peças para montar a tela
# ---------------------------------------------------------------------------


def _bloco(aba, linha, coluna, largura, texto, fundo, cor=BRANCO, tamanho=11,
           negrito=False, alinhar="left", borda=None):
    """Um retângulo com texto, ocupando `largura` colunas."""
    for c in range(coluna, coluna + largura):
        aba.cell(linha, c).fill = PatternFill("solid", start_color=fundo)
    celula = aba.cell(linha, coluna, texto)
    if isinstance(texto, str):
        celula.data_type = "s"  # texto do fornecedor nunca vira fórmula
    celula.font = Font(name="Segoe UI", size=tamanho, bold=negrito, color=cor)
    celula.alignment = Alignment(
        horizontal=alinhar, vertical="center", wrap_text=True,
        indent=1 if alinhar == "left" else 0,
    )
    if borda:
        celula.border = borda
    if largura > 1:
        aba.merge_cells(
            start_row=linha, start_column=coluna, end_row=linha, end_column=coluna + largura - 1
        )
    return celula


def _quantas_linhas(texto: str, largura: int) -> int:
    """O Excel não ajusta a altura de células juntas, então calculamos."""
    por_linha = largura * LETRAS_POR_COLUNA
    return sum(max(1, ceil(len(parte) / por_linha)) for parte in texto.split("\n"))


def _fileira(aba, linha, celulas, tema: Tema, fundo=None, tamanho=11, negrito=False,
             alinhar="left") -> int:
    """Uma linha de tabela. `celulas` = [(largura, texto, cor), ...].

    Devolve o número da próxima linha livre.
    """
    separador = Border(bottom=Side(style="medium", color=tema.noite))
    coluna, linhas = PRIMEIRA, 1
    for largura, texto, cor in celulas:
        _bloco(aba, linha, coluna, largura, texto, fundo or tema.cartao, cor, tamanho,
               negrito, alinhar, separador)
        linhas = max(linhas, _quantas_linhas(texto, largura))
        coluna += largura
    aba.row_dimensions[linha].height = linhas * tamanho * 1.6 + 10
    return linha + 1


def _texto_corrido(aba, linha, texto, tema, cor=BRANCO, fundo=None, tamanho=11) -> int:
    return _fileira(aba, linha, [(LARGURA, texto, cor)], tema, fundo, tamanho)


def _secao(aba, linha, titulo, tema) -> int:
    """Um espaço e o título da próxima parte."""
    aba.row_dimensions[linha].height = 18
    linha += 1
    _bloco(aba, linha, PRIMEIRA, LARGURA, titulo, tema.noite, tema.neon, 13, True)
    aba.row_dimensions[linha].height = 28
    return linha + 1


# ---------------------------------------------------------------------------
# 2. As partes do painel
# ---------------------------------------------------------------------------


def _cabecalho(aba, grupos, analise: Analise, tema) -> int:
    aba.row_dimensions[1].height = 10
    _bloco(aba, 2, PRIMEIRA, LARGURA, "COMPARADOR DE COTAÇÕES", tema.noite, tema.neon, 22, True)
    aba.row_dimensions[2].height = 40

    alertas = len(analise.alertas)
    resumo = (
        f"{len(analise.fornecedores)} fornecedores  •  {len(grupos)} produtos  •  "
        f"{alertas} {'alerta' if alertas == 1 else 'alertas'}"
    )
    _bloco(aba, 3, PRIMEIRA, 8, resumo, tema.noite, SUAVE)
    link = _bloco(aba, 3, PRIMEIRA + 8, 4, "Ver produto por produto  →", tema.cartao,
                  tema.neon, 11, True, "center")
    link.hyperlink = Hyperlink(ref=link.coordinate, location="'Item a item'!A1")
    aba.row_dimensions[3].height = 24
    return 4


def _sugestao(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    """O quadro grande: onde comprar."""
    aba.row_dimensions[linha].height = 12
    linha += 1
    if not indicadores.notas:
        return _texto_corrido(
            aba, linha, "Não dá para sugerir: nenhum produto foi cotado por todos.", tema, AMARELO
        )

    nota = indicadores.notas[0]
    nome = analise.fornecedores[nota.cotacao].fornecedor
    motivos = "    ".join(f"✔ {m}" for m in indicadores.avaliacoes[nota.cotacao].fortes)

    esquerda = [
        ("★  MELHOR CUSTO-BENEFÍCIO", tema.neon, 11, 22),
        (nome, BRANCO, 22, 42),
        (motivos, BRANCO, 11, 18 * _quantas_linhas(motivos, 9) + 12),
    ]
    direita = [("NOTA", SUAVE, 10), (str(nota.total), tema.neon, 30), ("de 100", SUAVE, 10)]
    for (texto, cor, tamanho, altura), (valor, cor_valor, tamanho_valor) in zip(esquerda, direita):
        _bloco(aba, linha, PRIMEIRA, 9, texto, tema.cartao, cor, tamanho, True)
        _bloco(aba, linha, PRIMEIRA + 9, 3, valor, tema.cartao, cor_valor, tamanho_valor,
               True, "center")
        aba.row_dimensions[linha].height = altura
        linha += 1

    if indicadores.ressalva:
        linha = _texto_corrido(aba, linha, "!  " + indicadores.ressalva, tema, AMARELO)
    return linha


def _cartoes(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    """Quatro respostas rápidas."""
    fornecedores = analise.fornecedores

    def quem(posicoes):
        return " e ".join(nome_curto(fornecedores[i].fornecedor) for i in posicoes) or "—"

    barata = analise.mais_barata
    rapida = analise.entrega_mais_rapida
    completa = analise.mais_completa
    economia = indicadores.plano.economia
    total_de_itens = len(indicadores.produtos)

    cartoes = [
        (
            "MENOR PREÇO",
            quem(barata),
            reais(fornecedores[barata[0]].total_para_comparar) if barata else "",
        ),
        (
            "ENTREGA MAIS RÁPIDA",
            quem(rapida),
            f"{fornecedores[rapida[0]].prazo_entrega_dias} dias" if rapida else "",
        ),
        (
            "MAIS COMPLETA",
            quem(completa),
            f"{total_de_itens - len(fornecedores[completa[0]].faltando)} de "
            f"{total_de_itens} produtos" if completa else "",
        ),
        (
            "DIVIDINDO A COMPRA",
            reais(economia) if economia > 0 else "—",
            "de economia" if economia > 0 else "veja abaixo",
        ),
    ]

    aba.row_dimensions[linha].height = 12
    linha += 1
    lado = Side(style="thick", color=tema.noite)
    estilos = [(SUAVE, 10, 24), (BRANCO, 15, 30), (tema.neon, 10, 22)]
    for parte, (cor, tamanho, altura) in enumerate(estilos):
        for numero, cartao in enumerate(cartoes):
            _bloco(aba, linha, PRIMEIRA + numero * 3, 3, cartao[parte], tema.cartao, cor,
                   tamanho, True, "center", Border(left=lado, right=lado))
        aba.row_dimensions[linha].height = altura
        linha += 1
    return linha


def _ranking(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    """Os fornecedores lado a lado, do melhor para o pior."""
    if not indicadores.notas:
        return linha
    linha = _secao(aba, linha, "RANKING", tema)
    titulos = [(3, "Fornecedor"), (3, "Nota"), (2, "Preço com frete *"), (1, "Itens"),
               (1, "Entrega"), (2, "Pagamento")]
    linha = _fileira(aba, linha, [(n, t, SUAVE) for n, t in titulos], tema, tema.noite, 10, True)

    total_de_itens = len(indicadores.produtos)
    for lugar, nota in enumerate(indicadores.notas, start=1):
        resumo = analise.fornecedores[nota.cotacao]
        cheios = round(nota.total / 10)
        barra = "█" * cheios + "░" * (10 - cheios)
        prazo = resumo.prazo_entrega_dias
        pagamento = indicadores.pagamentos[nota.cotacao]
        cor = tema.neon if lugar == 1 else BRANCO
        linha = _fileira(aba, linha, [
            (3, f"{lugar}º  {nome_curto(resumo.fornecedor)}", cor),
            (3, f"{barra}  {nota.total}", cor),
            (2, reais(resumo.total_para_comparar), BRANCO),
            (1, f"{total_de_itens - len(resumo.faltando)}/{total_de_itens}", BRANCO),
            (1, "?" if prazo is None else f"{prazo} dias", BRANCO),
            (2, pagamento or "?", BRANCO),
        ], tema)
    return _texto_corrido(
        aba, linha,
        "* Soma só dos produtos que todos cotaram, mais o frete. "
        "Assim quem cota menos coisas não parece mais barato.",
        tema, SUAVE, tema.noite, 10,
    )


def _pontos(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    linha = _secao(aba, linha, "PONTOS FORTES E CUIDADOS", tema)
    ordem = [n.cotacao for n in indicadores.notas] or range(len(analise.fornecedores))
    for i in ordem:
        avaliacao = indicadores.avaliacoes[i]
        linha = _fileira(aba, linha, [
            (3, nome_curto(analise.fornecedores[i].fornecedor), BRANCO),
            (4, "\n".join(f"✔ {p}" for p in avaliacao.fortes) or "—", tema.neon),
            (5, "\n".join(f"! {p}" for p in avaliacao.cuidados) or "—", AMARELO),
        ], tema)
    return linha


def _como_a_nota_e_feita(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    if not indicadores.notas:
        return linha
    linha = _secao(aba, linha, "COMO A NOTA É CALCULADA", tema)
    titulos = [(3, "Fornecedor")] + [
        (2, f"{rotulo} (até {PESOS[chave]})")
        for chave, rotulo in [("preço", "Preço"), ("itens", "Itens"), ("prazo", "Entrega"),
                              ("pagamento", "Pagamento")]
    ] + [(1, "Nota")]
    linha = _fileira(aba, linha, [(n, t, SUAVE) for n, t in titulos], tema, tema.noite, 10, True)
    for nota in indicadores.notas:
        nome = nome_curto(analise.fornecedores[nota.cotacao].fornecedor)
        celulas = [(3, nome, BRANCO)]
        celulas += [(2, f"{nota.pontos[chave]:.0f}", BRANCO) for chave in PESOS]
        celulas.append((1, str(nota.total), tema.neon))
        linha = _fileira(aba, linha, celulas, tema)
    return linha


def _divisao(aba, linha, analise: Analise, indicadores: Indicadores, tema) -> int:
    linha = _secao(aba, linha, "VALE A PENA DIVIDIR A COMPRA?", tema)
    plano = indicadores.plano

    def nomes(compra):
        return " + ".join(nome_curto(analise.fornecedores[i].fornecedor) for i in compra.produtos)

    if plano.melhor is None:
        return _texto_corrido(aba, linha, "Não há produtos para comparar.", tema)

    if plano.um_so and plano.economia <= 0:
        return _texto_corrido(
            aba, linha,
            f"Não. Comprar tudo de {nomes(plano.um_so)} ({reais(plano.um_so.total)}) "
            "é o jeito mais barato.",
            tema,
        )

    if plano.um_so:
        percentual = f"{100 * plano.economia / plano.um_so.total:.1f}".replace(".", ",")
        for textos, cor, tamanho in [
            (["Tudo num fornecedor só", "Dividindo a compra", "Você economiza"], SUAVE, 10),
            ([reais(plano.um_so.total), reais(plano.melhor.total), reais(plano.economia)],
             BRANCO, 16),
            ([nomes(plano.um_so), nomes(plano.melhor), f"{percentual}% a menos"], SUAVE, 11),
        ]:
            cores = [cor, cor, tema.neon if tamanho > 10 else cor]
            linha = _fileira(aba, linha, [(4, t, c) for t, c in zip(textos, cores)], tema,
                             tamanho=tamanho, negrito=True, alinhar="center")
    else:
        linha = _texto_corrido(
            aba, linha,
            "Precisa dividir: nenhum fornecedor tem tudo. O jeito mais barato custa "
            f"{reais(plano.melhor.total)}.",
            tema,
        )

    for i, produtos in plano.melhor.produtos.items():
        nome = nome_curto(analise.fornecedores[i].fornecedor)
        quantos = "1 produto" if len(produtos) == 1 else f"{len(produtos)} produtos"
        linha = _fileira(aba, linha, [
            (3, f"Comprar de {nome}\n({quantos})", tema.neon),
            (9, "  •  ".join(produtos), BRANCO),
        ], tema)
    return _texto_corrido(
        aba, linha, "Os valores já incluem o frete de cada fornecedor usado.", tema, SUAVE,
        tema.noite, 10,
    )


def _conferir(aba, linha, grupos: list[Grupo], analise: Analise, tema) -> int:
    linha = _secao(aba, linha, "ANTES DE FECHAR, CONFIRA", tema)
    avisos = [
        f"!  {nome_curto(analise.fornecedores[a.cotacao].fornecedor)} — {a.produto}: {a.mensagem}"
        for a in analise.alertas
    ]
    for grupo in grupos:
        if grupo.situacao == PENDENTE:
            escritas = "  /  ".join(dict.fromkeys(item.descricao for item in grupo.itens.values()))
            avisos.append(f"?  É o mesmo produto?  {escritas}")
    for aviso in avisos:
        linha = _texto_corrido(aba, linha, aviso, tema, AMARELO, tamanho=10)
    if not avisos:
        linha = _texto_corrido(aba, linha, "✔  Nada para conferir.", tema, tema.neon)
    return linha


# ---------------------------------------------------------------------------
# 3. Montagem
# ---------------------------------------------------------------------------


def _pintar_fundo(aba, ultima_linha: int, tema: Tema) -> None:
    fundo = PatternFill("solid", start_color=tema.noite)
    for linha in aba.iter_rows(min_row=1, max_row=ultima_linha + 30, max_col=26):
        for celula in linha:
            if not isinstance(celula, MergedCell) and celula.fill.fill_type is None:
                celula.fill = fundo


def montar_painel(
    aba, grupos: list[Grupo], analise: Analise, indicadores: Indicadores, tema: Tema
) -> None:
    aba.title = "Painel"
    aba.sheet_view.showGridLines = False
    aba.sheet_view.zoomScale = 110  # letras maiores
    aba.sheet_properties.tabColor = tema.neon
    aba.column_dimensions["A"].width = 3
    for letra in "BCDEFGHIJKLM":
        aba.column_dimensions[letra].width = 11.5
    aba.column_dimensions["N"].width = 3

    linha = _cabecalho(aba, grupos, analise, tema)
    linha = _sugestao(aba, linha, analise, indicadores, tema)
    linha = _cartoes(aba, linha, analise, indicadores, tema)
    linha = _ranking(aba, linha, analise, indicadores, tema)
    linha = _pontos(aba, linha, analise, indicadores, tema)
    linha = _divisao(aba, linha, analise, indicadores, tema)
    linha = _conferir(aba, linha, grupos, analise, tema)
    linha = _como_a_nota_e_feita(aba, linha, analise, indicadores, tema)
    _pintar_fundo(aba, linha, tema)

    aba.print_area = f"A1:N{linha + 1}"
    aba.page_setup.orientation = "portrait"
    aba.page_setup.paperSize = aba.PAPERSIZE_A4
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.page_setup.fitToHeight = 0
    aba.page_margins.left = aba.page_margins.right = 0.2
    aba.page_margins.top = aba.page_margins.bottom = 0.2
