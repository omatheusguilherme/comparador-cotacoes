"""Padroniza as descrições dos itens, para ficar mais fácil comparar.

Cada fornecedor escreve do seu jeito. Aqui todos passam a escrever do mesmo:

    "PARAF SEXT M8X30 ZB"                ->  "PARAFUSO SEXTAVADO 8X30MM ZINCADO BRANCO"
    "Paraf. sext. M8 x 30 zinc. branco"  ->  "PARAFUSO SEXTAVADO 8X30MM ZINCADO BRANCO"

Isto NÃO decide se dois itens são o mesmo produto (isso é a etapa 4).
A descrição original continua guardada; a padronizada é só para comparar.

Uso:
    normalizar_descricao("Vergalhão CA-50 Ø10,0 mm")  # "VERGALHAO CA50 10MM"
"""

import re
import unicodedata

# Abreviação -> palavra completa. Só vale para a palavra inteira.
# Para ensinar uma nova, é só acrescentar uma linha (sem acentos).
ABREVIACOES = {
    "PARAF": "PARAFUSO",
    "SEXT": "SEXTAVADO",
    "ZINC": "ZINCADO",
    "ZB": "ZINCADO BRANCO",
    "GALV": "GALVANIZADO",
    "SOLD": "SOLDAVEL",
    "CIM": "CIMENTO",
    "VERG": "VERGALHAO",
    "RECOZ": "RECOZIDO",
    "LAV": "LAVADA",
    "CX": "CAIXA",
    "PC": "PECA",
}

# Unidades de medida que grudamos no número: "50 KG" -> "50KG".
UNIDADES = r"(?:MM|CM|M2|M3|M|KG|G|ML|L)"

NUMERO = r"\d+(?:\.\d+)?"


def _trocar(texto: str, regras: list[tuple[str, str]]) -> str:
    """Aplica várias substituições, uma depois da outra.

    Cada regra é (o que procurar, pelo que trocar). A busca usa "expressões
    regulares" (regex), um jeito de descrever padrões de texto:
        \\d   um dígito             \\s*  zero ou mais espaços
        \\b   começo ou fim de palavra
        ( )   guarda o trecho, que depois é reusado como \\1, \\2...
    """
    for procurar, trocar_por in regras:
        texto = re.sub(procurar, trocar_por, texto)
    return texto


def remover_acentos(texto: str) -> str:
    """"Vergalhão" -> "Vergalhao"."""
    # NFKD separa a letra do acento ("ã" vira "a" + "~"); depois jogamos o "~" fora.
    separado = unicodedata.normalize("NFKD", texto)
    return "".join(letra for letra in separado if not unicodedata.combining(letra))


def _simbolos(texto: str) -> str:
    """Trata os símbolos que sumiriam ou mudariam ao tirar os acentos."""
    return _trocar(
        texto,
        [
            (r"\bN[º°.]\s*(?=\d)", " "),  # "Nº 18" -> "18"
            (r"(\d)\s*[°º]", r"\1 GRAUS "),  # "90°" -> "90 GRAUS"
            (r"[Ø⌀]", " "),  # símbolo de diâmetro
            (r"×", "X"),
            (r"(?=[¼½¾])", " "),  # "1½" -> "1 ½", para não virar "11/2"
        ],
    )


def _numeros(texto: str) -> str:
    """Escreve os números sempre do mesmo jeito."""
    return _trocar(
        texto,
        [
            (r"⁄", "/"),  # a barra especial que sobra de "½"
            (r"(\d)[.\-](\d+/\d+)", r"\1 \2"),  # "1.1/2" e "1-1/2" -> "1 1/2"
            (r"\b([1-9]\d{0,2})\.(\d{3})\b", r"\1\2"),  # milhar: "1.000" -> "1000"
            (r"(\d),(\d)", r"\1.\2"),  # vírgula decimal -> ponto
            (r"(\d+)\.0+(?!\d)", r"\1"),  # "10.0" -> "10"
            (r"(\d+\.\d*[1-9])0+(?!\d)", r"\1"),  # "2.50" -> "2.5"
        ],
    )


def _pontuacao(texto: str) -> str:
    """Remove pontuação, mas mantém o ponto e a barra que fazem parte de números."""
    return _trocar(
        texto,
        [
            # Polegada: 1/2" , 1/2 pol , 2 polegadas -> 1/2POL
            (r"(\d)\s*(?:\"|''|”|POLEGADAS?\b|POL\b)", r"\1POL "),
            (r"\bC/", " COM "),
            (r"\bS/", " SEM "),
            (r"\bP/", " PARA "),
            (r"[^A-Z0-9./]", " "),  # tudo que não for letra, número, ponto ou barra
            (r"(?<!\d)[./]|[./](?!\d)", " "),  # ponto ou barra fora de um número
        ],
    )


def _abreviacoes(texto: str) -> str:
    """Troca cada abreviação pela palavra completa."""
    return " ".join(ABREVIACOES.get(palavra, palavra) for palavra in texto.split())


def _medidas(texto: str) -> str:
    """Padroniza medidas e códigos técnicos."""
    return _trocar(
        texto,
        [
            # Cimento: "CPII 32", "CP II32" -> "CP II 32"
            (r"\bCP ?(III|II|IV|V|I) ?(\d{2})\b", r"CP \1 \2"),
            # Aço: "CA 50" -> "CA50"
            (r"\bCA ?(25|50|60)\b", r"CA\1"),
            # Diâmetro nominal: "DN 50" -> "DN50"
            (r"\bDN ?(\d)", r"DN\1"),
            # "JOELHO 90" -> "JOELHO 90 GRAUS"
            (r"\b(JOELHO|CURVA) (45|90)\b(?! GRAUS)", r"\1 \2 GRAUS"),
            # "8 X 30" -> "8X30"
            (r"(\d) ?X ?(?=\d)", r"\1X"),
            # "50 KG" -> "50KG"
            (rf"(\d) ({UNIDADES})\b", r"\1\2"),
            # "25MM X 6M" -> "25MM 6M"
            (rf"(\d(?:{UNIDADES}|POL)) X (?=\d)", r"\1 "),
            # Rosca métrica: "M8X30" -> "8X30MM" (o M de M8 quer dizer milímetros)
            (rf"\bM({NUMERO})X({NUMERO})(?:MM)?\b", r"\1X\2MM"),
        ],
    )


def normalizar_descricao(descricao: str) -> str:
    """Devolve a descrição padronizada. A ordem dos passos importa."""
    texto = descricao.upper()
    texto = _simbolos(texto)
    texto = remover_acentos(texto)
    texto = _numeros(texto)
    texto = _pontuacao(texto)
    texto = _abreviacoes(texto)
    texto = _medidas(texto)
    return " ".join(texto.split())  # tira espaços sobrando
