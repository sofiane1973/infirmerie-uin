"""Écrans des patients : liste avec recherche et pagination, formulaire et dossier.

Aucune règle métier ici : les écrans appellent ``contexte.registre.patients`` et affichent
le message des erreurs qu'il lève.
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
    RadioButton,
    RadioSet,
    Select,
    Static,
)

from infirmerie.erreurs import DonneeInvalide, ErreurMetier, PatientInconnu
from infirmerie.modeles import (
    NIVEAUX,
    CategoriePatient,
    Consultation,
    Patient,
    StatutConsultation,
    StatutPatient,
    code_filiere,
)
from infirmerie.ui.base import EcranBase, ligne_formulaire
from infirmerie.ui.contexte import Contexte
from infirmerie.ui.formatage import formater_date, formater_date_heure, libelle_issue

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
_STATUTS_CONSULTATION: Final = {
    StatutConsultation.ACTIVE: "Active",
    StatutConsultation.ANNULEE: "Annulée",
}
_EXEMPLES_MATRICULE: Final = {
    CategoriePatient.ETUDIANT: "INF-2304096",
    CategoriePatient.PERSONNEL: "PER-2304011",
}


class EcranPatients(EcranBase):
    """Liste des patients : recherche par nom, prénom ou matricule, page par page."""

    TITRE = "Patients"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("n", "nouveau", "Nouveau"),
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

    def on_data_table_row_selected(self, evenement: DataTable.RowSelected) -> None:
        """Entrée sur une ligne ouvre le dossier du patient."""
        if evenement.data_table.id == "table-patients" and evenement.row_key.value is not None:
            patient_id = int(evenement.row_key.value)
            self.app.push_screen(EcranDossierPatient(self.contexte, patient_id))

    def action_nouveau(self) -> None:
        """Ouvre le formulaire d'un nouveau patient."""
        self.app.push_screen(FormulairePatient(self.contexte))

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


class FormulairePatient(EcranBase):
    """Création ou modification d'un patient, étudiant ou membre du personnel."""

    TITRE = "Nouveau patient"

    def __init__(self, contexte: Contexte, patient: Patient | None = None) -> None:
        """Prépare une création, ou la modification du patient donné.

        Args:
            contexte: Services et agent connecté.
            patient: Patient à modifier ; None pour une création.
        """
        super().__init__(contexte)
        self._patient = patient
        if patient is not None:
            self.titre = f"Modifier : {patient.nom_complet}"

    def composer_contenu(self) -> ComposeResult:
        """Place la catégorie, les champs du patient et les deux boutons."""
        patient = self._patient
        etudiant = patient is None or patient.categorie == CategoriePatient.ETUDIANT
        niveau = patient.niveau if patient is not None and patient.niveau else Select.NULL
        with VerticalScroll(id="formulaire-patient"):
            with RadioSet(id="choix-categorie"):
                yield RadioButton("Étudiant", value=etudiant, id="categorie-etudiant")
                yield RadioButton("Personnel", value=not etudiant, id="categorie-personnel")
            yield ligne_formulaire("Matricule", self._champ("champ-matricule", "matricule"))
            yield Static("", id="aide-matricule", markup=False)
            yield ligne_formulaire("Nom", self._champ("champ-nom", "nom"))
            yield ligne_formulaire("Prénom", self._champ("champ-prenom", "prenom"))
            yield ligne_formulaire(
                "Filière", self._champ("champ-filiere", "filiere"), "ligne-filiere"
            )
            choix_niveau: Select[str] = Select(
                [(n, n) for n in NIVEAUX], prompt="Niveau", value=niveau, id="choix-niveau"
            )
            yield ligne_formulaire("Niveau", choix_niveau, "ligne-niveau")
            yield ligne_formulaire(
                "Fonction", self._champ("champ-fonction", "fonction"), "ligne-fonction"
            )
            yield ligne_formulaire("Téléphone", self._champ("champ-telephone", "telephone"))
            yield ligne_formulaire(
                "Contact d'urgence", self._champ("champ-contact-urgence", "contact_urgence")
            )
            yield ligne_formulaire(
                "Informations", self._champ("champ-informations", "informations")
            )
            yield Horizontal(
                Button("Enregistrer", id="enregistrer", variant="primary"),
                Button("Annuler", id="annuler"),
                id="boutons",
            )

    def on_mount(self) -> None:
        """Affiche les champs de la catégorie choisie."""
        self._afficher_champs()

    def on_radio_set_changed(self) -> None:
        """Le changement de catégorie montre ou masque les champs concernés."""
        self._afficher_champs()

    def on_input_changed(self, evenement: Input.Changed) -> None:
        """La filière saisie met à jour le préfixe attendu du matricule."""
        if evenement.input.id == "champ-filiere":
            self._aide_matricule()

    def on_button_pressed(self, evenement: Button.Pressed) -> None:
        """« Enregistrer » enregistre le patient ; « Annuler » ferme le formulaire."""
        if evenement.button.id == "enregistrer":
            self._enregistrer()
        elif evenement.button.id == "annuler":
            self.app.pop_screen()

    def _champ(self, identifiant: str, attribut: str) -> Input:
        """Champ de saisie prérempli avec l'attribut du patient modifié."""
        valeur = getattr(self._patient, attribut, None) or ""
        return Input(str(valeur), id=identifiant)

    def _categorie(self) -> CategoriePatient:
        """Catégorie cochée."""
        if self.query_one("#categorie-personnel", RadioButton).value:
            return CategoriePatient.PERSONNEL
        return CategoriePatient.ETUDIANT

    def _afficher_champs(self) -> None:
        """Filière et niveau pour un étudiant, fonction pour le personnel."""
        categorie = self._categorie()
        etudiant = categorie == CategoriePatient.ETUDIANT
        self.query_one("#ligne-filiere").display = etudiant
        self.query_one("#ligne-niveau").display = etudiant
        self.query_one("#ligne-fonction").display = not etudiant
        self.query_one("#champ-matricule", Input).placeholder = _EXEMPLES_MATRICULE[categorie]
        self._aide_matricule()

    def _aide_matricule(self) -> None:
        """« Préfixe attendu : DRO- » ; vide tant que la filière est trop courte."""
        if self._categorie() == CategoriePatient.PERSONNEL:
            texte = "Préfixe attendu : PER-"
        else:
            try:
                texte = f"Préfixe attendu : {code_filiere(self._valeur('#champ-filiere'))}-"
            except DonneeInvalide:
                texte = ""
        self.query_one("#aide-matricule", Static).update(texte)

    def _valeur(self, selecteur: str) -> str:
        """Texte saisi dans un champ."""
        return self.query_one(selecteur, Input).value

    def _lire_patient(self) -> Patient:
        """Construit le patient à partir des champs ; le modèle valide chaque valeur.

        Raises:
            DonneeInvalide: Si un champ est invalide ou si les champs sont incohérents.
        """
        categorie = self._categorie()
        etudiant = categorie == CategoriePatient.ETUDIANT
        niveau = self.query_one("#choix-niveau", Select).value
        return Patient(
            self._valeur("#champ-matricule"),
            self._valeur("#champ-nom"),
            self._valeur("#champ-prenom"),
            categorie,
            filiere=self._valeur("#champ-filiere") if etudiant else None,
            niveau=niveau if etudiant and isinstance(niveau, str) else None,
            fonction=None if etudiant else self._valeur("#champ-fonction"),
            statut=self._patient.statut if self._patient else StatutPatient.ACTIF,
            telephone=self._valeur("#champ-telephone"),
            contact_urgence=self._valeur("#champ-contact-urgence"),
            informations=self._valeur("#champ-informations"),
            id=self._patient.id if self._patient else None,
        )

    def _enregistrer(self) -> None:
        """Ajoute ou modifie le patient, puis ferme le formulaire ; sinon affiche l'erreur."""
        try:
            patient = self._lire_patient()
            if patient.id is None:
                self.contexte.registre.patients.ajouter(patient)
            else:
                self.contexte.registre.patients.modifier(patient)
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.notify("Patient enregistré.")
        self.app.pop_screen()


class EcranDossierPatient(EcranBase):
    """Dossier d'un patient : identité, synthèse et historique de ses consultations."""

    TITRE = "Dossier patient"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("e", "modifier", "Modifier"),
        Binding("c", "consultation", "Nouvelle consultation"),
    ]

    def __init__(self, contexte: Contexte, patient_id: int) -> None:
        """Garde l'id du patient ; le dossier est lu à l'affichage.

        Args:
            contexte: Services et agent connecté.
            patient_id: Id du patient dont on ouvre le dossier.
        """
        super().__init__(contexte)
        self._patient_id = patient_id
        self._patient: Patient | None = None

    @property
    def patient_id(self) -> int:
        """Id du patient dont le dossier est ouvert."""
        return self._patient_id

    def composer_contenu(self) -> ComposeResult:
        """Place l'identité, la synthèse et le tableau de l'historique."""
        yield Static("", id="identite", markup=False)
        yield Static("", id="synthese", markup=False)
        historique: DataTable[Text] = DataTable(id="table-historique", cursor_type="row")
        historique.add_columns("Date", "Motif", "Issue", "Statut")
        yield historique

    def on_screen_resume(self) -> None:
        """Relit le dossier à l'ouverture et au retour du formulaire."""
        self.recharger()

    def recharger(self) -> None:
        """Lit le patient et ses consultations ; un patient inconnu ferme le dossier."""
        registre = self.contexte.registre
        try:
            patient = registre.patients.consulter(self._patient_id)
            consultations = registre.consultations.historique(self._patient_id)
        except PatientInconnu as erreur:
            self.notify(str(erreur), severity="error")
            self.app.pop_screen()
            return
        except (ErreurMetier, ValueError) as erreur:
            self.afficher_erreur(erreur)
            return
        self.effacer_erreur()
        self._patient = patient
        self.query_one("#identite", Static).update(_identite(patient))
        self.query_one("#synthese", Static).update(_synthese(consultations))
        historique: DataTable[Text] = self.query_one("#table-historique", DataTable)
        historique.clear()
        for consultation in consultations:
            historique.add_row(
                Text(formater_date_heure(consultation.date_heure)),
                Text(consultation.motif),
                Text(libelle_issue(consultation.issue)),
                Text(_STATUTS_CONSULTATION[consultation.statut]),
                key=str(consultation.id),
            )

    def action_modifier(self) -> None:
        """Ouvre le formulaire prérempli du patient."""
        if self._patient is not None:
            self.app.push_screen(FormulairePatient(self.contexte, self._patient))

    def action_consultation(self) -> None:
        """Ouvre une nouvelle consultation pour ce patient."""
        # Import local : ecrans_consultations importe déjà ce module (import circulaire).
        from infirmerie.ui.ecrans_consultations import EcranNouvelleConsultation

        self.app.push_screen(EcranNouvelleConsultation(self.contexte, self._patient_id))


def _identite(patient: Patient) -> str:
    """Identité du patient sur quatre lignes."""
    return (
        f"{patient.nom_complet} · {patient.matricule}\n"
        f"{_CATEGORIES[patient.categorie]} · {patient.rattachement} · "
        f"{_STATUTS[patient.statut]}\n"
        f"Téléphone : {patient.telephone or 'non renseigné'} · "
        f"Contact d'urgence : {patient.contact_urgence or 'non renseigné'}\n"
        f"Informations : {patient.informations or 'aucune'}"
    )


def _synthese(consultations: list[Consultation]) -> str:
    """« Aucune consultation. » ou « 2 consultations · dernière le 26/11/2026 »."""
    if not consultations:
        return "Aucune consultation."
    nombre = len(consultations)
    libelle = "consultation" if nombre == 1 else "consultations"
    derniere = formater_date(consultations[0].date_heure.date())
    return f"{nombre} {libelle} · dernière le {derniere}"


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
