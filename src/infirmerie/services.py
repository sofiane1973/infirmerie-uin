"""Services de l'infirmerie : règles de gestion et transactions.

Chaque service reçoit un ``DepotAbstrait`` et une ``Horloge`` ; aucun n'importe ``sqlite3``.

"""

from datetime import date

from infirmerie.erreurs import (
    DonneeInvalide,
    Introuvable,
    QuantiteInvalide,
    StockInsuffisant,
)
from infirmerie.horloge import Horloge
from infirmerie.modeles import (
    Allocation,
    Lot,
    Medicament,
    MouvementStock,
    TypeMouvement,
    lire_peremption,
    stock_disponible,
    stock_total,
)
from infirmerie.stockage import DepotAbstrait

# --- Personne A ---

# --- Personne B ---


def _meme_medicament(premier: Medicament, second: Medicament) -> bool:
    """Dit si deux médicaments ont le même nom, la même forme et le même dosage."""
    return (
        premier.nom.casefold() == second.nom.casefold()
        and premier.forme.casefold() == second.forme.casefold()
        and premier.dosage.valeur == second.dosage.valeur
        and premier.dosage.unite == second.dosage.unite
    )


class CatalogueService:
    """Catalogue des médicaments et réception des lots."""

    def __init__(self, depot: DepotAbstrait, horloge: Horloge) -> None:
        """Garde le dépôt et l'horloge.

        Args:
            depot: Accès à la base.
            horloge: Source de la date du jour.
        """
        self._depot = depot
        self._horloge = horloge

    def ajouter_medicament(self, medicament: Medicament) -> Medicament:
        """Ajoute un médicament au catalogue.

        Raises:
            DonneeInvalide: Si le même médicament existe déjà.
        """
        with self._depot.transaction():
            for existant in self._depot.lister_medicaments():
                if _meme_medicament(existant, medicament):
                    raise DonneeInvalide(f"Ce médicament existe déjà : {medicament.libelle}.")
            return self._depot.ajouter_medicament(medicament)

    def modifier_medicament(self, medicament: Medicament) -> None:
        """Modifie un médicament du catalogue.

        Raises:
            Introuvable: Si le médicament n'a pas encore d'identifiant.
            DonneeInvalide: Si la modification crée un doublon.
        """
        if medicament.id is None:
            raise Introuvable("Médicament introuvable.")
        with self._depot.transaction():
            for existant in self._depot.lister_medicaments():
                if existant.id != medicament.id and _meme_medicament(existant, medicament):
                    raise DonneeInvalide(f"Ce médicament existe déjà : {medicament.libelle}.")
            self._depot.modifier_medicament(medicament)

    def consulter(self, medicament_id: int) -> Medicament:
        """Renvoie un médicament.

        Raises:
            Introuvable: Si l'identifiant n'existe pas.
        """
        medicament = self._depot.trouver_medicament(medicament_id)
        if medicament is None:
            raise Introuvable("Médicament introuvable.")
        return medicament

    def lister(self) -> list[Medicament]:
        """Renvoie tous les médicaments, triés par nom."""
        return self._depot.lister_medicaments()

    def rechercher(self, texte: str) -> list[Medicament]:
        """Renvoie les médicaments dont le nom contient le texte."""
        return self._depot.rechercher_medicaments(texte)

    def lots(self, medicament_id: int) -> list[Lot]:
        """Renvoie les lots d'un médicament, du plus proche de la péremption au plus loin."""
        self.consulter(medicament_id)
        return self._depot.lots_du_medicament(medicament_id)

    def stock_disponible(self, medicament_id: int) -> int:
        """Renvoie le stock délivrable d'un médicament, lots périmés exclus."""
        return stock_disponible(self.lots(medicament_id), self._horloge.aujourd_hui())

    def stock_total(self, medicament_id: int) -> int:
        """Renvoie le stock total d'un médicament, lots périmés compris."""
        return stock_total(self.lots(medicament_id))

    def recevoir_lot(
        self,
        medicament_id: int,
        numero_lot: str,
        nb_conditionnements: int,
        peremption: str,
        agent: str,
    ) -> Lot:
        """Reçoit un lot en stock et trace le mouvement de réception.

        Args:
            medicament_id: Médicament reçu.
            numero_lot: Numéro du lot, tel qu'imprimé sur la boîte.
            nb_conditionnements: Nombre de conditionnements reçus (plaquettes, flacons...).
            peremption: Péremption au format MM/AAAA.
            agent: Nom de l'agent qui reçoit.

        Returns:
            Le lot enregistré, complété de son id.

        Raises:
            QuantiteInvalide: Si le nombre de conditionnements n'est pas positif.
            DonneeInvalide: Si la péremption est mal écrite ou si le numéro existe déjà.
            Introuvable: Si le médicament n'existe pas.
        """
        if nb_conditionnements <= 0:
            raise QuantiteInvalide("La quantité doit être un entier positif.")
        date_peremption = lire_peremption(peremption)
        numero = numero_lot.strip()
        with self._depot.transaction():
            medicament = self.consulter(medicament_id)
            for lot_existant in self._depot.lots_du_medicament(medicament_id):
                if lot_existant.numero_lot == numero:
                    raise DonneeInvalide(f"Le lot {numero} existe déjà pour ce médicament.")
            if medicament.conditionnement is None:
                quantite = nb_conditionnements
            else:
                quantite = nb_conditionnements * medicament.conditionnement.unites
            aujourd_hui = self._horloge.aujourd_hui()
            lot = self._depot.ajouter_lot(
                Lot(medicament_id, numero, quantite, aujourd_hui, date_peremption)
            )
            assert lot.id is not None
            self._depot.enregistrer_mouvement(
                MouvementStock(
                    lot_id=lot.id,
                    type_mouvement=TypeMouvement.RECEPTION,
                    quantite=quantite,
                    quantite_avant=0,
                    quantite_apres=quantite,
                    horodatage=self._horloge.maintenant(),
                    agent=agent,
                    reference=f"REC-{lot.id}",
                )
            )
            return lot


def allouer_fefo(lots: list[Lot], quantite: int, aujourd_hui: date) -> list[Allocation]:
    """Répartit une quantité sur les lots, le plus proche de la péremption d'abord.

    Fonction pure : elle ne lit pas la base et ne modifie aucun lot.

    Args:
        lots: Les lots du médicament, dans n'importe quel ordre.
        quantite: Quantité demandée, en unités de référence.
        aujourd_hui: Date du jour.

    Returns:
        Les prélèvements prévus, dans l'ordre où il faut les faire.

    Raises:
        QuantiteInvalide: Si la quantité n'est pas un entier positif (RG02).
        StockInsuffisant: Si les lots délivrables ne suffisent pas (RG03).
    """
    if quantite <= 0:
        raise QuantiteInvalide("La quantité doit être un entier positif.")
    delivrables = [lot for lot in lots if lot.est_delivrable(aujourd_hui)]
    delivrables.sort(key=lambda lot: (lot.date_peremption, lot.date_reception, lot.id or 0))
    disponible = sum(lot.quantite_restante for lot in delivrables)
    if disponible < quantite:
        raise StockInsuffisant(
            f"Stock insuffisant : {disponible} disponibles, {quantite} demandés."
        )
    allocations: list[Allocation] = []
    reste = quantite
    for lot in delivrables:
        if reste <= 0:
            break
        pris = min(lot.quantite_restante, reste)
        allocations.append(Allocation(lot, pris))
        reste -= pris
    return allocations
