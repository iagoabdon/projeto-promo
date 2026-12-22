import re
from dataclasses import dataclass
from pathlib import Path

from banco import (
    inicializar_banco,
    normalizar_link,
    obter_historico_precos,
    salvar_oferta,
)
from filtro import classificar_oferta
from precos import PrecoAmbiguoError, extrair_precos


_URL_RE = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)
_MARCADOR_PRECO_RE = re.compile(r"R\s*\$", re.IGNORECASE)


@dataclass(frozen=True)
class ResultadoProcessamento:
    classificacao: str
    motivo: str
    titulo: str | None = None
    preco_atual: float | None = None
    preco_original: float | None = None
    link: str | None = None


def processar_mensagem(
    texto: str,
    origem: str,
    usuario_id: str,
    caminho_banco: str | Path = "ofertas.db",
) -> tuple[str, str]:
    resultado = processar_mensagem_detalhada(
        texto, origem, usuario_id, caminho_banco
    )
    return resultado.classificacao, resultado.motivo


def processar_mensagem_detalhada(
    texto: str,
    origem: str,
    usuario_id: str,
    caminho_banco: str | Path = "ofertas.db",
) -> ResultadoProcessamento:
    try:
        precos = extrair_precos(texto)
    except PrecoAmbiguoError:
        return ResultadoProcessamento("descartada", "preco_ambiguo")
    if precos is None:
        return ResultadoProcessamento("descartada", "sem_preco")

    correspondencia_url = _URL_RE.search(texto)
    if correspondencia_url is None:
        return ResultadoProcessamento("descartada", "sem_link")

    link = correspondencia_url.group().rstrip(".,;:!?)]}>'\"")
    if not link:
        return ResultadoProcessamento("descartada", "sem_link")

    marcador_preco = _MARCADOR_PRECO_RE.search(texto)
    trecho_titulo = texto[:marcador_preco.start()] if marcador_preco else texto
    titulo = _URL_RE.sub(" ", trecho_titulo)
    titulo = " ".join(titulo.strip(" \t\r\n-:|").split())
    if not titulo:
        return ResultadoProcessamento("descartada", "sem_titulo")

    preco_original, preco_atual = precos
    inicializar_banco(caminho_banco)
    historico = obter_historico_precos(caminho_banco, usuario_id, link)
    resultado = classificar_oferta(
        titulo, preco_atual, preco_original, historico
    )

    if resultado[0] != "descartada":
        salvar_oferta(
            caminho_banco,
            usuario_id,
            titulo,
            preco_atual,
            link,
            origem,
        )
    return ResultadoProcessamento(
        classificacao=resultado[0],
        motivo=resultado[1],
        titulo=titulo,
        preco_atual=preco_atual,
        preco_original=preco_original,
        link=normalizar_link(link),
    )
