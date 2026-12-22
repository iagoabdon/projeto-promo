import asyncio
import json
import logging
import os
import ssl
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

import certifi
from dotenv import load_dotenv

from banco import (
    obter_preco_alertado,
    obter_ultimo_alerta_em,
    registrar_alerta,
)
from processador import ResultadoProcessamento


INTERVALO_MINIMO_ALERTAS_SEGUNDOS = 10
TAMANHO_FILA_ALERTAS = 20
TIMEOUT_ENVIO_SEGUNDOS = 10
LIMITE_TITULO_ALERTA = 120
_LOGGER = logging.getLogger(__name__)


class ErroEnvioAlerta(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Falha no envio do alerta.")


def carregar_token_bot() -> str:
    load_dotenv(Path(__file__).resolve().with_name(".env"))
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("Configure TELEGRAM_BOT_TOKEN no .env")
    return token


def carregar_configuracao_alerta() -> tuple[str, str]:
    token = carregar_token_bot()
    chat_id = os.getenv("TELEGRAM_ALERTA_CHAT_ID")
    if not chat_id:
        raise ValueError("Configure TELEGRAM_ALERTA_CHAT_ID no .env")
    return token, chat_id


def _formatar_preco(preco: float) -> str:
    valor = f"{preco:,.2f}"
    return valor.replace(",", "\0").replace(".", ",").replace("\0", ".")


def formatar_alerta(resultado: ResultadoProcessamento) -> str:
    if (
        resultado.classificacao != "otima"
        or resultado.titulo is None
        or resultado.preco_atual is None
        or resultado.link is None
    ):
        raise ValueError("Resultado insuficiente para montar alerta")

    titulo = " ".join(resultado.titulo.split())
    if len(titulo) > LIMITE_TITULO_ALERTA:
        titulo = titulo[: LIMITE_TITULO_ALERTA - 3].rstrip() + "..."

    linhas = [
        f"Título: {titulo}",
        f"Preço atual: R$ {_formatar_preco(resultado.preco_atual)}",
    ]
    if resultado.preco_original is not None:
        linhas.append(
            f"Preço original: R$ {_formatar_preco(resultado.preco_original)}"
        )
    linhas.extend(
        (
            f"Motivo: {resultado.motivo}",
            f"Link: {resultado.link}",
        )
    )
    return "\n".join(linhas)


def enviar_alerta(
    token: str,
    chat_id: str,
    texto: str,
    timeout: float = TIMEOUT_ENVIO_SEGUNDOS,
    abrir_url: Callable[..., Any] = urlopen,
) -> None:
    endereco = f"https://api.telegram.org/bot{token}/sendMessage"
    corpo = json.dumps(
        {"chat_id": chat_id, "text": texto},
        ensure_ascii=False,
    ).encode("utf-8")
    requisicao = Request(
        endereco,
        data=corpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        contexto_tls = ssl.create_default_context(cafile=certifi.where())
        with abrir_url(
            requisicao,
            timeout=timeout,
            context=contexto_tls,
        ) as resposta:
            retorno = json.loads(resposta.read().decode("utf-8"))
    except (URLError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ErroEnvioAlerta() from None

    if not isinstance(retorno, dict) or retorno.get("ok") is not True:
        raise ErroEnvioAlerta()


def enfileirar_alerta(
    fila: asyncio.Queue[ResultadoProcessamento],
    resultado: ResultadoProcessamento,
) -> None:
    if fila.full():
        fila.get_nowait()
        fila.task_done()
        _LOGGER.warning("Fila de alertas cheia; o alerta mais antigo foi descartado.")
    fila.put_nowait(resultado)


def _preco_caiu_desde_alerta(
    caminho_banco: str | Path,
    usuario_id: str,
    resultado: ResultadoProcessamento,
) -> bool:
    if resultado.link is None or resultado.preco_atual is None:
        raise ValueError("Resultado sem link ou preço atual")
    ultimo_preco = obter_preco_alertado(
        caminho_banco, usuario_id, resultado.link
    )
    return ultimo_preco is None or resultado.preco_atual < ultimo_preco


def _segundos_ate_alerta(
    caminho_banco: str | Path,
    usuario_id: str,
    intervalo: float,
) -> float:
    ultimo_alerta = obter_ultimo_alerta_em(caminho_banco, usuario_id)
    if ultimo_alerta is None:
        return 0

    instante = datetime.fromisoformat(ultimo_alerta)
    decorrido = (datetime.now(timezone.utc) - instante).total_seconds()
    return max(0, intervalo - decorrido)


async def processar_fila_alertas(
    fila: asyncio.Queue[ResultadoProcessamento],
    caminho_banco: str | Path,
    usuario_id: str,
    token: str,
    chat_id: str,
    *,
    enviar: Callable[..., None] = enviar_alerta,
    dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
    intervalo: float = INTERVALO_MINIMO_ALERTAS_SEGUNDOS,
) -> None:
    while True:
        resultado = await fila.get()
        try:
            if resultado.classificacao != "otima":
                continue
            if not _preco_caiu_desde_alerta(
                caminho_banco, usuario_id, resultado
            ):
                continue

            espera = _segundos_ate_alerta(
                caminho_banco, usuario_id, intervalo
            )
            if espera:
                await dormir(espera)

            if not _preco_caiu_desde_alerta(
                caminho_banco, usuario_id, resultado
            ):
                continue

            texto = formatar_alerta(resultado)
            try:
                await asyncio.to_thread(
                    enviar,
                    token,
                    chat_id,
                    texto,
                    TIMEOUT_ENVIO_SEGUNDOS,
                )
            except ErroEnvioAlerta:
                _LOGGER.warning(
                    "Falha de rede ao enviar alerta; o leitor continuará ativo."
                )
                continue

            if resultado.link is None or resultado.preco_atual is None:
                raise ValueError("Resultado sem link ou preço atual")
            registrar_alerta(
                caminho_banco,
                usuario_id,
                resultado.link,
                resultado.preco_atual,
            )
        finally:
            fila.task_done()
