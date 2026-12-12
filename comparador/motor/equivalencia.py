"""Casa os itens equivalentes entre fornecedores.

Cada fornecedor escreve o mesmo produto de um jeito. Aqui descobrimos que

    "PARAF SEXT M8X30 ZB"  (Beta)  =  "Parafuso sextavado 8x30mm zincado"  (Alfa)

e juntamos os dois numa mesma linha do mapa comparativo (um "grupo").

Como a decisão é tomada, em camadas:
1. A descrição é padronizada (etapa 3) e limpa: tira palavras que não mudam o
   produto ("de", "saco", "barra"), a embalagem ("caixa com 100") e troca
   sinônimos ("pedra britada" -> "brita").
2. As MEDIDAS precisam bater. Comparamos só medidas do mesmo tipo: milímetro
   com milímetro, graus com graus. Se uma diz 8X30MM e a outra 8X40MM, os itens
   NUNCA casam, por mais parecido que seja o resto do texto.
3. O texto ganha uma nota de 0 a 100 (RapidFuzz): quanto mais palavras iguais,
   maior a nota. A ordem das palavras não importa.
4. Nota alta: casa sozinho. Nota média: casa como "pendente", para a pessoa
   confirmar. Nota baixa: não casa.

Uso:
    grupos = casar_itens(cotacoes)
    for grupo in grupos:
        grupo.descricao  # nome do produto
        grupo.itens      # {posição da cotação: item que ela cotou}
        grupo.situacao   # CASADO, PENDENTE ou SEM_PAR
"""

import re
from dataclasses import dataclass
from itertools import combinations

from rapidfuzz import fuzz

from comparador.motor.leitura import Cotacao, Item
from comparador.motor.normalizacao import normalizar_descricao

# Notas de corte (de 0 a 100). Ajustadas com as cotações de exemplo.
NOTA_AUTOMATICA = 90  # daqui para cima, casa sem perguntar
NOTA_MINIMA = 70  # abaixo disso, não casa

# Situação de cada grupo
CASADO = "casado"  # o programa tem certeza
PENDENTE = "pendente"  # parecido, mas a pessoa precisa confirmar
SEM_PAR = "sem par"  # só um fornecedor cotou este item

# Nomes diferentes para a mesma coisa. Para ensinar um novo, acrescente uma linha.
SINONIMOS = {
    "PEDRA BRITADA": "BRITA",
    "CIMENTO PORTLAND": "CIMENTO",
}

# Palavras que não mudam o produto: "Saco de cimento" = "Cimento".
PALAVRAS_SEM_PESO = {"DE", "DA", "DO", "DAS", "DOS", "E", "EM", "SACO", "BARRA", "PECA"}

# Embalagem não é o produto: "caixa com 100" é só o jeito de vender.
# (A conversão caixa -> unidade fica para a análise de preços.)
EMBALAGEM = re.compile(r"\b(?:CAIXA |PACOTE )?COM \d+(?: UNIDADES| PECAS)?\b")


# ---------------------------------------------------------------------------
# 1. Preparar a descrição para comparar
# ---------------------------------------------------------------------------


def extrair_medidas(texto: str) -> frozenset[str]:
    """Pega as medidas de uma descrição já padronizada.

    "PARAFUSO SEXTAVADO 8X30MM ZINCADO"  ->  {"8X30MM"}
    "CIMENTO CP II 32 50KG"              ->  {"CPII-32", "50KG"}

    Medida é toda palavra que tem número. Algumas medidas ocupam duas palavras
    e antes são juntadas numa só, para não se perderem.
    """
    texto = re.sub(r"\bCP (I{1,3}|IV|V) (\d+)", r"CP\1-\2", texto)  # "CP II 32" -> "CPII-32"
    texto = re.sub(r"(\d) (\d+/\d+POL)", r"\1+\2", texto)  # "1 1/2POL" -> "1+1/2POL"
    texto = re.sub(r"(\d) GRAUS\b", r"\1GRAUS", texto)  # "90 GRAUS" -> "90GRAUS"
    return frozenset(palavra for palavra in texto.split() if any(c.isdigit() for c in palavra))


def _tipo_da_medida(medida: str) -> str:
    """O "tipo" é a medida sem os números: 25MM -> #MM, 8X30MM -> #X#MM.

    Cimento é exceção: a classe (II, IV) faz parte do valor, então CPII-32 e
    CPIV-32 são do mesmo tipo "CP" e com valores diferentes.
    """
    if medida.startswith("CP"):
        return "CP"
    return re.sub(r"\d+(?:[./+]\d+)*", "#", medida)


def medidas_compativeis(medidas_a: frozenset[str], medidas_b: frozenset[str]) -> bool:
    """As medidas que os dois informam batem?

    Só compara medidas do mesmo tipo. Se um fornecedor não informou o
    comprimento (6M) e o outro sim, tudo bem: falta de informação não é conflito.
    """
    tipos_a: dict[str, set] = {}
    for medida in medidas_a:
        tipos_a.setdefault(_tipo_da_medida(medida), set()).add(medida)
    tipos_b: dict[str, set] = {}
    for medida in medidas_b:
        tipos_b.setdefault(_tipo_da_medida(medida), set()).add(medida)

    tipos_em_comum = tipos_a.keys() & tipos_b.keys()
    return all(tipos_a[tipo] == tipos_b[tipo] for tipo in tipos_em_comum)


def texto_para_comparar(descricao: str) -> str:
    """Padroniza e limpa a descrição.

    "Cimento Portland CP-II 32 - saco 50 kg"  ->  "CIMENTO CP II 32 50KG"
    """
    texto = normalizar_descricao(descricao)
    texto = EMBALAGEM.sub(" ", texto)
    for de, para in SINONIMOS.items():
        texto = re.sub(rf"\b{de}\b", para, texto)
    return " ".join(palavra for palavra in texto.split() if palavra not in PALAVRAS_SEM_PESO)


def nota_de_semelhanca(texto_a: str, texto_b: str) -> int:
    """De 0 a 100: o quanto os dois textos se parecem, sem ligar para a ordem."""
    return round(fuzz.token_sort_ratio(texto_a, texto_b))


# ---------------------------------------------------------------------------
# 2. Formar os grupos
# ---------------------------------------------------------------------------


@dataclass
class _Candidato:
    """Um item de uma cotação, já preparado para comparar."""

    cotacao: int  # posição da cotação na lista (0 = primeira)
    item: Item
    texto: str
    medidas: frozenset[str]


@dataclass
class Grupo:
    """Uma linha do mapa comparativo: o mesmo produto em cada fornecedor."""

    itens: dict[int, Item]  # posição da cotação -> item que ela cotou
    situacao: str  # CASADO, PENDENTE ou SEM_PAR
    nota: int | None  # nota do par menos parecido do grupo (None se SEM_PAR)

    @property
    def descricao(self) -> str:
        """Nome do produto, como escrito na primeira cotação que o tem."""
        return self.itens[min(self.itens)].descricao


def casar_itens(cotacoes: list[Cotacao]) -> list[Grupo]:
    """Junta os itens equivalentes de todas as cotações.

    Regras de cada grupo:
    - no máximo um item de cada cotação;
    - todos os itens do grupo têm medidas compatíveis e nota mínima entre si.

    Os pares mais parecidos são juntados primeiro. Assim, se Gama tem dois
    parafusos parecidos com o da Alfa, fica com a Alfa o mais parecido.
    """
    candidatos = [
        _Candidato(posicao, item, texto_para_comparar(item.descricao), frozenset())
        for posicao, cotacao in enumerate(cotacoes)
        for item in cotacao.itens
    ]
    for candidato in candidatos:
        candidato.medidas = extrair_medidas(candidato.texto)

    # Nota de cada par de itens de cotações diferentes. None = não podem casar.
    notas: dict[tuple[int, int], int | None] = {}
    for i, j in combinations(range(len(candidatos)), 2):
        a, b = candidatos[i], candidatos[j]
        if a.cotacao == b.cotacao or not medidas_compativeis(a.medidas, b.medidas):
            notas[i, j] = None
        else:
            nota = nota_de_semelhanca(a.texto, b.texto)
            notas[i, j] = nota if nota >= NOTA_MINIMA else None

    def nota(i: int, j: int) -> int | None:
        return notas[min(i, j), max(i, j)]

    # Começa com cada item sozinho no seu grupo.
    grupo_de = {i: [i] for i in range(len(candidatos))}

    # Do par mais parecido para o menos parecido. Empate: ordem das planilhas.
    pares = sorted((par for par, n in notas.items() if n is not None), key=lambda par: -notas[par])
    for i, j in pares:
        grupo_i, grupo_j = grupo_de[i], grupo_de[j]
        if grupo_i is grupo_j:
            continue  # já estão juntos
        if {candidatos[k].cotacao for k in grupo_i} & {candidatos[k].cotacao for k in grupo_j}:
            continue  # ficaria com dois itens da mesma cotação
        if any(nota(k, m) is None for k in grupo_i for m in grupo_j):
            continue  # algum par do grupo novo não pode casar
        juntos = grupo_i + grupo_j
        for k in juntos:
            grupo_de[k] = juntos

    # Monta o resultado, cada grupo uma vez só.
    grupos = []
    vistos = set()
    for membros in grupo_de.values():
        if id(membros) in vistos:
            continue
        vistos.add(id(membros))

        if len(membros) == 1:
            situacao, menor_nota = SEM_PAR, None
        else:
            menor_nota = min(nota(k, m) for k, m in combinations(membros, 2))
            situacao = CASADO if menor_nota >= NOTA_AUTOMATICA else PENDENTE

        itens = {candidatos[k].cotacao: candidatos[k].item for k in membros}
        grupos.append(Grupo(dict(sorted(itens.items())), situacao, menor_nota))

    # Mesma ordem das planilhas: primeiro os itens da 1ª cotação, depois os novos da 2ª...
    grupos.sort(key=lambda g: (min(g.itens), g.itens[min(g.itens)].linha))
    return grupos
