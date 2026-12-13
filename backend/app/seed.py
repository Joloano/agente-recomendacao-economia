"""Seed idempotente do banco a partir dos datasets de energia e de água (#27).

Execução:
    python -m app.seed
    docker compose run --rm api python -m app.seed

O que garante (de forma idempotente, podendo rodar repetidas vezes sem duplicar nada):
- Usuário administrador inicial a partir de `ADMIN_NOME`, `ADMIN_EMAIL` e `ADMIN_SENHA`,
  já com `email_verificado_em` preenchido e papel `admin`.
- Categorias de energia e de água com a descrição da ação recomendada (`EstrategiaEnergia.ACOES`
  e `EstrategiaAgua.ACOES`, com fallback para `ACAO_PADRAO`).
- As 10 residências (`R01` a `R10`), unificando metas e tarifas dos datasets de energia e de água,
  com os 4 pesos de preferência dos moradores.
- Todos os equipamentos de energia (`dataset_consumo_energia.csv`) e de água
  (`dataset_consumo_agua.csv`) de cada residência.

Nota sobre `horas_uso_diario > 24` no dataset acadêmico de energia: algumas geladeiras do CSV
original trazem valores como 25,66 h por ruído sintético de geração. Como a coluna tem o CHECK
`horas_no_maximo_24`, o seed limita `horas_uso_diario` a 24 h e ajusta `potencia_kw` na mesma
proporção para preservar o `consumo_diario_estimado_kwh` exato do dataset.
"""

import csv
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agente import (
    Essencialidade,
    EstrategiaAgua,
    EstrategiaEnergia,
    Pesos,
    Recurso,
    consumo_diario_estimado,
)
from app.agente.consumo import CASAS_CONSUMO, HORAS_POR_DIA
from app.core.banco import fabrica_sessao
from app.core.config import Configuracoes, obter_configuracoes
from app.core.seguranca import gerar_hash, verificar_senha
from app.modelos import Categoria, Equipamento, Papel, Preferencia, Residencia, Usuario

logger = logging.getLogger(__name__)

CASAS_MEDIDA = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class ResultadoSeed:
    admin_criado: bool
    categorias_criadas: int
    residencias_criadas: int
    equipamentos_criados: int


def pasta_dados_padrao() -> Path:
    """Localiza `dados/` na raiz do monorepo ou em `/app/dados` dentro do container."""
    for candidata in (
        Path(__file__).resolve().parents[1] / "dados",
        Path(__file__).resolve().parents[2] / "dados",
    ):
        if candidata.is_dir():
            return candidata
    raise FileNotFoundError("Pasta 'dados/' não encontrada.")


def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def _acao_categoria(recurso: Recurso, nome: str) -> str:
    if recurso is Recurso.ENERGIA:
        return EstrategiaEnergia.ACOES.get(nome, EstrategiaEnergia.ACAO_PADRAO)
    return EstrategiaAgua.ACOES.get(nome, EstrategiaAgua.ACAO_PADRAO)


def _garantir_admin(sessao: Session, config: Configuracoes) -> tuple[Usuario, bool]:
    email = str(config.admin_email).strip().lower()
    senha = config.admin_senha.get_secret_value()
    existente = sessao.scalar(select(Usuario).where(Usuario.email == email))
    if existente is not None:
        existente.papel = Papel.ADMIN
        existente.ativo = True
        if existente.email_verificado_em is None:
            existente.email_verificado_em = datetime.now(UTC)
        if not verificar_senha(senha, existente.senha_hash):
            existente.senha_hash = gerar_hash(senha)
        return existente, False

    admin = Usuario(
        nome=config.admin_nome.strip() or "Administrador",
        email=email,
        senha_hash=gerar_hash(senha),
        papel=Papel.ADMIN,
        ativo=True,
        email_verificado_em=datetime.now(UTC),
    )
    sessao.add(admin)
    sessao.flush()
    return admin, True


def _garantir_categorias(
    sessao: Session,
    linhas_energia: list[dict[str, str]],
    linhas_agua: list[dict[str, str]],
) -> tuple[dict[tuple[Recurso, str], Categoria], int]:
    nomes_energia = set(EstrategiaEnergia.ACOES) | {r["categoria"].strip() for r in linhas_energia}
    nomes_agua = set(EstrategiaAgua.ACOES) | {r["categoria"].strip() for r in linhas_agua}
    desejadas = [
        *((Recurso.ENERGIA, nome) for nome in sorted(nomes_energia)),
        *((Recurso.AGUA, nome) for nome in sorted(nomes_agua)),
    ]

    existentes = {(c.recurso, c.nome): c for c in sessao.scalars(select(Categoria)).all()}
    criadas = 0
    for recurso, nome in desejadas:
        chave = (recurso, nome)
        if chave not in existentes:
            categoria = Categoria(
                nome=nome,
                recurso=recurso,
                descricao_acao=_acao_categoria(recurso, nome),
            )
            sessao.add(categoria)
            existentes[chave] = categoria
            criadas += 1
    sessao.flush()
    return existentes, criadas


def _agrupar_por_residencia(linhas: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    grupos: dict[str, list[dict[str, str]]] = {}
    for linha in linhas:
        grupos.setdefault(linha["residencia_id"].strip(), []).append(linha)
    return grupos


def _garantir_residencia(
    sessao: Session,
    dono: Usuario,
    codigo: str,
    primeiro_e: dict[str, str],
    primeiro_a: dict[str, str],
) -> tuple[Residencia, bool]:
    pesos = Pesos(
        economia=Decimal(primeiro_e["peso_economia"]),
        conforto=Decimal(primeiro_e["peso_conforto"]),
        flexibilidade=Decimal(primeiro_e["peso_flexibilidade"]),
        baixo_esforco=Decimal(primeiro_e["peso_baixo_esforco"]),
    )
    residencia = sessao.scalar(
        select(Residencia).where(Residencia.usuario_id == dono.id, Residencia.nome == codigo)
    )
    criada = False
    if residencia is None:
        residencia = Residencia(
            usuario_id=dono.id,
            nome=codigo,
            numero_moradores=int(primeiro_e["numero_moradores"]),
            meta_energia_kwh_dia=Decimal(primeiro_e["meta_consumo_diario_kwh"]),
            meta_agua_litros_dia=Decimal(primeiro_a["meta_consumo_diario_litros"]),
            tarifa_energia_rs_kwh=Decimal(primeiro_e["tarifa_base_rs_kwh"]),
            tarifa_agua_rs_m3=Decimal(primeiro_a["tarifa_base_rs_m3"]),
            perfil_morador=primeiro_e["perfil_morador"].strip() or None,
        )
        sessao.add(residencia)
        sessao.flush()
        criada = True

    pref = sessao.scalar(select(Preferencia).where(Preferencia.residencia_id == residencia.id))
    if pref is None:
        sessao.add(
            Preferencia(
                residencia_id=residencia.id,
                peso_economia=pesos.economia,
                peso_conforto=pesos.conforto,
                peso_flexibilidade=pesos.flexibilidade,
                peso_baixo_esforco=pesos.baixo_esforco,
            )
        )
        sessao.flush()
    return residencia, criada


def _normalizar_energia(linha: dict[str, str]) -> tuple[Decimal, Decimal, Decimal]:
    horas = Decimal(linha["horas_uso_diario"])
    potencia = Decimal(linha["potencia_kw"])
    consumo_csv = Decimal(linha["consumo_diario_estimado_kwh"]).quantize(
        CASAS_CONSUMO, rounding=ROUND_HALF_UP
    )
    if horas > HORAS_POR_DIA:
        horas = HORAS_POR_DIA
        potencia = (consumo_csv / HORAS_POR_DIA).quantize(CASAS_MEDIDA, rounding=ROUND_HALF_UP)
        consumo = consumo_csv
    else:
        consumo = consumo_diario_estimado(Recurso.ENERGIA, horas, potencia_kw=potencia)
    return potencia, horas, consumo


def _garantir_equipamentos_residencia(
    sessao: Session,
    residencia: Residencia,
    categorias: dict[tuple[Recurso, str], Categoria],
    linhas_e: list[dict[str, str]],
    linhas_a: list[dict[str, str]],
) -> int:
    existentes = {
        (eq.recurso, eq.nome)
        for eq in sessao.scalars(
            select(Equipamento).where(
                Equipamento.residencia_id == residencia.id,
                Equipamento.removido_em.is_(None),
            )
        ).all()
    }
    criados = 0

    for linha in linhas_e:
        nome = linha["equipamento"].strip()
        if (Recurso.ENERGIA, nome) in existentes:
            continue
        potencia, horas, consumo = _normalizar_energia(linha)
        economia = min(Decimal(linha["economia_potencial_reducao_kwh"]), consumo)
        categoria = categorias[(Recurso.ENERGIA, linha["categoria"].strip())]
        sessao.add(
            Equipamento(
                residencia_id=residencia.id,
                categoria_id=categoria.id,
                nome=nome,
                recurso=Recurso.ENERGIA,
                potencia_kw=potencia,
                vazao_litros_min=None,
                horas_uso_diario=horas,
                consumo_diario_estimado=consumo,
                reducao_uso=linha["reducao_uso"].strip() == "True",
                essencialidade=Essencialidade(linha["essencialidade"].strip()),
                impacto_conforto_1a5=int(linha["impacto_conforto_1a5"]),
                flexibilidade_1a5=int(linha["flexibilidade_reducao_uso_1a5"]),
                esforco_1a5=int(linha["esforco_1a5"]),
                economia_potencial=economia,
            )
        )
        existentes.add((Recurso.ENERGIA, nome))
        criados += 1

    for linha in linhas_a:
        nome = linha["equipamento"].strip()
        if (Recurso.AGUA, nome) in existentes:
            continue
        vazao = Decimal(linha["vazao_litros_min"])
        horas = Decimal(linha["horas_uso_diario"])
        consumo = consumo_diario_estimado(Recurso.AGUA, horas, vazao_litros_min=vazao)
        economia = min(Decimal(linha["economia_potencial_reducao_litros"]), consumo)
        categoria = categorias[(Recurso.AGUA, linha["categoria"].strip())]
        sessao.add(
            Equipamento(
                residencia_id=residencia.id,
                categoria_id=categoria.id,
                nome=nome,
                recurso=Recurso.AGUA,
                potencia_kw=None,
                vazao_litros_min=vazao,
                horas_uso_diario=horas,
                consumo_diario_estimado=consumo,
                reducao_uso=linha["reducao_uso"].strip() == "True",
                essencialidade=Essencialidade(linha["essencialidade"].strip()),
                impacto_conforto_1a5=int(linha["impacto_conforto_1a5"]),
                flexibilidade_1a5=int(linha["flexibilidade_reducao_uso_1a5"]),
                esforco_1a5=int(linha["esforco_1a5"]),
                economia_potencial=economia,
            )
        )
        existentes.add((Recurso.AGUA, nome))
        criados += 1

    return criados


def executar_seed(
    sessao: Session,
    config: Configuracoes,
    pasta_dados: Path | None = None,
) -> ResultadoSeed:
    pasta = pasta_dados or pasta_dados_padrao()
    linhas_energia = _ler_csv(pasta / "dataset_consumo_energia.csv")
    linhas_agua = _ler_csv(pasta / "dataset_consumo_agua.csv")

    por_res_e = _agrupar_por_residencia(linhas_energia)
    por_res_a = _agrupar_por_residencia(linhas_agua)
    codigos = sorted(set(por_res_e) | set(por_res_a))
    if set(por_res_e) != set(por_res_a):
        raise ValueError("Os datasets de energia e de água devem ter as mesmas residências.")

    admin, admin_criado = _garantir_admin(sessao, config)
    categorias, categorias_criadas = _garantir_categorias(sessao, linhas_energia, linhas_agua)

    residencias_criadas = 0
    equipamentos_criados = 0
    for codigo in codigos:
        linhas_e = por_res_e[codigo]
        linhas_a = por_res_a[codigo]
        residencia, nova = _garantir_residencia(sessao, admin, codigo, linhas_e[0], linhas_a[0])
        if nova:
            residencias_criadas += 1
        equipamentos_criados += _garantir_equipamentos_residencia(
            sessao, residencia, categorias, linhas_e, linhas_a
        )

    sessao.commit()
    return ResultadoSeed(
        admin_criado=admin_criado,
        categorias_criadas=categorias_criadas,
        residencias_criadas=residencias_criadas,
        equipamentos_criados=equipamentos_criados,
    )


def main() -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    config = obter_configuracoes()
    with fabrica_sessao()() as sessao:
        resultado = executar_seed(sessao, config)
    logger.info(
        "Seed concluído: admin_criado=%s, categorias=%d, residencias=%d, equipamentos=%d",
        resultado.admin_criado,
        resultado.categorias_criadas,
        resultado.residencias_criadas,
        resultado.equipamentos_criados,
    )


if __name__ == "__main__":  # pragma: no cover
    main()
