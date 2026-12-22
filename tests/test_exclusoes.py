import sqlite3
from pathlib import Path

import pytest
import yaml

from filtro import classificar_oferta
from processador import processar_mensagem


_DIRETORIO = Path(__file__).resolve().parents[1]


def _configuracao_categorias():
    with (_DIRETORIO / "categorias.yaml").open(encoding="utf-8") as arquivo:
        return yaml.safe_load(arquivo)


def _casos_de_exclusao():
    configuracao = _configuracao_categorias()
    exclusoes = configuracao.get("exclusoes", [])
    palavra_categoria = configuracao["categorias"][0]["palavras"][0]
    casos = []

    for termo in exclusoes:
        variacoes = (
            termo.upper(),
            termo.title(),
            termo.lower(),
            termo.swapcase(),
            termo,
        )
        titulos = (
            f"{variacoes[0]} {palavra_categoria}",
            f"{palavra_categoria} {variacoes[1]}",
            f"promoção {variacoes[2]} {palavra_categoria}",
            f"{palavra_categoria} em ótimo estado {variacoes[3]}",
            f"oferta {palavra_categoria} {variacoes[4]}",
        )
        casos.extend((termo, titulo) for titulo in titulos)
    return casos


def test_configuracao_contem_lista_global_de_exclusoes():
    assert len(_configuracao_categorias().get("exclusoes", [])) == 17


@pytest.mark.parametrize(("termo", "titulo"), _casos_de_exclusao())
def test_exclusoes_globais_descartam_palavras_em_variadas_posicoes(
    termo, titulo
):
    classificacao = classificar_oferta(titulo, 500.0, None, [])

    assert classificacao == ("descartada", "palavra_excluida"), termo


def test_nao_descarta_palavra_que_contem_termo_como_substring():
    palavra_categoria = _configuracao_categorias()["categorias"][0]["palavras"][0]
    classificacao = classificar_oferta(
        f"{palavra_categoria} reusável", 500.0, None, []
    )

    assert classificacao == ("ok", "preco_regular")


def test_produto_do_catalogo_com_exclusao_prevalece_sobre_bom_preco():
    with (_DIRETORIO / "catalogo.yaml").open(encoding="utf-8") as arquivo:
        produtos = yaml.safe_load(arquivo)["produtos"]
    produto = produtos[0]
    termo_excluido = _configuracao_categorias()["exclusoes"][0]

    classificacao = classificar_oferta(
        f"{produto['produto']} {termo_excluido}",
        produto["bom_preco"],
        None,
        [],
    )

    assert classificacao == ("descartada", "palavra_excluida")


def test_mensagem_literal_com_produto_usado_e_descartada(tmp_path):
    caminho = tmp_path / "ofertas.db"
    texto = "Airfryer Walita usado por R$ 500 https://exemplo.com/a"

    resultado = processar_mensagem(texto, "grupo", "usuario-1", caminho)

    assert resultado == ("descartada", "palavra_excluida")
    with sqlite3.connect(caminho) as conexao:
        assert conexao.execute("SELECT COUNT(*) FROM ofertas").fetchone() == (0,)
