import asyncio
from types import SimpleNamespace

from telegram_leitor import criar_tratador


def test_ignora_mensagem_de_outro_grupo(capsys):
    chamadas = []
    tratar = criar_tratador(
        grupo_id=123,
        usuario_id="usuario-1",
        origem="grupo de teste",
        processador=lambda *args: chamadas.append(args) or ("ok", "preco_regular"),
    )
    evento = SimpleNamespace(chat_id=456, raw_text="texto privado da mensagem")

    asyncio.run(tratar(evento))

    assert chamadas == []
    assert capsys.readouterr().out == ""


def test_entrega_mensagem_e_imprime_apenas_classificacao_e_motivo(capsys):
    chamadas = []
    tratar = criar_tratador(
        grupo_id=123,
        usuario_id="usuario-1",
        origem="grupo de teste",
        processador=lambda *args: chamadas.append(args) or ("otima", "bom_preco"),
    )
    evento = SimpleNamespace(
        chat_id=123,
        raw_text="Airfryer Philips por R$ 900 texto que não deve ser impresso",
    )

    asyncio.run(tratar(evento))

    assert chamadas == [
        (
            "Airfryer Philips por R$ 900 texto que não deve ser impresso",
            "grupo de teste",
            "usuario-1",
        )
    ]
    assert capsys.readouterr().out == "otima: bom_preco\n"
