import sqlite3

from banco import inicializar_banco, normalizar_link, salvar_oferta


def test_normaliza_link_removendo_parametros():
    assert (
        normalizar_link(" https://loja.example/produto?id=123&utm_source=telegram ")
        == "https://loja.example/produto"
    )


def test_link_normalizado_impede_oferta_duplicada_e_preserva_historico(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)

    salvar_oferta(
        caminho, "usuario-1", "Fone", 100.0, "https://loja.example/fone", "grupo"
    )
    salvar_oferta(
        caminho,
        "usuario-1",
        "Fone",
        100.0,
        "https://loja.example/fone?utm_source=telegram",
        "grupo",
    )
    salvar_oferta(
        caminho,
        "usuario-1",
        "Fone",
        90.0,
        "https://loja.example/fone?utm_source=telegram",
        "grupo",
    )

    with sqlite3.connect(caminho) as conexao:
        ofertas = conexao.execute(
            "SELECT usuario_id, link, preco FROM ofertas"
        ).fetchall()
        historico = conexao.execute(
            """
            SELECT usuario_id, link, preco
            FROM historico_precos
            ORDER BY rowid
            """
        ).fetchall()

    assert ofertas == [("usuario-1", "https://loja.example/fone", 90.0)]
    assert historico == [
        ("usuario-1", "https://loja.example/fone", 100.0),
        ("usuario-1", "https://loja.example/fone", 90.0),
    ]


def test_mesmo_link_de_usuarios_diferentes_fica_separado(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)

    for usuario_id in ("usuario-1", "usuario-2"):
        salvar_oferta(
            caminho, usuario_id, "Fone", 100.0, "https://loja.example/fone", "grupo"
        )

    with sqlite3.connect(caminho) as conexao:
        usuarios = conexao.execute(
            "SELECT usuario_id FROM ofertas ORDER BY usuario_id"
        ).fetchall()

    assert usuarios == [("usuario-1",), ("usuario-2",)]
