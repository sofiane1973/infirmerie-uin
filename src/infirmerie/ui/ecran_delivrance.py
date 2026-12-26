"""Écrans de la délivrance : aperçu FEFO avant de délivrer, et historique des délivrances."""

from datetime import timedelta
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.widgets import Button, DataTable, Input, Label, Select

from infirmerie.erreurs import DonneeInvalide, ErreurMetier
from infirmerie.modeles import Allocation, DemandeDelivrance
from infirmerie.ui.base import EcranBase, ligne_formulaire
from infirmerie.ui.confirmation import FenetreConfirmation
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.ecrans_stock import lire_entier, quantite_du_medicament
from infirmerie.ui.formatage import formater_date, formater_date_heure, formater_quantite, lire_date


class EcranIssueMedicament(EcranBase):
    """Délivrance des médicaments d'une consultation, avec aperçu FEFO."""

    TITRE: ClassVar[str] = "Délivrance de médicaments"

    def __init__(self, contexte: Contexte, consultation_id: int) -> None:
        """Prépare l'écran.

        Args:
            contexte: Registre des services et nom de l'agent.
            consultation_id: Consultation d'issue « Médicament ».
        """
        super().__init__(contexte)
        self.consultation_id = consultation_id
        self.demandes: list[DemandeDelivrance] = []

    def composer_contenu(self) -> ComposeResult:
        """Choix du médicament, quantité, aperçu des lots et bouton de délivrance."""
        catalogue = self.contexte.registre.catalogue
        yield Select[int](
            [(m.libelle, m.id) for m in catalogue.lister() if m.id is not None],
            prompt="Médicament",
            id="choix-medicament",
        )
        yield Input(placeholder="Quantité (unités de référence)", id="champ-quantite")
        yield Button("Ajouter", id="bouton-ajouter")
        yield Label("Aperçu des lots prélevés (FEFO)")
        yield DataTable(id="table-apercu")
        yield Button("Délivrer", variant="primary", id="bouton-delivrer")

    def on_mount(self) -> None:
        """Crée les colonnes du tableau d'aperçu."""
        self.query_one("#table-apercu", DataTable).add_columns(
            "Médicament", "Lot", "Péremption", "Quantité"
        )

    @on(Button.Pressed, "#bouton-ajouter")
    def ajouter(self) -> None:
        """Ajoute une demande si l'aperçu FEFO est possible, sinon affiche l'erreur."""
        self.effacer_erreur()
        medicament_id = self.query_one("#choix-medicament", Select).value
        try:
            if not isinstance(medicament_id, int):
                raise DonneeInvalide("Choisissez un médicament.")
            quantite = lire_entier(self.query_one("#champ-quantite", Input).value, "Quantité")
            demandes = [*self.demandes, DemandeDelivrance(medicament_id, quantite)]
            allocations = self.contexte.registre.delivrances.apercu(demandes)
        except ErreurMetier as erreur:
            self.afficher_erreur(erreur)
            return
        self.demandes = demandes
        self.afficher_apercu(allocations)

    def afficher_apercu(self, allocations: list[Allocation]) -> None:
        """Remplit le tableau : une ligne par lot prélevé."""
        catalogue = self.contexte.registre.catalogue
        table = self.query_one("#table-apercu", DataTable)
        table.clear()
        for allocation in allocations:
            medicament = catalogue.consulter(allocation.lot.medicament_id)
            table.add_row(
                medicament.libelle,
                allocation.lot.numero_lot,
                formater_date(allocation.lot.date_peremption),
                quantite_du_medicament(allocation.quantite, medicament),
            )

    @on(Button.Pressed, "#bouton-delivrer")
    def demander_confirmation(self) -> None:
        """Ouvre la fenêtre de confirmation avant de délivrer."""
        self.effacer_erreur()
        if not self.demandes:
            self.afficher_erreur(DonneeInvalide("Aucun médicament demandé."))
            return
        self.app.push_screen(
            FenetreConfirmation(
                "Confirmer la délivrance", f"Délivrer {len(self.demandes)} médicament(s) ?"
            ),
            self.confirmation_recue,
        )

    def confirmation_recue(self, reponse: str | None) -> None:
        """Délivre si l'agent a confirmé, puis ouvre le dossier du patient."""
        if reponse is None:
            return
        registre = self.contexte.registre
        agent = self.contexte.agent
        try:
            registre.delivrances.delivrer(self.consultation_id, self.demandes, agent)
            patient_id = registre.consultations.consulter(self.consultation_id).patient_id
        except ErreurMetier as erreur:
            self.afficher_erreur(erreur)
            return
        self.notify("Délivrance enregistrée.")
        from infirmerie.ui.ecrans_patients import EcranDossierPatient

        pile = self.app.screen_stack
        dessous = pile[-2] if len(pile) > 1 else None
        if isinstance(dessous, EcranDossierPatient) and dessous.patient_id == patient_id:
            self.app.pop_screen()
        else:
            self.app.switch_screen(EcranDossierPatient(self.contexte, patient_id))


class EcranDelivrances(EcranBase):
    """Historique des délivrances sur une période (menu 4)."""

    TITRE: ClassVar[str] = "Délivrances"

    def composer_contenu(self) -> ComposeResult:
        """Deux dates, un bouton et le tableau de l'historique."""
        aujourd_hui = self.contexte.registre.horloge.aujourd_hui()
        yield ligne_formulaire(
            "Du", Input(formater_date(aujourd_hui - timedelta(days=30)), id="champ-debut")
        )
        yield ligne_formulaire("Au", Input(formater_date(aujourd_hui), id="champ-fin"))
        yield Button("Afficher", id="bouton-afficher")
        yield DataTable(id="table-delivrances")

    def on_mount(self) -> None:
        """Crée les colonnes du tableau."""
        self.query_one("#table-delivrances", DataTable).add_columns(
            "Date et heure", "Matricule", "Médicament", "Lot", "Quantité"
        )

    def on_screen_resume(self) -> None:
        """Charge l'historique chaque fois que l'écran redevient visible."""
        self.charger()

    @on(Button.Pressed, "#bouton-afficher")
    def charger(self) -> None:
        """Lit les deux dates puis remplit le tableau ; en cas d'erreur, il reste tel quel."""
        self.effacer_erreur()
        try:
            debut = lire_date(self.query_one("#champ-debut", Input).value)
            fin = lire_date(self.query_one("#champ-fin", Input).value)
            lignes = self.contexte.registre.delivrances.lignes_entre(debut, fin)
        except ErreurMetier as erreur:
            self.afficher_erreur(erreur)
            return
        table = self.query_one("#table-delivrances", DataTable)
        table.clear()
        for ligne in lignes:
            table.add_row(
                formater_date_heure(ligne.date_heure),
                ligne.matricule,
                f"{ligne.libelle_medicament} {ligne.dosage}",
                ligne.numero_lot,
                formater_quantite(ligne.quantite, ligne.unite, None),
            )
