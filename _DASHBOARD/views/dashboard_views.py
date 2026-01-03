from django.shortcuts import render, redirect
from django.db import models
from ..models import Genre, Story, Page, Option, Stat, Item, Category
from ..forms import StoryForm, PageForm, OptionForm, StatForm, ItemForm
from django.urls import reverse
from django.http import HttpResponseRedirect
from _ACCOUNTS.models import CustomUser as User
from natsort import natsorted


# Navigation Views


def dashboard_home_view(request):
    genres = Genre.objects.all()
    
    context = {
        'genres': genres
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-index.html', context)
    return render(request, '_DASHBOARD/initial-templates/index.html', context)


def search_view(request):
    genres = Genre.objects.all()
    
    context = {
        'genres': genres
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-search.html', context)
    return render(request, '_DASHBOARD/initial-templates/search_view.html', context)


def random_view(request):
    genres = Genre.objects.all()
    stories = Story.objects.all().order_by('?')
    
    context = {
        'genres': genres,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-random.html', context)
    return render(request, '_DASHBOARD/initial-templates/random_view.html', context)


def newest_view(request):
    genres = Genre.objects.all()
    stories = Story.objects.all().order_by('-created_at')
    
    context = {
        'genres': genres,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-newest.html', context)
    return render(request, '_DASHBOARD/initial-templates/newest_view.html', context)


def popular_view(request):
    genres = Genre.objects.all()
    stories = Genre.objects.all()
    
    context = {
        'genres': genres,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-popular.html', context)
    return render(request, '_DASHBOARD/initial-templates/popular_view.html', context)


def genre_view(request, genre_id):
    genres = Genre.objects.all()
    
    genre = Genre.objects.get(id=genre_id)
    stories = Story.objects.filter(genre=genre)
    
    context = {
        'genres': genres,
        'genre': genre,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-genre.html', context)
    return render(request, '_DASHBOARD/initial-templates/genre_view.html', context)


def published_view(request):
    genres = Genre.objects.all()
    stories = Story.objects.filter(publisher=request.user, status='published')
    
    context = {
        'genres': genres,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-published.html', context)
    return render(request, '_DASHBOARD/initial-templates/published_view.html', context)


def drafts_view(request):
    genres = Genre.objects.all()
    stories = Story.objects.filter(publisher=request.user, status='draft')
    
    context = {
        'genres': genres,
        'stories': stories
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-drafts.html', context)
    return render(request, '_DASHBOARD/initial-templates/drafts_view.html', context)

  
# Support views


def terms_view(request):
    genres = Genre.objects.all()
    
    context = {
        'genres': genres,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-terms.html', context)
    return render(request, '_DASHBOARD/initial-templates/terms_view.html', context)


def privacy_policy_view(request):
    genres = Genre.objects.all()
    
    context = {
        'genres': genres,
    }
    if request.htmx:
        return render(request, '_DASHBOARD/hx-templates/navigation/hx-privacy_policy.html', context)
    return render(request, '_DASHBOARD/initial-templates/privacy_policy_view.html', context)




