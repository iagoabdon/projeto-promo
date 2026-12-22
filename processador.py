import re
from pathlib import Path

from banco import (
    inicializar_banco,
    obter_historico_precos,
    salvar_oferta,
)
from filtro import classificar_oferta
from precos import PrecoAmbiguoError, extrair_precos


_URL_RE = re.compile(r"https?://[^\s<>]+", re.IGNORECASE)
_MARCADOR_PRECO_RE = re.compile(r"R\s*\$", re.IGNORECASE)


def processar_mensagem(
    texto: str,
    origem: str,
    usuario_id: str,
    caminho_banco: str | Path = "ofertas.db",
) -> tuple[str, str]:
    try:
        precos = extrair_precos(texto)
    except PrecoAmbiguoError:
        return "descartada", "preco_ambiguo"
    if precos is None:
        return "descartada", "sem_preco"

    correspondencia_url = _URL_RE.search(texto)
    if correspondencia_url is None:
        return "descartada", "sem_link"

    link = correspondencia_url.group().rstrip(".,;:!?)]}>'\"")
    if not link:
        return "descartada", "sem_link"

    marcador_preco = _MARCADOR_PRECO_RE.search(texto)
    trecho_titulo = texto[:marcador_preco.start()] if marcador_preco else texto
    titulo = _URL_RE.sub(" ", trecho_titulo)
    titulo = " ".join(titulo.strip(" \t\r\n-:|").split())
    if not titulo:
        return "descartada", "sem_titulo"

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
    return resultado
