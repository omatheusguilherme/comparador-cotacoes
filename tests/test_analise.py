"""Testes da etapa 5: totais, cobertura, destaques e alertas."""

from pathlib import Path

import pytest

from comparador.motor.analise import PRECO, QUANTIDADE, UNIDADE, analisar
from comparador.motor.equivalencia import CASADO, PENDENTE, SEM_PAR, Grupo, casar_itens
from comparador.motor.leitura import Cotacao, Item, ler_cotacoes

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"


def item(preco, quantidade=1, unidade="UN", descricao="Produto"):
    return Item(2, descricao, unidade, quantidade, preco)


def grupo(*itens, situacao=CASADO):
    """Um produto. A posição na lista é o fornecedor; None = não cotou."""
    cotados = {posicao: i for posicao, i in enumerate(itens) if i is not None}
    return Grupo(cotados, situacao, None)


def cotacoes(quantas, **condicoes):
    return [
        Cotacao(arquivo=Path("teste.xlsx"), fornecedor=f"F{i}", **condicoes)
        for i in range(quantas)
    ]


def tipos(analise):
    return [(alerta.tipo, alerta.cotacao) for alerta in analise.alertas]


# --- Totais e cobertura -----------------------------------------------------


def test_total_e_total_dos_itens_em_comum():
    grupos = [
        grupo(item(10, quantidade=2), item(12, quantidade=2)),
        grupo(item(100), None, situacao=SEM_PAR),
    ]
    alfa, beta = analisar(cotacoes(2), grupos).fornecedores
    assert (alfa.total, alfa.total_comum) == (120, 20)
    assert (beta.total, beta.total_comum) == (24, 24)


def test_cobertura_e_itens_faltando():
    grupos = [
        grupo(item(1, descricao="Areia"), item(1)),
        grupo(item(1, descricao="Brita"), None, situacao=SEM_PAR),
    ]
    alfa, beta = analisar(cotacoes(2), grupos).fornecedores
    assert (alfa.cobertura, alfa.faltando) == (100, [])
    assert (beta.cobertura, beta.faltando) == (50, ["Brita"])


def test_pendente_entra_no_total_mas_marcado():
    grupos = [grupo(item(10), item(12)), grupo(item(5), item(6), situacao=PENDENTE)]
    alfa = analisar(cotacoes(2), grupos).fornecedores[0]
    assert alfa.total == alfa.total_comum == 15
    assert alfa.total_pendente == 5
    assert alfa.pendentes == ["Produto"]


# --- Destaques --------------------------------------------------------------


def test_quem_cota_menos_itens_nao_vira_o_mais_barato():
    grupos = [
        grupo(item(10), item(11)),
        grupo(item(500), None, situacao=SEM_PAR),
    ]
    analise = analisar(cotacoes(2), grupos)
    assert analise.mais_barata == [0]
    assert analise.mais_cara == [1]


def test_frete_entra_na_escolha_do_mais_barato():
    lista = cotacoes(2)
    lista[0].frete = 50
    lista[1].frete = 0
    analise = analisar(lista, [grupo(item(10), item(12))])
    assert analise.mais_barata == [1]


def test_empate():
    analise = analisar(cotacoes(2), [grupo(item(10), item(10))])
    assert analise.mais_barata == [0, 1]


def test_sem_item_em_comum_nao_aponta_o_mais_barato():
    grupos = [grupo(item(10), None), grupo(None, item(12))]
    analise = analisar(cotacoes(2), grupos)
    assert analise.mais_barata == []
    assert analise.mais_cara == []


def test_entrega_mais_rapida_ignora_quem_nao_informou():
    lista = cotacoes(3)
    lista[0].prazo_entrega_dias = None
    lista[1].prazo_entrega_dias = 10
    lista[2].prazo_entrega_dias = 4
    assert analisar(lista, []).entrega_mais_rapida == [2]


def test_sem_cotacoes():
    analise = analisar([], [])
    assert analise.fornecedores == []
    assert analise.alertas == []


# --- Alerta de preço --------------------------------------------------------


@pytest.mark.parametrize(
    "precos, quem",
    [
        ((19.8, 18.5, 198), [2]),  # 10x acima
        ((19.8, 18.5, 1.9), [2]),  # 10x abaixo
        ((10, 12, 15), []),  # diferença normal
        ((10, 100), [1]),  # só dois preços: avisa no maior
        ((10, 20), []),
    ],
)
def test_preco_fora_do_padrao(precos, quem):
    analise = analisar(cotacoes(len(precos)), [grupo(*[item(p) for p in precos])])
    assert tipos(analise) == [(PRECO, i) for i in quem]


# --- Alerta de unidade e quantidade -----------------------------------------


def test_unidade_diferente_nao_vira_alerta_de_preco():
    """Uma caixa a R$ 40 não é "preço errado" perto da unidade a R$ 0,40."""
    caixa = item(40, quantidade=5, unidade="CX")
    unidades = item(0.40, quantidade=500)
    analise = analisar(cotacoes(3), [grupo(unidades, unidades, caixa)])
    assert tipos(analise) == [(UNIDADE, 2)]


def test_quantidade_diferente():
    grupos = [grupo(item(1, quantidade=100), item(1, quantidade=80), item(1, quantidade=100))]
    assert tipos(analisar(cotacoes(3), grupos)) == [(QUANTIDADE, 1)]


def test_pc_e_un_sao_a_mesma_unidade():
    grupos = [grupo(item(1, unidade="UN"), item(1, unidade="PC"), item(1, unidade="PÇ"))]
    assert analisar(cotacoes(3), grupos).alertas == []


def test_alerta_de_grupo_pendente_vem_marcado():
    grupos = [grupo(item(10), item(10), item(100), situacao=PENDENTE)]
    assert analisar(cotacoes(3), grupos).alertas[0].pendente


# --- Cotações de exemplo ----------------------------------------------------

ALFA, BETA, GAMA = 0, 1, 2


@pytest.fixture
def exemplo():
    lista = ler_cotacoes(sorted(PASTA_EXEMPLOS.glob("*.xlsx")))
    return analisar(lista, casar_itens(lista))


def test_exemplos_totais(exemplo):
    totais = [resumo.total for resumo in exemplo.fornecedores]
    assert totais == pytest.approx([14197.00, 11504.50, 16775.00])


def test_exemplos_itens_em_comum(exemplo):
    """Dos 10 produtos, Beta não cotou 2 e Gama não cotou 1: sobram 7."""
    assert len(exemplo.itens_em_comum) == 7


def test_exemplos_cobertura(exemplo):
    assert [resumo.cobertura for resumo in exemplo.fornecedores] == [100, 80, 90]
    assert exemplo.fornecedores[GAMA].faltando == ["Areia média lavada"]


def test_exemplos_destaques(exemplo):
    assert exemplo.mais_barata == [BETA]
    assert exemplo.mais_cara == [GAMA]
    assert exemplo.entrega_mais_rapida == [GAMA]


def test_exemplos_alertas(exemplo):
    """As duas pegadinhas da Gama, e nenhum alarme falso."""
    assert tipos(exemplo) == [(UNIDADE, GAMA), (PRECO, GAMA)]
    parafuso, arame = exemplo.alertas
    assert "8x30" in parafuso.produto
    assert "Arame" in arame.produto
    assert arame.pendente
