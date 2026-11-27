from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from urllib.parse import urlsplit
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Order
from .owner_orders import PreparationError, change_preparation_status, owner_order_board


class OwnerAuthenticationForm(AuthenticationForm):
    username = forms.CharField(label="Usuario", widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}))

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.has_perm("menu.view_order"):
            raise forms.ValidationError("Esta cuenta no tiene acceso al panel de pedidos.", code="no_access")


class OwnerLoginView(LoginView):
    template_name = "menu/panel/login.html"
    authentication_form = OwnerAuthenticationForm
    redirect_authenticated_user = True
    next_page = reverse_lazy("owner_orders")


@never_cache
@login_required(login_url="owner_login")
@permission_required("menu.view_order", raise_exception=True)
def orders(request):
    status = request.GET.get("status", "")
    valid_statuses = dict(Order.Status.choices)
    if status and status not in valid_statuses:
        return HttpResponseBadRequest("Estado no válido.")
    query = request.GET.get("q", "").strip()[:100]
    fulfillment = request.GET.get("fulfillment", "")
    if fulfillment and fulfillment not in dict(Order.Fulfillment.choices):
        return HttpResponseBadRequest("Modalidad no válida.")
    page, tabs = owner_order_board(
        status, query, fulfillment, request.GET.get("page"), request.user.has_perm("menu.change_order"),
    )
    return render(request, "menu/panel/orders.html", {
        "page_obj": page, "tabs": tabs, "selected_status": status,
        "query": query, "fulfillment": fulfillment,
    })


@never_cache
@require_POST
@login_required(login_url="owner_login")
@permission_required(("menu.view_order", "menu.change_order"), raise_exception=True)
def update_status(request, pk):
    target = request.POST.get("status")
    expected = request.POST.get("expected_status")
    try:
        order, changed = change_preparation_status(pk, target, expected)
    except Order.DoesNotExist as exc:
        raise Http404 from exc
    except PreparationError as exc:
        return HttpResponseBadRequest(str(exc))
    if changed:
        messages.success(request, f"Pedido #{order.pk}: {order.get_status_display()}.")
    else:
        messages.warning(request, f"El pedido #{order.pk} cambió desde que abriste la pantalla. Revisá su estado actual.")
    return_to = request.POST.get("return_to", "")
    try:
        parsed = urlsplit(return_to)
    except ValueError:
        return redirect("owner_orders")
    if not parsed.scheme and not parsed.netloc and parsed.path == reverse("owner_orders"):
        return redirect(return_to)
    return redirect("owner_orders")
