"""Consumo diário estimado de um equipamento (puro, sem banco).

- Energia: `potencia_kw * horas_uso_diario`, em kWh/dia.
- Água: `vazao_litros_min * 60 * horas_uso_diario`, em litros/dia.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.agente.dominio import ErroAgente, Recurso

CASAS_CONSUMO = Decimal("0.0001")  # mesma escala da coluna Numeric(14, 4)
CASAS_DINHEIRO = Decimal("0.01")
MINUTOS_POR_HORA = Decimal(60)
HORAS_POR_DIA = Decimal(24)
LITROS_POR_M3 = Decimal(1000)


def _finito_nao_negativo(nome: str, valor: object) -> Decimal:
    if not isinstance(valor, Decimal) or not valor.is_finite() or valor < 0:
        raise ErroAgente(f"{nome} deve ser um Decimal finito e não negativo.")
    return valor


def consumo_diario_estimado(
    recurso: Recurso,
    horas_uso_diario: Decimal,
    potencia_kw: Decimal | None = None,
    vazao_litros_min: Decimal | None = None,
) -> Decimal:
    """kWh/dia (energia) ou litros/dia (água), arredondado a 4 casas."""
    horas = _finito_nao_negativo("horas_uso_diario", horas_uso_diario)
    if horas > HORAS_POR_DIA:
        raise ErroAgente("horas_uso_diario deve estar entre 0 e 24.")
    if recurso is Recurso.ENERGIA:
        if potencia_kw is None or vazao_litros_min is not None:
            raise ErroAgente("Energia exige potencia_kw e não aceita vazao_litros_min.")
        medida = _finito_nao_negativo("potencia_kw", potencia_kw)
    else:
        if vazao_litros_min is None or potencia_kw is not None:
            raise ErroAgente("Água exige vazao_litros_min e não aceita potencia_kw.")
        medida = _finito_nao_negativo("vazao_litros_min", vazao_litros_min) * MINUTOS_POR_HORA
    return (medida * horas).quantize(CASAS_CONSUMO, rounding=ROUND_HALF_UP)


def valor_economia_rs(recurso: Recurso, economia: Decimal, tarifa: Decimal) -> Decimal:
    """Valor em R$ da economia informada, arredondado a centavos (ROUND_HALF_UP).

    - Energia: `economia_kwh * tarifa_rs_kwh`.
    - Água: `(economia_litros / 1000) * tarifa_rs_m3`.
    """
    qtd = _finito_nao_negativo("economia", economia)
    preco = _finito_nao_negativo("tarifa", tarifa)
    if preco == 0:
        raise ErroAgente("tarifa deve ser maior que zero.")
    unidades = qtd if recurso is Recurso.ENERGIA else qtd / LITROS_POR_M3
    return (unidades * preco).quantize(CASAS_DINHEIRO, rounding=ROUND_HALF_UP)
