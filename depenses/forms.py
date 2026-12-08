from django import forms
from django.forms import inlineformset_factory
from .models import Cheque, Depense, Versement, DepenseImage


class ChequeForm(forms.ModelForm):
    class Meta:
        model = Cheque
        fields = ["numero", "date", "tireur", "montant", "annule"]
        widgets = {
            "numero": forms.NumberInput(attrs={"class": "form-control"}),
            "date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "form-control", "type": "date"},
            ),
            "tireur": forms.TextInput(attrs={"class": "form-control"}),
            "montant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Auto-fill only on create
        if not self.instance.pk:
            self.fields["numero"].initial = Cheque.next_numero()

class DepenseForm(forms.ModelForm):
    class Meta:
        model = Depense
        fields = [
            "type_depense", "beneficiaire", "personne_responsable",
            "montant", "facture", "scanee", "piece_physique", "remarque",
        ]
        widgets = {
            "type_depense": forms.Select(attrs={"class": "form-select"}),
            "beneficiaire": forms.TextInput(attrs={"class": "form-control"}),
            "personne_responsable": forms.TextInput(attrs={"class": "form-control"}),
            "montant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "remarque": forms.TextInput(attrs={"class": "form-control"}),
        }


DepenseFormSet = inlineformset_factory(
    Cheque, Depense,
    form=DepenseForm,
    extra=2,
    can_delete=True,
)


class VersementForm(forms.ModelForm):
    class Meta:
        model = Versement
        fields = ["date", "montant", "bordereau", "papier_don", "releve", "remarque"]
        widgets = {
            "date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "form-control", "type": "date"},
            ),
            "montant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "remarque": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


class DepenseImageForm(forms.ModelForm):
    class Meta:
        model = DepenseImage
        fields = ["image", "legende"]
        widgets = {
            "image": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}),
            "legende": forms.TextInput(attrs={"class": "form-control", "placeholder": "ex : facture loyer"}),
        }


DepenseImageFormSet = inlineformset_factory(
    Depense, DepenseImage,
    form=DepenseImageForm,
    extra=1,
    can_delete=True,
)

