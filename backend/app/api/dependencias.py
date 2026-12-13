"""Dependências comuns das rotas: sessão, configuração, usuário autenticado e papéis."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.banco import obter_sessao
from app.core.config import Configuracoes, obter_configuracoes
from app.core.erros import AcessoNegado, NaoAutenticado, TokenRecusado
from app.core.seguranca import DadosToken, TokenInvalido, ler_token_acesso
from app.modelos import Papel, TokenRevogado, Usuario

# auto_error=False: sem token, devolvemos nosso próprio 401 em português.
_esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

SessaoDep = Annotated[Session, Depends(obter_sessao)]
ConfigDep = Annotated[Configuracoes, Depends(obter_configuracoes)]


def obter_dados_token(
    config: ConfigDep,
    token: Annotated[str | None, Depends(_esquema_oauth2)],
) -> DadosToken:
    if not token:
        raise NaoAutenticado("Entre na sua conta para continuar.")
    try:
        return ler_token_acesso(token, config)
    except TokenInvalido as erro:
        raise TokenRecusado("Sua sessão expirou ou é inválida. Entre novamente.") from erro


DadosTokenDep = Annotated[DadosToken, Depends(obter_dados_token)]


def usuario_atual(
    sessao: SessaoDep,
    dados: DadosTokenDep,
) -> Usuario:
    if dados.jti and sessao.scalar(select(exists().where(TokenRevogado.jti == dados.jti))):
        raise TokenRecusado("Sua sessão foi encerrada. Entre novamente.")
    usuario = sessao.get(Usuario, dados.usuario_id)
    # O papel é lido do banco (não do token): rebaixar ou desativar vale na hora.
    if usuario is None or not usuario.ativo:
        raise TokenRecusado("Sua sessão expirou ou é inválida. Entre novamente.")
    # Troca de senha ou de e-mail sobe a versão e derruba as sessões abertas antes dela.
    if dados.versao != usuario.versao_credenciais:
        raise TokenRecusado("Sua senha ou seu e-mail foi alterado. Entre novamente.")
    return usuario


UsuarioDep = Annotated[Usuario, Depends(usuario_atual)]


def exigir_admin(usuario: UsuarioDep) -> Usuario:
    if usuario.papel is not Papel.ADMIN:
        raise AcessoNegado("Você não tem permissão para acessar esta área.")
    return usuario


AdminDep = Annotated[Usuario, Depends(exigir_admin)]
