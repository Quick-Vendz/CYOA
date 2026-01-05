from django.shortcuts import render, redirect
from django.db import models
from ..models import Genre, Story, Page, Option, Stat, StoryStat
from ..signals import get_used_stats_from_page
from ..forms import StoryForm, PageForm, OptionForm, StatForm, ItemForm
from natsort import natsorted
import re


# Story Views

def story_create_view(request):
    genres = Genre.objects.all()
    
    if request.method == 'POST':
        form = StoryForm(request.POST, request.FILES)
        if form.is_valid():
            form.save(commit=False)
            form.instance.publisher = request.user
            form.save()
            story = form.instance
            return redirect('page_create_view', story_id=story.id)
    else:
        form = StoryForm()   
    
    context = {
        'editing': True,
        'genres': genres,
        'form': form,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-story_create.html', context)
    return render(request, '_DASHBOARD/initial-templates/story_create_view.html', context)


def story_edit_view(request, story_id):
    genres = Genre.objects.all()
    story = Story.objects.get(id=story_id)
    pages = natsorted(story.page_set.all(), key=lambda p: p.title)
    if request.method == 'POST':
        form = StoryForm(request.POST, request.FILES, instance=story)
        if form.is_valid():
            form.save()
            return redirect('story_edit_view', story_id=story.id)
    else:
        form = StoryForm(instance=story)
    
    context = {
        'editing': True,
        'genres': genres,
        'story': story,
        'pages': pages,
        'form': form,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-story_edit.html', context)
    return render(request, '_DASHBOARD/initial-templates/story_edit_view.html', context)


# Page Views


def page_create_view(request, story_id):
    genres = Genre.objects.all()
    story = Story.objects.get(id=story_id)
    pages = natsorted(story.page_set.all(), key=lambda p: p.title)
    
    if request.method == 'POST':
        form = PageForm(request.POST, request.FILES)
        form.instance.story = story  # Set before validation!
        if form.is_valid():
            form.save()
            page = form.instance
            return redirect('page_edit_view', page.id) 
    else:
        form = PageForm()
    
    context = {
        'editing': True,
        'genres': genres,
        'form': form,
        'story': story,
        'pages': pages,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-page_create.html', context)
    return render(request, '_DASHBOARD/initial-templates/page_create_view.html', context)


def page_edit_view(request, page_id):
    genres = Genre.objects.all()
    page = Page.objects.get(id=page_id)
    story = page.story
    pages = natsorted(story.page_set.all(), key=lambda p: p.title)
    linked_pages = Page.objects.filter(option__next_page=page).distinct()
    
    # Collect all global vars used in the story
    global_vars_dict = {}
    for var_name, page_ids in story.var_pages.items():
        page_titles = Page.objects.filter(id__in=page_ids).values_list('title', flat=True)
        global_vars_dict[var_name] = set(page_titles)
    global_vars_list = sorted(global_vars_dict.items())
    
    if request.method == 'POST':
        if 'title' in request.POST:  # Page form
            form = PageForm(request.POST, request.FILES, instance=page)
            if form.is_valid():
                form.save()
                
                # Ensure any new stats are created
                used = get_used_stats_from_page(page)
                for slug in used['stats']:
                    stat, created = Stat.objects.get_or_create(
                        slug=slug,
                        defaults={
                            'name': slug.replace('_', ' ').title(),
                            'creator': request.user,
                            'min_value': 0,
                            'max_value': 100,
                            'starting_value': 0,
                        }
                    )
                    StoryStat.objects.get_or_create(
                        story=story,
                        stat=stat,
                        defaults={'starting_value': stat.starting_value, 'pages': []}
                    )
                
                # Ensure any new items are created
                from ..models import Item, Category, StoryItem
                for slug in used['items']:
                    item, created = Item.objects.get_or_create(
                        slug=slug,
                        defaults={
                            'name': slug.replace('_', ' ').title(),
                            'creator': request.user,
                            'category': Category.objects.first(),  # Default category
                            'description': '',
                        }
                    )
                    StoryItem.objects.get_or_create(
                        story=story,
                        item=item,
                        defaults={'pages': []}
                    )
                
                redirect_url = request.POST.get('redirect_after_save')
                if redirect_url:
                    return redirect(redirect_url)
                return redirect('page_edit_view', page.id)
    else:
        form = PageForm(instance=page)
        option_form = OptionForm(story=story)
        option_form.fields['next_page'].queryset = Page.objects.filter(story=story)
    
    context = {
        'editing': True,
        'story': story,
        'genres': genres,
        'pages': pages,
        'page': page,
        'form': form,
        'option_form': option_form,
        'options': page.option_set.order_by('sort_order', 'id'),
        'linked_pages': linked_pages,
        'global_vars': global_vars_list,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-page_edit.html', context)
    return render(request, '_DASHBOARD/initial-templates/page_edit_view.html', context)


# Choice Views


def choice_create_view(request, page_id):
    genres = Genre.objects.all()
    page = Page.objects.get(id=page_id)
    story = page.story
    pages = natsorted(story.page_set.all(), key=lambda p: p.title)
    
    if request.method == 'POST':
        form = OptionForm(request.POST, story=story)
        form.fields['next_page'].queryset = Page.objects.filter(story=story)
        form.instance.story = story  # Set before validation!
        if form.is_valid():
            form.instance.page = page
            # Set incremental sort order
            existing_options = Option.objects.filter(page=page)
            max_sort_order = existing_options.aggregate(models.Max('sort_order'))['sort_order__max'] or 0
            form.instance.sort_order = max_sort_order + 1
            form.save()
            return redirect('page_edit_view', page.id)
    else:
        form = OptionForm(story=story)
        form.fields['next_page'].queryset = Page.objects.filter(story=story)
    
    context = {
        'editing': True,
        'form': form,
        'page': page,
        'genres': genres,
        'story': story,
        'pages': pages,
        
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-choice_create.html', context)
    return render(request, '_DASHBOARD/initial-templates/choice_create.html', context)


def choice_edit_view(request, choice_id):
    genres = Genre.objects.all()
    choice = Option.objects.get(id=choice_id)
    story = choice.page.story
    pages = natsorted(story.page_set.all(), key=lambda p: p.title)
    page = choice.page
    
    if request.method == 'POST':
        form = OptionForm(request.POST, instance=choice, story=story)
        form.fields['next_page'].queryset = Page.objects.filter(story=story)
        form.instance.story = story  # Set before validation!
        if form.is_valid():
            form.save()
            
            # Ensure any new stats are created
            used = get_used_stats_from_page(page)
            for slug in used['stats']:
                stat, created = Stat.objects.get_or_create(
                    slug=slug,
                    defaults={
                        'name': slug.replace('_', ' ').title(),
                        'creator': request.user,
                        'min_value': 0,
                        'max_value': 100,
                        'starting_value': 0,
                    }
                )
                StoryStat.objects.get_or_create(
                    story=story,
                    stat=stat,
                    defaults={'starting_value': stat.starting_value, 'pages': []}
                )
            
            # Ensure any new items are created
            from ..models import Item, Category, StoryItem
            for slug in used['items']:
                item, created = Item.objects.get_or_create(
                    slug=slug,
                    defaults={
                        'name': slug.replace('_', ' ').title(),
                        'creator': request.user,
                        'category': Category.objects.first(),  # Default category
                        'description': '',
                    }
                )
                StoryItem.objects.get_or_create(
                    story=story,
                    item=item,
                    defaults={'pages': []}
                )
            
            return redirect('page_edit_view', choice.page.id)
    else:
        form = OptionForm(instance=choice, story=story)
        form.fields['next_page'].queryset = Page.objects.filter(story=story)
    
    context = {
        'editing': True,
        'form': form,
        'choice': choice,
        'genres': genres,
        'story': story,
        'pages': pages,
        'page': page,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/editing/hx-choice_edit.html', context)
    return render(request, '_DASHBOARD/initial-templates/choice_edit.html', context)


def choice_delete_view(request, choice_id):
    choice = Option.objects.get(id=choice_id)
    page_id = choice.page.id
    choice.delete()
    return redirect('page_edit_view', page_id)


def choice_move_up_view(request, choice_id):
    choice = Option.objects.get(id=choice_id)
    page = choice.page
    # Find the previous choice in order
    prev_choice = page.option_set.filter(sort_order__lt=choice.sort_order).order_by('sort_order').last()
    if prev_choice:
        # Swap sort_orders
        choice.sort_order, prev_choice.sort_order = prev_choice.sort_order, choice.sort_order
        choice.save()
        prev_choice.save()
    return redirect('page_edit_view', page.id)


def choice_move_down_view(request, choice_id):
    choice = Option.objects.get(id=choice_id)
    page = choice.page
    # Find the next choice in order
    next_choice = page.option_set.filter(sort_order__gt=choice.sort_order).order_by('sort_order').first()
    if next_choice:
        # Swap sort_orders
        choice.sort_order, next_choice.sort_order = next_choice.sort_order, choice.sort_order
        choice.save()
        next_choice.save()
    return redirect('page_edit_view', page.id)

