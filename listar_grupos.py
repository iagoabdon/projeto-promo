import asyncio
import getpass

from telethon import TelegramClient

from telegram_config import carregar_configuracao


async def _listar_grupos() -> None:
    configuracao = carregar_configuracao()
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
        async for dialogo in cliente.iter_dialogs():
            if dialogo.is_group:
                nome = " ".join(dialogo.name.split())
                print(f"{nome}\t{dialogo.id}")
    finally:
        await cliente.disconnect()


def main() -> None:
    asyncio.run(_listar_grupos())


if __name__ == "__main__":
    main()
