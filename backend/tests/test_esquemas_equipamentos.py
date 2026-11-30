import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.agente.dominio import Recurso
from app.core.erros import CampoRecusado
from app.esquemas.equipamentos import (
    CategoriaAtualizacao,
    EquipamentoAtualizacao,
    EquipamentoCriacao,
)
from app.servicos.equipamentos import validar_estado

BASE: dict[str, Any] = {
    "nome": "Chuveiro",
    "categoria_id": str(uuid.uuid4()),
    "recurso": "agua",
    "vazao_litros_min": "9",
    "horas_uso_diario": "0.5",
    "reducao_uso": True,
    "essencialidade": "importante",
    "impacto_conforto_1a5": 3,
    "flexibilidade_1a5": 2,
    "esforco_1a5": 1,
    "economia_potencial": "30",
}


@pytest.mark.parametrize("campo", ["impacto_conforto_1a5", "flexibilidade_1a5", "esforco_1a5"])
@pytest.mark.parametrize("valor", [0, 6])
def test_escalas_fora_de_1_a_5_sao_recusadas(campo: str, valor: int) -> None:
    with pytest.raises(ValidationError):
        EquipamentoCriacao.model_validate({**BASE, campo: valor})


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("essencialidade", "luxo"),
        ("recurso", "gas"),
        ("horas_uso_diario", "24.5"),
        ("vazao_litros_min", "0"),
        ("economia_potencial", "-1"),
        ("consumo_diario_estimado", "1"),
    ],
)
def test_valores_invalidos_e_campos_extras_sao_recusados(campo: str, valor: str) -> None:
    with pytest.raises(ValidationError):
        EquipamentoCriacao.model_validate({**BASE, campo: valor})


def test_patch_aceita_null_so_nas_medidas() -> None:
    assert EquipamentoAtualizacao(potencia_kw=None).model_fields_set == {"potencia_kw"}
    with pytest.raises(ValidationError):
        EquipamentoAtualizacao.model_validate({"nome": None})
    with pytest.raises(ValidationError):
        CategoriaAtualizacao.model_validate({})


def test_validar_estado_aponta_o_campo_da_medida() -> None:
    with pytest.raises(CampoRecusado) as erro:
        validar_estado({"recurso": Recurso.ENERGIA, "potencia_kw": None})
    assert erro.value.campo == "potencia_kw"
    with pytest.raises(CampoRecusado) as erro:
        validar_estado({"recurso": Recurso.AGUA, "vazao_litros_min": Decimal(1), "potencia_kw": 1})
    assert erro.value.campo == "potencia_kw"
    validar_estado({"recurso": Recurso.AGUA, "vazao_litros_min": Decimal(1)})
