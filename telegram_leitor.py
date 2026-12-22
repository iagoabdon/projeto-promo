import asyncio
import getpass
from collections.abc import Callable
from pathlib import Path
from typing import Any

from telethon import TelegramClient, events, utils

from alerta import (
    TAMANHO_FILA_ALERTAS,
    carregar_configuracao_alerta,
    enfileirar_alerta,
    processar_fila_alertas,
)
from processador import ResultadoProcessamento, processar_mensagem_detalhada
from telegram_config import carregar_configuracao


def criar_tratador(
    grupo_id: int,
    usuario_id: str,
    origem: str,
    fila_alertas: asyncio.Queue[ResultadoProcessamento] | None = None,
    processador: Callable[..., ResultadoProcessamento] = processar_mensagem_detalhada,
) -> Callable[[Any], Any]:
    async def tratar_mensagem(evento: Any) -> None:
        if evento.chat_id != grupo_id:
            return

        resultado = processador(
            evento.raw_text or "", origem, usuario_id
        )
        print(f"{resultado.classificacao}: {resultado.motivo}")
        if resultado.classificacao == "otima" and fila_alertas is not None:
            enfileirar_alerta(fila_alertas, resultado)

    return tratar_mensagem


def _identificador_grupo(valor: str) -> str | int:
    try:
        return int(valor)
    except ValueError:
        return valor


async def _executar() -> None:
    configuracao = carregar_configuracao()
    identificador = configuracao.grupo_teste
    if not identificador:
        raise ValueError("Configure TELEGRAM_GRUPO_TESTE no .env")

    token, chat_id = carregar_configuracao_alerta()
    configuracao.caminho_sessao.parent.mkdir(parents=True, exist_ok=True)
    cliente = TelegramClient(
        str(configuracao.caminho_sessao),
        configuracao.api_id,
        configuracao.api_hash,
        sequential_updates=True,
    )
    await cliente.start(
        phone=configuracao.telefone,
        code_callback=lambda: getpass.getpass("Código de login (entrada oculta): "),
    )
    caminho_banco = Path("ofertas.db")
    fila_alertas: asyncio.Queue[ResultadoProcessamento] = asyncio.Queue(
        maxsize=TAMANHO_FILA_ALERTAS
    )
    trabalhador_alertas = None
    try:
        grupo = await cliente.get_entity(_identificador_grupo(identificador))
        usuario = await cliente.get_me()
        grupo_id = utils.get_peer_id(grupo)
        origem = getattr(grupo, "title", identificador)
        trabalhador_alertas = asyncio.create_task(
            processar_fila_alertas(
                fila_alertas,
                caminho_banco,
                str(usuario.id),
                token,
                chat_id,
            )
        )
        cliente.add_event_handler(
            criar_tratador(grupo_id, str(usuario.id), origem, fila_alertas),
            events.NewMessage(chats=grupo),
        )
        await cliente.run_until_disconnected()
    finally:
        if trabalhador_alertas is not None:
            await fila_alertas.join()
            trabalhador_alertas.cancel()
            try:
                await trabalhador_alertas
            except asyncio.CancelledError:
                pass
        await cliente.disconnect()


def main() -> None:
    asyncio.run(_executar())


if __name__ == "__main__":
    main()
