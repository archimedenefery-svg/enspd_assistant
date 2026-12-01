"""
Modèle de données d'ENSPD Assistant (cahier des charges, partie 8.4).

Huit entités : Thème, FicheQR (+ Formulation), Service, Lieu, Plan,
Itinéraire (+ Étape), Interaction, Administrateur.

Règle centrale (BF-15, recette R5) : seule une fiche au statut VALIDEE
peut être servie par le bot. Voir core/depot.py.
"""
from __future__ import annotations

import enum
from datetime import datetime, date, timezone

from sqlalchemy import (
    String, Text, Integer, Float, Date, DateTime, ForeignKey, Enum, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Classe mère de toutes les tables."""


class Statut(str, enum.Enum):
    """Cycle de vie d'une fiche : rédigée par l'équipe, validée par le référent, puis archivée."""
    BROUILLON = "brouillon"
    VALIDEE = "validee"
    ARCHIVEE = "archivee"


class Role(str, enum.Enum):
    REDACTEUR = "redacteur"   # l'équipe : crée et modifie les fiches
    VALIDEUR = "valideur"     # le référent administratif : valide les fiches


# --------------------------------------------------------------------------
# Référentiel
# --------------------------------------------------------------------------
class Theme(Base):
    __tablename__ = "theme"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)      # ex. INS, FRA
    nom_fr: Mapped[str] = mapped_column(String(80))
    nom_en: Mapped[str | None] = mapped_column(String(80))
    emoji: Mapped[str | None] = mapped_column(String(8))            # affiché dans le menu du bot
    ordre: Mapped[int] = mapped_column(Integer, default=0)          # ordre dans le menu

    fiches: Mapped[list[FicheQR]] = relationship(back_populates="theme")


class Plan(Base):
    """Un plan d'orientation photographié sur le campus (campus général, bâtiment, étage)."""
    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(120))
    image: Mapped[str | None] = mapped_column(String(255))         # chemin de l'image dans miniapp/

    lieux: Mapped[list[Lieu]] = relationship(back_populates="plan")


class Lieu(Base):
    """Emplacement physique d'un service, repéré sur un plan par des coordonnées (x, y) en %."""
    __tablename__ = "lieu"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("plan.id"))
    batiment: Mapped[str | None] = mapped_column(String(80))
    etage: Mapped[str | None] = mapped_column(String(40))
    bureau: Mapped[str | None] = mapped_column(String(40))
    x: Mapped[float | None] = mapped_column(Float)                  # 0 à 100, % de la largeur du plan
    y: Mapped[float | None] = mapped_column(Float)                  # 0 à 100, % de la hauteur du plan
    latitude: Mapped[float | None] = mapped_column(Float)           # GPS, pour l'épingle sur la carte Telegram
    longitude: Mapped[float | None] = mapped_column(Float)

    plan: Mapped[Plan | None] = relationship(back_populates="lieux")
    services: Mapped[list[Service]] = relationship(back_populates="lieu")
    itineraires: Mapped[list[Itineraire]] = relationship(back_populates="lieu_arrivee")


class Service(Base):
    __tablename__ = "service"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)      # ex. SCOL
    nom: Mapped[str] = mapped_column(String(160))
    missions: Mapped[str | None] = mapped_column(Text)
    responsable: Mapped[str | None] = mapped_column(String(120))
    horaires: Mapped[str | None] = mapped_column(String(160))
    contact: Mapped[str | None] = mapped_column(String(160))
    lieu_id: Mapped[int | None] = mapped_column(ForeignKey("lieu.id"))

    lieu: Mapped[Lieu | None] = relationship(back_populates="services")
    fiches: Mapped[list[FicheQR]] = relationship(back_populates="service")


# --------------------------------------------------------------------------
# Base de connaissances
# --------------------------------------------------------------------------
class FicheQR(Base):
    """Une question-réponse. Le bot ne sert que les fiches VALIDEE."""
    __tablename__ = "fiche_qr"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)      # ex. QR-INS-004
    theme_id: Mapped[int] = mapped_column(ForeignKey("theme.id"))
    question_type: Mapped[str] = mapped_column(String(255))
    reponse_fr: Mapped[str] = mapped_column(Text)
    reponse_en: Mapped[str | None] = mapped_column(Text)            # traduit après validation du FR
    service_id: Mapped[int | None] = mapped_column(ForeignKey("service.id"))
    source: Mapped[str | None] = mapped_column(String(255))         # document ou personne à l'origine
    statut: Mapped[Statut] = mapped_column(Enum(Statut), default=Statut.BROUILLON)
    valideur: Mapped[str | None] = mapped_column(String(120))
    date_validation: Mapped[date | None] = mapped_column(Date)

    theme: Mapped[Theme] = relationship(back_populates="fiches")
    service: Mapped[Service | None] = relationship(back_populates="fiches")
    formulations: Mapped[list[Formulation]] = relationship(
        back_populates="fiche", cascade="all, delete-orphan")


class Formulation(Base):
    """Façons différentes de poser la même question : elles entraînent le moteur NLP (≥ 5 par fiche)."""
    __tablename__ = "formulation"
    __table_args__ = (UniqueConstraint("fiche_id", "texte"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fiche_id: Mapped[int] = mapped_column(ForeignKey("fiche_qr.id"))
    texte: Mapped[str] = mapped_column(String(255))
    langue: Mapped[str] = mapped_column(String(2), default="fr")

    fiche: Mapped[FicheQR] = relationship(back_populates="formulations")


# --------------------------------------------------------------------------
# Guidage
# --------------------------------------------------------------------------
class Itineraire(Base):
    """Chemin depuis l'entrée principale jusqu'à un lieu, découpé en étapes photographiées."""
    __tablename__ = "itineraire"

    id: Mapped[int] = mapped_column(primary_key=True)
    lieu_arrivee_id: Mapped[int] = mapped_column(ForeignKey("lieu.id"))
    depart: Mapped[str] = mapped_column(String(120), default="Entrée principale")

    lieu_arrivee: Mapped[Lieu] = relationship(back_populates="itineraires")
    etapes: Mapped[list[Etape]] = relationship(
        back_populates="itineraire", order_by="Etape.ordre", cascade="all, delete-orphan")


class Etape(Base):
    __tablename__ = "etape"

    id: Mapped[int] = mapped_column(primary_key=True)
    itineraire_id: Mapped[int] = mapped_column(ForeignKey("itineraire.id"))
    ordre: Mapped[int] = mapped_column(Integer)
    photo: Mapped[str | None] = mapped_column(String(255))
    consigne_fr: Mapped[str] = mapped_column(Text)
    consigne_en: Mapped[str | None] = mapped_column(Text)

    itineraire: Mapped[Itineraire] = relationship(back_populates="etapes")


# --------------------------------------------------------------------------
# Suivi
# --------------------------------------------------------------------------
class Interaction(Base):
    """Une question posée au bot. L'identifiant Telegram est haché (BNF-08)."""
    __tablename__ = "interaction"

    id: Mapped[int] = mapped_column(primary_key=True)
    horodatage: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    utilisateur_hash: Mapped[str] = mapped_column(String(64))
    question: Mapped[str] = mapped_column(Text)
    fiche_id: Mapped[int | None] = mapped_column(ForeignKey("fiche_qr.id"))   # None = sans réponse
    score: Mapped[float | None] = mapped_column(Float)
    avis: Mapped[int | None] = mapped_column(Integer)               # 1 utile, -1 pas utile


class Administrateur(Base):
    __tablename__ = "administrateur"

    id: Mapped[int] = mapped_column(primary_key=True)
    identifiant: Mapped[str] = mapped_column(String(80), unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255))     # jamais le mot de passe en clair
    nom: Mapped[str | None] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.REDACTEUR)


class Profil(Base):
    """Niveau (et plus tard filière) choisi par un utilisateur, pour adapter les réponses.
    Aucune donnée personnelle : seulement l'identifiant haché et deux codes."""
    __tablename__ = "profil"

    utilisateur_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    niveau: Mapped[str | None] = mapped_column(String(10))      # ex. N3, MP
    filiere: Mapped[str | None] = mapped_column(String(20))
    etape: Mapped[int | None] = mapped_column(Integer)          # dernière étape du parcours marquée « faite »
    mis_a_jour: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc),
                                                 onupdate=lambda: datetime.now(timezone.utc))
