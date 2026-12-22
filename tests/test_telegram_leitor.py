import asyncio
from types import SimpleNamespace

from processador import ResultadoProcessamento
from telegram_leitor import criar_tratador


def test_ignora_mensagem_de_outro_grupo(capsys):
    chamadas = []
    fila_alertas = asyncio.Queue(maxsize=20)
    tratar = criar_tratador(
        grupo_id=123,
        usuario_id="usuario-1",
        origem="grupo de teste",
        fila_alertas=fila_alertas,
        processador=lambda *args: chamadas.append(args)
        or ResultadoProcessamento("ok", "preco_regular"),
    )
    evento = SimpleNamespace(chat_id=456, raw_text="texto privado da mensagem")

    asyncio.run(tratar(evento))

    assert chamadas == []
    assert fila_alertas.empty()
    assert capsys.readouterr().out == ""


def test_enfileira_so_otimas_e_imprime_classificacao_e_motivo(capsys):
    chamadas = []
    fila_alertas = asyncio.Queue(maxsize=20)
    resultado = ResultadoProcessamento(
        "otima",
        "bom_preco",
        "Título",
        900.0,
        1200.0,
        "https://loja.example/item",
    )
    tratar = criar_tratador(
        grupo_id=123,
        usuario_id="usuario-1",
        origem="grupo de teste",
        fila_alertas=fila_alertas,
        processador=lambda *args: chamadas.append(args) or resultado,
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
    assert fila_alertas.get_nowait() == resultado


def test_nao_enfileira_resultados_nao_otimos(capsys):
    fila_alertas = asyncio.Queue(maxsize=20)
    tratar = criar_tratador(
        grupo_id=123,
        usuario_id="usuario-1",
        origem="grupo de teste",
        fila_alertas=fila_alertas,
        processador=lambda *args: ResultadoProcessamento(
            "ok", "preco_regular"
        ),
    )
    evento = SimpleNamespace(chat_id=123, raw_text="mensagem")

    asyncio.run(tratar(evento))

    assert fila_alertas.empty()
    assert capsys.readouterr().out == "ok: preco_regular\n"
