"""Testes dos campos novos: validade, impostos, desconto, frete, pedido mínimo etc."""

from datetime import date

import pytest
from openpyxl import Workbook, load_workbook

from comparador.motor.analise import analisar
from comparador.motor.equivalencia import casar_itens
from comparador.motor.indicadores import calcular_indicadores
from comparador.motor.leitura import ler_cotacao
from comparador.saida.modelo import criar_modelo

HOJE = date(2026, 12, 11)


def criar(pasta, nome, preco=10.0, marca="", **condicoes):
    """Uma cotação de um item só: 100 sacos de cimento."""
    planilha = Workbook()
    itens = planilha.active
    itens.title = "itens"
    itens.append(["descricao", "unidade", "quantidade", "preco_unitario", "marca"])
    itens.append(["Cimento CP II 50kg", "SC", 100, preco, marca])
    aba = planilha.create_sheet("condicoes")
    aba.append(["campo", "valor"])
    base = {"fornecedor": nome, "prazo_entrega_dias": 5, "frete": 0,
            "condicao_pagamento": "30 dias"}
    for campo, valor in {**base, **condicoes}.items():
        aba.append([campo, valor])
    caminho = pasta / f"{nome}.xlsx"
    planilha.save(caminho)
    return ler_cotacao(caminho)


def comparar(*cotacoes):
    grupos = casar_itens(list(cotacoes))
    analise = analisar(list(cotacoes), grupos, HOJE)
    return analise, calcular_indicadores(list(cotacoes), grupos, analise)


def test_le_todos_os_campos(tmp_path):
    c = criar(tmp_path, "A", marca="Forte", validade_proposta="31/01/2027", tipo_frete="fob",
              impostos_percentual="5%", desconto_percentual=2, pedido_minimo="R$ 1.500,00",
              garantia_meses=12)
    assert c.validade == date(2027, 1, 31)
    assert c.tipo_frete == "FOB"
    assert (c.impostos_percentual, c.desconto_percentual) == (5, 2)
    assert c.pedido_minimo == 1500
    assert c.garantia_meses == 12
    assert c.itens[0].marca == "Forte"


def test_sem_os_campos_nada_muda(tmp_path):
    c = criar(tmp_path, "A")
    assert c.itens[0].preco_final == 10
    assert c.validade is None and c.pedido_minimo is None
    assert not c.problemas


def test_imposto_por_fora_pode_mudar_quem_e_o_mais_barato(tmp_path):
    a = criar(tmp_path, "A", preco=10.0, impostos_percentual=10)  # sai 11,00
    b = criar(tmp_path, "B", preco=10.5)
    analise, _ = comparar(a, b)
    assert analise.mais_barata == [1]
    assert analise.fornecedores[0].total == pytest.approx(1100)


def test_desconto_entra_no_preco(tmp_path):
    c = criar(tmp_path, "A", preco=10.0, desconto_percentual=10)
    assert c.itens[0].preco_final == pytest.approx(9)
    assert c.itens[0].preco_unitario == 10  # o original continua guardado


def test_porcentagem_do_excel(tmp_path):
    c = criar(tmp_path, "A", impostos_percentual=0.05)  # célula formatada como 5%
    assert c.impostos_percentual == 5
    assert any("5%" in p.mensagem for p in c.problemas)


def test_valores_errados_viram_problema(tmp_path):
    c = criar(tmp_path, "A", validade_proposta="semana que vem", tipo_frete="grátis",
              desconto_percentual=150, pedido_minimo=-1)
    assert len(c.problemas) == 4
    assert c.itens[0].preco_final == 10


def test_proposta_vencida_gera_aviso(tmp_path):
    a = criar(tmp_path, "A", preco=9, validade_proposta="01/12/2026")
    b = criar(tmp_path, "B", preco=10, validade_proposta="13/12/2026")
    analise, indicadores = comparar(a, b)
    assert analise.vencidas == [0]
    assert "vencida" in indicadores.ressalva
    assert any("vence em 13/12/2026" in frase for _, frase in analise.avisos_condicoes)


def test_frete_cif_vazio_e_zero_e_fob_sem_valor_avisa(tmp_path):
    cif = criar(tmp_path, "A", tipo_frete="CIF", frete=None)
    fob = criar(tmp_path, "B", tipo_frete="FOB", frete=None)
    assert cif.frete == 0 and not cif.problemas
    analise, _ = comparar(cif, fob)
    assert any(i == 1 and "FOB" in frase for i, frase in analise.avisos_condicoes)


def test_pedido_minimo_nao_alcancado_nao_entra_na_compra(tmp_path):
    barato = criar(tmp_path, "A", preco=9, pedido_minimo=5000)  # compra seria de 900
    caro = criar(tmp_path, "B", preco=10)
    analise, indicadores = comparar(barato, caro)
    assert list(indicadores.plano.melhor.produtos) == [1]
    assert any("pedido mínimo" in frase for _, frase in analise.avisos_condicoes)


def test_modelo_tem_o_formato_que_o_programa_le(tmp_path):
    modelo = criar_modelo(tmp_path / "modelo")
    planilha = load_workbook(modelo)
    assert planilha.sheetnames == ["itens", "condicoes", "como preencher"]
    planilha["itens"].append(["Areia", "M3", 2, 130])
    planilha["condicoes"]["B2"] = "Loja Teste"
    planilha.save(modelo)
    c = ler_cotacao(modelo)
    assert c.fornecedor == "Loja Teste" and len(c.itens) == 1
