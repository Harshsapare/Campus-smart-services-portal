from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404,redirect,render
from .forms import FoodOrderForm
from .models import FoodItem,FoodOrder,FoodOrderItem

@login_required
def food_menu(request):
    food_items=FoodItem.objects.filter(available=True)
    return render(request,"food/food_menu.html",{"food_items":food_items})

@login_required
def place_order(request):
    food_items=FoodItem.objects.filter(available=True)
    if request.method=="POST":
        form=FoodOrderForm(request.POST)
        if form.is_valid():
            selected_items=[]
            for item in food_items:
                quantity=form.cleaned_data.get(f"food_{item.id}") or 0
                if quantity>0:
                    selected_items.append((item,quantity))
            if selected_items:
                order=FoodOrder.objects.create(student=request.user)
                for item,quantity in selected_items:
                    FoodOrderItem.objects.create(
                        order=order,
                        food_item=item,
                        quantity=quantity
                    )
                return redirect("food_orders")
            form.add_error(None,"Please select at least one food item.")
    else:
        form=FoodOrderForm()
    return render(request,"food/place_order.html",{"form":form,"food_items":food_items})

@login_required
def food_orders(request):
    orders=FoodOrder.objects.filter(
        student=request.user
    ).prefetch_related(
        "items__food_item"
    ).order_by("-ordered_at")
    return render(request,"food/food_orders.html",{"orders":orders})

@login_required
def cancel_order(request,order_id):
    order=get_object_or_404(
        FoodOrder,
        id=order_id,
        student=request.user
    )
    if request.method=="POST" and order.status=="Placed":
        order.status="Cancelled"
        order.save()
    return redirect("food_orders")