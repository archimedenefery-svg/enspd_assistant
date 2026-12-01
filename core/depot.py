"""
Accès aux fiches pour le bot et la mini-app.

C'est ici, et seulement ici, que s'applique la règle de diffusion (BF-15, R5) :
une fiche BROUILLON ou ARCHIVEE n'est jamais servie, sauf en mode démonstration
où les brouillons sont servis avec un avertissement.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from core.models import FicheQR, Statut, Theme


def statuts_diffusables(mode_demo: bool) -> tuple[Statut, ...]:
    return (Statut.VALIDEE, Statut.BROUILLON) if mode_demo else (Statut.VALIDEE,)


def fiches_diffusables(session: Session, mode_demo: bool = False) -> list[FicheQR]:
    """Fiches que le bot a le droit de servir, avec leurs formulations et leur service."""
    req = (
        select(FicheQR)
        .where(FicheQR.statut.in_(statuts_diffusables(mode_demo)))
        .options(selectinload(FicheQR.formulations), selectinload(FicheQR.service))
        .order_by(FicheQR.code)
    )
    return list(session.scalars(req))


def fiches_du_theme(session: Session, code_theme: str, mode_demo: bool = False) -> list[FicheQR]:
    req = (
        select(FicheQR).join(Theme)
        .where(Theme.code == code_theme, FicheQR.statut.in_(statuts_diffusables(mode_demo)))
        .order_by(FicheQR.code)
    )
    return list(session.scalars(req))


def themes(session: Session) -> list[Theme]:
    return list(session.scalars(select(Theme).order_by(Theme.ordre)))
