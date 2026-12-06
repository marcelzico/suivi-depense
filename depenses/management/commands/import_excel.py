# depenses/management/commands/import_excel.py
import openpyxl
from django.core.management.base import BaseCommand
from depenses.models import Cheque, Depense, TypeDepense


def yn(val):
    return str(val).strip().lower() in ("oui", "yes", "1", "true")


class Command(BaseCommand):
    help = "Importe suivi des dépenses.xlsx dans le nouveau schéma"

    def add_arguments(self, parser):
        parser.add_argument("fichier")

    def handle(self, *args, **options):
        wb = openpyxl.load_workbook(options["fichier"], data_only=True)
        ws = wb["jun-dec-2025"]
        created = 0

        for row in ws.iter_rows(min_row=3, values_only=True):
            numero, date, montant, types_txt, factures, scan, enreg, appr, pieces, rem, *_ = row
            if not numero:
                continue
            try:
                numero = int(numero)
            except (TypeError, ValueError):
                continue
            if Cheque.objects.filter(numero=numero).exists():
                continue

            cheque = Cheque.objects.create(
                numero=numero,
                date=date.date() if hasattr(date, "date") else date,
                montant=montant or 0,
                annule=str(rem or "").strip().upper() == "ANNULE",
            )

            # Split the old "TYPE" cell into comma-separated types
            type_names = [x.strip() for x in str(types_txt or "").split(",") if x.strip()]

            # Create one Depense per type, split amount evenly
            if type_names:
                split = (montant or 0) / len(type_names)
                for name in type_names:
                    td, _ = TypeDepense.objects.get_or_create(nom=name)
                    Depense.objects.create(
                        cheque=cheque,
                        type_depense=td,
                        montant=round(split, 2),
                        facture=(str(factures).strip().lower() == "complet"),
                        scanee=yn(scan),
                        piece_physique=yn(pieces),
                        remarque=str(rem or "").strip(),
                    )
            created += 1

        self.stdout.write(self.style.SUCCESS(f"{created} chèques importés"))
    
