"""Erreurs métier de l'infirmerie.

Chaque erreur porte un message en français destiné à l'agent : l'interface l'affiche tel quel
avec ``str(erreur)``. Ce module n'importe rien du projet.
"""


class ErreurMetier(Exception):
    """Erreur prévue par une règle de gestion : message destiné à l'agent."""


class DonneeInvalide(ErreurMetier):
    """Champ vide, format faux, doublon, valeur hors liste ou fichier absent."""


class Introuvable(ErreurMetier):
    """Identifiant inexistant : médicament, lot ou consultation."""


class PatientInconnu(Introuvable):
    """RG01 : la consultation vise un patient qui n'existe pas."""


class QuantiteInvalide(ErreurMetier):
    """Quantité nulle, négative ou non entière (RG02, RG07)."""


class StockInsuffisant(ErreurMetier):
    """Demande supérieure au stock délivrable (RG03)."""


class LotPerime(ErreurMetier):
    """Action interdite sur un lot périmé (RG04, RG13)."""


class LotNonDelivrable(ErreurMetier):
    """Lot en quarantaine, retiré ou vide (RG06)."""


class MotifRequis(ErreurMetier):
    """Action qui exige un motif, faite sans motif (RG11, RG14)."""
