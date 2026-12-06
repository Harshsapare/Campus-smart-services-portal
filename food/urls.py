
from django.urls import path
from . import views


urlpatterns = [
    path("", views.food_menu, name="food_menu"),
    path("order/", views.place_order, name="place_order"),
    path("orders/", views.food_orders, name="food_orders"),
    path(
        "orders/<int:order_id>/cancel/",
        views.cancel_order,
        name="cancel_order",
    ),
]
