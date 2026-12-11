"""Temas de cor da planilha (e, depois, da tela do programa).

O verde é o padrão. Os códigos são cores em hexadecimal (RRGGBB).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tema:
    nome: str
    escuro: str  # cabeçalhos das tabelas
    texto_no_escuro: str
    destaque: str  # barras
    noite: str  # fundo do painel
    cartao: str  # blocos em cima do fundo
    neon: str  # o que precisa chamar atenção no painel


TEMAS = {
    "verde": Tema("verde", "04342C", "E1F5EE", "1D9E75", "071A15", "0F2E25", "3DF5B0"),
    "azul": Tema("azul", "042C53", "FFFFFF", "185FA5", "06121F", "0E2740", "5CC8FF"),
    "laranja": Tema("laranja", "2C2C2A", "FAC775", "EF9F27", "1B1A18", "2F2C27", "FFB84D"),
}

TEMA_PADRAO = "verde"
