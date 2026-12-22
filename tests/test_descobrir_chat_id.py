import json
from io import BytesIO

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


def test_consulta_chat_ids_com_get_simulado():
    chamadas = []
    retorno = {"ok": True, "result": []}

    def abrir_url(requisicao, timeout):
        chamadas.append((requisicao.method, requisicao.data, timeout))
        return BytesIO(json.dumps(retorno).encode("utf-8"))

    assert consultar_chat_ids(
        "token-falso",
        timeout=2,
        abrir_url=abrir_url,
    ) == []
    assert chamadas == [("GET", None, 2)]
