"""Signal handlers to update StoryStat/StoryItem pages and story.var_pages
moved out of models.py to keep models isolated and avoid top-level side-effects.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver
import re

from .models import Page, Option, StoryStat, StoryItem


def get_used_stats_from_page(page):
    used = {'stats': set(), 'items': set(), 'vars': set()}
    content = page.content or ''
    matches = re.findall(r'stat\.(\w+)', content)
    used['stats'].update(matches)
    matches = re.findall(r'item\.(\w+)', content)
    used['items'].update(matches)
    matches = re.findall(r'global\.(\w+)', content)
    used['vars'].update(matches)
    for effect in page.effects or []:
        matches = re.findall(r'stat\.(\w+)', effect)
        used['stats'].update(matches)
        matches = re.findall(r'item\.(\w+)', effect)
        used['items'].update(matches)
        matches = re.findall(r'global\.(\w+)', effect)
        used['vars'].update(matches)
    for option in page.option_set.all():
        text = option.text or ''
        matches = re.findall(r'stat\.(\w+)', text)
        used['stats'].update(matches)
        matches = re.findall(r'item\.(\w+)', text)
        used['items'].update(matches)
        matches = re.findall(r'global\.(\w+)', text)
        used['vars'].update(matches)
        for effect in option.effects or []:
            matches = re.findall(r'stat\.(\w+)', effect)
            used['stats'].update(matches)
            matches = re.findall(r'item\.(\w+)', effect)
            used['items'].update(matches)
            matches = re.findall(r'global\.(\w+)', effect)
            used['vars'].update(matches)
    return used


@receiver(post_save, sender=Page)
def update_stat_pages_on_page_save(sender, instance, **kwargs):
    if not instance.story:
        return
    used = get_used_stats_from_page(instance)
    story = instance.story
    # Update stats
    for story_stat in StoryStat.objects.filter(story=story):
        slug = story_stat.stat.slug
        if slug in used['stats']:
            if instance.id not in story_stat.pages:
                story_stat.pages.append(instance.id)
                story_stat.save()
        else:
            if instance.id in story_stat.pages:
                story_stat.pages.remove(instance.id)
                story_stat.save()
                if not story_stat.pages:
                    story_stat.delete()
    # Update items
    for story_item in StoryItem.objects.filter(story=story):
        slug = story_item.item.slug
        if slug in used['items']:
            if instance.id not in story_item.pages:
                story_item.pages.append(instance.id)
                story_item.save()
        else:
            if instance.id in story_item.pages:
                story_item.pages.remove(instance.id)
                story_item.save()
                if not story_item.pages:
                    story_item.delete()
    # Update vars
    var_pages = story.var_pages.copy()
    for var_name in used['vars']:
        if var_name not in var_pages:
            var_pages[var_name] = []
        if instance.id not in var_pages[var_name]:
            var_pages[var_name].append(instance.id)
    # Remove vars not used
    for var_name in list(var_pages.keys()):
        if var_name not in used['vars']:
            if instance.id in var_pages[var_name]:
                var_pages[var_name].remove(instance.id)
            if not var_pages[var_name]:
                del var_pages[var_name]
    if var_pages != story.var_pages:
        story.var_pages = var_pages
        story.save()


@receiver(post_save, sender=Option)
def update_stat_pages_on_option_save(sender, instance, **kwargs):
    page = instance.page
    if not page or not page.story:
        return
    used = get_used_stats_from_page(page)
    story = page.story
    # Update stats
    for story_stat in StoryStat.objects.filter(story=story):
        slug = story_stat.stat.slug
        if slug in used['stats']:
            if page.id not in story_stat.pages:
                story_stat.pages.append(page.id)
                story_stat.save()
        else:
            if page.id in story_stat.pages:
                story_stat.pages.remove(page.id)
                story_stat.save()
                if not story_stat.pages:
                    story_stat.delete()
    # Update items
    for story_item in StoryItem.objects.filter(story=story):
        slug = story_item.item.slug
        if slug in used['items']:
            if page.id not in story_item.pages:
                story_item.pages.append(page.id)
                story_item.save()
        else:
            if page.id in story_item.pages:
                story_item.pages.remove(page.id)
                story_item.save()
                if not story_item.pages:
                    story_item.delete()
    # Update vars
    var_pages = story.var_pages.copy()
    for var_name in used['vars']:
        if var_name not in var_pages:
            var_pages[var_name] = []
        if page.id not in var_pages[var_name]:
            var_pages[var_name].append(page.id)
    # Remove vars not used
    for var_name in list(var_pages.keys()):
        if var_name not in used['vars']:
            if page.id in var_pages[var_name]:
                var_pages[var_name].remove(page.id)
            if not var_pages[var_name]:
                del var_pages[var_name]
    if var_pages != story.var_pages:
        story.var_pages = var_pages
        story.save()
