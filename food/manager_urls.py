
from django.urls import path

from . import manager_views


urlpatterns = [
    path(
        "login/",
        manager_views.hotel_manager_login,
        name="hotel_manager_login",
    ),
    path(
        "logout/",
        manager_views.hotel_manager_logout,
        name="hotel_manager_logout",
    ),
    path(
        "",
        manager_views.hotel_manager_dashboard,
        name="hotel_manager_dashboard",
    ),

    # Food categories
    path(
        "categories/add/",
        manager_views.manager_category_add,
        name="manager_category_add",
    ),
    path(
        "categories/<int:category_id>/edit/",
        manager_views.manager_category_edit,
        name="manager_category_edit",
    ),
    path(
        "categories/<int:category_id>/delete/",
        manager_views.manager_category_delete,
        name="manager_category_delete",
    ),

    # Food items
    path(
        "food/add/",
        manager_views.manager_food_add,
        name="manager_food_add",
    ),
    path(
        "food/<int:item_id>/edit/",
        manager_views.manager_food_edit,
        name="manager_food_edit",
    ),
    path(
        "food/<int:item_id>/delete/",
        manager_views.manager_food_delete,
        name="manager_food_delete",
    ),

    # Orders
    path(
        "orders/",
        manager_views.manager_orders,
        name="manager_orders",
    ),
    path(
        "orders/<int:order_id>/",
        manager_views.manager_order_detail,
        name="manager_order_detail",
    ),
    path(
        "orders/<int:order_id>/status/",
        manager_views.manager_update_order_status,
        name="manager_update_order_status",
    ),
]
