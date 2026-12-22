import re
from dataclasses import dataclass


_NUMERO_RE = re.compile(
    r"(?<!\w)(?P<valor>(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?)(?![\d.])(?!,\d)"
)
_MOEDA_ANTES_RE = re.compile(r"(?<!\w)R\s*(?:\$|S)\s*$", re.IGNORECASE)
_REAIS_DEPOIS_RE = re.compile(r"^\s*reais\b", re.IGNORECASE)
_UNIDADE_DEPOIS_RE = re.compile(
    r"\s*(?:litros?|polegadas?|unidades?|volts?|kg|gb|tb|ml|pol|un|hz|l|w|g|x|v)\b",
    re.IGNORECASE,
)
_CONTEXTO_PRECO_RE = re.compile(
    r"(?<!\w)(?:a\s+partir\s+de|apenas|por)\s*[:\-]?\s*$",
    re.IGNORECASE,
)
_DE_PREFIXO_RE = re.compile(
    r"(?<!\w)de\s+(?:(?:R\s*(?:\$|S))\s*)?$",
    re.IGNORECASE,
)
_POR_PREFIXO_RE = re.compile(
    r"(?<!\w)por\s+(?:(?:R\s*(?:\$|S))\s*)?$",
    re.IGNORECASE,
)
_AUXILIAR_ANTES_RE = re.compile(
    r"(?<!\w)(?:cupom|frete|cashback|desconto)\b(?:[^\d]{0,24})$",
    re.IGNORECASE,
)
_AUXILIAR_DEPOIS_RE = re.compile(
    r"^\s*(?:de\s+)?(?:cupom|frete|cashback|off|desconto)\b",
    re.IGNORECASE,
)
_PARCELA_ANTES_RE = re.compile(
    r"(?<!\w)\d+\s*x\s*(?:de\s*)?(?:R\s*(?:\$|S)\s*)?$",
    re.IGNORECASE,
)


class PrecoAmbiguoError(ValueError):
    def __init__(self) -> None:
        super().__init__("preco_ambiguo")


@dataclass(frozen=True)
class _Candidato:
    valor: float
    inicio: int
    fim: int
    texto_valor: str
    com_moeda: bool


def _para_float(valor: str) -> float:
    return float(valor.replace(".", "").replace(",", "."))


def _tem_moeda(texto: str, inicio: int) -> bool:
    return bool(_MOEDA_ANTES_RE.search(texto[max(0, inicio - 12) : inicio]))


def _eh_auxiliar(
    texto: str, candidatos: list[_Candidato], indice: int
) -> bool:
    candidato = candidatos[indice]
    limite_inicio = max(0, candidato.inicio - 32)
    if indice:
        limite_inicio = max(limite_inicio, candidatos[indice - 1].fim)
    antes = texto[limite_inicio : candidato.inicio]
    if _AUXILIAR_ANTES_RE.search(antes):
        return True

    limite_fim = candidato.fim + 24
    if indice + 1 < len(candidatos):
        limite_fim = min(limite_fim, candidatos[indice + 1].inicio)
    depois = texto[candidato.fim : limite_fim]
    return bool(_AUXILIAR_DEPOIS_RE.match(depois))


def _eh_par_de_por(
    texto: str, primeiro: _Candidato, segundo: _Candidato
) -> bool:
    antes = texto[max(0, primeiro.inicio - 32) : primeiro.inicio]
    entre = texto[primeiro.fim : segundo.inicio]
    return bool(
        _DE_PREFIXO_RE.search(antes) and _POR_PREFIXO_RE.search(entre)
    )


def extrair_precos(texto: str) -> tuple[float | None, float] | None:
    candidatos_brutos = [
        _Candidato(
            valor=_para_float(match.group("valor")),
            inicio=match.start("valor"),
            fim=match.end("valor"),
            texto_valor=match.group("valor"),
            com_moeda=_tem_moeda(texto, match.start("valor")),
        )
        for match in _NUMERO_RE.finditer(texto)
    ]
    candidatos_validos = []

    for indice, candidato in enumerate(candidatos_brutos):
        cauda = texto[candidato.fim :]
        if not candidato.com_moeda and _UNIDADE_DEPOIS_RE.match(cauda):
            continue
        if _PARCELA_ANTES_RE.search(
            texto[max(0, candidato.inicio - 32) : candidato.inicio]
        ):
            continue
        if _eh_auxiliar(texto, candidatos_brutos, indice):
            continue

        prefixo = texto[max(0, candidato.inicio - 32) : candidato.inicio]
        tem_contexto = bool(_CONTEXTO_PRECO_RE.search(prefixo))
        tem_reais = bool(_REAIS_DEPOIS_RE.match(cauda))
        tem_decimal = "," in candidato.texto_valor
        eh_original = (
            indice + 1 < len(candidatos_brutos)
            and _eh_par_de_por(
                texto, candidato, candidatos_brutos[indice + 1]
            )
        )
        if (
            candidato.com_moeda
            or tem_contexto
            or tem_reais
            or tem_decimal
            or eh_original
        ):
            candidatos_validos.append(candidato)

    if not candidatos_validos:
        return None

    if (
        len(candidatos_validos) == 2
        and _eh_par_de_por(texto, candidatos_validos[0], candidatos_validos[1])
    ):
        return candidatos_validos[0].valor, candidatos_validos[1].valor

    if len(candidatos_validos) > 1:
        raise PrecoAmbiguoError()

    return None, candidatos_validos[0].valor
