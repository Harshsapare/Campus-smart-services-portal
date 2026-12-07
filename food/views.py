
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import student_required
from .forms import FoodOrderForm
from .models import FoodCategory, FoodItem, FoodOrder, FoodOrderItem


@student_required
def food_menu(request):
    categories = (
        FoodCategory.objects
        .filter(food_items__available=True)
        .distinct()
        .order_by("name")
    )

    uncategorized_items = FoodItem.objects.filter(
        available=True,
        category__isnull=True,
    ).order_by("name")

    return render(
        request,
        "food/food_menu.html",
        {
            "categories": categories,
            "uncategorized_items": uncategorized_items,
        },
    )


@student_required
def food_category_detail(request, category_id):
    category = get_object_or_404(
        FoodCategory,
        id=category_id,
    )

    food_items = FoodItem.objects.filter(
        category=category,
        available=True,
    ).order_by("name")

    return render(
        request,
        "food/category_detail.html",
        {
            "category": category,
            "food_items": food_items,
        },
    )


@student_required
def place_order(request):
    food_items = FoodItem.objects.filter(
        available=True
    ).order_by("name")

    if request.method == "POST":
        form = FoodOrderForm(request.POST)

        if form.is_valid():
            selected_items = []

            for item in food_items:
                quantity = form.cleaned_data.get(
                    f"food_{item.id}"
                ) or 0

                if quantity > 0:
                    selected_items.append((item, quantity))

            if selected_items:
                with transaction.atomic():
                    order = FoodOrder.objects.create(
                        student=request.user
                    )

                    for item, quantity in selected_items:
                        FoodOrderItem.objects.create(
                            order=order,
                            food_item=item,
                            quantity=quantity,
                        )

                messages.success(
                    request,
                    "Your food order was placed successfully.",
                )
                return redirect("food_orders")

            form.add_error(
                None,
                "Please select at least one food item.",
            )
    else:
        form = FoodOrderForm()

    return render(
        request,
        "food/place_order.html",
        {
            "form": form,
            "food_items": food_items,
        },
    )


@student_required
def food_orders(request):
    orders = (
        FoodOrder.objects
        .filter(student=request.user)
        .prefetch_related("items__food_item")
        .order_by("-ordered_at")
    )

    return render(
        request,
        "food/food_orders.html",
        {"orders": orders},
    )


@student_required
@require_POST
def cancel_order(request, order_id):
    with transaction.atomic():
        order = get_object_or_404(
            FoodOrder.objects.select_for_update(),
            id=order_id,
            student=request.user,
        )

        if order.status == "Placed":
            order.status = "Cancelled"
            order.save(update_fields=["status"])
            messages.success(
                request,
                "Your order has been cancelled.",
            )
        else:
            messages.error(
                request,
                "Only orders with Placed status can be cancelled.",
            )

    return redirect("food_orders")
