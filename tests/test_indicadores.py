"""Testes dos indicadores: nota, compra dividida e comparação por produto."""

from pathlib import Path

import pytest

from comparador.motor.analise import analisar
from comparador.motor.equivalencia import CASADO, Grupo, casar_itens
from comparador.motor.indicadores import calcular_indicadores, dias_para_pagar
from comparador.motor.leitura import Cotacao, Item, ler_cotacoes

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"
ALFA, BETA, GAMA = 0, 1, 2


def calcular(precos, fretes=(0, 0)):
    """Dois fornecedores. `precos` = [(preço do F0, preço do F1), ...] por produto."""
    cotacoes = [
        Cotacao(arquivo=Path("t.xlsx"), fornecedor=f"F{i}", frete=frete,
                prazo_entrega_dias=5, condicao_pagamento="30 dias")
        for i, frete in enumerate(fretes)
    ]
    grupos = [
        Grupo(
            {i: Item(2, f"Produto {n}", "UN", 1, p) for i, p in enumerate(par) if p is not None},
            CASADO,
            None,
        )
        for n, par in enumerate(precos)
    ]
    return calcular_indicadores(cotacoes, grupos, analisar(cotacoes, grupos))


@pytest.fixture
def exemplo():
    cotacoes = ler_cotacoes(sorted(PASTA_EXEMPLOS.glob("cotacao_*.xlsx")))
    grupos = casar_itens(cotacoes)
    return calcular_indicadores(cotacoes, grupos, analisar(cotacoes, grupos))


@pytest.mark.parametrize(
    "texto, dias",
    [
        ("à vista", 0),
        ("A VISTA com 5% de desconto", 0),
        ("30 dias", 30),
        ("30/60/90 dias", 60),
        ("28 DDL", 28),
        ("a combinar", None),
        ("", None),
    ],
)
def test_dias_para_pagar(texto, dias):
    assert dias_para_pagar(texto) == dias


def test_melhor_em_tudo_tira_100():
    notas = calcular([(10, 20)]).notas
    assert (notas[0].cotacao, notas[0].total) == (0, 100)
    assert notas[1].total < 100


def test_dividir_a_compra_quando_compensa():
    plano = calcular([(10, 50), (50, 10)]).plano
    assert plano.um_so.total == 60
    assert plano.melhor.total == 20
    assert plano.economia == 40


def test_nao_divide_se_o_segundo_frete_nao_compensa():
    plano = calcular([(10, 50), (12, 10)], fretes=(30, 30)).plano
    assert len(plano.melhor.produtos) == 1
    assert plano.economia == 0


def test_ninguem_tem_tudo():
    plano = calcular([(10, None), (None, 10)]).plano
    assert plano.um_so is None
    assert plano.melhor.total == 20


def test_sem_produto_em_comum_nao_da_nota():
    assert calcular([(10, None), (None, 10)]).notas == []


def test_exemplos_ranking(exemplo):
    """Beta é a mais barata, mas Alfa ganha no conjunto."""
    assert [(n.cotacao, n.total) for n in exemplo.notas] == [(ALFA, 90), (GAMA, 78), (BETA, 76)]
    assert "Beta" in exemplo.ressalva


def test_exemplos_compra_dividida(exemplo):
    """Brita e luva são mais baratas na Gama, mas o frete dela não compensa."""
    assert exemplo.plano.um_so.total == pytest.approx(14197.00)
    assert exemplo.plano.melhor.total == pytest.approx(13616.50)
    assert set(exemplo.plano.melhor.produtos) == {ALFA, BETA}
    assert exemplo.plano.economia == pytest.approx(580.50)


def test_exemplos_produtos_do_maior_dinheiro_para_o_menor(exemplo):
    valores = [p.em_jogo for p in exemplo.produtos]
    assert valores == sorted(valores, reverse=True)
    arame = exemplo.produtos[0]
    assert "Arame" in arame.nome
    assert "! Preço suspeito, confira" in arame.observacoes


def test_exemplos_pontos_fortes(exemplo):
    assert "Cotou tudo" in exemplo.avaliacoes[ALFA].fortes
    assert "Menor preço total" in exemplo.avaliacoes[BETA].fortes
    assert "Pagamento à vista" in exemplo.avaliacoes[BETA].cuidados
