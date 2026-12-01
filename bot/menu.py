"""
Chargement du menu d'accueil (data/menu.json).

Le menu est un fichier de configuration : on peut renommer une rubrique,
changer son emoji ou les fiches qu'elle regroupe sans toucher au code.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "menu.json"
ACTIONS = {"services", "themes", "profil", "parcours"}


@dataclass(frozen=True)
class Rubrique:
    code: str
    emoji: str
    libelle: str
    fiches: tuple[str, ...] = ()
    action: str | None = None
    large: bool = False                          # bouton sur toute la largeur

    @property
    def bouton(self) -> str:
        return f"{self.emoji} {self.libelle}"


@dataclass(frozen=True)
class Etape:
    titre: str
    fiche: str


@dataclass(frozen=True)
class Menu:
    rubriques: tuple[Rubrique, ...]
    niveaux: dict[str, str]                      # code -> libellé, dans l'ordre
    filieres: dict[str, str] = field(default_factory=dict)
    parcours: tuple[Etape, ...] = ()
    fin_parcours: str | None = None              # fiche affichée quand le parcours est terminé
    liens: dict[str, str] = field(default_factory=dict)

    def rubrique(self, code: str) -> Rubrique | None:
        return next((r for r in self.rubriques if r.code == code), None)


def charger(chemin: Path = FICHIER) -> Menu:
    d = json.loads(chemin.read_text(encoding="utf-8"))
    rubriques = []
    for r in d["rubriques"]:
        action = r.get("action")
        if action and action not in ACTIONS:
            raise ValueError(f"Rubrique {r['code']} : action inconnue « {action} »")
        if not action and not r.get("fiches"):
            raise ValueError(f"Rubrique {r['code']} : ni fiches ni action")
        rubriques.append(Rubrique(r["code"], r["emoji"], r["libelle"], tuple(r.get("fiches", [])),
                                  action, bool(r.get("large"))))
    p = d.get("parcours", {})
    return Menu(
        tuple(rubriques),
        {n["code"]: n["libelle"] for n in d.get("niveaux", [])},
        {f["code"]: f["libelle"] for f in d.get("filieres", [])},
        tuple(Etape(e["titre"], e["fiche"]) for e in p.get("etapes", [])),
        p.get("fin"),
        {k: v for k, v in d.get("liens", {}).items() if v},
    )
