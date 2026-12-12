"""Testes da tela. Rodam "no escuro", sem abrir janela de verdade."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QTableWidget, QTabWidget

from comparador.app import Janela
from comparador.interface.painel_tela import Duelo
from comparador.interface.tela_ajuda import ASSUNTOS, link_de_email
from comparador.interface.tela_principal import TelaPrincipal
from comparador.interface.usuario import Usuario, carregar


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_primeira_vez_mostra_boas_vindas_e_salva(app, tmp_path):
    arquivo = tmp_path / "usuario.json"
    janela = Janela(arquivo)
    tela = janela.boas_vindas
    assert janela.telas.currentWidget() is tela

    tela.nome.setText("  Ana  ")
    tela.email.setText("ana@exemplo.com")
    tela.botao.click()

    assert carregar(arquivo) == Usuario("Ana", "ana@exemplo.com")
    assert janela.principal.saudacao.text() == "Olá, Ana"


@pytest.mark.parametrize("nome, email", [("", "ana@exemplo.com"), ("Ana", "ana")])
def test_dados_incompletos_nao_passam(app, tmp_path, nome, email):
    arquivo = tmp_path / "usuario.json"
    janela = Janela(arquivo)
    janela.boas_vindas.nome.setText(nome)
    janela.boas_vindas.email.setText(email)
    janela.boas_vindas.botao.click()

    assert janela.telas.currentWidget() is janela.boas_vindas
    assert janela.boas_vindas.aviso.text().startswith("!")
    assert not arquivo.exists()


def test_na_segunda_vez_vai_direto_para_a_principal(app, tmp_path):
    arquivo = tmp_path / "usuario.json"
    arquivo.write_text('{"nome": "Ana", "email": "ana@exemplo.com"}', encoding="utf-8")
    janela = Janela(arquivo)
    assert janela.telas.currentWidget() is janela.principal


# ---------------------------------------------------------------------------
# Tela principal
# ---------------------------------------------------------------------------

EXEMPLOS = sorted((Path(__file__).parent.parent / "dados_exemplo").glob("cotacao_*.xlsx"))


@pytest.fixture
def principal(app):
    return TelaPrincipal(Usuario("Ana", "ana@exemplo.com"))


def test_com_uma_cotacao_ainda_nao_compara(principal):
    principal.adicionar_arquivos(EXEMPLOS[:1])
    assert len(principal.cotacoes) == 1
    assert not isinstance(principal.corpo, QTabWidget)


def test_com_tres_cotacoes_mostra_a_comparacao(principal):
    principal.adicionar_arquivos(EXEMPLOS)
    assert isinstance(principal.corpo, QTabWidget)
    tabela = principal.corpo.findChild(QTableWidget)
    assert tabela.columnCount() == 4  # produto + 3 fornecedores
    assert principal.aviso.isHidden()


def test_remover_volta_para_o_convite(principal):
    principal.adicionar_arquivos(EXEMPLOS[:2])
    principal.remover(principal.cotacoes[0])
    assert len(principal.cotacoes) == 1
    assert not isinstance(principal.corpo, QTabWidget)


def test_arquivo_repetido_ou_estragado_vira_aviso(principal, tmp_path):
    estragado = tmp_path / "estragado.xlsx"
    estragado.write_text("isto não é um Excel", encoding="utf-8")
    principal.adicionar_arquivos([EXEMPLOS[0], EXEMPLOS[0], estragado, EXEMPLOS[1]])

    assert len(principal.cotacoes) == 2  # as boas entraram
    assert "já foi adicionada" in principal.aviso.text()
    assert "estragado.xlsx" in principal.aviso.text()


def test_no_maximo_cinco(principal, tmp_path):
    copias = []
    for i in range(6):
        copia = tmp_path / f"cotacao_{i}.xlsx"
        copia.write_bytes(EXEMPLOS[0].read_bytes())
        copias.append(copia)
    principal.adicionar_arquivos(copias)

    assert len(principal.cotacoes) == 5
    assert "no máximo 5" in principal.aviso.text()


def test_exportar_so_liga_com_duas_cotacoes(principal):
    assert not principal.botao_exportar.isEnabled()
    principal.adicionar_arquivos(EXEMPLOS[:2])
    assert principal.botao_exportar.isEnabled()


def test_fornecedor_x_fornecedor_muda_com_a_escolha(principal):
    principal.adicionar_arquivos(EXEMPLOS)
    duelo = principal.corpo.findChild(Duelo)
    assert "mais em conta" in duelo.resposta.text()
    duelo.b.setCurrentIndex(0)  # o mesmo dos dois lados
    assert "diferentes" in duelo.resposta.text()


def test_ajuda_passa_por_todos_os_passos(principal):
    principal.abrir_ajuda()
    ajuda = principal.ajuda
    for linha, (assunto, passos) in enumerate(ASSUNTOS.items()):
        ajuda.assuntos.setCurrentRow(linha)
        for numero, (_, _, alvo) in enumerate(passos):
            ajuda.ir_para(numero)
            if alvo is not None:
                ajuda.mostrar()  # não pode dar erro, com ou sem cotações
    ajuda.assuntos.setCurrentRow(len(ASSUNTOS))
    assert ajuda.paginas.currentIndex() == 1  # contato
    assert link_de_email("Oi tudo").endswith("?subject=Oi%20tudo")


def test_meus_dados_atualiza_a_saudacao(principal):
    principal.trocar_usuario(Usuario("Bia", "bia@exemplo.com"))
    assert principal.saudacao.text() == "Olá, Bia"
