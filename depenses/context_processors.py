from .models import Cheque, Versement

def global_stats(request):
    """Lightweight counts shown in the sidebar (cached per request)."""
    if not request.user.is_authenticated:
        return {}
    actifs = Cheque.objects.filter(annule=False)
    return {
        "nav_a_verifier": actifs.exclude(
            factures=StatutFactures.COMPLET
        ).count(),
        "nav_total": actifs.count(),
    }


def global_stats(request):
    if not request.user.is_authenticated:
        return {}
    return {
        "nav_total": Cheque.objects.filter(annule=False).count(),
        "nav_versements": Versement.objects.count(),
    }