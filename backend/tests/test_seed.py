from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.agente import EstrategiaAgua, EstrategiaEnergia, Recurso
from app.core.config import Ambiente, Configuracoes
from app.modelos import Base, Categoria, Equipamento, Papel, Preferencia, Residencia, Usuario
from app.seed import _normalizar_energia, executar_seed, pasta_dados_padrao

TABELAS_SEED = [
    Base.metadata.tables["usuario"],
    Base.metadata.tables["categoria"],
    Base.metadata.tables["residencia"],
    Base.metadata.tables["preferencia"],
    Base.metadata.tables["equipamento"],
]


@pytest.fixture
def sessao_sqlite() -> Session:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine, tables=TABELAS_SEED)
    return Session(engine)


def _config_seed() -> Configuracoes:
    return Configuracoes(
        _env_file=None,
        ambiente=Ambiente.TESTE,
        admin_nome="Admin Inicial",
        admin_email="admin@exemplo.com",
        admin_senha=SecretStr("senha-admin-segura-123"),
        jwt_segredo=SecretStr("s" * 48),
    )


def test_pasta_dados_padrao_contem_os_dois_datasets() -> None:
    pasta = pasta_dados_padrao()
    assert (pasta / "dataset_consumo_energia.csv").is_file()
    assert (pasta / "dataset_consumo_agua.csv").is_file()


def test_normalizar_energia_limita_horas_a_24_preservando_consumo() -> None:
    potencia, horas, consumo = _normalizar_energia(
        {
            "horas_uso_diario": "25.66",
            "potencia_kw": "0.18",
            "consumo_diario_estimado_kwh": "4.619",
        }
    )
    assert horas == Decimal(24)
    assert consumo == Decimal("4.6190")
    assert potencia > Decimal("0.18")


def test_seed_cria_admin_categorias_10_residencias_e_e_idempotente(
    sessao_sqlite: Session,
) -> None:
    config = _config_seed()
    primeiro = executar_seed(sessao_sqlite, config)

    assert primeiro.admin_criado is True
    assert primeiro.residencias_criadas == 10
    assert primeiro.equipamentos_criados == 120  # 60 de energia + 60 de água
    assert primeiro.categorias_criadas >= len(EstrategiaEnergia.ACOES) + len(EstrategiaAgua.ACOES)

    admin = sessao_sqlite.scalar(select(Usuario).where(Usuario.email == "admin@exemplo.com"))
    assert admin is not None
    assert admin.papel is Papel.ADMIN
    assert admin.email_verificado_em is not None

    assert sessao_sqlite.scalar(select(func.count()).select_from(Residencia)) == 10
    assert sessao_sqlite.scalar(select(func.count()).select_from(Preferencia)) == 10
    assert (
        sessao_sqlite.scalar(
            select(func.count())
            .select_from(Equipamento)
            .where(Equipamento.recurso == Recurso.ENERGIA)
        )
        == 60
    )
    assert (
        sessao_sqlite.scalar(
            select(func.count()).select_from(Equipamento).where(Equipamento.recurso == Recurso.AGUA)
        )
        == 60
    )

    cat_tv = sessao_sqlite.scalar(
        select(Categoria).where(
            Categoria.recurso == Recurso.ENERGIA, Categoria.nome == "entretenimento"
        )
    )
    assert cat_tv is not None
    assert cat_tv.descricao_acao == EstrategiaEnergia.ACOES["entretenimento"]

    # Rodar o seed uma segunda vez não duplica nada.
    segundo = executar_seed(sessao_sqlite, config)
    assert segundo.admin_criado is False
    assert segundo.categorias_criadas == 0
    assert segundo.residencias_criadas == 0
    assert segundo.equipamentos_criados == 0
    assert sessao_sqlite.scalar(select(func.count()).select_from(Equipamento)) == 120


def test_seed_recusa_datasets_com_residencias_divergentes(
    sessao_sqlite: Session, tmp_path: Path
) -> None:
    (tmp_path / "dataset_consumo_energia.csv").write_text(
        "residencia_id,categoria\nR01,cozinha\n", encoding="utf-8"
    )
    (tmp_path / "dataset_consumo_agua.csv").write_text(
        "residencia_id,categoria\nR02,banho\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="mesmas residências"):
        executar_seed(sessao_sqlite, _config_seed(), pasta_dados=tmp_path)
