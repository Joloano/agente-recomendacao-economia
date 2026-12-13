"""Casos de uso de conta: cadastro e login."""

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.core.erros import NaoAutenticado
from app.core.seguranca import DadosToken, gerar_hash, precisa_rehash, verificar_senha
from app.esquemas.autenticacao import RegistroEntrada, normalizar_email
from app.modelos import Papel, TokenRevogado, Usuario
from app.servicos.usuarios import SenhaRecusada, ServicoUsuarios

__all__ = ["CredenciaisInvalidas", "SenhaRecusada", "ServicoAutenticacao"]

MENSAGEM_LOGIN_INVALIDO = "E-mail ou senha incorretos."


class CredenciaisInvalidas(NaoAutenticado):
    """E-mail ou senha incorretos (ou conta inativa)."""


class ServicoAutenticacao:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def registrar(self, dados: RegistroEntrada) -> Usuario:
        # O cadastro público nunca cria admin.
        return ServicoUsuarios(self._sessao).criar(
            dados.nome,
            dados.email,
            dados.senha,
            Papel.CLIENTE,
            mensagem_conflito="Este e-mail já está cadastrado. Quer entrar?",
        )

    def autenticar(self, email: str, senha: str) -> Usuario:
        """Mesma mensagem e tempo parecido para e-mail inexistente, senha errada ou inativo."""
        try:
            normalizado: str | None = normalizar_email(email)
        except ValueError:
            normalizado = None  # segue para o hash fictício e o 401 genérico
        usuario = (
            self._sessao.scalars(select(Usuario).where(Usuario.email == normalizado)).one_or_none()
            if normalizado
            else None
        )
        self._sessao.commit()  # libera a conexão do banco durante o argon2
        senha_ok = verificar_senha(senha, usuario.senha_hash if usuario else None)
        if usuario is None or not senha_ok or not usuario.ativo:
            raise CredenciaisInvalidas(MENSAGEM_LOGIN_INVALIDO)
        if precisa_rehash(usuario.senha_hash):
            usuario.senha_hash = gerar_hash(senha)
            self._sessao.commit()
        return usuario

    def sair(self, dados: DadosToken) -> None:
        """Revoga o token atual até a sua expiração e limpa tokens já vencidos."""
        self._sessao.execute(delete(TokenRevogado).where(TokenRevogado.expira_em <= func.now()))
        if dados.jti and not self._sessao.scalar(
            select(exists().where(TokenRevogado.jti == dados.jti))
        ):
            self._sessao.add(TokenRevogado(jti=dados.jti, expira_em=dados.expira_em))
        self._sessao.commit()
