
from functools import wraps
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F, DecimalField, ExpressionWrapper
from django.db.models import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.utils import timezone

from accounts.models import HotelManagerProfile
from .models import FoodCategory, FoodItem, FoodOrder


ACTIVE_ORDER_STATUSES = ["Placed", "Preparing", "Ready"]


def hotel_manager_required(view_func):
    @wraps(view_func)
    @login_required(login_url="/hotel-manager/login/")
    def wrapper(request, *args, **kwargs):
        if (
            request.user.is_staff
            or request.user.is_superuser
            or not request.user.is_active
        ):
            return redirect("hotel_manager_login")

        if not HotelManagerProfile.objects.filter(
            user=request.user
        ).exists():
            return redirect("hotel_manager_login")

        return view_func(request, *args, **kwargs)

    return wrapper


class FoodCategoryForm(forms.ModelForm):
    class Meta:
        model = FoodCategory
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
        }


class FoodItemForm(forms.ModelForm):
    class Meta:
        model = FoodItem
        fields = [
            "category",
            "name",
            "description",
            "image",
            "price",
            "available",
        ]
        widgets = {
            "category": forms.Select(attrs={"class": "form-control"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "price": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0.01",
                    "step": "0.01",
                }
            ),
            "available": forms.CheckboxInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = FoodCategory.objects.all()
        self.fields["category"].required = False
        self.fields["image"].required = False

    def clean_price(self):
        price = self.cleaned_data["price"]

        if price <= 0:
            raise forms.ValidationError(
                "Price must be greater than zero."
            )

        return price


def hotel_manager_login(request):
    if request.user.is_authenticated:
        if (
            request.user.is_active
            and not request.user.is_staff
            and not request.user.is_superuser
            and HotelManagerProfile.objects.filter(
                user=request.user
            ).exists()
        ):
            return redirect("hotel_manager_dashboard")

        logout(request)

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is not None:
            is_manager = HotelManagerProfile.objects.filter(
                user=user
            ).exists()

            if (
                is_manager
                and user.is_active
                and not user.is_staff
                and not user.is_superuser
            ):
                login(request, user)
                return redirect("hotel_manager_dashboard")

        messages.error(
            request,
            "Invalid Hotel Manager username or password."
        )

    return render(request, "food_manager/login.html")


@hotel_manager_required
def hotel_manager_dashboard(request):
    food_items = (
        FoodItem.objects
        .select_related("category")
        .all()
        .order_by("name")
    )

    categories = FoodCategory.objects.all()
    all_orders = FoodOrder.objects.all()

    revenue_orders = all_orders.exclude(status="Cancelled")

    item_amount = ExpressionWrapper(
        F("items__food_item__price") * F("items__quantity"),
        output_field=DecimalField(
            max_digits=12,
            decimal_places=2,
        ),
    )

    total_revenue = (
        revenue_orders.aggregate(total=Sum(item_amount))["total"]
        or Decimal("0.00")
    )

    today = timezone.localdate()

    today_revenue = (
        revenue_orders
        .filter(ordered_at__date=today)
        .aggregate(total=Sum(item_amount))["total"]
        or Decimal("0.00")
    )

    completed_revenue = (
        all_orders
        .filter(status="Completed")
        .aggregate(total=Sum(item_amount))["total"]
        or Decimal("0.00")
    )

    # CURRENT FOOD ITEMS: orders that still need action.
    current_orders = (
        all_orders
        .filter(status__in=ACTIVE_ORDER_STATUSES)
        .select_related("student")
        .prefetch_related("items__food_item")
        .order_by("-ordered_at")
    )

    recent_orders = (
        all_orders
        .select_related("student")
        .prefetch_related("items__food_item")
        .order_by("-ordered_at")[:10]
    )

    context = {
        "food_items": food_items,
        "categories": categories,
        "recent_orders": recent_orders,
        "current_orders": current_orders,

        "total_food_items": food_items.count(),
        "available_items": food_items.filter(
            available=True
        ).count(),
        "total_orders": all_orders.count(),

        "total_revenue": total_revenue,
        "today_revenue": today_revenue,
        "completed_revenue": completed_revenue,
    }

    return render(
        request,
        "food_manager/dashboard.html",
        context,
    )


@hotel_manager_required
def manager_category_add(request):
    if request.method == "POST":
        form = FoodCategoryForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Food category added successfully."
            )
            return redirect("hotel_manager_dashboard")
    else:
        form = FoodCategoryForm()

    return render(
        request,
        "food_manager/category_form.html",
        {
            "form": form,
            "page_title": "Add Food Category",
        },
    )


@hotel_manager_required
def manager_category_edit(request, category_id):
    category = get_object_or_404(FoodCategory, id=category_id)

    if request.method == "POST":
        form = FoodCategoryForm(request.POST, instance=category)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Food category updated successfully."
            )
            return redirect("hotel_manager_dashboard")
    else:
        form = FoodCategoryForm(instance=category)

    return render(
        request,
        "food_manager/category_form.html",
        {
            "form": form,
            "page_title": "Edit Food Category",
        },
    )


@hotel_manager_required
def manager_category_delete(request, category_id):
    category = get_object_or_404(FoodCategory, id=category_id)

    if request.method == "POST":
        category.delete()
        messages.success(
            request,
            "Food category deleted successfully. "
            "Its food items have been kept."
        )
        return redirect("hotel_manager_dashboard")

    return render(
        request,
        "food_manager/category_confirm_delete.html",
        {"category": category},
    )


@hotel_manager_required
def manager_food_add(request):
    if request.method == "POST":
        form = FoodItemForm(request.POST, request.FILES)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Food item added successfully."
            )
            return redirect("hotel_manager_dashboard")
    else:
        form = FoodItemForm()

    return render(
        request,
        "food_manager/food_form.html",
        {
            "form": form,
            "page_title": "Add Food Item",
        },
    )


@hotel_manager_required
def manager_food_edit(request, item_id):
    item = get_object_or_404(FoodItem, id=item_id)

    if request.method == "POST":
        form = FoodItemForm(
            request.POST,
            request.FILES,
            instance=item,
        )

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Food item updated successfully."
            )
            return redirect("hotel_manager_dashboard")
    else:
        form = FoodItemForm(instance=item)

    return render(
        request,
        "food_manager/food_form.html",
        {
            "form": form,
            "page_title": "Edit Food Item",
            "item": item,
        },
    )


@hotel_manager_required
def manager_food_delete(request, item_id):
    item = get_object_or_404(FoodItem, id=item_id)

    if request.method == "POST":
        try:
            item.delete()
            messages.success(
                request,
                "Food item deleted successfully."
            )
        except ProtectedError:
            item.available = False
            item.save(update_fields=["available"])
            messages.warning(
                request,
                "This food item has previous orders. "
                "It has been marked as unavailable instead "
                "to preserve order history."
            )

        return redirect("hotel_manager_dashboard")

    return render(
        request,
        "food_manager/food_confirm_delete.html",
        {"item": item},
    )


@hotel_manager_required
def manager_orders(request):
    orders = (
        FoodOrder.objects
        .select_related("student")
        .prefetch_related("items__food_item")
        .order_by("-ordered_at")
    )

    return render(
        request,
        "food_manager/orders.html",
        {"orders": orders},
    )


@hotel_manager_required
def manager_order_detail(request, order_id):
    order = get_object_or_404(
        FoodOrder.objects.select_related("student"),
        id=order_id,
    )

    order_items = order.items.select_related("food_item").all()

    return render(
        request,
        "food_manager/order_detail.html",
        {
            "order": order,
            "order_items": order_items,
            "status_choices": FoodOrder._meta.get_field(
                "status"
            ).choices,
        },
    )


@hotel_manager_required
@require_POST
def manager_update_order_status(request, order_id):
    order = get_object_or_404(FoodOrder, id=order_id)
    new_status = request.POST.get("status")

    # Dashboard actions can only complete or cancel active orders.
    if request.POST.get("source") == "dashboard":
        if order.status not in ACTIVE_ORDER_STATUSES:
            messages.error(
                request,
                "This order has already been completed or cancelled."
            )
            return redirect("hotel_manager_dashboard")

        if new_status not in ["Completed", "Cancelled"]:
            messages.error(
                request,
                "Invalid action for a current order."
            )
            return redirect("hotel_manager_dashboard")

        order.status = new_status
        order.save(update_fields=["status"])

        messages.success(
            request,
            f"Order #{order.id} marked as {new_status}."
        )
        return redirect("hotel_manager_dashboard")

    valid_statuses = [
        choice[0]
        for choice in FoodOrder._meta.get_field("status").choices
    ]

    if new_status in valid_statuses:
        order.status = new_status
        order.save(update_fields=["status"])
        messages.success(request, "Order status updated.")
    else:
        messages.error(request, "Invalid order status.")

    return redirect(
        "manager_order_detail",
        order_id=order.id,
    )


@require_POST
def hotel_manager_logout(request):
    logout(request)
    return redirect("/")
