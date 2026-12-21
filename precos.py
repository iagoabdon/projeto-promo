import re


_VALOR_RE = r"R\$\s*((?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?)(?!\d)(?![.,]\d)"
_PRECO_RE = re.compile(_VALOR_RE, re.IGNORECASE)
_DE_POR_RE = re.compile(
    rf"\bde\s+{_VALOR_RE}\s+por\s+{_VALOR_RE}",
    re.IGNORECASE,
)


def _para_float(valor: str) -> float:
    return float(valor.replace(".", "").replace(",", "."))


def extrair_precos(texto: str) -> tuple[float | None, float] | None:
    correspondencia = _DE_POR_RE.search(texto)
    if correspondencia:
        return (
            _para_float(correspondencia.group(1)),
            _para_float(correspondencia.group(2)),
        )

    correspondencia = _PRECO_RE.search(texto)
    if correspondencia:
        return None, _para_float(correspondencia.group(1))

    return None
