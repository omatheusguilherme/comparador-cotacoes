"""Guarda o nome e o e-mail da pessoa que usa o programa.

Os dados ficam num arquivo de texto (JSON) no próprio computador, em
%APPDATA%\\ComparadorCotacoes\\usuario.json. Nada é enviado para fora.

Não tem nada de tela aqui, por isso dá para testar sozinho.
"""

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Usuario:
    nome: str
    email: str


def arquivo_padrao() -> Path:
    """Onde o Windows espera que os programas guardem suas configurações."""
    pasta = os.environ.get("APPDATA") or Path.home()
    return Path(pasta) / "ComparadorCotacoes" / "usuario.json"


def email_valido(email: str) -> bool:
    """Confere só o formato: algo@algo.algo, sem espaços."""
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is not None


def carregar(arquivo: Path) -> Usuario | None:
    """Devolve quem já se apresentou, ou None se for a primeira vez.

    Um arquivo estragado também conta como primeira vez: é melhor perguntar
    de novo do que o programa não abrir.
    """
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        usuario = Usuario(dados["nome"].strip(), dados["email"].strip())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if not usuario.nome or not email_valido(usuario.email):
        return None
    return usuario


def salvar(usuario: Usuario, arquivo: Path) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(asdict(usuario), ensure_ascii=False, indent=2)
    arquivo.write_text(texto, encoding="utf-8")
