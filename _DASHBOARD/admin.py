from django.contrib import admin
from .models import Genre, MaturityRating, DifficultyLevel, Story, Page, Stat, Item, Category, Option, StoryStat, StoryItem
from django.db.models.functions import Lower


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    ordering = [Lower('title')]


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_filter = ['story', 'status']
    ordering = [Lower('title')]


@admin.register(StoryStat)
class StoryStatAdmin(admin.ModelAdmin):
    list_display = ['story', 'stat']
    list_filter = ['story']
    
    
@admin.register(StoryItem)
class StoryItemAdmin(admin.ModelAdmin):
    list_display = ['story', 'item']
    list_filter = ['story']


admin.site.register(Genre)
admin.site.register(MaturityRating)
admin.site.register(DifficultyLevel)
admin.site.register(Stat)
admin.site.register(Item)
admin.site.register(Category)
admin.site.register(Option)