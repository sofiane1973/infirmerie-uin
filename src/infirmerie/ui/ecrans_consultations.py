"""Écrans des consultations : consultations du jour et nouvelle consultation.

Aucune règle métier ici : les écrans appellent ``contexte.registre.consultations`` et
affichent le message des erreurs qu'il lève.
"""

from typing import ClassVar, Final

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import (
    Button,
    DataTable,
    Input,
    Label,
    RadioButton,
    RadioSet,
    Static,
    TextArea,
)

from infirmerie.erreurs import ErreurMetier, PatientInconnu
from infirmerie.modeles import (
    MOTIF_LONGUEUR_MAX,
    Consultation,
    IssueConsultation,
    Orientation,
    Patient,
    PremiersSoins,
)
from infirmerie.ui.base import EcranBase, ligne_formulaire
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.ecran_delivrance import EcranIssueMedicament
from infirmerie.ui.ecrans_patients import EcranDossierPatient
from infirmerie.ui.formatage import formater_date, libelle_issue, lire_date

_COLONNES: Final = ("Heure", "Patient", "Motif", "Issue", "Agent")
_ISSUES: Final = {
    "issue-medicament": IssueConsultation.MEDICAMENT,
    "issue-premiers-soins": IssueConsultation.PREMIERS_SOINS,
    "issue-orientation": IssueConsultation.ORIENTATION,
}
_AUCUN_PATIENT_CHOISI: Final = "Aucun patient choisi."
_MATRICULE_INCONNU: Final = "Aucun patient avec ce matricule."
_MATRICULE_VIDE: Final = "Saisissez le matricule du patient."


class EcranConsultations(EcranBase):
    """Consultations du jour, de la plus ancienne à la plus récente."""

    TITRE = "Consultations"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("n", "nouvelle", "Nouvelle consultation"),
    ]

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

    def action_nouvelle(self) -> None:
        """Ouvre une nouvelle consultation ; le patient sera cherché par son matricule."""
        self.app.push_screen(EcranNouvelleConsultation(self.contexte))


class EcranNouvelleConsultation(EcranBase):
    """Saisie d'une consultation : patient, motif, observations et l'une des trois issues."""

    TITRE = "Nouvelle consultation"

    def __init__(self, contexte: Contexte, patient_id: int | None = None) -> None:
        """Prépare la saisie, pour un patient déjà connu ou à chercher par son matricule.

        Args:
            contexte: Services et agent connecté.
            patient_id: Patient reçu ; None pour le chercher par son matricule.
        """
        super().__init__(contexte)
        self._patient_id_initial = patient_id
        self._patient: Patient | None = None

    def composer_contenu(self) -> ComposeResult:
        """Place la recherche du patient, les champs de la consultation et les boutons."""
        with VerticalScroll(id="formulaire-consultation"):
            yield Horizontal(
                Label("Matricule"),
                Input(placeholder="INF-2304096", id="champ-matricule"),
                Button("Rechercher", id="rechercher"),
                id="ligne-recherche",
                classes="ligne",
            )
            yield Static(_AUCUN_PATIENT_CHOISI, id="patient-choisi", markup=False)
            motif = Input(max_length=MOTIF_LONGUEUR_MAX, id="champ-motif")
            yield ligne_formulaire("Motif", motif)
            yield ligne_formulaire("Observations", TextArea(id="champ-observations"))
            with RadioSet(id="choix-issue"):
                for identifiant, issue in _ISSUES.items():
                    yield RadioButton(
                        libelle_issue(issue),
                        value=issue == IssueConsultation.MEDICAMENT,
                        id=identifiant,
                    )
            yield ligne_formulaire(
                "Soins donnés", Input(id="champ-description"), "ligne-description"
            )
            yield ligne_formulaire(
                "Établissement", Input(id="champ-etablissement"), "ligne-etablissement"
            )
            yield ligne_formulaire(
                "Date d'orientation",
                Input(placeholder="JJ/MM/AAAA", id="champ-date-orientation"),
                "ligne-date-orientation",
            )
            yield ligne_formulaire("Consigne", Input(id="champ-consigne"), "ligne-consigne")
            yield Horizontal(
                Button("Enregistrer", id="enregistrer", variant="primary"),
                Button("Annuler", id="annuler"),
                id="boutons",
            )

    def on_mount(self) -> None:
        """Affiche les champs de l'issue choisie et, s'il est connu, le patient."""
        self._afficher_details()
        if self._patient_id_initial is None:
            return
        try:
            patient = self.contexte.registre.patients.consulter(self._patient_id_initial)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.query_one("#ligne-recherche").display = False
        self._choisir(patient)

    def on_radio_set_changed(self) -> None:
        """Le changement d'issue montre les champs de son détail."""
        self._afficher_details()

    def on_input_changed(self, evenement: Input.Changed) -> None:
        """Un matricule modifié oblige à chercher de nouveau le patient."""
        if evenement.input.id != "champ-matricule" or self._patient is None:
            return
        if evenement.value.strip().upper() != self._patient.matricule:
            self._patient = None
            self.query_one("#patient-choisi", Static).update(_AUCUN_PATIENT_CHOISI)

    def on_input_submitted(self, evenement: Input.Submitted) -> None:
        """Entrée dans le champ du matricule lance la recherche."""
        if evenement.input.id == "champ-matricule":
            self._rechercher()

    def on_button_pressed(self, evenement: Button.Pressed) -> None:
        """« Rechercher », « Enregistrer » ou « Annuler »."""
        if evenement.button.id == "rechercher":
            self._rechercher()
        elif evenement.button.id == "enregistrer":
            self._enregistrer()
        elif evenement.button.id == "annuler":
            self.app.pop_screen()

    def _valeur(self, selecteur: str) -> str:
        """Texte saisi dans un champ."""
        return self.query_one(selecteur, Input).value

    def _issue(self) -> IssueConsultation:
        """Issue cochée."""
        for identifiant, issue in _ISSUES.items():
            if self.query_one(f"#{identifiant}", RadioButton).value:
                return issue
        return IssueConsultation.MEDICAMENT

    def _afficher_details(self) -> None:
        """Montre la description (premiers soins) ou l'établissement, la date et la consigne."""
        issue = self._issue()
        orientation = issue == IssueConsultation.ORIENTATION
        self.query_one("#ligne-description").display = issue == IssueConsultation.PREMIERS_SOINS
        for identifiant in ("#ligne-etablissement", "#ligne-date-orientation", "#ligne-consigne"):
            self.query_one(identifiant).display = orientation

    def _choisir(self, patient: Patient) -> None:
        """Retient le patient et affiche son identité."""
        self._patient = patient
        self.query_one("#patient-choisi", Static).update(
            f"Patient : {patient.nom_complet} · {patient.matricule} · {patient.rattachement}"
        )

    def _rechercher(self) -> None:
        """Cherche le patient dont le matricule est exactement celui saisi."""
        matricule = self._valeur("#champ-matricule").strip().upper()
        if not matricule:
            self.afficher_erreur(PatientInconnu(_MATRICULE_VIDE))
            return
        try:
            page = self.contexte.registre.patients.rechercher(matricule)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        patient: Patient | None = None
        for candidat in page.patients:
            if candidat.matricule == matricule:
                patient = candidat
        if patient is None:
            self._patient = None
            self.query_one("#patient-choisi", Static).update(_AUCUN_PATIENT_CHOISI)
            self.afficher_erreur(PatientInconnu(_MATRICULE_INCONNU))
            return
        self.effacer_erreur()
        self._choisir(patient)

    def _detail(self, issue: IssueConsultation) -> PremiersSoins | Orientation | None:
        """Détail de l'issue, construit à partir des champs ; le modèle valide chaque valeur.

        Raises:
            DonneeInvalide: Si la description, l'établissement ou la date est invalide.
        """
        if issue == IssueConsultation.PREMIERS_SOINS:
            return PremiersSoins(self._valeur("#champ-description"))
        if issue == IssueConsultation.ORIENTATION:
            date_saisie = self._valeur("#champ-date-orientation").strip()
            return Orientation(
                self._valeur("#champ-etablissement"),
                lire_date(date_saisie) if date_saisie else None,
                self._valeur("#champ-consigne"),
            )
        return None

    def _enregistrer(self) -> None:
        """Enregistre la consultation, puis ouvre la suite ; sinon affiche l'erreur."""
        if self._patient is None:
            self._rechercher()
        if self._patient is None or self._patient.id is None:
            return
        issue = self._issue()
        observations = self.query_one("#champ-observations", TextArea).text
        try:
            consultation = self.contexte.registre.consultations.creer(
                self._patient.id,
                self._valeur("#champ-motif"),
                issue,
                self.contexte.agent,
                observations,
                self._detail(issue),
            )
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self._apres_enregistrement(consultation)

    def _apres_enregistrement(self, consultation: Consultation) -> None:
        """Ouvre la délivrance pour l'issue Médicament, sinon revient au dossier du patient."""
        self.notify("Consultation enregistrée.")
        if consultation.issue == IssueConsultation.MEDICAMENT and consultation.id is not None:
            self.app.switch_screen(EcranIssueMedicament(self.contexte, consultation.id))
            return
        pile = self.app.screen_stack
        dessous = pile[-2] if len(pile) > 1 else None
        if (
            isinstance(dessous, EcranDossierPatient)
            and dessous.patient_id == consultation.patient_id
        ):
            self.app.pop_screen()
        else:
            self.app.switch_screen(EcranDossierPatient(self.contexte, consultation.patient_id))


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
