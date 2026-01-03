from django.shortcuts import render
from ..models import Genre, Stat, Item, Category
from ..forms import StatForm, ItemForm
from django.urls import reverse
from django.http import HttpResponseRedirect
from _ACCOUNTS.models import CustomUser as User
from natsort import natsorted


# Stat Views


def stat_database_view(request):
    genres = Genre.objects.all()
    
    if request.GET.get('user_stats'):
        stats = Stat.objects.filter(creator=request.user)
    else:
        stats = Stat.objects.filter(creator=User.objects.get(username='admin'))
    
    context = {
        'genres': genres,
        'stats': stats
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-stat_database.html', context)
    return render(request, '_DASHBOARD/initial-templates/stat_database_view.html', context) 


def stat_create_view(request):
    genres = Genre.objects.all()
    
    if request.method == 'POST':
        form = StatForm(request.POST)
        if form.is_valid():
            form.instance.creator = request.user
            form.save()
            return HttpResponseRedirect(f"{reverse('stat_database_view')}?user_stats=True")
    else:
        form = StatForm()
    
    context = {
        'genres': genres,
        'form': form,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-stat_create.html', context)
    return render(request, '_DASHBOARD/initial-templates/stat_create_view.html', context) 


def stat_edit_view(request, stat_id):
    genres = Genre.objects.all()
    stat = Stat.objects.get(id=stat_id)
    
    if request.method == 'POST':
        form = StatForm(request.POST, instance=stat)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect(f"{reverse('stat_database_view')}?user_stats=True")
    else:
        form = StatForm(instance=stat)
        
    context = {
        'genres': genres,
        'form': form,
        'stat': stat,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-stat_edit.html', context)
    return render(request, '_DASHBOARD/initial-templates/stat_edit_view.html', context)
   
   
def stat_delete_view(request, stat_id):
    stat = Stat.objects.get(id=stat_id)
    stat.delete()
    return HttpResponseRedirect(f"{reverse('stat_database_view')}?user_stats=True")   
   
   
# Item Views 
    
    
def item_database_view(request):
    genres = Genre.objects.all()
    categories = Category.objects.all()

    selected_category_id = request.GET.get('selected_category_id', '0')
    is_custom_items = request.GET.get('is_custom_items', 'false')
    
    print("Selected Category ID:", selected_category_id)
    print("Is Custom Items:", is_custom_items)
    
    if is_custom_items == 'true':
        if selected_category_id and selected_category_id != '0':
            items = Item.objects.filter(creator=request.user, category__id=selected_category_id)
        else:
            items = Item.objects.filter(creator=request.user)
    else:
        if selected_category_id and selected_category_id != '0':
            items = Item.objects.filter(creator=User.objects.get(username='admin'), category__id=selected_category_id)
        else:
            items = Item.objects.filter(creator=User.objects.get(username='admin'))

    context = {
        'genres': genres,
        'selected_category_id': selected_category_id,
        'is_custom_items': is_custom_items,
        
        'categories': categories,
        'items': items, 
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-item_database.html', context)
    return render(request, '_DASHBOARD/initial-templates/item-database_view.html', context)


def item_create_view(request):
    genres = Genre.objects.all()
    
    if request.method == 'POST':
        form = ItemForm(request.POST)
        form.user = request.user  # Pass the user to the form for validation
        if form.is_valid():
            form.instance.creator = request.user
            form.save()
            return HttpResponseRedirect(f"{reverse('item_database_view')}?user_items=True")
    else:
        form = ItemForm()
    
    context = {
        'genres': genres,
        'form': form,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-item_create.html', context)
    return render(request, '_DASHBOARD/initial-templates/item_create_view.html', context)


def item_edit_view(request, item_id):
    genres = Genre.objects.all()
    item = Item.objects.get(id=item_id)
    
    if request.method == 'POST':
        form = ItemForm(request.POST, instance=item)
        form.user = request.user  # Pass the user to the form for validation
        if form.is_valid():
            form.save()
            return HttpResponseRedirect(f"{reverse('item_database_view')}?user_items=True")
    else:
        form = ItemForm(instance=item)
        
    context = {
        'genres': genres,
        'form': form,
        'item': item,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/database/hx-item_edit.html', context)
    return render(request, '_DASHBOARD/initial-templates/item_edit_view.html', context)


def item_delete_view(request, item_id):
    item = Item.objects.get(id=item_id)
    item.delete()
    return HttpResponseRedirect(f"{reverse('item_database_view')}?user_items=True")






