"""Lê cotações em Excel/CSV e valida os dados.

Os arquivos originais são abertos somente para leitura: nada é alterado.

Formatos aceitos:
- Excel (.xlsx) com as abas "itens" e "condicoes".
- CSV: um arquivo com os itens (ex.: alfa.csv) e, na mesma pasta,
  outro com as condições (ex.: alfa_condicoes.csv), já que CSV não tem abas.

Campos opcionais (se faltarem, o programa funciona igual):
- na aba "itens", a coluna "marca";
- na aba "condicoes": validade_proposta (data), tipo_frete (CIF ou FOB),
  impostos_percentual (impostos que NÃO estão no preço), desconto_percentual,
  pedido_minimo e garantia_meses.

Uso:
    cotacao = ler_cotacao("dados_exemplo/cotacao_alfa.xlsx")
    cotacao.itens      # linhas que passaram na validação
    cotacao.problemas  # o que está errado, e em qual linha
"""

import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook

COLUNAS_ITENS = ["descricao", "unidade", "quantidade", "preco_unitario"]
COLUNAS_CONDICOES = ["campo", "valor"]
MAXIMO_COTACOES = 5

# "erro": a informação foi descartada. "aviso": foi aceita, mas vale conferir.
ERRO = "erro"
AVISO = "aviso"


class ErroDeLeitura(Exception):
    """O arquivo inteiro não pode ser usado (não existe, falta uma aba etc.)."""


@dataclass
class Item:
    """Uma linha válida da cotação."""

    linha: int  # número da linha na planilha, para o usuário achar
    descricao: str
    unidade: str
    quantidade: float
    preco_unitario: float  # como está escrito no arquivo
    marca: str = ""
    fator: float = 1.0  # ajuste do desconto e dos impostos

    @property
    def preco_final(self) -> float:
        """O que se paga de verdade por unidade: é o preço usado nas comparações."""
        return self.preco_unitario * self.fator


@dataclass
class Problema:
    """Algo errado ou suspeito encontrado no arquivo."""

    nivel: str  # ERRO ou AVISO
    aba: str  # "itens" ou "condicoes"
    linha: int | None
    mensagem: str


@dataclass
class Cotacao:
    """Tudo o que foi lido de um arquivo."""

    arquivo: Path
    fornecedor: str = ""
    prazo_entrega_dias: int | None = None  # None = não informado
    frete: float | None = None  # None = não informado (diferente de zero!)
    condicao_pagamento: str = ""
    validade: date | None = None  # até quando o preço vale
    tipo_frete: str = ""  # "CIF" (fornecedor paga), "FOB" (comprador paga) ou ""
    impostos_percentual: float = 0  # impostos por fora, a somar no preço
    desconto_percentual: float = 0
    pedido_minimo: float | None = None
    garantia_meses: int | None = None
    itens: list[Item] = field(default_factory=list)
    problemas: list[Problema] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. Abrir o arquivo e transformar em "lista de linhas"
# ---------------------------------------------------------------------------


def _ler_excel(caminho: Path) -> tuple[list, list | None]:
    """Devolve as linhas das abas 'itens' e 'condicoes'."""
    try:
        # read_only=True: não altera o arquivo.
        # data_only=True: pega o resultado das fórmulas, não a fórmula.
        planilha = load_workbook(caminho, read_only=True, data_only=True)
    except Exception as erro:
        raise ErroDeLeitura(
            f"Não consegui abrir '{caminho.name}'. O arquivo pode estar corrompido "
            "ou não ser um Excel de verdade."
        ) from erro

    try:
        # Aceita "Itens", "ITENS", "itens "...
        abas = {nome.strip().lower(): nome for nome in planilha.sheetnames}
        if "itens" not in abas:
            raise ErroDeLeitura(f"'{caminho.name}' não tem a aba \"itens\".")

        def linhas(nome):
            return [list(linha) for linha in planilha[abas[nome]].iter_rows(values_only=True)]

        condicoes = linhas("condicoes") if "condicoes" in abas else None
        return linhas("itens"), condicoes
    finally:
        planilha.close()


def _ler_csv(caminho: Path) -> list:
    """Devolve as linhas de um CSV."""
    conteudo = caminho.read_bytes()
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        # O Excel em português costuma salvar CSV nesta outra codificação.
        texto = conteudo.decode("cp1252", errors="replace")

    # No Brasil o separador costuma ser ";", porque a vírgula é o decimal.
    primeira_linha = texto.split("\n", 1)[0]
    separador = ";" if ";" in primeira_linha else ","
    return list(csv.reader(io.StringIO(texto, newline=""), delimiter=separador))


# ---------------------------------------------------------------------------
# 2. Entender o valor de cada célula
# ---------------------------------------------------------------------------


def _texto(valor) -> str:
    """Converte a célula em texto sem espaços sobrando. Célula vazia vira ""."""
    if valor is None:
        return ""
    return " ".join(str(valor).split())


def _numero(valor) -> tuple[float | None, str | None]:
    """Tenta entender a célula como número.

    Devolve (numero, None) se deu certo, ou (None, motivo) se não deu.
    Aceita o jeito brasileiro de escrever: "1.234,56" e "R$ 36,90".
    """
    if _texto(valor) == "":
        return None, "está vazio"

    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if math.isfinite(valor):
            return float(valor), None
        return None, "não é um número válido"

    texto = _texto(valor).upper().replace("R$", "").replace(" ", "")

    # Com ponto de milhar e/ou vírgula decimal: 1.234,56 | 1234,5 | 1.500
    if re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?|-?\d+,\d+", texto):
        return float(texto.replace(".", "").replace(",", ".")), None
    # Número simples, com ou sem ponto decimal: 500 | 0.42
    if re.fullmatch(r"-?\d+(\.\d+)?", texto):
        return float(texto), None

    return None, f"tem texto no lugar de número: \"{_texto(valor)}\""


def _ponto_ambiguo(valor) -> bool:
    """"1.500" escrito como texto: lemos como mil e quinhentos, mas avisamos."""
    return isinstance(valor, str) and bool(
        re.fullmatch(r"\s*(R\$)?\s*-?[1-9]\d{0,2}(\.\d{3})+\s*", valor)
    )


# ---------------------------------------------------------------------------
# 3. Validar a aba "itens"
# ---------------------------------------------------------------------------


def _posicoes_das_colunas(cabecalho: list, esperadas: list, arquivo: str) -> dict:
    """Descobre em qual posição está cada coluna (a ordem não importa)."""
    nomes = [_texto(nome).lower() for nome in cabecalho]
    faltando = [coluna for coluna in esperadas if coluna not in nomes]
    if faltando:
        raise ErroDeLeitura(f"'{arquivo}' não tem a(s) coluna(s): {', '.join(faltando)}.")
    return {coluna: nomes.index(coluna) for coluna in esperadas}


def _validar_itens(linhas: list, cotacao: Cotacao) -> None:
    cabecalho = linhas[0] if linhas else []
    posicoes = _posicoes_das_colunas(cabecalho, COLUNAS_ITENS, cotacao.arquivo.name)
    nomes = [_texto(nome).lower() for nome in cabecalho]

    def anotar(nivel, linha, mensagem):
        cotacao.problemas.append(Problema(nivel, "itens", linha, mensagem))

    ja_vistos: dict[tuple, Item] = {}

    # A linha 1 é o cabeçalho, então os dados começam na linha 2.
    for numero_linha, celulas in enumerate(linhas[1:], start=2):
        if all(_texto(c) == "" for c in celulas):
            continue  # linha em branco: ignora sem reclamar

        # Célula sobrando num CSV quase sempre é vírgula decimal quebrando a linha.
        if any(_texto(c) != "" for c in celulas[len(cabecalho):]):
            anotar(ERRO, numero_linha, "A linha tem mais colunas que o cabeçalho.")
            continue

        valores = {
            coluna: celulas[i] if i < len(celulas) else None
            for coluna, i in posicoes.items()
        }
        descricao = _texto(valores["descricao"])
        unidade = _texto(valores["unidade"]).upper()
        erros = []

        if not descricao:
            erros.append("A descrição está vazia.")

        numeros = {}
        for coluna, nome in [("quantidade", "A quantidade"), ("preco_unitario", "O preço")]:
            numero, motivo = _numero(valores[coluna])
            if motivo:
                erros.append(f"{nome} {motivo}.")
            elif numero < 0:
                erros.append(f"{nome} é um valor negativo.")
            elif numero == 0:
                erros.append(f"{nome} é zero.")
            numeros[coluna] = numero

        if erros:
            for mensagem in erros:
                anotar(ERRO, numero_linha, mensagem)
            continue  # linha com erro fica fora da comparação

        for coluna in numeros:
            if _ponto_ambiguo(valores[coluna]):
                anotar(
                    AVISO,
                    numero_linha,
                    f"\"{_texto(valores[coluna])}\" foi lido como {numeros[coluna]:.0f}. Confira.",
                )

        if not unidade:
            anotar(AVISO, numero_linha, "A unidade está vazia.")

        marca = ""
        if "marca" in nomes and nomes.index("marca") < len(celulas):
            marca = _texto(celulas[nomes.index("marca")])
        item = Item(numero_linha, descricao, unidade, **numeros, marca=marca)

        # Duplicada = mesma descrição e unidade (sem ligar para maiúsculas).
        chave = (descricao.casefold(), unidade)
        primeiro = ja_vistos.get(chave)
        if primeiro is None:
            ja_vistos[chave] = item
            cotacao.itens.append(item)
        elif (primeiro.quantidade, primeiro.preco_unitario) == (
            item.quantidade,
            item.preco_unitario,
        ):
            anotar(AVISO, numero_linha, f"Linha repetida (igual à linha {primeiro.linha}). Ignorada.")
        else:
            anotar(
                ERRO,
                numero_linha,
                f"Item repetido com quantidade ou preço diferente da linha {primeiro.linha}. "
                f"Foi usada a linha {primeiro.linha}.",
            )

    if not cotacao.itens:
        anotar(ERRO, None, "Nenhum item válido neste arquivo.")


# ---------------------------------------------------------------------------
# 4. Validar a aba "condicoes"
# ---------------------------------------------------------------------------


def _validar_condicoes(linhas: list | None, cotacao: Cotacao) -> None:
    def anotar(nivel, linha, mensagem):
        cotacao.problemas.append(Problema(nivel, "condicoes", linha, mensagem))

    campos = {}  # nome do campo -> (número da linha, valor)

    if linhas is None:
        anotar(AVISO, None, "Condições não encontradas (prazo, frete e pagamento).")
    else:
        cabecalho = linhas[0] if linhas else []
        posicoes = _posicoes_das_colunas(cabecalho, COLUNAS_CONDICOES, cotacao.arquivo.name)
        for numero_linha, celulas in enumerate(linhas[1:], start=2):
            def celula(coluna):
                i = posicoes[coluna]
                return celulas[i] if i < len(celulas) else None

            nome = _texto(celula("campo")).lower()
            if not nome:
                continue
            if nome in campos:
                anotar(AVISO, numero_linha, f"Campo \"{nome}\" repetido. Foi usado o primeiro.")
                continue
            campos[nome] = (numero_linha, celula("valor"))

    def valor_de(nome):
        return campos.get(nome, (None, None))

    # Fornecedor: se não vier, usa o nome do arquivo.
    linha, valor = valor_de("fornecedor")
    cotacao.fornecedor = _texto(valor)
    if not cotacao.fornecedor:
        cotacao.fornecedor = cotacao.arquivo.stem
        anotar(AVISO, linha, "Fornecedor não informado. Usei o nome do arquivo.")

    # Prazo: número inteiro de dias, zero ou mais.
    linha, valor = valor_de("prazo_entrega_dias")
    numero, motivo = _numero(valor)
    if motivo:
        nivel = AVISO if _texto(valor) == "" else ERRO
        anotar(nivel, linha, f"O prazo de entrega {motivo}.")
    elif numero < 0 or not numero.is_integer():
        anotar(ERRO, linha, "O prazo de entrega deve ser um número inteiro de dias, sem sinal de menos.")
    else:
        cotacao.prazo_entrega_dias = int(numero)

    linha, valor = valor_de("tipo_frete")
    tipo = _texto(valor).upper()
    if tipo in ("CIF", "FOB"):
        cotacao.tipo_frete = tipo
    elif tipo:
        anotar(ERRO, linha, f"O tipo de frete deve ser CIF ou FOB, e veio \"{_texto(valor)}\".")

    # Frete: zero é válido (frete incluso).
    linha, valor = valor_de("frete")
    numero, motivo = _numero(valor)
    if cotacao.tipo_frete == "CIF" and _texto(valor) == "":
        cotacao.frete = 0  # CIF: o frete já está no preço
    elif motivo:
        nivel = AVISO if _texto(valor) == "" else ERRO
        anotar(nivel, linha, f"O frete {motivo}.")
    elif numero < 0:
        anotar(ERRO, linha, "O frete é um valor negativo.")
    else:
        cotacao.frete = numero

    linha, valor = valor_de("condicao_pagamento")
    cotacao.condicao_pagamento = _texto(valor)
    if not cotacao.condicao_pagamento:
        anotar(AVISO, linha, "Condição de pagamento não informada.")

    _ler_opcionais(valor_de, anotar, cotacao)


def _data(valor) -> date | None:
    """Aceita data do Excel, "31/12/2026" ou "2026-12-31"."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    for formato in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(_texto(valor), formato).date()
        except ValueError:
            pass
    return None


def _ler_opcionais(valor_de, anotar, cotacao: Cotacao) -> None:
    """Campos que podem faltar sem problema. Só reclama se vierem errados."""
    linha, valor = valor_de("validade_proposta")
    if _texto(valor):
        cotacao.validade = _data(valor)
        if cotacao.validade is None:
            anotar(ERRO, linha, "Não entendi a validade da proposta. Use dia/mês/ano.")

    def numero_opcional(campo, nome, maximo=None):
        linha, valor = valor_de(campo)
        if not _texto(valor):
            return None
        e_texto = isinstance(valor, str)
        numero, motivo = _numero(valor.replace("%", "") if e_texto else valor)
        if not motivo and numero < 0:
            motivo = "é um valor negativo"
        # O Excel guarda "5%" como 0,05.
        if not motivo and maximo and not e_texto and 0 < numero < 1:
            numero = round(numero * 100, 4)
            anotar(AVISO, linha, f"{nome} foi lido como {numero:g}%. Confira.")
        if not motivo and maximo and numero > maximo:
            motivo = f"passa de {maximo}%"
        if motivo:
            anotar(ERRO, linha, f"{nome} {motivo}.")
            return None
        return numero

    cotacao.impostos_percentual = numero_opcional("impostos_percentual", "O imposto", 100) or 0
    cotacao.desconto_percentual = numero_opcional("desconto_percentual", "O desconto", 99) or 0
    cotacao.pedido_minimo = numero_opcional("pedido_minimo", "O pedido mínimo")
    garantia = numero_opcional("garantia_meses", "A garantia")
    cotacao.garantia_meses = None if garantia is None else int(garantia)


# ---------------------------------------------------------------------------
# 5. Funções que o resto do programa usa
# ---------------------------------------------------------------------------


def ler_cotacao(caminho: str | Path) -> Cotacao:
    """Lê um arquivo de cotação (.xlsx ou .csv) e valida os dados."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise ErroDeLeitura(f"Arquivo não encontrado: {caminho}")

    extensao = caminho.suffix.lower()
    try:
        if extensao == ".xlsx":
            itens, condicoes = _ler_excel(caminho)
        elif extensao == ".csv":
            itens = _ler_csv(caminho)
            arquivo_condicoes = caminho.with_name(f"{caminho.stem}_condicoes.csv")
            condicoes = _ler_csv(arquivo_condicoes) if arquivo_condicoes.is_file() else None
        else:
            raise ErroDeLeitura(f"Formato não aceito: '{caminho.name}'. Use .xlsx ou .csv.")
    except (OSError, csv.Error) as erro:
        raise ErroDeLeitura(f"Não consegui ler '{caminho.name}': {erro}") from erro

    cotacao = Cotacao(arquivo=caminho)
    _validar_itens(itens, cotacao)
    _validar_condicoes(condicoes, cotacao)

    # Primeiro o desconto, depois os impostos sobre o valor já com desconto.
    fator = (1 - cotacao.desconto_percentual / 100) * (1 + cotacao.impostos_percentual / 100)
    for item in cotacao.itens:
        item.fator = fator
    return cotacao


def ler_cotacoes(caminhos: list) -> list[Cotacao]:
    """Lê várias cotações de uma vez (no máximo 5)."""
    if len(caminhos) > MAXIMO_COTACOES:
        raise ErroDeLeitura(f"Escolha no máximo {MAXIMO_COTACOES} cotações.")
    return [ler_cotacao(caminho) for caminho in caminhos]
