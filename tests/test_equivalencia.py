"""Testes da etapa 4: casar os itens equivalentes entre fornecedores."""

from pathlib import Path

import pytest

from comparador.motor.equivalencia import (
    CASADO,
    PENDENTE,
    SEM_PAR,
    casar_itens,
    extrair_medidas,
    medidas_compativeis,
    texto_para_comparar,
)
from comparador.motor.leitura import Cotacao, Item, ler_cotacoes

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"


def cotacao(*descricoes):
    """Cria uma cotação de mentira, só com as descrições."""
    itens = [Item(linha, d, "UN", 1, 1) for linha, d in enumerate(descricoes, start=2)]
    return Cotacao(arquivo=Path("teste.xlsx"), itens=itens)


def medidas(descricao):
    return extrair_medidas(texto_para_comparar(descricao))


# --- Medidas ----------------------------------------------------------------


@pytest.mark.parametrize(
    "descricao, esperado",
    [
        ("Parafuso sextavado M8x30 zincado", {"8X30MM"}),
        ("Cimento CP II-32 saco 50kg", {"CPII-32", "50KG"}),
        ('Registro 1.1/2"', {"1+1/2POL"}),
        ("Joelho 90° PVC 25mm", {"90GRAUS", "25MM"}),
        ("Parafuso M8x30 - cx c/100", {"8X30MM"}),  # embalagem não é medida
        ("Areia média lavada", set()),
    ],
)
def test_extrai_medidas(descricao, esperado):
    assert medidas(descricao) == esperado


@pytest.mark.parametrize(
    "um_item, outro_item",
    [
        ("Parafuso M8x30", "Parafuso M8x40"),
        ("Tubo PVC 25mm", "Tubo PVC 32mm"),
        ("Joelho 90°", "Joelho 45°"),
        ("Cimento CP II-32", "Cimento CP IV-32"),
        ('Registro 1/2"', 'Registro 1.1/2"'),
        ("Brita 1", "Brita 2"),
    ],
)
def test_medidas_diferentes_nao_combinam(um_item, outro_item):
    assert not medidas_compativeis(medidas(um_item), medidas(outro_item))


@pytest.mark.parametrize(
    "um_item, outro_item",
    [
        ("Tubo PVC 25mm 6m", "Tubo PVC 25mm"),  # um não informou o comprimento
        ("Joelho 90 PVC 25", "Joelho 90° PVC 25mm"),  # "25" sem unidade não conflita
        ("Areia média", "Areia média lavada"),  # sem medidas
    ],
)
def test_informacao_a_menos_nao_e_conflito(um_item, outro_item):
    assert medidas_compativeis(medidas(um_item), medidas(outro_item))


# --- Casamento --------------------------------------------------------------


def test_casa_nomes_diferentes_do_mesmo_produto():
    grupos = casar_itens(
        [
            cotacao("Parafuso sextavado 8x30mm zincado"),
            cotacao("PARAF SEXT M8X30 ZB"),
        ]
    )
    assert len(grupos) == 1
    assert grupos[0].situacao == CASADO
    assert set(grupos[0].itens) == {0, 1}


def test_texto_quase_igual_com_medida_diferente_nao_casa():
    grupos = casar_itens(
        [
            cotacao("Parafuso sextavado M8x30 zincado"),
            cotacao("Parafuso sextavado M8x40 zincado"),
        ]
    )
    assert [g.situacao for g in grupos] == [SEM_PAR, SEM_PAR]


def test_produtos_diferentes_nao_casam():
    grupos = casar_itens([cotacao("Areia média lavada"), cotacao("Arame recozido 18")])
    assert len(grupos) == 2


def test_parecido_mas_nao_igual_fica_pendente():
    grupos = casar_itens([cotacao("Luva de raspa cano curto"), cotacao("Luva raspa punho curto")])
    assert len(grupos) == 1
    assert grupos[0].situacao == PENDENTE


def test_fica_com_o_par_mais_parecido():
    """Beta tem um item igual ao da Alfa e outro só parecido."""
    grupos = casar_itens(
        [
            cotacao("Luva de raspa cano curto"),
            cotacao("Luva raspa punho curto", "Luva de raspa cano curto"),
        ]
    )
    juntos = [g for g in grupos if len(g.itens) == 2]
    assert len(juntos) == 1
    assert juntos[0].itens[1].descricao == "Luva de raspa cano curto"
    assert juntos[0].situacao == CASADO


def test_nunca_junta_dois_itens_da_mesma_cotacao():
    grupos = casar_itens([cotacao("Areia média lavada", "Areia media lavada fina")])
    assert len(grupos) == 2


def test_todos_do_grupo_precisam_combinar_entre_si():
    """A combina com B e B com C, mas A e C têm medidas diferentes."""
    grupos = casar_itens(
        [
            cotacao("Tubo PVC 25mm 6m"),
            cotacao("Tubo PVC 25mm"),
            cotacao("Tubo PVC 25mm 3m"),
        ]
    )
    for grupo in grupos:
        assert not {0, 2} <= set(grupo.itens)


def test_sem_cotacoes():
    assert casar_itens([]) == []


# --- Cotações de exemplo ----------------------------------------------------


@pytest.fixture
def grupos_exemplo():
    return casar_itens(ler_cotacoes(sorted(PASTA_EXEMPLOS.glob("*.xlsx"))))


def test_exemplos_viram_10_produtos(grupos_exemplo):
    assert len(grupos_exemplo) == 10


def test_exemplos_cada_item_aparece_uma_vez(grupos_exemplo):
    usados = [id(item) for grupo in grupos_exemplo for item in grupo.itens.values()]
    assert len(usados) == len(set(usados)) == 10 + 8 + 9


def test_exemplos_casam_o_parafuso_certo(grupos_exemplo):
    parafuso = next(g for g in grupos_exemplo if "8x30" in g.descricao)
    assert parafuso.situacao == CASADO
    assert parafuso.itens[1].descricao == "PARAF SEXT M8X30 ZB"
    assert parafuso.itens[2].descricao.startswith("Paraf. sext. M8 x 30")


def test_exemplos_quem_nao_cotou(grupos_exemplo):
    """Beta não cotou brita nem luva; Gama não cotou areia."""
    faltando = {g.descricao: set(range(3)) - set(g.itens) for g in grupos_exemplo}
    assert faltando["Brita 1"] == {1}
    assert faltando["Luva de raspa cano curto"] == {1}
    assert faltando["Areia média lavada"] == {2}


def test_exemplos_pendentes(grupos_exemplo):
    pendentes = {g.descricao for g in grupos_exemplo if g.situacao == PENDENTE}
    assert pendentes == {"Arame recozido 18 BWG", "Luva de raspa cano curto"}
