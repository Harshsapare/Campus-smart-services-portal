
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import student_required
from .models import FoodCategory, FoodItem, FoodOrder, FoodOrderItem


CART_SESSION_KEY = "student_food_cart"
PAYMENT_SUCCESS_SESSION_KEY = "food_payment_success_order_id"
MAX_ITEM_QUANTITY = 10

ACTIVE_ORDER_STATUSES = ["Placed", "Preparing", "Ready"]


def get_cart(request):
    cart = request.session.get(CART_SESSION_KEY, {})
    return cart if isinstance(cart, dict) else {}


def get_cart_count(request):
    cart = get_cart(request)
    total = 0

    for quantity in cart.values():
        if isinstance(quantity, int) and 0 < quantity <= MAX_ITEM_QUANTITY:
            total += quantity

    return total


def get_cart_details(request):
    cart = get_cart(request)

    if not cart:
        return [], Decimal("0.00")

    try:
        item_ids = [int(item_id) for item_id in cart]
    except (TypeError, ValueError):
        return [], Decimal("0.00")

    food_items = FoodItem.objects.filter(
        id__in=item_ids,
        available=True,
    ).order_by("name")

    cart_items = []
    total_amount = Decimal("0.00")

    for food_item in food_items:
        quantity = cart.get(str(food_item.id))

        if not isinstance(quantity, int) or not 1 <= quantity <= MAX_ITEM_QUANTITY:
            continue

        item_total = food_item.price * quantity

        cart_items.append({
            "food_item": food_item,
            "quantity": quantity,
            "item_total": item_total,
        })

        total_amount += item_total

    return cart_items, total_amount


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
            "cart_count": get_cart_count(request),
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
            "cart_count": get_cart_count(request),
        },
    )


@student_required
@require_POST
def add_to_cart(request, item_id):
    food_item = get_object_or_404(
        FoodItem,
        id=item_id,
        available=True,
    )

    cart = get_cart(request)
    item_key = str(food_item.id)

    current_quantity = cart.get(item_key, 0)

    if not isinstance(current_quantity, int):
        current_quantity = 0

    if current_quantity >= MAX_ITEM_QUANTITY:
        messages.warning(
            request,
            f"You can add a maximum of {MAX_ITEM_QUANTITY} units of {food_item.name}.",
        )
    else:
        cart[item_key] = current_quantity + 1
        request.session[CART_SESSION_KEY] = cart
        request.session.modified = True

        messages.success(
            request,
            f"{food_item.name} added to your cart.",
        )

    return redirect(request.META.get("HTTP_REFERER", "food_menu"))


@student_required
def view_cart(request):
    cart_items, total_amount = get_cart_details(request)

    return render(
        request,
        "food/cart.html",
        {
            "cart_items": cart_items,
            "total_amount": total_amount,
            "cart_count": get_cart_count(request),
        },
    )


@student_required
@require_POST
def update_cart(request, item_id):
    food_item = get_object_or_404(
        FoodItem,
        id=item_id,
    )

    cart = get_cart(request)
    item_key = str(food_item.id)

    if item_key not in cart:
        messages.error(request, "This item is not in your cart.")
        return redirect("view_cart")

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 0

    if not food_item.available:
        cart.pop(item_key, None)
        messages.error(
            request,
            f"{food_item.name} is no longer available and was removed from your cart.",
        )
    elif 1 <= quantity <= MAX_ITEM_QUANTITY:
        cart[item_key] = quantity
        messages.success(request, "Cart quantity updated.")
    else:
        messages.error(
            request,
            f"Quantity must be between 1 and {MAX_ITEM_QUANTITY}.",
        )

    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True

    return redirect("view_cart")


@student_required
@require_POST
def remove_from_cart(request, item_id):
    cart = get_cart(request)
    item_key = str(item_id)

    if item_key in cart:
        cart.pop(item_key)
        request.session[CART_SESSION_KEY] = cart
        request.session.modified = True
        messages.success(request, "Item removed from your cart.")

    return redirect("view_cart")


@student_required
def demo_payment(request):
    cart_items, total_amount = get_cart_details(request)

    if not cart_items:
        messages.error(
            request,
            "Your cart is empty or your selected items are unavailable.",
        )
        return redirect("view_cart")

    if request.method == "POST":
        with transaction.atomic():
            cart = get_cart(request)

            try:
                item_ids = [int(item_id) for item_id in cart]
            except (TypeError, ValueError):
                item_ids = []

            locked_items = list(
                FoodItem.objects.select_for_update().filter(
                    id__in=item_ids,
                    available=True,
                ).order_by("id")
            )

            if not item_ids or len(locked_items) != len(item_ids):
                messages.error(
                    request,
                    "Some food items are no longer available. Please review your cart.",
                )
                return redirect("view_cart")

            order = FoodOrder.objects.create(
                student=request.user,
            )

            for food_item in locked_items:
                quantity = cart.get(str(food_item.id))

                if (
                    not isinstance(quantity, int)
                    or not 1 <= quantity <= MAX_ITEM_QUANTITY
                ):
                    transaction.set_rollback(True)
                    messages.error(
                        request,
                        "Your cart contains an invalid quantity. Please review it.",
                    )
                    return redirect("view_cart")

                FoodOrderItem.objects.create(
                    order=order,
                    food_item=food_item,
                    quantity=quantity,
                )

        request.session.pop(CART_SESSION_KEY, None)

        # Show the payment-success popup on the orders page.
        request.session[PAYMENT_SUCCESS_SESSION_KEY] = order.id

        return redirect("food_orders")

    return render(
        request,
        "food/demo_payment.html",
        {
            "cart_items": cart_items,
            "total_amount": total_amount,
        },
    )


@student_required
def food_orders(request):
    show_previous_orders = request.GET.get("history") == "1"

    all_orders = (
        FoodOrder.objects
        .filter(student=request.user)
        .prefetch_related("items__food_item")
        .order_by("-ordered_at")
    )

    if show_previous_orders:
        orders = all_orders
    else:
        orders = all_orders.filter(
            status__in=ACTIVE_ORDER_STATUSES
        )

    # Retrieve the order created by the successful payment.
    success_order_id = request.session.pop(
        PAYMENT_SUCCESS_SESSION_KEY,
        None,
    )

    success_order = None

    if success_order_id:
        success_order = FoodOrder.objects.filter(
            id=success_order_id,
            student=request.user,
        ).first()

    return render(
        request,
        "food/food_orders.html",
        {
            "orders": orders,
            "show_previous_orders": show_previous_orders,
            "success_order": success_order,
            "cart_count": get_cart_count(request),
        },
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
