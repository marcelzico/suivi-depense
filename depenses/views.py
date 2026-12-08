from django.db.models import Sum, Count, Q, F, Prefetch
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from .models import Cheque, Depense, TypeDepense, Versement, DepenseImage
from .forms import ChequeForm, DepenseFormSet, VersementForm, DepenseImageFormSet
from django.db.models.functions import TruncMonth
from django.forms import modelformset_factory


@login_required
def dashboard(request):
    cheques = Cheque.objects.all()
    actifs = cheques.filter(annule=False)
    depenses = Depense.objects.filter(cheque__annule=False)
    versements = Versement.objects.all()

    montant_cheques = cheques.aggregate(s=Sum("montant"))["s"] or 0
    montant_depenses = depenses.aggregate(s=Sum("montant"))["s"] or 0
    montant_versements = versements.aggregate(s=Sum("montant"))["s"] or 0

    stats = {
        # --- chèques ---
        "total_cheques": cheques.count(),
        "total_actifs": actifs.count(),
        "total_annules": cheques.filter(annule=True).count(),
        "montant_cheques": montant_cheques,

        # --- dépenses ---
        "depenses_total": depenses.count(),
        "montant_depenses": montant_depenses,
        "factures_oui": depenses.filter(facture=True).count(),
        "factures_non": depenses.filter(facture=False).count(),
        "scanee_oui": depenses.filter(scanee=True).count(),
        "scanee_non": depenses.filter(scanee=False).count(),
        "pieces_oui": depenses.filter(piece_physique=True).count(),
        "pieces_non": depenses.filter(piece_physique=False).count(),
        "approuvables_oui": depenses.filter(
            facture=True, scanee=True, piece_physique=True).count(),
        "approuvables_non": depenses.exclude(
            facture=True, scanee=True, piece_physique=True).count(),

        # --- versements ---
        "versements_total": versements.count(),
        "montant_versements": montant_versements,
        "versements_complets": versements.filter(
            bordereau=True, papier_don=True, releve=True).count(),
        "versements_incomplets": versements.exclude(
            bordereau=True, papier_don=True, releve=True).count(),

        # --- solde global ---
        "solde_global": montant_versements - montant_depenses,
    }

    a_verifier = (
        depenses
        .exclude(facture=True, scanee=True, piece_physique=True)
        .select_related("cheque", "type_depense")
        .order_by("cheque__numero")[:10]
    )

    versements_a_verifier = (
        versements
        .exclude(bordereau=True, papier_don=True, releve=True)
        .order_by("-date")[:10]
    )

    top_types = (
        TypeDepense.objects
        .annotate(
            total=Sum("depenses__montant", filter=Q(depenses__cheque__annule=False)),
            nb=Count("depenses", filter=Q(depenses__cheque__annule=False)),
        )
        .filter(nb__gt=0)
        .order_by("-total")[:5]
    )

    return render(request, "depenses/dashboard.html", {
        "stats": stats,
        "a_verifier": a_verifier,
        "versements_a_verifier": versements_a_verifier,
        "top_types": top_types,
    })
    

from django.db.models import Count, Q

@login_required
def cheque_list(request):
    qs = Cheque.objects.prefetch_related("depenses__type_depense")

    # filters (unchanged)
    q = request.GET.get("q", "").strip()
    type_id = request.GET.get("type", "")
    annule = request.GET.get("annule", "0")

    if q:
        qs = qs.filter(
            Q(numero__icontains=q)
            | Q(tireur__icontains=q)
            | Q(depenses__beneficiaire__icontains=q)
            | Q(depenses__remarque__icontains=q)
        ).distinct()
    if type_id:
        qs = qs.filter(depenses__type_depense_id=type_id).distinct()
    if annule == "1":
        qs = qs.filter(annule=True)
    elif annule == "0":
        qs = qs.filter(annule=False)

    # ---- roll-up annotations (one query for the whole page) ----
    qs = qs.annotate(
        nb_deps=Count("depenses", distinct=True),
        nb_facture=Count(
            "depenses", filter=Q(depenses__facture=True), distinct=True
        ),
        nb_scanee=Count(
            "depenses", filter=Q(depenses__scanee=True), distinct=True
        ),
        nb_piece=Count(
            "depenses", filter=Q(depenses__piece_physique=True), distinct=True
        ),
    )

    paginator = Paginator(qs.order_by("numero"), 50)
    page = paginator.get_page(request.GET.get("page"))

    total_cheques = qs.aggregate(s=Sum("montant"))["s"] or 0

    return render(request, "depenses/cheque_list.html", {
        "page_obj": page,
        "types": TypeDepense.objects.all(),
        "filters": {"q": q, "type": type_id, "annule": annule},
        "total_montant": total_cheques,
        "total_count": qs.count(),
    })


@login_required
def cheque_detail(request, pk):
    depenses_qs = (
        Depense.objects
        .select_related("type_depense")
        .annotate(num_images=Count("images"))
    )
    cheque = get_object_or_404(
        Cheque.objects.prefetch_related(
            Prefetch("depenses", queryset=depenses_qs)
        ),
        pk=pk,
    )
    return render(request, "depenses/cheque_detail.html", {"cheque": cheque})


@login_required
def cheque_create(request):
    if request.method == "POST":
        form = ChequeForm(request.POST)
        formset = DepenseFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            cheque = form.save()
            formset.instance = cheque
            formset.save()
            messages.success(request, f"Chèque {cheque.numero} créé.")
            return redirect("depenses:cheque_detail", pk=cheque.pk)
    else:
        form = ChequeForm()
        formset = DepenseFormSet()
    return render(request, "depenses/cheque_form.html", {
        "form": form, "formset": formset, "titre": "Nouveau chèque",
    })


@login_required
def cheque_update(request, pk):
    cheque = get_object_or_404(Cheque, pk=pk)
    if request.method == "POST":
        form = ChequeForm(request.POST, instance=cheque)
        formset = DepenseFormSet(request.POST, instance=cheque)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, "Chèque mis à jour.")
            return redirect("depenses:cheque_detail", pk=cheque.pk)
    else:
        form = ChequeForm(instance=cheque)
        formset = DepenseFormSet(instance=cheque)
    return render(request, "depenses/cheque_form.html", {
        "form": form, "formset": formset,
        "titre": f"Modifier chèque {cheque.numero}",
    })


@login_required
def cheque_delete(request, pk):
    cheque = get_object_or_404(Cheque, pk=pk)
    if request.method == "POST":
        numero = cheque.numero
        cheque.delete()
        messages.success(request, f"Chèque {numero} supprimé.")
        return redirect("depenses:cheque_list")
    return render(request, "depenses/cheque_confirm_delete.html", {"cheque": cheque})



@login_required
def rapports(request):
    # --- Dépenses par type (chèques actifs) ---
    par_type = (
        TypeDepense.objects
        .annotate(
            total=Sum("depenses__montant", filter=Q(depenses__cheque__annule=False)),
            nb=Count("depenses", filter=Q(depenses__cheque__annule=False)),
        )
        .filter(nb__gt=0)
        .order_by("-total")
    )

    # --- Dépenses par mois ---
    par_mois = (
        Depense.objects
        .filter(cheque__annule=False)
        .annotate(mois=TruncMonth("cheque__date"))
        .values("mois")
        .annotate(total=Sum("montant"), nb=Count("id"))
        .order_by("mois")
    )

    # --- Versements par mois ---
    versements_par_mois = (
        Versement.objects
        .annotate(mois=TruncMonth("date"))
        .values("mois")
        .annotate(total=Sum("montant"), nb=Count("id"))
        .order_by("mois")
    )

    # --- Totaux globaux ---
    total_depenses = (
        Depense.objects.filter(cheque__annule=False)
        .aggregate(s=Sum("montant"))["s"] or 0
    )
    total_versements = (
        Versement.objects.aggregate(s=Sum("montant"))["s"] or 0
    )

    totaux = {
        "depenses": total_depenses,
        "versements": total_versements,
        "solde": total_versements - total_depenses,
    }

    return render(request, "depenses/rapports.html", {
        "par_type": par_type,
        "par_mois": par_mois,
        "versements_par_mois": versements_par_mois,
        "totaux": totaux,
    })


@login_required
def versement_list(request):
    qs = Versement.objects.all()

    q = request.GET.get("q", "").strip()
    statut = request.GET.get("statut", "")  # "complet" | "incomplet"

    if q:
        qs = qs.filter(Q(remarque__icontains=q))
    if statut == "complet":
        qs = qs.filter(bordereau=True, papier_don=True, releve=True)
    elif statut == "incomplet":
        qs = qs.exclude(bordereau=True, papier_don=True, releve=True)

    paginator = Paginator(qs.order_by("-date", "-id"), 50)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "depenses/versement_list.html", {
        "page_obj": page,
        "filters": {"q": q, "statut": statut},
        "total_montant": qs.aggregate(s=Sum("montant"))["s"] or 0,
        "total_count": qs.count(),
    })


@login_required
def versement_detail(request, pk):
    versement = get_object_or_404(Versement, pk=pk)
    return render(request, "depenses/versement_detail.html", {"versement": versement})


@login_required
def versement_create(request):
    form = VersementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        v = form.save()
        messages.success(request, f"Versement du {v.date:%d/%m/%Y} enregistré.")
        return redirect("depenses:versement_detail", pk=v.pk)
    return render(request, "depenses/versement_form.html", {
        "form": form, "titre": "Nouveau versement",
    })


@login_required
def versement_update(request, pk):
    versement = get_object_or_404(Versement, pk=pk)
    form = VersementForm(request.POST or None, instance=versement)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Versement mis à jour.")
        return redirect("depenses:versement_detail", pk=versement.pk)
    return render(request, "depenses/versement_form.html", {
        "form": form, "titre": f"Modifier versement du {versement.date:%d/%m/%Y}",
    })


@login_required
def versement_delete(request, pk):
    versement = get_object_or_404(Versement, pk=pk)
    if request.method == "POST":
        versement.delete()
        messages.success(request, "Versement supprimé.")
        return redirect("depenses:versement_list")
    return render(request, "depenses/versement_confirm_delete.html", {
        "versement": versement,
    })


@login_required
def depense_image_manage(request, pk):
    depense = get_object_or_404(
        Depense.objects.select_related("cheque", "type_depense"), pk=pk
    )

    if request.method == "POST":
        formset = DepenseImageFormSet(
            request.POST, request.FILES, instance=depense
        )
        if formset.is_valid():
            formset.save()
            messages.success(request, "Images mises à jour.")
            return redirect("depenses:depense_image_manage", pk=depense.pk)
    else:
        formset = DepenseImageFormSet(instance=depense)

    return render(request, "depenses/depense_image_manage.html", {
        "depense": depense,
        "formset": formset,
    })


@login_required
def depense_image_delete(request, pk):
    img = get_object_or_404(DepenseImage, pk=pk)
    depense_pk = img.depense_id
    if request.method == "POST":
        img.image.delete(save=False)  # remove the file from disk
        img.delete()
        messages.success(request, "Image supprimée.")
        return redirect("depenses:depense_image_manage", pk=depense_pk)
    return render(request, "depenses/depense_image_confirm_delete.html", {"img": img})

