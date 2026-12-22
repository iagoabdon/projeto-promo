import asyncio
import json
import logging
import sqlite3
import ssl
import threading
from io import BytesIO
from urllib.error import URLError

import pytest

import alerta
import certifi
from alerta import (
    ErroEnvioAlerta,
    enfileirar_alerta,
    enviar_alerta,
    formatar_alerta,
    processar_fila_alertas,
)
from banco import (
    inicializar_banco,
    obter_preco_alertado,
    registrar_alerta,
    salvar_oferta,
)
from processador import ResultadoProcessamento


def _resultado(link, preco, titulo="Produto", preco_original=None):
    return ResultadoProcessamento(
        "otima",
        "bom_preco",
        titulo,
        preco,
        preco_original,
        link,
    )


def test_formata_mensagem_em_texto_puro_e_corta_titulo():
    resultado = _resultado(
        "https://loja.example/item",
        899.9,
        "Título longo " * 20,
        1200.0,
    )

    texto = formatar_alerta(resultado)

    assert texto.startswith("Título: ")
    assert "Preço atual: R$ 899,90" in texto
    assert "Preço original: R$ 1.200,00" in texto
    assert "Motivo: bom_preco" in texto
    assert "Link: https://loja.example/item" in texto
    titulo = texto.splitlines()[0].removeprefix("Título: ")
    assert len(titulo) <= 120
    assert titulo.endswith("...")


def test_envia_json_sem_parse_mode_com_contexto_tls_verificado_simulado(
    monkeypatch,
):
    chamadas = []
    cafiles = []
    criar_contexto = ssl.create_default_context

    def criar_contexto_com_cafile(*, cafile):
        cafiles.append(cafile)
        return criar_contexto(cafile=cafile)

    monkeypatch.setattr(
        alerta.ssl, "create_default_context", criar_contexto_com_cafile
    )

    def abrir_url(requisicao, timeout, context):
        chamadas.append(
            (
                requisicao.method,
                json.loads(requisicao.data.decode("utf-8")),
                timeout,
                context.verify_mode,
                context.check_hostname,
                context.cert_store_stats()["x509_ca"] > 0,
            )
        )
        return BytesIO(b'{"ok": true}')

    enviar_alerta(
        "token-falso",
        "12345",
        "texto simples",
        timeout=3,
        abrir_url=abrir_url,
    )

    assert chamadas == [
        (
            "POST",
            {"chat_id": "12345", "text": "texto simples"},
            3,
            ssl.CERT_REQUIRED,
            True,
            True,
        )
    ]
    assert cafiles == [certifi.where()]


def test_erro_de_rede_nao_expoe_excecao_original():
    def abrir_url(*args, **kwargs):
        raise URLError("erro com token-falso")

    with pytest.raises(ErroEnvioAlerta) as erro:
        enviar_alerta(
            "token-falso",
            "12345",
            "texto simples",
            abrir_url=abrir_url,
        )

    assert str(erro.value) == "Falha no envio do alerta."
    assert "token-falso" not in str(erro.value)
    assert "erro com" not in str(erro.value)


def test_tabela_de_alertas_e_aditiva_e_tem_usuario_id(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    salvar_oferta(
        caminho,
        "usuario-1",
        "Produto",
        900.0,
        "https://loja.example/item",
        "grupo",
    )

    inicializar_banco(caminho)

    with sqlite3.connect(caminho) as conexao:
        oferta = conexao.execute(
            "SELECT titulo, preco FROM ofertas"
        ).fetchone()
        colunas = {
            linha[1] for linha in conexao.execute("PRAGMA table_info(alertas)")
        }

    assert oferta == ("Produto", 900.0)
    assert "usuario_id" in colunas


def test_deduplica_por_usuario_link_normalizado_e_registra_preco(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    link = "https://loja.example/item"
    salvar_oferta(caminho, "usuario-1", "Produto", 900, link, "grupo")

    registrar_alerta(
        caminho,
        "usuario-1",
        f"{link}?utm_source=telegram",
        900.0,
    )

    assert obter_preco_alertado(caminho, "usuario-1", link) == 900.0
    assert obter_preco_alertado(
        caminho, "usuario-1", f"{link}?outro=valor"
    ) == 900.0
    assert obter_preco_alertado(caminho, "usuario-2", link) is None


def test_fila_descarta_o_mais_antigo_com_log_generico(caplog):
    fila = asyncio.Queue(maxsize=2)
    antigos = (
        _resultado("https://loja.example/1", 100, "conteúdo antigo 1"),
        _resultado("https://loja.example/2", 100, "conteúdo antigo 2"),
        _resultado("https://loja.example/3", 100, "conteúdo novo"),
    )

    with caplog.at_level(logging.WARNING, logger="alerta"):
        for resultado in antigos:
            enfileirar_alerta(fila, resultado)

    assert fila.get_nowait() == antigos[1]
    assert fila.get_nowait() == antigos[2]
    assert len(caplog.records) == 1
    assert "conteúdo" not in caplog.text


def test_fila_envia_em_ordem_so_apos_queda_e_fora_do_loop(tmp_path):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    link = "https://loja.example/item"
    salvar_oferta(caminho, "usuario-1", "Produto", 1000, link, "grupo")
    fila = asyncio.Queue()
    envios = []
    threads = []
    esperas = []
    thread_principal = threading.get_ident()

    def enviar(token, chat_id, texto, timeout):
        threads.append(threading.get_ident())
        envios.append(texto)

    async def dormir(segundos):
        esperas.append(segundos)

    async def executar():
        trabalhador = asyncio.create_task(
            processar_fila_alertas(
                fila,
                caminho,
                "usuario-1",
                "token-falso",
                "12345",
                enviar=enviar,
                dormir=dormir,
                intervalo=10,
            )
        )
        for preco in (1000.0, 1000.0, 1100.0, 900.0):
            fila.put_nowait(_resultado(link, preco))
        await asyncio.wait_for(fila.join(), timeout=3)
        trabalhador.cancel()
        with pytest.raises(asyncio.CancelledError):
            await trabalhador

    asyncio.run(executar())

    assert len(envios) == 2
    assert "Preço atual: R$ 1.000,00" in envios[0]
    assert "Preço atual: R$ 900,00" in envios[1]
    assert len(threads) == 2
    assert all(thread != thread_principal for thread in threads)
    assert len(esperas) == 1
    assert 0 < esperas[0] <= 10
    assert obter_preco_alertado(caminho, "usuario-1", link) == 900.0


def test_falha_de_envio_nao_marca_alerta_e_nao_para_a_fila(tmp_path, caplog):
    caminho = tmp_path / "ofertas.db"
    inicializar_banco(caminho)
    link = "https://loja.example/item"
    salvar_oferta(caminho, "usuario-1", "Produto", 900, link, "grupo")
    fila = asyncio.Queue()

    def falhar(*args):
        raise ErroEnvioAlerta()

    async def executar():
        trabalhador = asyncio.create_task(
            processar_fila_alertas(
                fila,
                caminho,
                "usuario-1",
                "token-falso",
                "12345",
                enviar=falhar,
                intervalo=0,
            )
        )
        fila.put_nowait(_resultado(link, 900))
        await asyncio.wait_for(fila.join(), timeout=3)
        assert not trabalhador.done()
        trabalhador.cancel()
        with pytest.raises(asyncio.CancelledError):
            await trabalhador

    with caplog.at_level(logging.WARNING, logger="alerta"):
        asyncio.run(executar())

    assert obter_preco_alertado(caminho, "usuario-1", link) is None
    assert "token-falso" not in caplog.text
    assert "Produto" not in caplog.text
