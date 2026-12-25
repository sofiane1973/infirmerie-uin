"""Écrans des consultations : consultations du jour.

Aucune règle métier ici : les écrans appellent ``contexte.registre.consultations`` et
affichent le message des erreurs qu'il lève.
"""

from typing import Final

from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import DataTable, Static

from infirmerie.erreurs import ErreurMetier
from infirmerie.modeles import Consultation
from infirmerie.ui.base import EcranBase
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.ecrans_patients import EcranDossierPatient
from infirmerie.ui.formatage import formater_date, libelle_issue

_COLONNES: Final = ("Heure", "Patient", "Motif", "Issue", "Agent")


class EcranConsultations(EcranBase):
    """Consultations du jour, de la plus ancienne à la plus récente."""

    TITRE = "Consultations"

    def __init__(self, contexte: Contexte) -> None:
        """Prépare la correspondance entre les lignes du tableau et les patients.

        Args:
            contexte: Services et agent connecté.
        """
        super().__init__(contexte)
        self._patient_de_la_ligne: dict[str, int] = {}

    def composer_contenu(self) -> ComposeResult:
        """Place le nombre de consultations du jour et leur tableau."""
        yield Static("", id="nombre-consultations", markup=False)
        tableau: DataTable[Text] = DataTable(id="table-consultations", cursor_type="row")
        tableau.add_columns(*_COLONNES)
        yield tableau

    def on_screen_resume(self) -> None:
        """Recharge la liste à l'ouverture et au retour d'une nouvelle consultation."""
        self.recharger()

    def recharger(self) -> None:
        """Affiche les consultations du jour avec le nom de chaque patient."""
        registre = self.contexte.registre
        aujourd_hui = registre.horloge.aujourd_hui()
        try:
            consultations = registre.consultations.entre(aujourd_hui, aujourd_hui)
            noms = {
                patient_id: registre.patients.consulter(patient_id).nom_complet
                for patient_id in {c.patient_id for c in consultations}
            }
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        tableau: DataTable[Text] = self.query_one("#table-consultations", DataTable)
        tableau.clear()
        self._patient_de_la_ligne.clear()
        for consultation in consultations:
            cle = str(consultation.id)
            self._patient_de_la_ligne[cle] = consultation.patient_id
            tableau.add_row(*_cellules(consultation, noms[consultation.patient_id]), key=cle)
        self.query_one("#nombre-consultations", Static).update(
            _nombre_consultations(len(consultations), formater_date(aujourd_hui))
        )

    def on_data_table_row_selected(self, evenement: DataTable.RowSelected) -> None:
        """Entrée sur une ligne ouvre le dossier du patient."""
        cle = evenement.row_key.value
        if evenement.data_table.id == "table-consultations" and cle in self._patient_de_la_ligne:
            patient_id = self._patient_de_la_ligne[cle]
            self.app.push_screen(EcranDossierPatient(self.contexte, patient_id))


def _cellules(consultation: Consultation, nom_patient: str) -> tuple[Text, ...]:
    """Cellules d'une ligne du tableau, en texte brut (sans balisage)."""
    valeurs = (
        consultation.date_heure.strftime("%H:%M"),
        nom_patient,
        consultation.motif,
        libelle_issue(consultation.issue),
        consultation.agent,
    )
    return tuple(Text(valeur) for valeur in valeurs)


def _nombre_consultations(nombre: int, jour: str) -> str:
    """« Aucune consultation le 26/11/2026. » ou « 3 consultations le 26/11/2026. »."""
    if nombre == 0:
        return f"Aucune consultation le {jour}."
    libelle = "consultation" if nombre == 1 else "consultations"
    return f"{nombre} {libelle} le {jour}."
