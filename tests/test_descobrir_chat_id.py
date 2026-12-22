import json
import ssl
from io import BytesIO

import certifi

import descobrir_chat_id
from descobrir_chat_id import consultar_chat_ids, extrair_chat_ids


def test_extrai_apenas_chat_ids_privados_sem_ler_conteudo():
    retorno = {
        "ok": True,
        "result": [
            {"message": {"chat": {"id": 321, "type": "private"}}},
            {"message": {"chat": {"id": -1007, "type": "supergroup"}}},
            {"message": {"chat": {"id": 321, "type": "private"}}},
        ],
    }

    assert extrair_chat_ids(retorno) == [321]


def test_consulta_chat_ids_com_get_simulado_e_tls_verificado(monkeypatch):
    chamadas = []
    cafiles = []
    criar_contexto = ssl.create_default_context
    retorno = {"ok": True, "result": []}

    def criar_contexto_com_cafile(*, cafile):
        cafiles.append(cafile)
        return criar_contexto(cafile=cafile)

    monkeypatch.setattr(
        descobrir_chat_id.ssl,
        "create_default_context",
        criar_contexto_com_cafile,
    )

    def abrir_url(requisicao, timeout, context):
        chamadas.append(
            (
                requisicao.method,
                requisicao.data,
                timeout,
                context.verify_mode,
                context.check_hostname,
                context.cert_store_stats()["x509_ca"] > 0,
            )
        )
        return BytesIO(json.dumps(retorno).encode("utf-8"))

    assert consultar_chat_ids(
        "token-falso",
        timeout=2,
        abrir_url=abrir_url,
    ) == []
    assert chamadas == [
        ("GET", None, 2, ssl.CERT_REQUIRED, True, True)
    ]
    assert cafiles == [certifi.where()]
