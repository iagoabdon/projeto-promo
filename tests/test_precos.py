from precos import extrair_precos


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
