import asyncio
import getpass
from collections.abc import Callable
from pathlib import Path
from typing import Any

from telethon import TelegramClient, events, utils

from processador import processar_mensagem
from telegram_config import carregar_configuracao


def criar_tratador(
    grupo_id: int,
    usuario_id: str,
    origem: str,
    processador: Callable[..., tuple[str, str]] = processar_mensagem,
) -> Callable[[Any], Any]:
    async def tratar_mensagem(evento: Any) -> None:
        if evento.chat_id != grupo_id:
            return

        classificacao, motivo = processador(
            evento.raw_text or "", origem, usuario_id
        )
        print(f"{classificacao}: {motivo}")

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

    configuracao.caminho_sessao.parent.mkdir(parents=True, exist_ok=True)
    cliente = TelegramClient(
        str(configuracao.caminho_sessao),
        configuracao.api_id,
        configuracao.api_hash,
    )
    await cliente.start(
        phone=configuracao.telefone,
        code_callback=lambda: getpass.getpass("Código de login (entrada oculta): "),
    )
    try:
        grupo = await cliente.get_entity(_identificador_grupo(identificador))
        usuario = await cliente.get_me()
        grupo_id = utils.get_peer_id(grupo)
        origem = getattr(grupo, "title", identificador)
        cliente.add_event_handler(
            criar_tratador(grupo_id, str(usuario.id), origem),
            events.NewMessage(chats=grupo),
        )
        await cliente.run_until_disconnected()
    finally:
        await cliente.disconnect()


def main() -> None:
    asyncio.run(_executar())


if __name__ == "__main__":
    main()
