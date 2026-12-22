import sqlite3

from banco import inicializar_banco, salvar_oferta
from processador import processar_mensagem


_LINK = "https://loja.example/airfryer"


def test_descarta_texto_sem_preco_ou_link(tmp_path):
    caminho = tmp_path / "ofertas.db"

    assert processar_mensagem(
        "Airfryer Philips em promoção", "grupo", "usuario-1", caminho
    ) == ("descartada", "sem_preco")
    assert processar_mensagem(
        "Airfryer Philips por R$ 900", "grupo", "usuario-1", caminho
    ) == ("descartada", "sem_link")


def test_descarta_mensagem_com_precos_ambiguos(tmp_path):
    caminho = tmp_path / "ofertas.db"

    resultado = processar_mensagem(
        f"Airfryer Philips R$ 899 no pix ou R$ 999 no cartão {_LINK}",
        "grupo",
        "usuario-1",
        caminho,
    )

    assert resultado == ("descartada", "preco_ambiguo")
    assert not caminho.exists()


def test_salva_oferta_e_classifica_bom_preco(tmp_path):
    caminho = tmp_path / "ofertas.db"
    texto = f"Airfryer Philips por R$ 900 {_LINK}"

    assert processar_mensagem(texto, "grupo", "usuario-1", caminho) == (
        "otima",
        "bom_preco",
    )

    with sqlite3.connect(caminho) as conexao:
        oferta = conexao.execute(
            "SELECT titulo, origem, preco, link FROM ofertas"
        ).fetchone()
    assert oferta == (
        "Airfryer Philips por",
        "grupo",
        900.0,
        _LINK,
    )


def test_classifica_desconto_com_preco_original(tmp_path):
    caminho = tmp_path / "ofertas.db"
    texto = f"Airfryer Philips de R$ 1.500 por R$ 1.125 {_LINK}"

    assert processar_mensagem(texto, "grupo", "usuario-1", caminho) == (
        "otima",
        "desconto",
    )


def test_mediana_exige_pelo_menos_cinco_registros(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    for preco in (1000.0, 1100.0, 1200.0, 1300.0):
        salvar_oferta(
            caminho, "usuario-1", "Airfryer Philips", preco, _LINK, "grupo"
        )

    assert processar_mensagem(
        f"Airfryer Philips por R$ 970 {_LINK}",
        "grupo",
        "usuario-1",
        caminho,
    ) == ("ok", "preco_regular")


def test_classifica_mediana_com_cinco_registros(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    for preco in (1000.0, 1100.0, 1200.0, 1300.0, 1400.0):
        salvar_oferta(
            caminho, "usuario-1", "Airfryer Philips", preco, _LINK, "grupo"
        )

    assert processar_mensagem(
        f"Airfryer Philips por R$ 1.000 {_LINK}",
        "grupo",
        "usuario-1",
        caminho,
    ) == ("otima", "mediana")
