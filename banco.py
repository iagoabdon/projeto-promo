import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def normalizar_link(link: str) -> str:
    return link.strip().split("?", 1)[0]


def inicializar_banco(caminho: str | Path) -> None:
    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.execute("PRAGMA foreign_keys = ON")
        with conexao:
            conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS ofertas (
                    usuario_id TEXT NOT NULL,
                    link TEXT NOT NULL,
                    titulo TEXT NOT NULL,
                    origem TEXT NOT NULL,
                    preco REAL NOT NULL,
                    primeira_vez TEXT NOT NULL,
                    ultima_vez TEXT NOT NULL
                )
                """
            )
            conexao.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_ofertas_usuario_link
                ON ofertas (usuario_id, link)
                """
            )
            conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS historico_precos (
                    usuario_id TEXT NOT NULL,
                    link TEXT NOT NULL,
                    preco REAL NOT NULL,
                    registrado_em TEXT NOT NULL,
                    FOREIGN KEY (usuario_id, link)
                        REFERENCES ofertas (usuario_id, link)
                )
                """
            )


def salvar_oferta(
    caminho: str | Path,
    usuario_id: str,
    titulo: str,
    preco: float,
    link: str,
    origem: str,
) -> None:
    link_normalizado = normalizar_link(link)
    agora = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.execute("PRAGMA foreign_keys = ON")
        with conexao:
            oferta_atual = conexao.execute(
                """
                SELECT preco
                FROM ofertas
                WHERE usuario_id = ? AND link = ?
                """,
                (usuario_id, link_normalizado),
            ).fetchone()

            if oferta_atual is None:
                conexao.execute(
                    """
                    INSERT INTO ofertas (
                        usuario_id, link, titulo, origem, preco,
                        primeira_vez, ultima_vez
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        usuario_id,
                        link_normalizado,
                        titulo,
                        origem,
                        preco,
                        agora,
                        agora,
                    ),
                )
                registrar_historico(
                    conexao, usuario_id, link_normalizado, preco, agora
                )
                return

            conexao.execute(
                """
                UPDATE ofertas
                SET titulo = ?, origem = ?, preco = ?, ultima_vez = ?
                WHERE usuario_id = ? AND link = ?
                """,
                (titulo, origem, preco, agora, usuario_id, link_normalizado),
            )
            if oferta_atual[0] != preco:
                registrar_historico(
                    conexao, usuario_id, link_normalizado, preco, agora
                )


def obter_historico_precos(
    caminho: str | Path, usuario_id: str, link: str
) -> list[float]:
    link_normalizado = normalizar_link(link)
    with closing(sqlite3.connect(caminho)) as conexao:
        linhas = conexao.execute(
            """
            SELECT preco
            FROM historico_precos
            WHERE usuario_id = ? AND link = ?
            ORDER BY rowid
            """,
            (usuario_id, link_normalizado),
        ).fetchall()
    return [linha[0] for linha in linhas]


def registrar_historico(
    conexao: sqlite3.Connection,
    usuario_id: str,
    link: str,
    preco: float,
    registrado_em: str,
) -> None:
    conexao.execute(
        """
        INSERT INTO historico_precos (usuario_id, link, preco, registrado_em)
        VALUES (?, ?, ?, ?)
        """,
        (usuario_id, link, preco, registrado_em),
    )
