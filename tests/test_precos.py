import pytest

from precos import extrair_precos


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("R$ 899", (None, 899.0)),
        ("R$899", (None, 899.0)),
        ("RS 899", (None, 899.0)),
        ("899 reais", (None, 899.0)),
        ("899,90", (None, 899.90)),
        ("por 899", (None, 899.0)),
        ("apenas 899", (None, 899.0)),
        ("a partir de 899", (None, 899.0)),
        ("de 1500 por 899", (1500.0, 899.0)),
        ("de R$ 1500 por R$899", (1500.0, 899.0)),
        ("de 1500 por R$ 899", (1500.0, 899.0)),
        ("de R$ 1500 por 899", (1500.0, 899.0)),
        ("de R$ 2.000 por R$ 1.400, texto", (2000.0, 1400.0)),
    ],
)
def test_extrai_formatos_de_preco(texto, esperado):
    assert extrair_precos(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        "4,1L",
        "4,1 L",
        "128GB",
        "128 GB",
        "128 TB",
        "50 W",
        "3 kg",
        "3 g",
        "3 ml",
        "50 polegadas",
        "50 pol",
        "3 un",
        "3 unidades",
        "12x",
        "12 x",
        "50 V",
        "50 volts",
        "50 Hz",
        "por 4,1 L",
        "por 128 GB",
        "por 3 unidades",
        "por 12 x",
        "por 50 polegadas",
        "RA9200",
        "R$ RA9200",
    ],
)
def test_ignora_numeros_de_especificacoes_e_unidades(texto):
    assert extrair_precos(texto) is None


def test_moeda_explicita_identifica_preco_mesmo_antes_de_unidade():
    assert extrair_precos("R$ 50 V") == (None, 50.0)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("R$ 899 + cupom R$ 50 OFF", (None, 899.0)),
        ("R$ 899 + frete R$ 50", (None, 899.0)),
        ("R$ 899 com cashback R$ 50", (None, 899.0)),
        ("R$ 899 + R$ 50 OFF", (None, 899.0)),
        ("R$ 899 com R$ 50 de desconto", (None, 899.0)),
    ],
)
def test_ignora_valores_de_cupom_frete_cashback_off_e_desconto(
    texto, esperado
):
    assert extrair_precos(texto) == esperado


def test_sinaliza_precos_ambiguos():
    with pytest.raises(ValueError, match="preco_ambiguo"):
        extrair_precos("R$ 899 no pix ou R$ 999 no cartão")


def test_extrai_preco_unico():
    assert extrair_precos("Airfryer Philips por R$ 1.299,90") == (None, 1299.90)


def test_extrai_preco_original_e_atual():
    texto = "Oferta da semana: de R$ 2.000 por R$ 1.400, somente hoje!"
    assert extrair_precos(texto) == (2000.0, 1400.0)


def test_extrai_preco_sem_espaco_apos_simbolo():
    assert extrair_precos("Oferta por R$1299") == (None, 1299.0)


def test_usa_primeiro_preco_sem_indicacao_de_desconto():
    texto = "Produto por R$ 1.400 ou parcelado em 10x de R$ 140"
    assert extrair_precos(texto) == (None, 1400.0)


def test_retorna_none_quando_nao_encontra_preco():
    assert extrair_precos("Airfryer Philips em promoção") is None
