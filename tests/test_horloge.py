"""Tests de l'horloge injectable."""

from datetime import date, datetime

from infirmerie.horloge import HorlogeFixe, HorlogeSysteme


def test_horloge_fixe_renvoie_le_moment_impose() -> None:
    """L'horloge fixe renvoie toujours le moment reçu."""
    horloge = HorlogeFixe(datetime(2026, 11, 26, 10, 0))

    assert horloge.maintenant() == datetime(2026, 11, 26, 10, 0)
    assert horloge.aujourd_hui() == date(2026, 11, 26)


def test_horloge_fixe_avancer() -> None:
    """Avancer ajoute les jours et les minutes demandés."""
    horloge = HorlogeFixe(datetime(2026, 11, 26, 10, 0))

    horloge.avancer(jours=1, minutes=30)

    assert horloge.maintenant() == datetime(2026, 11, 27, 10, 30)
    assert horloge.aujourd_hui() == date(2026, 11, 27)


def test_horloge_systeme_sans_microsecondes() -> None:
    """L'heure du système est arrondie à la seconde."""
    assert HorlogeSysteme().maintenant().microsecond == 0
