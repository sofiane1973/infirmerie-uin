"""Écrans du stock : liste des médicaments et des lots, formulaires."""

from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.widgets import Button, DataTable, Input, Label, Select

from infirmerie.erreurs import DonneeInvalide, ErreurMetier
from infirmerie.modeles import UNITES_DOSAGE, Conditionnement, Dosage, EtatLot, Medicament
from infirmerie.ui.base import EcranBase, ligne_formulaire
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import formater_date, formater_quantite

LIBELLES_ETAT: dict[EtatLot, str] = {
    EtatLot.AVAILABLE: "Disponible",
    EtatLot.QUARANTINE: "Quarantaine",
    EtatLot.EXPIRED: "Périmé",
    EtatLot.WITHDRAWN: "Retiré",
}


def lire_entier(texte: str, champ: str) -> int:
    """Convertit une saisie en entier.

    Raises:
        DonneeInvalide: Si le texte n'est pas un nombre entier.
    """
    try:
        return int(texte.strip())
    except ValueError:
        raise DonneeInvalide(f"{champ} : saisissez un nombre entier.") from None


def lire_decimal(texte: str, champ: str) -> float:
    """Convertit une saisie en nombre décimal ; la virgule est acceptée.

    Raises:
        DonneeInvalide: Si le texte n'est pas un nombre.
    """
    try:
        return float(texte.strip().replace(",", "."))
    except ValueError:
        raise DonneeInvalide(f"{champ} : saisissez un nombre.") from None


def quantite_du_medicament(quantite: int, medicament: Medicament) -> str:
    """Écrit une quantité avec l'unité et le conditionnement du médicament."""
    return formater_quantite(quantite, medicament.unite_reference, medicament.conditionnement)


class EcranMedicaments(EcranBase):
    """Catalogue des médicaments et lots du médicament sélectionné (menu 5)."""

    TITRE: ClassVar[str] = "Médicaments"
    BINDINGS: ClassVar[list[BindingType]] = [
        ("n", "nouveau", "Nouveau"),
        ("e", "modifier", "Modifier"),
        ("l", "recevoir_lot", "Réception d'un lot"),
    ]

    def __init__(self, contexte: Contexte) -> None:
        """Prépare l'écran.

        Args:
            contexte: Registre des services et nom de l'agent.
        """
        super().__init__(contexte)
        self.medicament_id: int | None = None

    def composer_contenu(self) -> ComposeResult:
        """Champ de recherche, tableau des médicaments, tableau des lots."""
        yield Input(placeholder="Rechercher un médicament", id="champ-recherche")
        yield DataTable(id="table-medicaments", cursor_type="row")
        yield Label("Lots du médicament sélectionné")
        yield DataTable(id="table-lots", cursor_type="row")

    def on_mount(self) -> None:
        """Crée les colonnes des deux tableaux."""
        self.query_one("#table-medicaments", DataTable).add_columns(
            "Médicament", "Forme", "Stock disponible", "Seuil"
        )
        self.query_one("#table-lots", DataTable).add_columns(
            "N° de lot", "Péremption", "Restant", "État"
        )

    def on_screen_resume(self) -> None:
        """Recharge la liste à chaque retour sur l'écran (après un formulaire)."""
        self.afficher_medicaments(self.query_one("#champ-recherche", Input).value)

    @on(Input.Changed, "#champ-recherche")
    def recherche_modifiee(self, evenement: Input.Changed) -> None:
        """Filtre la liste pendant la saisie."""
        self.afficher_medicaments(evenement.value)

    def afficher_medicaments(self, texte: str) -> None:
        """Remplit le tableau des médicaments."""
        self.medicament_id = None
        self.query_one("#table-lots", DataTable).clear()
        catalogue = self.contexte.registre.catalogue
        table = self.query_one("#table-medicaments", DataTable)
        table.clear()
        for medicament in catalogue.rechercher(texte):
            if medicament.id is None:
                continue
            stock = catalogue.stock_disponible(medicament.id)
            table.add_row(
                medicament.libelle,
                medicament.forme,
                quantite_du_medicament(stock, medicament),
                str(medicament.seuil_minimal),
                key=str(medicament.id),
            )

    @on(DataTable.RowHighlighted, "#table-medicaments")
    def medicament_surligne(self, evenement: DataTable.RowHighlighted) -> None:
        """Affiche les lots du médicament sous le curseur."""
        if evenement.row_key.value is None:
            return
        self.medicament_id = int(evenement.row_key.value)
        catalogue = self.contexte.registre.catalogue
        medicament = catalogue.consulter(self.medicament_id)
        aujourd_hui = self.contexte.registre.horloge.aujourd_hui()
        table = self.query_one("#table-lots", DataTable)
        table.clear()
        for lot in catalogue.lots(self.medicament_id):
            etat = "Périmé" if lot.est_perime(aujourd_hui) else LIBELLES_ETAT[lot.etat]
            table.add_row(
                lot.numero_lot,
                formater_date(lot.date_peremption),
                quantite_du_medicament(lot.quantite_restante, medicament),
                etat,
            )

    def action_nouveau(self) -> None:
        """N : ouvre le formulaire de création."""
        self.app.push_screen(FormulaireMedicament(self.contexte))

    def action_modifier(self) -> None:
        """E : ouvre le formulaire de modification du médicament sélectionné."""
        if self.medicament_id is None:
            self.afficher_erreur(DonneeInvalide("Sélectionnez d'abord un médicament."))
            return
        medicament = self.contexte.registre.catalogue.consulter(self.medicament_id)
        self.app.push_screen(FormulaireMedicament(self.contexte, medicament))

    def action_recevoir_lot(self) -> None:
        """L : ouvre la réception d'un lot pour le médicament sélectionné."""
        if self.medicament_id is None:
            self.afficher_erreur(DonneeInvalide("Sélectionnez d'abord un médicament."))
            return
        self.app.push_screen(FormulaireReceptionLot(self.contexte, self.medicament_id))


class FormulaireReceptionLot(EcranBase):
    """Réception d'un lot pour un médicament."""

    TITRE: ClassVar[str] = "Réception d'un lot"

    def __init__(self, contexte: Contexte, medicament_id: int) -> None:
        """Prépare le formulaire.

        Args:
            contexte: Registre des services et nom de l'agent.
            medicament_id: Médicament reçu.
        """
        super().__init__(contexte)
        self.medicament_id = medicament_id

    def composer_contenu(self) -> ComposeResult:
        """Les trois champs et le bouton."""
        medicament = self.contexte.registre.catalogue.consulter(self.medicament_id)
        yield Label(medicament.libelle)
        yield Input(placeholder="Numéro de lot", id="champ-numero")
        yield Input(placeholder="Nombre de conditionnements", id="champ-nombre")
        yield Input(placeholder="Péremption MM/AAAA", id="champ-peremption")
        yield Button("Enregistrer", variant="primary", id="bouton-enregistrer")

    @on(Button.Pressed, "#bouton-enregistrer")
    def enregistrer(self) -> None:
        """Enregistre le lot, ou affiche l'erreur."""
        self.effacer_erreur()
        try:
            nombre = lire_entier(self.query_one("#champ-nombre", Input).value, "Nombre")
            lot = self.contexte.registre.catalogue.recevoir_lot(
                self.medicament_id,
                self.query_one("#champ-numero", Input).value,
                nombre,
                self.query_one("#champ-peremption", Input).value,
                self.contexte.agent,
            )
        except ErreurMetier as erreur:
            self.afficher_erreur(erreur)
            return
        medicament = self.contexte.registre.catalogue.consulter(self.medicament_id)
        quantite = quantite_du_medicament(lot.quantite_initiale, medicament)
        self.notify(f"Lot {lot.numero_lot} reçu : {quantite}.")
        self.app.pop_screen()


class FormulaireMedicament(EcranBase):
    """Création ou modification d'un médicament."""

    TITRE: ClassVar[str] = "Médicament"

    def __init__(self, contexte: Contexte, medicament: Medicament | None = None) -> None:
        """Prépare le formulaire.

        Args:
            contexte: Registre des services et nom de l'agent.
            medicament: Médicament à modifier ; None pour en créer un.
        """
        super().__init__(contexte)
        self.medicament = medicament

    def composer_contenu(self) -> ComposeResult:
        """Les champs du médicament, préremplis en modification."""
        m = self.medicament
        conditionnement = None if m is None else m.conditionnement
        yield ligne_formulaire("Nom", Input(m.nom if m else "", placeholder="Nom", id="champ-nom"))
        yield ligne_formulaire(
            "Forme",
            Input(m.forme if m else "", placeholder="Forme (comprimé, sirop...)", id="champ-forme"),
        )
        yield ligne_formulaire(
            "Dosage",
            Input(
                f"{m.dosage.valeur:g}" if m else "", placeholder="Dosage (500)", id="champ-dosage"
            ),
        )
        yield ligne_formulaire(
            "Unité",
            Select[str](
                [(unite, unite) for unite in UNITES_DOSAGE],
                value=m.dosage.unite if m else "mg",
                allow_blank=False,
                id="choix-unite",
            ),
        )
        yield ligne_formulaire(
            "Par", Input((m.dosage.par or "") if m else "", placeholder="Par", id="champ-par")
        )
        yield ligne_formulaire(
            "Unité de référence",
            Input(
                m.unite_reference if m else "",
                placeholder="Unité de référence (comprimé)",
                id="champ-unite-reference",
            ),
        )
        yield ligne_formulaire(
            "Conditionnement",
            Input(
                conditionnement.nom if conditionnement else "",
                placeholder="Conditionnement (plaquette), facultatif",
                id="champ-conditionnement",
            ),
        )
        yield ligne_formulaire(
            "Unités par conditionnement",
            Input(
                str(conditionnement.unites) if conditionnement else "",
                placeholder="Unités par conditionnement (10)",
                id="champ-unites",
            ),
        )
        yield ligne_formulaire(
            "Seuil minimal",
            Input(str(m.seuil_minimal) if m else "0", placeholder="Seuil", id="champ-seuil"),
        )
        yield Button("Enregistrer", variant="primary", id="bouton-enregistrer")

    def _valeur(self, identifiant: str) -> str:
        return self.query_one(f"#{identifiant}", Input).value.strip()

    def _lire_medicament(self) -> Medicament:
        unite = self.query_one("#choix-unite", Select).value
        if not isinstance(unite, str):
            raise DonneeInvalide("Choisissez l'unité du dosage.")
        conditionnement = None
        if self._valeur("champ-conditionnement"):
            conditionnement = Conditionnement(
                self._valeur("champ-conditionnement"),
                lire_entier(self._valeur("champ-unites"), "Unités par conditionnement"),
            )
        return Medicament(
            nom=self._valeur("champ-nom"),
            forme=self._valeur("champ-forme"),
            dosage=Dosage(
                lire_decimal(self._valeur("champ-dosage"), "Dosage"),
                unite,
                self._valeur("champ-par") or None,
            ),
            unite_reference=self._valeur("champ-unite-reference"),
            seuil_minimal=lire_entier(self._valeur("champ-seuil") or "0", "Seuil"),
            conditionnement=conditionnement,
            id=None if self.medicament is None else self.medicament.id,
        )

    @on(Button.Pressed, "#bouton-enregistrer")
    def enregistrer(self) -> None:
        """Crée ou modifie le médicament, ou affiche l'erreur."""
        self.effacer_erreur()
        catalogue = self.contexte.registre.catalogue
        try:
            medicament = self._lire_medicament()
            if self.medicament is None:
                catalogue.ajouter_medicament(medicament)
            else:
                catalogue.modifier_medicament(medicament)
        except ErreurMetier as erreur:
            self.afficher_erreur(erreur)
            return
        self.notify(f"Médicament enregistré : {medicament.libelle}.")
        self.app.pop_screen()
