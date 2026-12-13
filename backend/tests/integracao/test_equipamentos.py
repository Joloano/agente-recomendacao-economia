"""API de equipamentos e de categorias, contra o PostgreSQL real."""

import uuid
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agente import Recurso
from app.core.erros import TIPO_PROBLEMA, CampoRecusado, Conflito, NaoEncontrado
from app.esquemas.equipamentos import (
    CategoriaAtualizacao,
    EquipamentoAtualizacao,
    EquipamentoCriacao,
)
from app.modelos import Categoria, Equipamento, Recomendacao, Residencia, Usuario
from app.servicos.categorias import ServicoCategorias
from app.servicos.equipamentos import ServicoEquipamentos
from tests.integracao.fabricas import (
    _criar_usuario,
    _nova,
    _recomendacao,
    _residencia,
    _simulacao,
)

URL_CAT = "/api/v1/admin/categorias"
URL_CAT_LEITURA = "/api/v1/categorias"


def _url(residencia_id: str) -> str:
    return f"/api/v1/residencias/{residencia_id}/equipamentos"


@pytest.fixture
def cat_energia(sessao: Session) -> Categoria:
    categoria = Categoria(
        nome="Entretenimento", recurso=Recurso.ENERGIA, descricao_acao="Desligue da tomada."
    )
    sessao.add(categoria)
    sessao.flush()
    return categoria


@pytest.fixture
def cat_agua(sessao: Session) -> Categoria:
    categoria = Categoria(nome="Banho", recurso=Recurso.AGUA, descricao_acao="Banhos curtos.")
    sessao.add(categoria)
    sessao.flush()
    return categoria


def _tv(categoria: Categoria, **mudancas: Any) -> dict[str, Any]:
    return {
        "nome": "TV",
        "categoria_id": str(categoria.id),
        "recurso": "energia",
        "potencia_kw": "0.12",
        "horas_uso_diario": "5",
        "reducao_uso": True,
        "essencialidade": "nao_essencial",
        "impacto_conforto_1a5": 2,
        "flexibilidade_1a5": 4,
        "esforco_1a5": 1,
        "economia_potencial": "0.2",
        **mudancas,
    }


def _chuveiro(categoria: Categoria, **mudancas: Any) -> dict[str, Any]:
    dados = _tv(categoria, nome="Chuveiro", recurso="agua", vazao_litros_min="9")
    dados.pop("potencia_kw")
    dados["horas_uso_diario"] = "0.5"
    dados["economia_potencial"] = "60"
    return {**dados, **mudancas}


def _campos(resposta: Any) -> list[str]:
    return [e["campo"] for e in resposta.json()["erros"]]


# ---------- CRUD e cálculo ----------
def test_cliente_cria_le_atualiza_e_remove_com_consumo_calculado(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria, cat_agua: Categoria
) -> None:
    casa = _nova(cliente, h_ana)
    url = _url(casa["id"])

    tv = cliente.post(url, json=_tv(cat_energia), headers=h_ana)
    assert tv.status_code == 201, tv.text
    assert Decimal(tv.json()["consumo_diario_estimado"]) == Decimal("0.6")
    chuveiro = cliente.post(url, json=_chuveiro(cat_agua), headers=h_ana)
    assert chuveiro.status_code == 201, chuveiro.text
    assert Decimal(chuveiro.json()["consumo_diario_estimado"]) == Decimal(270)

    lista = cliente.get(url, params={"tamanho": 1}, headers=h_ana).json()
    assert (lista["total"], lista["paginas"], len(lista["itens"])) == (2, 2, 1)

    caminho = f"{url}/{tv.json()['id']}"
    alterado = cliente.patch(caminho, json={"horas_uso_diario": "10"}, headers=h_ana)
    assert alterado.status_code == 200
    assert Decimal(alterado.json()["consumo_diario_estimado"]) == Decimal("1.2")
    assert cliente.get(caminho, headers=h_ana).json()["nome"] == "TV"

    assert cliente.delete(caminho, headers=h_ana).status_code == 204
    assert cliente.get(caminho, headers=h_ana).status_code == 404
    assert cliente.patch(caminho, json={"nome": "Outro"}, headers=h_ana).status_code == 404
    assert cliente.delete(caminho, headers=h_ana).status_code == 404
    assert cliente.get(url, headers=h_ana).json()["total"] == 1


def test_troca_de_recurso_limpa_a_medida_antiga_e_exige_a_nova(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria, cat_agua: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    caminho = f"{url}/{cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()['id']}"

    sem_vazao = cliente.patch(
        caminho, json={"recurso": "agua", "categoria_id": str(cat_agua.id)}, headers=h_ana
    )
    assert sem_vazao.status_code == 422
    assert _campos(sem_vazao) == ["vazao_litros_min"]

    ok = cliente.patch(
        caminho,
        json={"recurso": "agua", "categoria_id": str(cat_agua.id), "vazao_litros_min": "6"},
        headers=h_ana,
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["potencia_kw"] is None
    assert Decimal(ok.json()["consumo_diario_estimado"]) == Decimal(1800)


# ---------- validação ----------
@pytest.mark.parametrize(
    ("mudancas", "campo"),
    [
        ({"potencia_kw": None}, "potencia_kw"),
        ({"vazao_litros_min": "3"}, "vazao_litros_min"),
        ({"economia_potencial": "0.7"}, "economia_potencial"),
        ({"categoria_id": str(uuid.uuid4())}, "categoria_id"),
    ],
)
def test_energia_recusa_dados_incoerentes(
    cliente: TestClient,
    h_ana: dict[str, str],
    cat_energia: Categoria,
    mudancas: dict[str, Any],
    campo: str,
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    resposta = cliente.post(url, json=_tv(cat_energia, **mudancas), headers=h_ana)
    assert resposta.status_code == 422
    assert resposta.headers["content-type"] == TIPO_PROBLEMA
    assert _campos(resposta) == [campo]


def test_agua_exige_vazao_e_recusa_potencia(
    cliente: TestClient, h_ana: dict[str, str], cat_agua: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    sem = _chuveiro(cat_agua)
    sem.pop("vazao_litros_min")
    assert _campos(cliente.post(url, json=sem, headers=h_ana)) == ["vazao_litros_min"]
    com_potencia = _chuveiro(cat_agua, potencia_kw="1")
    assert _campos(cliente.post(url, json=com_potencia, headers=h_ana)) == ["potencia_kw"]


def test_categoria_de_outro_recurso_e_recusada(
    cliente: TestClient, h_ana: dict[str, str], cat_agua: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    resposta = cliente.post(url, json=_tv(cat_agua), headers=h_ana)
    assert resposta.status_code == 422
    assert resposta.json()["erros"][0]["campo"] == "categoria_id"


@pytest.mark.parametrize(
    "mudancas",
    [
        {"impacto_conforto_1a5": 0},
        {"esforco_1a5": 6},
        {"essencialidade": "luxo"},
        {"consumo_diario_estimado": "9"},
    ],
)
def test_escalas_essencialidade_e_consumo_enviado_respondem_422(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria, mudancas: dict[str, Any]
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    resposta = cliente.post(url, json=_tv(cat_energia, **mudancas), headers=h_ana)
    assert resposta.status_code == 422
    assert resposta.headers["content-type"] == TIPO_PROBLEMA
    assert resposta.json()["erros"]


# ---------- autorização ----------
def test_equipamentos_de_residencia_alheia_respondem_404(
    cliente: TestClient,
    h_ana: dict[str, str],
    h_bia: dict[str, str],
    h_admin: dict[str, str],
    cat_energia: Categoria,
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    caminho = f"{url}/{cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()['id']}"

    for resposta in (
        cliente.get(url, headers=h_bia),
        cliente.post(url, json=_tv(cat_energia), headers=h_bia),
        cliente.get(caminho, headers=h_bia),
        cliente.patch(caminho, json={"nome": "Outro"}, headers=h_bia),
        cliente.delete(caminho, headers=h_bia),
    ):
        assert resposta.status_code == 404
        assert resposta.headers["content-type"] == TIPO_PROBLEMA
    # Equipamento de outra residência pelo caminho de uma residência da Bia: 404.
    outra = _url(_nova(cliente, h_bia)["id"])
    assert cliente.get(f"{outra}/{caminho.rsplit('/', 1)[1]}", headers=h_bia).status_code == 404

    # Admin gerencia todos.
    assert cliente.get(url, headers=h_admin).json()["total"] == 1
    assert cliente.patch(caminho, json={"nome": "TV da sala"}, headers=h_admin).status_code == 200
    assert cliente.post(url, json=_tv(cat_energia), headers=h_admin).status_code == 201
    assert cliente.delete(caminho, headers=h_admin).status_code == 204


def test_sem_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(_url(str(uuid.uuid4()))).status_code == 401
    assert cliente.get(URL_CAT_LEITURA).status_code == 401


# ---------- exclusão lógica ----------
def test_remocao_preserva_recomendacoes_e_categoria_fica_em_uso(
    cliente: TestClient,
    sessao: Session,
    h_ana: dict[str, str],
    h_admin: dict[str, str],
    cat_energia: Categoria,
) -> None:
    casa = _nova(cliente, h_ana)
    url = _url(casa["id"])
    criado = cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()
    equipamento = sessao.get(Equipamento, uuid.UUID(criado["id"]))
    residencia = sessao.get(Residencia, uuid.UUID(casa["id"]))
    assert equipamento is not None and residencia is not None
    sessao.add(_recomendacao(_simulacao(residencia), equipamento))
    sessao.flush()

    assert cliente.delete(f"{url}/{criado['id']}", headers=h_ana).status_code == 204
    sessao.refresh(equipamento)
    assert equipamento.removido_em is not None
    assert sessao.scalar(select(Recomendacao).where(Recomendacao.equipamento_id == equipamento.id))

    # Mesmo removido, o equipamento segue no histórico e faz a categoria ser arquivada.
    resposta = cliente.delete(f"{URL_CAT}/{cat_energia.id}", headers=h_admin)
    assert resposta.status_code == 204
    sessao.refresh(cat_energia)
    assert cat_energia.arquivada_em is not None

    # Categoria arquivada some da listagem padrão e não pode ser usada em novos equipamentos.
    ids_leitura = [c["id"] for c in cliente.get(URL_CAT_LEITURA, headers=h_ana).json()["itens"]]
    assert str(cat_energia.id) not in ids_leitura
    ids_admin = [c["id"] for c in cliente.get(URL_CAT, headers=h_admin).json()["itens"]]
    assert str(cat_energia.id) not in ids_admin
    com_arq = cliente.get(URL_CAT, params={"incluir_arquivadas": True}, headers=h_admin).json()[
        "itens"
    ]
    assert any(c["id"] == str(cat_energia.id) and c["arquivada_em"] is not None for c in com_arq)
    assert cliente.get(URL_CAT, headers=h_ana).status_code == 403

    novo_invalido = cliente.post(url, json=_tv(cat_energia), headers=h_ana)
    assert novo_invalido.status_code == 422
    assert "categoria_id" in _campos(novo_invalido)

    # Admin pode desarquivar; depois disso ela volta à listagem e aceita novos equipamentos.
    desarq = cliente.post(f"{URL_CAT}/{cat_energia.id}/desarquivar", headers=h_admin)
    assert desarq.status_code == 200
    assert desarq.json()["arquivada_em"] is None
    ids_apos = [c["id"] for c in cliente.get(URL_CAT_LEITURA, headers=h_ana).json()["itens"]]
    assert str(cat_energia.id) in ids_apos

    # Equipamento existente com categoria arquivada segue editável sem trocar categoria.
    eq2 = cliente.post(url, json=_tv(cat_energia, nome="TV 2"), headers=h_ana).json()
    assert cliente.delete(f"{URL_CAT}/{cat_energia.id}", headers=h_admin).status_code == 204
    assert (
        cliente.patch(f"{url}/{eq2['id']}", json={"nome": "TV Sala"}, headers=h_ana).status_code
        == 200
    )


# ---------- categorias ----------
def test_admin_gerencia_categorias(
    cliente: TestClient, h_admin: dict[str, str], h_ana: dict[str, str]
) -> None:
    dados = {"nome": "Iluminação", "recurso": "energia", "descricao_acao": "Troque por LED."}
    criada = cliente.post(URL_CAT, json=dados, headers=h_admin)
    assert criada.status_code == 201, criada.text
    caminho = f"{URL_CAT}/{criada.json()['id']}"

    repetida = cliente.post(URL_CAT, json=dados, headers=h_admin)
    assert repetida.status_code == 409
    assert repetida.headers["content-type"] == TIPO_PROBLEMA
    # Mesmo nome em outro recurso pode.
    assert (
        cliente.post(URL_CAT, json={**dados, "recurso": "agua"}, headers=h_admin).status_code == 201
    )

    filtro = cliente.get(URL_CAT_LEITURA, params={"recurso": "agua"}, headers=h_admin).json()
    assert [c["recurso"] for c in filtro["itens"]] == ["agua"]
    assert cliente.get(caminho, headers=h_admin).json()["descricao_acao"] == "Troque por LED."
    alterada = cliente.patch(caminho, json={"descricao_acao": "Use luz natural."}, headers=h_admin)
    assert alterada.json()["descricao_acao"] == "Use luz natural."
    assert cliente.patch(caminho, json={"recurso": "agua"}, headers=h_admin).status_code == 409

    # Cliente lê pela rota aberta, mas não administra.
    assert cliente.get("/api/v1/categorias", headers=h_ana).json()["total"] == 2
    for resposta in (
        cliente.get(caminho, headers=h_ana),
        cliente.post(URL_CAT, json=dados, headers=h_ana),
        cliente.delete(caminho, headers=h_ana),
    ):
        assert resposta.status_code == 403

    assert cliente.delete(caminho, headers=h_admin).status_code == 204
    assert cliente.get(caminho, headers=h_admin).status_code == 404
    assert cliente.delete(caminho, headers=h_admin).status_code == 404


def test_categoria_em_uso_nao_troca_de_recurso(
    cliente: TestClient, h_ana: dict[str, str], h_admin: dict[str, str], cat_energia: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    cliente.post(url, json=_tv(cat_energia), headers=h_ana)
    caminho = f"{URL_CAT}/{cat_energia.id}"
    assert cliente.patch(caminho, json={"recurso": "agua"}, headers=h_admin).status_code == 409
    assert cliente.patch(caminho, json={"nome": "Lazer"}, headers=h_admin).status_code == 200


def test_categoria_sem_descricao_responde_422(cliente: TestClient, h_admin: dict[str, str]) -> None:
    resposta = cliente.post(URL_CAT, json={"nome": "X1", "recurso": "agua"}, headers=h_admin)
    assert resposta.status_code == 422
    assert "descricao_acao" in _campos(resposta)


# ---------- concorrência (transações reais) ----------
@pytest.fixture
def confirmados(engine: Engine) -> Iterator[tuple[Usuario, Residencia, Categoria]]:
    with Session(engine, expire_on_commit=False) as sessao:
        dona = _criar_usuario(sessao, f"{uuid.uuid4().hex}@exemplo.com")
        residencia = _residencia(dona)
        categoria = Categoria(
            nome=f"C{uuid.uuid4().hex[:8]}", recurso=Recurso.ENERGIA, descricao_acao="Desligue."
        )
        sessao.add_all([residencia, categoria])
        sessao.commit()
    try:
        yield dona, residencia, categoria
    finally:
        with Session(engine) as limpeza:
            limpeza.execute(delete(Usuario).where(Usuario.id == dona.id))
            limpeza.execute(delete(Categoria).where(Categoria.id == categoria.id))
            limpeza.commit()


def _dados(categoria: Categoria) -> EquipamentoCriacao:
    return EquipamentoCriacao.model_validate(_tv(categoria))


def test_residencia_excluida_no_meio_da_criacao_da_404(
    engine: Engine, confirmados: tuple[Usuario, Residencia, Categoria]
) -> None:
    dona, residencia, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        solicitante = primeira.get(Usuario, dona.id)
        assert solicitante is not None
        primeira.get(Residencia, residencia.id)  # já carregada: obter() não volta ao banco
        segunda.execute(delete(Residencia).where(Residencia.id == residencia.id))
        segunda.commit()
        with pytest.raises(NaoEncontrado):
            ServicoEquipamentos(primeira).criar(solicitante, residencia.id, _dados(categoria))


def test_categoria_apagada_no_meio_da_criacao_da_422(
    engine: Engine, confirmados: tuple[Usuario, Residencia, Categoria]
) -> None:
    dona, residencia, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        solicitante = primeira.get(Usuario, dona.id)
        assert solicitante is not None
        primeira.get(Categoria, categoria.id)  # validada com a versão em memória
        segunda.execute(delete(Categoria).where(Categoria.id == categoria.id))
        segunda.commit()
        with pytest.raises(CampoRecusado) as erro:
            ServicoEquipamentos(primeira).criar(solicitante, residencia.id, _dados(categoria))
    assert erro.value.campo == "categoria_id"


def test_equipamento_apagado_por_outra_requisicao_da_404(
    engine: Engine, confirmados: tuple[Usuario, Residencia, Categoria]
) -> None:
    dona, residencia, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        solicitante = primeira.get(Usuario, dona.id)
        assert solicitante is not None
        servico = ServicoEquipamentos(primeira)
        equipamento = servico.criar(solicitante, residencia.id, _dados(categoria))
        servico.obter(solicitante, residencia.id, equipamento.id)
        segunda.execute(delete(Equipamento).where(Equipamento.id == equipamento.id))
        segunda.commit()
        with pytest.raises(NaoEncontrado):
            servico.atualizar(
                solicitante, residencia.id, equipamento.id, EquipamentoAtualizacao(nome="Outra")
            )


def test_categoria_ligada_no_meio_da_exclusao_arquiva_e_troca_de_recurso_da_409(
    engine: Engine,
    confirmados: tuple[Usuario, Residencia, Categoria],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dona, residencia, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        servico = ServicoCategorias(primeira)
        servico.obter(categoria.id)
        solicitante = segunda.get(Usuario, dona.id)
        assert solicitante is not None
        ServicoEquipamentos(segunda).criar(solicitante, residencia.id, _dados(categoria))
        # Simula a corrida: a checagem de uso já passou antes do equipamento existir.
        monkeypatch.setattr(servico, "_em_uso", lambda categoria_id: False)
        try:
            servico.excluir(categoria.id)
            assert servico.obter(categoria.id).arquivada_em is not None
            with pytest.raises(Conflito, match="trocar de recurso"):
                servico.atualizar(categoria.id, CategoriaAtualizacao(recurso=Recurso.AGUA))
        finally:
            with Session(engine) as limpeza:
                limpeza.execute(delete(Equipamento).where(Equipamento.categoria_id == categoria.id))
                limpeza.commit()


def test_categoria_apagada_por_outra_requisicao_da_404(
    engine: Engine, confirmados: tuple[Usuario, Residencia, Categoria]
) -> None:
    _, _, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        servico = ServicoCategorias(primeira)
        servico.obter(categoria.id)
        segunda.execute(delete(Categoria).where(Categoria.id == categoria.id))
        segunda.commit()
        with pytest.raises(NaoEncontrado):
            servico.atualizar(categoria.id, CategoriaAtualizacao(nome="Outra"))


# ---------- revisão do PR #151 ----------
def test_patch_que_derruba_o_consumo_abaixo_da_economia_explica_o_que_fazer(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    caminho = f"{url}/{cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()['id']}"
    resposta = cliente.patch(caminho, json={"horas_uso_diario": "1"}, headers=h_ana)
    assert resposta.status_code == 422
    erro = resposta.json()["erros"][0]
    assert erro["campo"] == "economia_potencial"
    assert "envie uma economia menor junto" in erro["mensagem"]
    junto = cliente.patch(
        caminho, json={"horas_uso_diario": "1", "economia_potencial": "0.1"}, headers=h_ana
    )
    assert junto.status_code == 200
    assert Decimal(junto.json()["consumo_diario_estimado"]) == Decimal("0.12")


def test_troca_de_recurso_sem_categoria_ou_com_a_medida_antiga_e_recusada(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria, cat_agua: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    caminho = f"{url}/{cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()['id']}"
    sem_categoria = cliente.patch(
        caminho, json={"recurso": "agua", "vazao_litros_min": "6"}, headers=h_ana
    )
    assert sem_categoria.status_code == 422
    erro = sem_categoria.json()["erros"][0]
    assert erro["campo"] == "categoria_id"
    assert "trocar o recurso" in erro["mensagem"]

    com_medida_antiga = cliente.patch(
        caminho,
        json={
            "recurso": "agua",
            "categoria_id": str(cat_agua.id),
            "vazao_litros_min": "6",
            "potencia_kw": "0.12",
        },
        headers=h_ana,
    )
    assert com_medida_antiga.status_code == 422
    assert _campos(com_medida_antiga) == ["potencia_kw"]


def test_vazao_maxima_o_dia_inteiro_cabe_na_coluna(
    cliente: TestClient, h_ana: dict[str, str], cat_agua: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    maximo = _chuveiro(cat_agua, vazao_litros_min="999999.9999", horas_uso_diario="24")
    resposta = cliente.post(url, json=maximo, headers=h_ana)
    assert resposta.status_code == 201, resposta.text
    assert Decimal(resposta.json()["consumo_diario_estimado"]) == Decimal("1439999999.8560")
    acima = _chuveiro(cat_agua, vazao_litros_min="1000000")
    assert _campos(cliente.post(url, json=acima, headers=h_ana)) == ["vazao_litros_min"]


def test_equipamento_pelo_caminho_de_outra_residencia_da_mesma_dona_da_404(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria
) -> None:
    url_a = _url(_nova(cliente, h_ana, nome="Casa A")["id"])
    url_b = _url(_nova(cliente, h_ana, nome="Casa B")["id"])
    equipamento_id = cliente.post(url_a, json=_tv(cat_energia), headers=h_ana).json()["id"]
    errado = f"{url_b}/{equipamento_id}"
    assert cliente.get(errado, headers=h_ana).status_code == 404
    assert cliente.patch(errado, json={"nome": "Outro"}, headers=h_ana).status_code == 404
    assert cliente.delete(errado, headers=h_ana).status_code == 404
    assert cliente.get(f"{url_a}/{equipamento_id}", headers=h_ana).status_code == 200


def test_removido_some_da_listagem_e_do_total(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria
) -> None:
    url = _url(_nova(cliente, h_ana)["id"])
    ids = [cliente.post(url, json=_tv(cat_energia), headers=h_ana).json()["id"] for _ in range(3)]
    assert cliente.delete(f"{url}/{ids[1]}", headers=h_ana).status_code == 204
    lista = cliente.get(url, headers=h_ana).json()
    assert lista["total"] == 2
    assert {e["id"] for e in lista["itens"]} == {ids[0], ids[2]}


def test_cliente_filtra_categorias_por_recurso(
    cliente: TestClient, h_ana: dict[str, str], cat_energia: Categoria, cat_agua: Categoria
) -> None:
    resposta = cliente.get(URL_CAT_LEITURA, params={"recurso": "agua"}, headers=h_ana)
    assert resposta.status_code == 200
    assert [c["id"] for c in resposta.json()["itens"]] == [str(cat_agua.id)]


def test_patch_em_equipamento_removido_por_outra_requisicao_da_404(
    engine: Engine, confirmados: tuple[Usuario, Residencia, Categoria]
) -> None:
    """O FOR UPDATE relê a linha: a versão em memória (sem `removido_em`) não vale."""
    dona, residencia, categoria = confirmados
    with Session(engine) as primeira, Session(engine) as segunda:
        solicitante = primeira.get(Usuario, dona.id)
        outra = segunda.get(Usuario, dona.id)
        assert solicitante is not None and outra is not None
        servico = ServicoEquipamentos(primeira)
        equipamento = servico.criar(solicitante, residencia.id, _dados(categoria))
        servico.obter(solicitante, residencia.id, equipamento.id)  # fica no identity map
        ServicoEquipamentos(segunda).excluir(outra, residencia.id, equipamento.id)
        with pytest.raises(NaoEncontrado, match="Equipamento não encontrado"):
            servico.atualizar(
                solicitante, residencia.id, equipamento.id, EquipamentoAtualizacao(nome="Outro")
            )


def test_outras_violacoes_de_integridade_nao_viram_conflito(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Só as constraints conhecidas são traduzidas; o resto sobe como bug (500)."""

    def falhar() -> None:
        raise IntegrityError("x", {}, Exception("outra"))

    servico = ServicoCategorias(sessao)
    monkeypatch.setattr(sessao, "commit", falhar)
    with pytest.raises(IntegrityError):
        servico._confirmar()
    servico_eq = ServicoEquipamentos(sessao)
    with pytest.raises(IntegrityError):
        servico_eq._confirmar()
