"""Connexion à la base de données et création des tables."""
from contextlib import contextmanager

from sqlalchemy import create_engine, event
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
    """Crée les tables manquantes (sans toucher aux données existantes)."""
    Base.metadata.create_all(engine or moteur)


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
