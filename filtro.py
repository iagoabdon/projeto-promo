import re
import unicodedata
from pathlib import Path
from statistics import median
from typing import Any

import yaml


_DIRETORIO = Path(__file__).resolve().parent


def _carregar_yaml(caminho: Path) -> dict[str, Any]:
    with caminho.open(encoding="utf-8") as arquivo:
        conteudo = yaml.safe_load(arquivo)
    if not isinstance(conteudo, dict):
        raise ValueError(f"Configuração YAML inválida: {caminho}")
    return conteudo


def _normalizar_texto(texto: str) -> str:
    sem_acentos = unicodedata.normalize("NFKD", texto.casefold())
    sem_marcas = "".join(
        caractere for caractere in sem_acentos
        if not unicodedata.combining(caractere)
    )
    return re.sub(r"[^\w]+", " ", sem_marcas).strip()


def _contem_termo(texto: str, termo: str) -> bool:
    return f" {_normalizar_texto(termo)} " in f" {texto} "


def _carregar_regras() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    list[str],
]:
    configuracao_categorias = _carregar_yaml(_DIRETORIO / "categorias.yaml")
    configuracao_catalogo = _carregar_yaml(_DIRETORIO / "catalogo.yaml")

    categorias = configuracao_categorias.get("categorias")
    alerta = configuracao_categorias.get("alerta")
    exclusoes = configuracao_categorias.get("exclusoes")
    produtos = configuracao_catalogo.get("produtos")
    if not isinstance(categorias, list) or not isinstance(produtos, list):
        raise ValueError("Configuração deve conter listas de categorias e produtos")
    if not isinstance(alerta, dict):
        raise ValueError("Configuração de alerta inválida")
    if "desconto_minimo_pct" not in alerta or "abaixo_mediana_pct" not in alerta:
        raise ValueError("Configuração de alerta incompleta")
    if not isinstance(exclusoes, list) or not all(
        isinstance(termo, str) and termo.strip() for termo in exclusoes
    ):
        raise ValueError("Configuração da lista de exclusões inválida")
    return categorias, produtos, alerta, exclusoes


def _produto_correspondente(
    titulo: str, produtos: list[dict[str, Any]]
) -> dict[str, Any] | None:
    texto = _normalizar_texto(titulo)
    for produto in produtos:
        termos = [produto["produto"], *produto["aliases"], *produto["modelo"]]
        if any(_contem_termo(texto, termo) for termo in termos):
            return produto

        marca = _normalizar_texto(produto["marca"])
        palavras_nome = [
            palavra
            for palavra in _normalizar_texto(produto["produto"]).split()
            if len(palavra) > 2 and palavra != marca
        ]
        if _contem_termo(texto, marca) and any(
            _contem_termo(texto, palavra) for palavra in palavras_nome
        ):
            return produto
    return None


def classificar_oferta(
    titulo: str,
    preco: float,
    preco_original: float | None,
    historico: list[float],
) -> tuple[str, str]:
    categorias, produtos, alerta, exclusoes = _carregar_regras()
    texto = _normalizar_texto(titulo)
    if any(_contem_termo(texto, termo) for termo in exclusoes):
        return "descartada", "palavra_excluida"

    categorias_correspondentes = [
        categoria
        for categoria in categorias
        if any(
            _contem_termo(texto, palavra)
            for palavra in categoria["palavras"]
        )
    ]
    if not categorias_correspondentes:
        return "descartada", "sem_categoria"

    produto = _produto_correspondente(titulo, produtos)
    if produto:
        texto_produto = _normalizar_texto(titulo)
        if any(_contem_termo(texto_produto, termo) for termo in produto["excluir"]):
            return "descartada", "palavra_excluida"
        limite = produto["preco_maximo"]
    else:
        limite = min(
            categoria["preco_maximo"] for categoria in categorias_correspondentes
        )

    if preco > limite:
        return "descartada", "acima_preco_maximo"

    if produto and preco <= produto["bom_preco"]:
        return "otima", "bom_preco"

    if (
        preco_original is not None
        and preco_original > 0
        and (preco_original - preco) / preco_original * 100
        >= alerta["desconto_minimo_pct"]
    ):
        return "otima", "desconto"

    if len(historico) >= 5:
        mediana_historica = median(historico)
        if (
            mediana_historica > 0
            and (mediana_historica - preco) / mediana_historica * 100
            >= alerta["abaixo_mediana_pct"]
        ):
            return "otima", "mediana"

    return "ok", "preco_regular"
