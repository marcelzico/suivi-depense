from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from .models import Cheque, Depense, TypeDepense, AppSettings, Versement, DepenseImage
from django.utils.html import format_html


@admin.register(TypeDepense)
class TypeDepenseAdmin(admin.ModelAdmin):
    list_display = ("nom", "nb_depenses", "total_depense")
    search_fields = ("nom",)

    @admin.display(description="Utilisations")
    def nb_depenses(self, obj):
        return obj.depenses.count()

    @admin.display(description="Total")
    def total_depense(self, obj):
        from django.db.models import Sum
        return obj.depenses.aggregate(s=Sum("montant"))["s"] or 0


class DepenseInline(admin.TabularInline):
    model = Depense
    extra = 1
    fields = (
        "type_depense", "beneficiaire", "personne_responsable",
        "montant", "facture", "scanee", "piece_physique", "remarque",
    )
    autocomplete_fields = ("type_depense",)


@admin.register(Cheque)
class ChequeAdmin(admin.ModelAdmin):
    list_display = (
        "numero", "date", "tireur", "montant",
        "total_depenses_affiche", "solde_affiche",
        "nb_depenses", "annule", "badge_approuvable",
    )
    list_filter = ("annule", "depenses__type_depense", "date")
    search_fields = ("numero", "tireur", "depenses__beneficiaire", "depenses__remarque")
    date_hierarchy = "date"
    list_per_page = 50
    inlines = [DepenseInline]

    fieldsets = (
        ("Identifiant", {"fields": ("numero", "date", "tireur", "montant")}),
        ("Statut", {"fields": ("annule",)}),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .prefetch_related("depenses__type_depense")
        )

    @admin.display(description="Total dépenses")
    def total_depenses_affiche(self, obj):
        return f"{obj.total_depenses:,.0f} Ar"

    @admin.display(description="Solde")
    def solde_affiche(self, obj):
        if obj.est_equilibre:
            color = "green"
        elif obj.solde > 0:
            color = "orange"
        else:
            color = "red"
        montant = f"{obj.solde:,.0f} Ar"
        return format_html('<span style="color:{}">{}</span>', color, montant)

    @admin.display(description="Statut")
    def badge_approuvable(self, obj):
        if obj.annule:
            return format_html('<span style="color:gray">❌ Annulé</span>')
        if obj.est_approuvable:
            return format_html('<span style="color:green">✅ Approuvable</span>')
        return format_html('<span style="color:red">⚠ Incomplet</span>')


class DepenseImageInline(admin.TabularInline):
    model = DepenseImage
    extra = 1
    fields = ("image", "legende", "apercu")
    readonly_fields = ("apercu",)

    @admin.display(description="Aperçu")
    def apercu(self, obj):
        if obj.image:
            return format_html(
                '<a href="{}" target="_blank">'
                '<img src="{}" style="max-height:80px;border-radius:4px" /></a>',
                obj.image.url, obj.image.url,
            )
        return "—"


@admin.register(Depense)
class DepenseAdmin(admin.ModelAdmin):
    list_display = (
        "id", "cheque", "type_depense", "beneficiaire",
        "montant", "facture", "scanee", "piece_physique", "nb_images_admin",
    )
    list_filter = ("type_depense", "facture", "scanee", "piece_physique", "cheque__annule")
    search_fields = ("beneficiaire", "personne_responsable", "remarque", "cheque__numero")
    autocomplete_fields = ("cheque", "type_depense")
    inlines = [DepenseImageInline]
    list_per_page = 50

    @admin.display(description="Images")
    def nb_images_admin(self, obj):
        return obj.nb_images


@admin.register(DepenseImage)
class DepenseImageAdmin(admin.ModelAdmin):
    list_display = ("id", "depense", "legende", "uploaded_at", "apercu")
    list_filter = ("uploaded_at",)
    search_fields = ("legende", "depense__beneficiaire", "depense__cheque__numero")
    readonly_fields = ("apercu",)

    @admin.display(description="Aperçu")
    def apercu(self, obj):
        if obj.image:
            return format_html(
                '<a href="{}" target="_blank">'
                '<img src="{}" style="max-height:80px;border-radius:4px" /></a>',
                obj.image.url, obj.image.url,
            )
        return "—"
    

@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    list_display = ("numero_depart",)

    def has_add_permission(self, request):
        # Only one row ever
        return not AppSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Versement)
class VersementAdmin(admin.ModelAdmin):
    list_display = (
        "date", "montant", "bordereau", "papier_don", "releve",
        "badge_complet", "remarque_court",
    )
    list_filter = ("bordereau", "papier_don", "releve", "date")
    search_fields = ("remarque",)
    date_hierarchy = "date"
    list_per_page = 50

    @admin.display(description="Statut")
    def badge_complet(self, obj):
        if obj.est_complet:
            return format_html('<span style="color:green">✅ Complet</span>')
        return format_html('<span style="color:orange">⚠ {}</span>',
                           ", ".join(obj.docs_manquants))

    @admin.display(description="Remarque")
    def remarque_court(self, obj):
        return (obj.remarque[:60] + "…") if len(obj.remarque) > 60 else obj.remarque

