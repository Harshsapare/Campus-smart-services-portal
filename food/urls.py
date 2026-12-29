
from django.urls import path

from . import views


urlpatterns = [
    path("", views.food_menu, name="food_menu"),

    path(
        "category/<int:category_id>/",
        views.food_category_detail,
        name="food_category_detail",
    ),

    path(
        "cart/",
        views.view_cart,
        name="view_cart",
    ),

    path(
        "cart/add/<int:item_id>/",
        views.add_to_cart,
        name="add_to_cart",
    ),

    path(
        "cart/update/<int:item_id>/",
        views.update_cart,
        name="update_cart",
    ),

    path(
        "cart/remove/<int:item_id>/",
        views.remove_from_cart,
        name="remove_from_cart",
    ),

    path(
        "order/",
        views.view_cart,
        name="place_order",
    ),

    path(
        "payment/",
        views.demo_payment,
        name="demo_payment",
    ),

    path(
        "orders/",
        views.food_orders,
        name="food_orders",
    ),

    path(
        "orders/<int:order_id>/cancel/",
        views.cancel_order,
        name="cancel_order",
    ),
]
