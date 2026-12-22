import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class ConfiguracaoTelegram:
    api_id: int
    api_hash: str
    telefone: str
    grupo_teste: str | None
    caminho_sessao: Path


def carregar_configuracao() -> ConfiguracaoTelegram:
    load_dotenv(Path(__file__).resolve().with_name(".env"))

    api_id_texto = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    telefone = os.getenv("TELEGRAM_PHONE")
    if not api_id_texto or not api_hash or not telefone:
        raise ValueError(
            "Configure TELEGRAM_API_ID, TELEGRAM_API_HASH e TELEGRAM_PHONE no .env"
        )

    try:
        api_id = int(api_id_texto)
    except ValueError as erro:
        raise ValueError("TELEGRAM_API_ID deve ser numérico") from erro

    return ConfiguracaoTelegram(
        api_id=api_id,
        api_hash=api_hash,
        telefone=telefone,
        grupo_teste=os.getenv("TELEGRAM_GRUPO_TESTE"),
        caminho_sessao=Path.home() / ".projeto-promo" / "telegram_session",
    )
