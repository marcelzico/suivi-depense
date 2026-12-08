from django.db import models
from django.core.validators import MinValueValidator
from django.db.models import Sum, Max
from django.utils import timezone
import os
from uuid import uuid4
from django.utils.deconstruct import deconstructible


class TypeDepense(models.Model):
    nom = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['nom']
        verbose_name = "Type de dépense"
        verbose_name_plural = "Types de dépense"

    def __str__(self):
        return self.nom


class Cheque(models.Model):
    numero = models.PositiveIntegerField(unique=True, db_index=True)
    date = models.DateField(default=timezone.now)
    tireur = models.CharField(max_length=255, blank=True)
    montant = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    annule = models.BooleanField(default=False)

    class Meta:
        ordering = ['numero']
        verbose_name = "Chèque"
        verbose_name_plural = "Chèques"

    def __str__(self):
        return f"Chèque {self.numero} – {self.montant} Ar"

    # --- computed helpers ---
    @property
    def total_depenses(self):
        return self.depenses.aggregate(s=Sum("montant"))["s"] or 0

    @property
    def solde(self):
        return self.montant - self.total_depenses

    @property
    def est_equilibre(self):
        return abs(self.montant - self.total_depenses) < 0.01

    @property
    def nb_depenses(self):
        return self.depenses.count()

    @property
    def est_complet(self):
        return self.depenses.exists() and all(d.est_complete for d in self.depenses.all())

    @property
    def est_approuvable(self):
        return (
            not self.annule
            and self.depenses.exists()
            and all(d.est_approuvable for d in self.depenses.all())
        )
        
    @classmethod
    def next_numero(cls):
        """Returns max(numero)+1, or the configured start if empty."""
        last = cls.objects.aggregate(m=Max("numero"))["m"]
        if last is None:
            return AppSettings.get().numero_depart
        return last + 1

    @property
    def docs_rollup(self):
        """
        Returns a dict describing the roll-up of doc completeness across
        all dépenses of this cheque:
            {
            "facture":        "tous" | "partiel" | "aucun" | "vide",
            "scanee":         ...,
            "piece_physique": ...,
            }
        """
        deps = list(self.depenses.all())
        if not deps:
            return {
                "facture": "vide",
                "scanee": "vide",
                "piece_physique": "vide",
            }

        def rollup(attr):
            n_yes = sum(1 for d in deps if getattr(d, attr))
            if n_yes == 0:
                return "aucun"
            if n_yes == len(deps):
                return "tous"
            return "partiel"

        return {
            "facture": rollup("facture"),
            "scanee": rollup("scanee"),
            "piece_physique": rollup("piece_physique"),
        }


class Depense(models.Model):
    cheque = models.ForeignKey(Cheque, on_delete=models.CASCADE, related_name="depenses")
    beneficiaire = models.CharField(max_length=255, blank=True)
    personne_responsable = models.CharField(max_length=255, blank=True)
    type_depense = models.ForeignKey(TypeDepense, on_delete=models.PROTECT, related_name="depenses")
    montant = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    piece_physique = models.BooleanField("Pièce physique", default=False)
    facture = models.BooleanField("Facture reçue", default=False)
    scanee = models.BooleanField("Scannée", default=False)
    remarque = models.TextField(blank=True)

    class Meta:
        ordering = ['cheque', 'id']
        verbose_name = "Dépense"
        verbose_name_plural = "Dépenses"

    def __str__(self):
        return f"{self.cheque.numero} – {self.type_depense.nom} – {self.montant} Ar"

    @property
    def est_complete(self):
        return self.facture  # "complete" = has the invoice

    @property
    def est_approuvable(self):
        return self.facture and self.scanee and self.piece_physique

    @property
    def nb_images(self):
        return self.images.count()

    @property
    def a_des_images(self):
        return self.images.exists()
    

class AppSettings(models.Model):
    """Singleton: one row, id=1. Editable via admin."""
    numero_depart = models.PositiveIntegerField(
        default=462,
        help_text="Numéro de départ pour les nouveaux chèques."
    )

    class Meta:
        verbose_name = "Paramètres de l'application"
        verbose_name_plural = "Paramètres de l'application"

    def save(self, *args, **kwargs):
        self.pk = 1  # force singleton
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"Numéro de départ : {self.numero_depart}"


@deconstructible
class _UploadTo:
    """Callable used as upload_to — generates a unique file name."""
    def __init__(self, subdir):
        self.subdir = subdir

    def __call__(self, instance, filename):
        ext = os.path.splitext(filename)[1].lower()
        name = f"{uuid4().hex}{ext}"
        return f"{self.subdir}/{name}"


depense_image_upload = _UploadTo("depenses/factures")


class DepenseImage(models.Model):
    depense = models.ForeignKey(
        Depense, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to=depense_image_upload)
    legende = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "Image de facture"
        verbose_name_plural = "Images de facture"

    def __str__(self):
        return f"Image #{self.pk} de dépense #{self.depense_id}"


class Versement(models.Model):
    date = models.DateField(default=timezone.now)
    montant = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    bordereau = models.BooleanField("Bordereau reçu", default=False)
    papier_don = models.BooleanField("Papier de don reçu", default=False)
    releve = models.BooleanField("Relevé reçu", default=False)
    remarque = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)   # ← add
    updated_at = models.DateTimeField(auto_now=True)       # ← add

    class Meta:
        ordering = ['-date']
        verbose_name = "Versement"
        verbose_name_plural = "Versements"

    def __str__(self):
        return f"Versement {self.date} – {self.montant} Ar"

    @property
    def est_complet(self):
        return self.bordereau and self.papier_don and self.releve

    @property
    def docs_manquants(self):
        manquants = []
        if not self.bordereau:
            manquants.append("Bordereau")
        if not self.papier_don:
            manquants.append("Papier de don")
        if not self.releve:
            manquants.append("Relevé")
        return manquants


