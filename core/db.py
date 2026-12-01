"""Connexion à la base de données et création des tables."""
from contextlib import contextmanager

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import sessionmaker, Session

from core.config import DATABASE_URL
from core.models import Base


def creer_moteur(url: str = DATABASE_URL):
    moteur = create_engine(url, future=True)
    if url.startswith("sqlite"):
        # SQLite n'applique les clés étrangères que si on le lui demande.
        @event.listens_for(moteur, "connect")
        def _fk_on(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")
    return moteur


moteur = creer_moteur()
SessionLocal = sessionmaker(bind=moteur, expire_on_commit=False)


def init_db(engine=None) -> None:
    """Crée les tables manquantes, puis ajoute les colonnes apparues depuis
    (sans toucher aux données existantes)."""
    engine = engine or moteur
    Base.metadata.create_all(engine)
    _ajouter_colonnes_manquantes(engine)


def _ajouter_colonnes_manquantes(engine) -> None:
    """Migration minimale : une nouvelle colonne facultative ajoutée dans models.py
    est créée dans une base existante (ALTER TABLE ... ADD COLUMN)."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existantes = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in existantes and col.nullable:
                    type_sql = col.type.compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {type_sql}'))


@contextmanager
def session_scope(factory=SessionLocal):
    """Ouvre une session, valide à la fin, annule en cas d'erreur."""
    s: Session = factory()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
