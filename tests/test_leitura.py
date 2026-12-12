"""Testes da etapa 2: leitura e validação das cotações."""

from pathlib import Path

import pytest
from openpyxl import Workbook

from comparador.motor.leitura import AVISO, ERRO, ErroDeLeitura, ler_cotacao, ler_cotacoes

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"
CABECALHO = "descricao;unidade;quantidade;preco_unitario\n"


def criar_csv(pasta, linhas, condicoes=None):
    """Cria um CSV temporário só para o teste."""
    caminho = pasta / "teste.csv"
    caminho.write_text(CABECALHO + linhas, encoding="utf-8")
    if condicoes is not None:
        (pasta / "teste_condicoes.csv").write_text("campo;valor\n" + condicoes, encoding="utf-8")
    return caminho


def mensagens(cotacao, nivel=ERRO, aba="itens"):
    return [p.mensagem for p in cotacao.problemas if p.nivel == nivel and p.aba == aba]


# --- Arquivos de exemplo ----------------------------------------------------


@pytest.mark.parametrize(
    "arquivo, quantos_itens",
    [("cotacao_alfa.xlsx", 10), ("cotacao_beta.xlsx", 8), ("cotacao_gama.xlsx", 9)],
)
def test_le_os_exemplos_sem_problemas(arquivo, quantos_itens):
    cotacao = ler_cotacao(PASTA_EXEMPLOS / arquivo)
    assert len(cotacao.itens) == quantos_itens
    assert cotacao.problemas == []


def test_le_as_condicoes():
    beta = ler_cotacao(PASTA_EXEMPLOS / "cotacao_beta.xlsx")
    assert beta.fornecedor == "Beta Distribuidora (fictício)"
    assert beta.prazo_entrega_dias == 12
    assert beta.frete == 150.0
    assert beta.condicao_pagamento == "à vista"


def test_nao_altera_o_arquivo_original():
    arquivo = PASTA_EXEMPLOS / "cotacao_alfa.xlsx"
    antes = arquivo.read_bytes()
    ler_cotacao(arquivo)
    assert arquivo.read_bytes() == antes


# --- Validação dos itens ----------------------------------------------------


@pytest.mark.parametrize(
    "linha, trecho_esperado",
    [
        ("Cimento;SC;10;", "preço está vazio"),
        ("Cimento;SC;10;a combinar", "texto no lugar de número"),
        ("Cimento;SC;dez;36,90", "texto no lugar de número"),
        ("Cimento;SC;10;1,234.56", "texto no lugar de número"),
        ("Cimento;SC;10;-36,90", "negativo"),
        ("Cimento;SC;-10;36,90", "negativo"),
        ("Cimento;SC;10;0", "zero"),
        (";SC;10;36,90", "descrição está vazia"),
        ("Cimento;SC;10;36;90", "mais colunas"),
    ],
)
def test_linha_com_erro_fica_de_fora(tmp_path, linha, trecho_esperado):
    cotacao = ler_cotacao(criar_csv(tmp_path, linha + "\nAreia;M3;1;100\n"))
    assert [item.descricao for item in cotacao.itens] == ["Areia"]
    assert trecho_esperado in " ".join(mensagens(cotacao))
    assert cotacao.problemas[0].linha == 2


@pytest.mark.parametrize(
    "escrito, esperado",
    [("36,90", 36.9), ("36.90", 36.9), ("R$ 36,90", 36.9), ("1.234,56", 1234.56)],
)
def test_entende_numero_no_formato_brasileiro(tmp_path, escrito, esperado):
    cotacao = ler_cotacao(criar_csv(tmp_path, f"Cimento;SC;10;{escrito}\n"))
    assert cotacao.itens[0].preco_unitario == pytest.approx(esperado)


def test_avisa_quando_o_ponto_pode_confundir(tmp_path):
    cotacao = ler_cotacao(criar_csv(tmp_path, "Parafuso;UN;1.500;0,42\n"))
    assert cotacao.itens[0].quantidade == 1500
    assert "lido como 1500" in mensagens(cotacao, AVISO)[0]


def test_linha_repetida_conta_uma_vez(tmp_path):
    cotacao = ler_cotacao(criar_csv(tmp_path, "Areia;M3;1;100\nAREIA;m3;1;100\n"))
    assert len(cotacao.itens) == 1
    assert "repetida" in mensagens(cotacao, AVISO)[0]


def test_item_repetido_com_preco_diferente_e_erro(tmp_path):
    cotacao = ler_cotacao(criar_csv(tmp_path, "Areia;M3;1;100\nAreia;M3;1;120\n"))
    assert [item.preco_unitario for item in cotacao.itens] == [100]
    assert "diferente da linha 2" in mensagens(cotacao)[0]


def test_ignora_linha_em_branco_e_mantem_a_numeracao(tmp_path):
    cotacao = ler_cotacao(criar_csv(tmp_path, "\nAreia;M3;1;100\n"))
    assert cotacao.itens[0].linha == 3


def test_valida_tambem_no_excel(tmp_path):
    planilha = Workbook()
    aba = planilha.active
    aba.title = "itens"
    aba.append(["descricao", "unidade", "quantidade", "preco_unitario"])
    aba.append(["Cimento", "SC", 10, None])
    aba.append(["Areia", "M3", 1, "N/A"])
    aba.append(["Brita", "M3", 1, -5])
    caminho = tmp_path / "ruim.xlsx"
    planilha.save(caminho)

    cotacao = ler_cotacao(caminho)
    assert cotacao.itens == []
    texto = " ".join(mensagens(cotacao))
    assert "vazio" in texto and "N/A" in texto and "negativo" in texto


# --- Condições --------------------------------------------------------------


def test_csv_com_condicoes(tmp_path):
    condicoes = "fornecedor;Delta\nprazo_entrega_dias;5\nfrete;80,50\ncondicao_pagamento;30 dias\n"
    cotacao = ler_cotacao(criar_csv(tmp_path, "Areia;M3;1;100\n", condicoes))
    assert (cotacao.fornecedor, cotacao.prazo_entrega_dias, cotacao.frete) == ("Delta", 5, 80.5)
    assert cotacao.problemas == []


def test_sem_condicoes_nao_inventa_frete_zero(tmp_path):
    cotacao = ler_cotacao(criar_csv(tmp_path, "Areia;M3;1;100\n"))
    assert cotacao.frete is None
    assert cotacao.prazo_entrega_dias is None
    assert cotacao.fornecedor == "teste"
    assert mensagens(cotacao, AVISO, "condicoes")


def test_condicoes_invalidas(tmp_path):
    condicoes = "fornecedor;Delta\nprazo_entrega_dias;uma semana\nfrete;-10\n"
    cotacao = ler_cotacao(criar_csv(tmp_path, "Areia;M3;1;100\n", condicoes))
    assert cotacao.prazo_entrega_dias is None
    assert cotacao.frete is None
    assert len(mensagens(cotacao, ERRO, "condicoes")) == 2


# --- Arquivos que não dá para usar ------------------------------------------


def test_arquivo_que_nao_existe(tmp_path):
    with pytest.raises(ErroDeLeitura, match="não encontrado"):
        ler_cotacao(tmp_path / "nada.xlsx")


def test_formato_nao_aceito(tmp_path):
    caminho = tmp_path / "cotacao.pdf"
    caminho.write_bytes(b"x")
    with pytest.raises(ErroDeLeitura, match="Formato não aceito"):
        ler_cotacao(caminho)


def test_excel_corrompido(tmp_path):
    caminho = tmp_path / "quebrado.xlsx"
    caminho.write_bytes(b"isto nao e um excel")
    with pytest.raises(ErroDeLeitura, match="Não consegui abrir"):
        ler_cotacao(caminho)


def test_falta_coluna(tmp_path):
    caminho = tmp_path / "teste.csv"
    caminho.write_text("descricao;unidade\nAreia;M3\n", encoding="utf-8")
    with pytest.raises(ErroDeLeitura, match="quantidade, preco_unitario"):
        ler_cotacao(caminho)


def test_no_maximo_cinco_cotacoes():
    with pytest.raises(ErroDeLeitura, match="no máximo 5"):
        ler_cotacoes(["a.xlsx"] * 6)
