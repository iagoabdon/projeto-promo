import json
import ssl
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

import certifi

from alerta import TIMEOUT_ENVIO_SEGUNDOS, carregar_token_bot


class ErroConsultaChat(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Falha ao consultar atualizações do bot.")


def extrair_chat_ids(retorno: Any) -> list[int]:
    if (
        not isinstance(retorno, dict)
        or retorno.get("ok") is not True
        or not isinstance(retorno.get("result"), list)
    ):
        raise ErroConsultaChat()

    chat_ids = set()
    for atualizacao in retorno["result"]:
        if not isinstance(atualizacao, dict):
            continue
        mensagem = atualizacao.get("message") or atualizacao.get("edited_message")
        if not isinstance(mensagem, dict):
            continue
        chat = mensagem.get("chat")
        if not isinstance(chat, dict) or chat.get("type") != "private":
            continue
        chat_id = chat.get("id")
        if isinstance(chat_id, int) and not isinstance(chat_id, bool):
            chat_ids.add(chat_id)
    return sorted(chat_ids)


def consultar_chat_ids(
    token: str,
    timeout: float = TIMEOUT_ENVIO_SEGUNDOS,
    abrir_url=urlopen,
) -> list[int]:
    endereco = f"https://api.telegram.org/bot{token}/getUpdates?limit=100&timeout=0"
    requisicao = Request(endereco, method="GET")
    try:
        contexto_tls = ssl.create_default_context(cafile=certifi.where())
        with abrir_url(
            requisicao,
            timeout=timeout,
            context=contexto_tls,
        ) as resposta:
            retorno = json.loads(resposta.read().decode("utf-8"))
    except (URLError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ErroConsultaChat() from None
    return extrair_chat_ids(retorno)


def main() -> None:
    for chat_id in consultar_chat_ids(carregar_token_bot()):
        print(chat_id)


if __name__ == "__main__":
    main()
