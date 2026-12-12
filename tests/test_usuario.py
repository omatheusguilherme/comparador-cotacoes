from comparador.interface.usuario import Usuario, carregar, email_valido, salvar


def test_salva_e_carrega(tmp_path):
    arquivo = tmp_path / "pasta_nova" / "usuario.json"
    salvar(Usuario("João", "joao@exemplo.com"), arquivo)
    assert carregar(arquivo) == Usuario("João", "joao@exemplo.com")


def test_primeira_vez_nao_tem_arquivo(tmp_path):
    assert carregar(tmp_path / "usuario.json") is None


def test_arquivo_estragado_conta_como_primeira_vez(tmp_path):
    arquivo = tmp_path / "usuario.json"
    for conteudo in ["isto não é json", "[]", '{"nome": "Ana"}', '{"nome": 1, "email": 2}',
                     '{"nome": "", "email": "a@b.com"}']:
        arquivo.write_text(conteudo, encoding="utf-8")
        assert carregar(arquivo) is None, conteudo


def test_formato_do_email():
    assert email_valido("ana.souza@empresa.com.br")
    for errado in ["", "ana", "ana@", "ana@empresa", "ana @empresa.com", "a@@b.com"]:
        assert not email_valido(errado), errado
