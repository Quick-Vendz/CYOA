from django.db import models
from _ACCOUNTS.models import CustomUser as User
from django.core.exceptions import ValidationError


STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('published', 'Published'),
    ('pending', 'Pending'),
]


PAGE_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('pending', 'Pending'),
    ('final', 'Final'),
    ('issue', 'Issue'),
]


STAT_CATEGORIES = [
    ('basic', 'Basic Stats'),
    ('advanced', 'Advanced Stats')
]


class Genre(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name
    
    
class MaturityRating(models.Model):
    rating = models.CharField(max_length=50)
    description = models.TextField()

    def __str__(self):
        return self.rating
    
    
class DifficultyLevel(models.Model):
    level = models.CharField(max_length=50)
    description = models.TextField()

    def __str__(self):
        return self.level
    

class Story(models.Model):
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    title = models.CharField(max_length=200)
    show_page_number = models.BooleanField(default=True)
    show_title = models.BooleanField(default=True)
    image = models.ImageField(upload_to='story_images/', null=True, blank=True)
    publisher = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    authors = models.CharField(max_length=100, null=True, blank=True)
    genre = models.ForeignKey(Genre, on_delete=models.CASCADE, null=True, blank=True)
    maturity_rating = models.ForeignKey(MaturityRating, on_delete=models.CASCADE, null=True, blank=True)
    difficulty_level = models.ForeignKey(DifficultyLevel, on_delete=models.CASCADE, null=True, blank=True)
    short_description = models.CharField(max_length=300, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    first_page = models.ForeignKey('Page', on_delete=models.SET_NULL, null=True, blank=True, related_name='first_page_of_story')
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True) 
    
    stats = models.JSONField(default=list, blank=True)
    items = models.JSONField(default=list, blank=True)
    vars = models.JSONField(default=list, blank=True)  
    effects = models.JSONField(default=list, blank=True)
    var_pages = models.JSONField(default=dict, blank=True, help_text="Dict of var_name to list of page IDs that use this global var")

    def __str__(self):
        return self.title
    

class Page(models.Model):
    story = models.ForeignKey(Story, on_delete=models.CASCADE, null=True, blank=True)
    content = models.TextField(null=True, blank=True)
    title = models.CharField(max_length=200)
    
    status = models.CharField(max_length=20, choices=PAGE_STATUS_CHOICES, default='draft')
    notes = models.TextField(null=True, blank=True)
    
    stats = models.JSONField(default=list, blank=True)
    items = models.JSONField(default=list, blank=True)
    vars = models.JSONField(default=list, blank=True)
    effects = models.JSONField(default=list, blank=True)

    def clean(self):
        super().clean()
        if self.story and self.title:
            qs = Page.objects.filter(story=self.story, title=self.title)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({'title': 'A page with this title already exists in this story.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
    
    
class Option(models.Model):
    page = models.ForeignKey(Page, on_delete=models.CASCADE, null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    text = models.CharField(max_length=200)
    next_page = models.ForeignKey(Page, related_name='next_page', on_delete=models.CASCADE, null=True, blank=True)
    effects = models.JSONField(default=list, blank=True, help_text="List of effects, e.g. ['skill +1', '-sword', 'battle_axe']")

    def __str__(self):
        return self.page.title + ' - ' + self.text + ' - ' + (self.next_page.title if self.next_page else 'No Next Page')


class Stat(models.Model):
    creator = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    category = models.CharField(max_length=50, choices=STAT_CATEGORIES, default='basic')
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    min_value = models.IntegerField(default=0)
    max_value = models.IntegerField(default=100)
    starting_value = models.IntegerField(default=0)
    
    # order by sort order
    class Meta:
        ordering = ['sort_order']
    
    def __str__(self):
        return str(self.sort_order) + ' - ' + self.name
   
    
class Category(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name
   
    
class Item(models.Model):
    creator = models.ForeignKey(User, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(null=True, blank=True)
    
    def __str__(self):
        return self.name
    

class StoryStat(models.Model):
    story = models.ForeignKey(Story, on_delete=models.CASCADE)
    stat = models.ForeignKey(Stat, on_delete=models.CASCADE)
    starting_value = models.IntegerField(default=0, help_text="Starting value for this stat in this story (overrides global default if set)")
    pages = models.JSONField(default=list, blank=True, help_text="List of page IDs that use this stat")

    class Meta:
        unique_together = ('story', 'stat')

    def __str__(self):
        return f"{self.story.title} - {self.stat.name}"

    def get_starting_value(self):
        return self.starting_value if self.starting_value != 0 else self.stat.starting_value


class StoryItem(models.Model):
    story = models.ForeignKey(Story, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    pages = models.JSONField(default=list, blank=True, help_text="List of page IDs that use this item")

    class Meta:
        unique_together = ('story', 'item')

    def __str__(self):
        return f"{self.story.title} - {self.item.name}"
