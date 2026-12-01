"""
Accès aux fiches pour le bot et la mini-app.

C'est ici, et seulement ici, que s'applique la règle de diffusion (BF-15, R5) :
une fiche BROUILLON ou ARCHIVEE n'est jamais servie, sauf en mode démonstration
où les brouillons sont servis avec un avertissement.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from core.models import FicheQR, Profil, Service, Statut, Theme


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


def fiche_par_code(session: Session, code: str, mode_demo: bool = False) -> FicheQR | None:
    """Une fiche précise, seulement si elle est diffusable (même règle que la liste)."""
    req = (
        select(FicheQR)
        .where(FicheQR.code == code, FicheQR.statut.in_(statuts_diffusables(mode_demo)))
        .options(selectinload(FicheQR.service), selectinload(FicheQR.theme))
    )
    return session.scalar(req)


def services(session: Session) -> list[Service]:
    return list(session.scalars(select(Service).order_by(Service.nom)))


def service_par_code(session: Session, code: str) -> Service | None:
    return session.scalar(select(Service).where(Service.code == code).options(selectinload(Service.lieu)))


def fiches_par_codes(session: Session, codes: list[str] | tuple[str, ...], mode_demo: bool = False) -> list[FicheQR]:
    """Fiches diffusables d'une rubrique, dans l'ordre du menu (les fiches non diffusables sont omises)."""
    if not codes:
        return []
    req = (select(FicheQR)
           .where(FicheQR.code.in_(codes), FicheQR.statut.in_(statuts_diffusables(mode_demo)))
           .options(selectinload(FicheQR.service), selectinload(FicheQR.theme)))
    par_code = {f.code: f for f in session.scalars(req)}
    return [par_code[c] for c in codes if c in par_code]


def profil(session: Session, utilisateur_hash: str) -> Profil | None:
    return session.get(Profil, utilisateur_hash)


def enregistrer_profil(session: Session, utilisateur_hash: str, niveau: str | None = None,
                       filiere: str | None = None, etape: int | None = None) -> Profil:
    p = session.get(Profil, utilisateur_hash) or Profil(utilisateur_hash=utilisateur_hash)
    if etape is not None:
        p.etape = etape
    if niveau is not None:
        p.niveau = niveau
    if filiere is not None:
        p.filiere = filiere
    session.add(p)
    return p
