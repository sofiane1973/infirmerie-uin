"""Tests des consultations : issues, modèle Consultation, dépôt et service."""

from datetime import date, datetime

import pytest

from infirmerie.erreurs import DonneeInvalide, Introuvable, PatientInconnu
from infirmerie.horloge import HorlogeFixe
from infirmerie.modeles import (
    Consultation,
    IssueConsultation,
    Orientation,
    Patient,
    PremiersSoins,
)
from infirmerie.services import ConsultationService
from infirmerie.stockage import DepotSqlite

MATIN = datetime(2026, 11, 26, 10, 0)


def test_premiers_soins_vides_refuses() -> None:
    """Une description de premiers soins faite d'espaces est refusée."""
    with pytest.raises(DonneeInvalide, match="Décrivez les premiers soins"):
        PremiersSoins("  ")


def test_orientation_sans_etablissement() -> None:
    """RG18 : une orientation sans établissement est refusée."""
    with pytest.raises(DonneeInvalide, match="établissement d'orientation"):
        Orientation("")


@pytest.mark.parametrize("motif", ["", "   ", "x" * 201], ids=["vide", "espaces", "201"])
def test_motif_vide_ou_trop_long_refuse(motif: str) -> None:
    """Le motif est obligatoire et fait 200 caractères au plus."""
    with pytest.raises(DonneeInvalide, match="Le motif est obligatoire"):
        Consultation(1, MATIN, motif, IssueConsultation.MEDICAMENT, "Aïssata Maïga")


@pytest.mark.parametrize(
    ("issue", "detail", "message"),
    [
        (IssueConsultation.PREMIERS_SOINS, Orientation("CHU"), "Décrivez les premiers soins"),
        (IssueConsultation.ORIENTATION, None, "établissement d'orientation"),
        (IssueConsultation.MEDICAMENT, PremiersSoins("Pansement"), "n'a pas de détail"),
    ],
    ids=["soins-avec-orientation", "orientation-sans-detail", "medicament-avec-soins"],
)
def test_detail_incoherent_avec_issue_refuse(
    issue: IssueConsultation, detail: PremiersSoins | Orientation | None, message: str
) -> None:
    """Le détail doit correspondre à l'issue de la consultation."""
    with pytest.raises(DonneeInvalide, match=message):
        Consultation(1, MATIN, "Chute", issue, "Aïssata Maïga", detail=detail)


def test_issue_medicament_sans_detail() -> None:
    """Une consultation Médicament se crée sans détail."""
    consultation = Consultation(1, MATIN, " Céphalées ", IssueConsultation.MEDICAMENT, "Aïssata")

    assert consultation.motif == "Céphalées"
    assert consultation.detail is None


def _relue(depot: DepotSqlite, consultation: Consultation) -> Consultation:
    """Enregistre la consultation puis la relit depuis la base."""
    depot.ajouter_consultation(consultation)
    assert consultation.id is not None
    relue = depot.trouver_consultation(consultation.id)
    assert relue is not None
    return relue


def test_premiers_soins_relus_a_l_identique(depot: DepotSqlite, patient_amina: Patient) -> None:
    """La consultation et la description des soins reviennent identiques."""
    assert patient_amina.id is not None
    consultation = Consultation(
        patient_amina.id,
        MATIN,
        "Coupure au doigt",
        IssueConsultation.PREMIERS_SOINS,
        "Aïssata Maïga",
        observations="Plaie superficielle",
        detail=PremiersSoins("Nettoyage et pansement"),
    )

    assert vars(_relue(depot, consultation)) == vars(consultation)


def test_orientation_relue_a_l_identique(depot: DepotSqlite, patient_amina: Patient) -> None:
    """L'établissement, la date d'orientation et la consigne reviennent identiques."""
    assert patient_amina.id is not None
    consultation = Consultation(
        patient_amina.id,
        MATIN,
        "Chute, douleur au poignet",
        IssueConsultation.ORIENTATION,
        "Aïssata Maïga",
        detail=Orientation("Hôpital National de Niamey", date(2026, 11, 27), "Radiographie"),
    )

    assert vars(_relue(depot, consultation)) == vars(consultation)


def test_consultations_entre_bornes_incluses(depot: DepotSqlite, patient_amina: Patient) -> None:
    """Le 25/11 à 18 h et le 26/11 à 23 h 59 sont gardés ; le 27/11 à 8 h ne l'est pas."""
    assert patient_amina.id is not None
    moments = [
        datetime(2026, 11, 27, 8, 0),
        datetime(2026, 11, 25, 18, 0),
        datetime(2026, 11, 26, 23, 59),
    ]
    for moment in moments:
        depot.ajouter_consultation(
            Consultation(
                patient_amina.id, moment, "Fièvre", IssueConsultation.MEDICAMENT, "Aïssata"
            )
        )

    trouvees = depot.consultations_entre(date(2026, 11, 25), date(2026, 11, 26))

    assert [c.date_heure for c in trouvees] == [moments[1], moments[2]]


@pytest.fixture
def consultations(depot: DepotSqlite, horloge: HorlogeFixe) -> ConsultationService:
    """Service des consultations sur la base temporaire, horloge au 26/11/2026 à 10 h."""
    return ConsultationService(depot, horloge)


def test_patient_inconnu_rien_n_est_ecrit(consultations: ConsultationService) -> None:
    """RG01 : une consultation pour un patient inexistant est refusée, rien n'est écrit."""
    with pytest.raises(PatientInconnu, match="enregistrez-le d'abord"):
        consultations.creer(999, "Fièvre", IssueConsultation.MEDICAMENT, "Aïssata Maïga")

    assert consultations.entre(date(2026, 1, 1), date(2026, 12, 31)) == []


def test_date_heure_fournie_par_l_horloge(
    consultations: ConsultationService, patient_amina: Patient
) -> None:
    """La consultation porte la date et l'heure de l'horloge : le 26/11/2026 à 10 h."""
    assert patient_amina.id is not None
    consultation = consultations.creer(
        patient_amina.id, "Céphalées", IssueConsultation.MEDICAMENT, "Aïssata Maïga"
    )
    assert consultation.id is not None

    assert consultations.consulter(consultation.id).date_heure == MATIN


def test_historique_plus_recent_d_abord(
    consultations: ConsultationService, horloge: HorlogeFixe, patient_amina: Patient
) -> None:
    """Deux consultations à 30 minutes d'écart : la plus récente vient en premier."""
    assert patient_amina.id is not None
    premiere = consultations.creer(
        patient_amina.id, "Fièvre", IssueConsultation.MEDICAMENT, "Aïssata Maïga"
    )
    horloge.avancer(minutes=30)
    seconde = consultations.creer(
        patient_amina.id,
        "Malaise",
        IssueConsultation.PREMIERS_SOINS,
        "Aïssata Maïga",
        detail=PremiersSoins("Repos allongé et boisson sucrée"),
    )

    historique = consultations.historique(patient_amina.id)

    assert [c.id for c in historique] == [seconde.id, premiere.id]


def test_entre_debut_apres_fin_refuse(consultations: ConsultationService) -> None:
    """Une période dont le début suit la fin est refusée."""
    with pytest.raises(DonneeInvalide, match="La date de début doit précéder"):
        consultations.entre(date(2026, 11, 27), date(2026, 11, 26))


def test_consultation_inexistante_introuvable(consultations: ConsultationService) -> None:
    """Consulter un id qui n'existe pas lève Introuvable."""
    with pytest.raises(Introuvable, match="Consultation introuvable"):
        consultations.consulter(999)
