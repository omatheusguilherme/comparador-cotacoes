"""Exporta a comparação em Excel, PDF ou CSV.

A pessoa escolhe O QUE exportar (completo, item por item ou fornecedor x
fornecedor) e EM QUE formato, que é decidido pelo final do nome do arquivo.
"""

import csv
import io
from html import escape
from pathlib import Path

from openpyxl import Workbook
from PySide6.QtCore import QBuffer, QIODevice, QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

from comparador.saida import tabelas
from comparador.motor.analise import Analise, reais
from comparador.motor.equivalencia import Grupo
from comparador.motor.indicadores import calcular_indicadores, o_que_conferir
from comparador.motor.leitura import Cotacao
from comparador.saida.relatorio import ErroDeExportacao, aba_de_tabelas, exportar_mapa, salvar_com_aviso
from comparador.saida.tabelas import Reais, Tabela
from comparador.saida.temas import TEMA_PADRAO, TEMAS

COMPLETO = "completo"
ITENS = "itens"
FORNECEDORES = "fornecedores"

FORMATOS = [".xlsx", ".pdf", ".csv"]


def _escolher_tabelas(conteudo, cotacoes, grupos, analise, indicadores) -> list[Tabela]:
    lista = []
    if conteudo in (COMPLETO, FORNECEDORES):
        lista.append(tabelas.fornecedores_lado_a_lado(cotacoes, analise, indicadores))
        lista.append(tabelas.um_contra_um(grupos, analise))
    if conteudo in (COMPLETO, ITENS):
        lista.append(tabelas.item_por_item(grupos, analise))
    return lista


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


def _para_csv(valor) -> str:
    if isinstance(valor, Reais):
        return f"{valor:.2f}".replace(".", ",")  # o Excel em português usa vírgula
    texto = str(valor)
    # Segurança: texto começando assim viraria fórmula ao abrir no Excel.
    if texto.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + texto
    return texto


def _csv(lista: list[Tabela]) -> bytes:
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=";")
    for tabela in lista:
        escritor.writerow([tabela.titulo])
        escritor.writerow(map(_para_csv, tabela.colunas))
        for linha in tabela.linhas:
            escritor.writerow(map(_para_csv, linha))
        escritor.writerow([])
    return saida.getvalue().encode("utf-8-sig")  # com isso o Excel lê os acentos


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _tabela_em_html(tabela: Tabela) -> str:
    def celula(valor):
        texto = reais(valor) if isinstance(valor, Reais) else str(valor)
        return f"<td>{escape(texto)}</td>"

    cabecalho = "".join(f"<th>{escape(c)}</th>" for c in tabela.colunas)
    linhas = "".join(f"<tr>{''.join(map(celula, linha))}</tr>" for linha in tabela.linhas)
    nota = f"<p><i>{escape(tabela.nota)}</i></p>" if tabela.nota else ""
    return (
        f"<h2>{escape(tabela.titulo)}</h2>"
        '<table width="100%" border="1" cellspacing="0" cellpadding="3" '
        'style="border-color:#D5DBE1">'
        f'<tr style="background:#14543F; color:white">{cabecalho}</tr>{linhas}</table>{nota}'
    )


def _pdf(lista: list[Tabela], cotacoes, grupos, analise, indicadores) -> bytes:
    partes = ["<h1 style='color:#14543F'>Comparação de cotações</h1>"]
    if indicadores.notas:
        melhor = indicadores.notas[0]
        nome = analise.fornecedores[melhor.cotacao].fornecedor
        partes.append(
            f"<p><b>Melhor custo-benefício: {escape(nome)} "
            f"(nota {melhor.total} de 100)</b></p>"
        )
        if indicadores.ressalva:
            partes.append(f"<p>! {escape(indicadores.ressalva)}</p>")
    partes += [_tabela_em_html(t) for t in lista]
    avisos = o_que_conferir(grupos, analise)
    if avisos:
        partes.append("<h2>Antes de fechar, confira</h2>")
        partes += [f"<p>{escape(a)}</p>" for a in avisos]

    memoria = QBuffer()
    memoria.open(QIODevice.OpenModeFlag.WriteOnly)
    escritor = QPdfWriter(memoria)
    escritor.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    escritor.setPageOrientation(QPageLayout.Orientation.Landscape)
    escritor.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter)
    documento = QTextDocument()
    documento.setHtml(
        "<body style='font-family:Segoe UI; font-size:8pt'>" + "".join(partes) + "</body>"
    )
    documento.print_(escritor)
    memoria.close()
    return bytes(memoria.data())


# ---------------------------------------------------------------------------
# Função que a tela usa
# ---------------------------------------------------------------------------


def exportar(
    cotacoes: list[Cotacao],
    grupos: list[Grupo],
    analise: Analise,
    destino: str | Path,
    conteudo: str = COMPLETO,
) -> Path:
    destino = Path(destino)
    formato = destino.suffix.lower()
    if formato not in FORMATOS:
        raise ErroDeExportacao("Escolha um arquivo .xlsx, .pdf ou .csv.")
    # O programa nunca altera os arquivos originais.
    if destino.resolve() in {c.arquivo.resolve() for c in cotacoes}:
        raise ErroDeExportacao(f"'{destino.name}' é uma das cotações originais. Escolha outro nome.")

    if formato == ".xlsx" and conteudo == COMPLETO:
        return exportar_mapa(cotacoes, grupos, analise, destino)

    indicadores = calcular_indicadores(cotacoes, grupos, analise)
    lista = _escolher_tabelas(conteudo, cotacoes, grupos, analise, indicadores)

    if formato == ".xlsx":
        planilha = Workbook()
        planilha.active.title = (
            "Item por item" if conteudo == ITENS else "Fornecedor x fornecedor"
        )
        aba_de_tabelas(planilha.active, lista, TEMAS[TEMA_PADRAO])
        salvar_com_aviso(destino, planilha.save)
    else:
        if formato == ".pdf":
            dados = _pdf(lista, cotacoes, grupos, analise, indicadores)
        else:
            dados = _csv(lista)
        salvar_com_aviso(destino, lambda caminho: caminho.write_bytes(dados))
    return destino
