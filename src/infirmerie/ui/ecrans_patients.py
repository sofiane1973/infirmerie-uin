"""Écrans des patients : liste avec recherche et pagination.

Aucune règle métier ici : les écrans appellent ``contexte.registre.patients`` et affichent
le message des erreurs qu'il lève.
"""

from typing import ClassVar, Final

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.widgets import DataTable, Input, Static

from infirmerie.erreurs import ErreurMetier
from infirmerie.modeles import CategoriePatient, Patient, StatutPatient
from infirmerie.ui.base import EcranBase
from infirmerie.ui.contexte import Contexte

_COLONNES: Final = (
    "Matricule",
    "Nom",
    "Prénom",
    "Catégorie",
    "Filière ou fonction",
    "Niveau",
    "Statut",
)
_CATEGORIES: Final = {
    CategoriePatient.ETUDIANT: "Étudiant",
    CategoriePatient.PERSONNEL: "Personnel",
}
_STATUTS: Final = {StatutPatient.ACTIF: "Actif", StatutPatient.INACTIF: "Inactif"}


class EcranPatients(EcranBase):
    """Liste des patients : recherche par nom, prénom ou matricule, page par page."""

    TITRE = "Patients"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("pageup", "page_precedente", "Page précédente", priority=True),
        Binding("pagedown", "page_suivante", "Page suivante", priority=True),
    ]

    def __init__(self, contexte: Contexte) -> None:
        """Commence à la première page.

        Args:
            contexte: Services et agent connecté.
        """
        super().__init__(contexte)
        self._page = 1
        self._nb_pages = 1

    def composer_contenu(self) -> ComposeResult:
        """Place le champ de recherche, le tableau des patients et la pagination."""
        yield Input(placeholder="Nom, prénom ou matricule", id="champ-recherche")
        tableau: DataTable[Text] = DataTable(id="table-patients", cursor_type="row")
        tableau.add_columns(*_COLONNES)
        yield tableau
        yield Static("", id="pagination", markup=False)

    def on_screen_resume(self) -> None:
        """Recharge la liste à l'ouverture et au retour d'un formulaire."""
        self.recharger()

    def recharger(self) -> None:
        """Affiche la page courante des patients qui correspondent à la recherche."""
        texte = self.query_one("#champ-recherche", Input).value
        try:
            page = self.contexte.registre.patients.rechercher(texte, self._page)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        tableau: DataTable[Text] = self.query_one("#table-patients", DataTable)
        tableau.clear()
        for patient in page.patients:
            tableau.add_row(*_cellules(patient), key=str(patient.id))
        self._nb_pages = page.nb_pages
        self.query_one("#pagination", Static).update(
            f"Page {page.page} sur {page.nb_pages} · {_nombre_patients(page.total)}"
        )

    def on_input_changed(self, evenement: Input.Changed) -> None:
        """Une nouvelle recherche repart de la page 1."""
        if evenement.input.id == "champ-recherche":
            self._page = 1
            self.recharger()

    def action_page_precedente(self) -> None:
        """Affiche la page précédente, s'il y en a une."""
        if self._page > 1:
            self._page -= 1
            self.recharger()

    def action_page_suivante(self) -> None:
        """Affiche la page suivante, s'il y en a une."""
        if self._page < self._nb_pages:
            self._page += 1
            self.recharger()


def _cellules(patient: Patient) -> tuple[Text, ...]:
    """Cellules d'une ligne du tableau, en texte brut (sans balisage)."""
    valeurs = (
        patient.matricule,
        patient.nom,
        patient.prenom,
        _CATEGORIES[patient.categorie],
        patient.filiere or patient.fonction or "",
        patient.niveau or "",
        _STATUTS[patient.statut],
    )
    return tuple(Text(valeur) for valeur in valeurs)


def _nombre_patients(total: int) -> str:
    """« 0 patient », « 1 patient », « 25 patients »."""
    return f"{total} patient" if total <= 1 else f"{total} patients"
