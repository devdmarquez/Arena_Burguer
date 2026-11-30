import re
from datetime import date

from django import forms

from .models import Order


class CheckoutForm(forms.Form):
    name = forms.CharField(max_length=100, label="Nombre")
    phone = forms.CharField(max_length=30, label="Teléfono")
    fulfillment = forms.ChoiceField(label="Modalidad de entrega", choices=Order.Fulfillment.choices)
    address = forms.CharField(max_length=250, required=False)
    locality = forms.CharField(label="Localidad", max_length=100, required=False)
    reference = forms.CharField(max_length=250, required=False)
    shipping_quote = forms.CharField(max_length=3000, required=False)

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        digits = re.sub(r"\D", "", phone)
        if not re.fullmatch(r"[+\d\s()\-]+", phone) or not 8 <= len(digits) <= 15:
            raise forms.ValidationError("Ingresá un teléfono válido, con código de área.")
        return phone

    def clean(self):
        data = super().clean()
        if data.get("fulfillment") == Order.Fulfillment.DELIVERY:
            if not data.get("address"):
                self.add_error("address", "Ingresá la dirección de entrega.")
            if not data.get("locality"):
                self.add_error("locality", "Ingresá la localidad de entrega.")
        else:
            data["address"] = ""
            data["locality"] = ""
            data["reference"] = ""
        return data


class DeliveryQuoteForm(forms.Form):
    address = forms.CharField(max_length=250)
    locality = forms.CharField(max_length=100)
    latitude = forms.DecimalField(max_digits=10, decimal_places=7, min_value=-90, max_value=90)
    longitude = forms.DecimalField(max_digits=11, decimal_places=7, min_value=-180, max_value=180)


class ManualOrderForm(CheckoutForm):
    shipping_quote = None
    token = forms.UUIDField(widget=forms.HiddenInput)
    delivery_fee = forms.IntegerField(label='Costo de envío acordado ($)', min_value=0, max_value=2_000_000, required=False)
    paid = forms.BooleanField(label='Ya recibí el pago por otro medio', required=False)
    address = forms.CharField(label='Dirección', max_length=250, required=False)
    reference = forms.CharField(label='Referencia de entrega', max_length=250, required=False)

    def clean(self):
        data = super().clean()
        if data.get('fulfillment') == Order.Fulfillment.DELIVERY and data.get('delivery_fee') is None and 'delivery_fee' not in self.errors:
            self.add_error('delivery_fee', 'Indicá el costo acordado. Usá 0 si el envío es gratis.')
        return data


class ManualItemForm(forms.Form):
    product = forms.ChoiceField(label='Producto')
    qty = forms.IntegerField(label='Cantidad', min_value=1, max_value=99, initial=1)
    aderezos = forms.MultipleChoiceField(label='Aderezos', required=False, widget=forms.CheckboxSelectMultiple)
    extras = forms.MultipleChoiceField(label='Extras', required=False, widget=forms.CheckboxSelectMultiple)
    notes = forms.CharField(label='Aclaraciones del producto', max_length=500, required=False)

    def __init__(self, *args, catalog, **kwargs):
        super().__init__(*args, **kwargs)
        for field, choices in catalog.items():
            self.fields[field].choices = choices




class ReportFilters(forms.Form):
    start = forms.DateField(label="Desde", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    end = forms.DateField(label="Hasta", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    burger = forms.ChoiceField(label="Hamburguesa", required=False)

    def __init__(self, *args, burgers, **kwargs):
        super().__init__(*args, **kwargs)
        self.burgers = {str(burger.pk): burger for burger in burgers}
        self.fields["burger"].choices = [
            ("", "Todos los productos"),
            *((key, str(burger)) for key, burger in self.burgers.items()),
        ]

    def clean_burger(self):
        return self.burgers.get(self.cleaned_data["burger"])

    def clean(self):
        values = super().clean()
        start, end = values.get("start"), values.get("end")
        if start and end:
            if end == date.max:
                raise forms.ValidationError("Elegí una fecha final válida.")
            if end < start:
                raise forms.ValidationError("La fecha final debe ser igual o posterior a la inicial.")
            elif (end - start).days > 365:
                raise forms.ValidationError("Elegí un período de hasta 366 días.")
        return values
