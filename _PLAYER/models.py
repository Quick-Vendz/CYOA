from django.db import models
from _ACCOUNTS.models import CustomUser as User
from _DASHBOARD.models import Story, Page, Item, Stat

class PlayerSave(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    story = models.ForeignKey(Story, on_delete=models.CASCADE)
    items = models.ManyToManyField(Item, through='PlayerItem', related_name='player_saves')
    global_vars = models.JSONField(default=dict, help_text="Global variables like inventory and stats")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'story')

    def __str__(self):
        return f"{self.user.username} - {self.story.title}"


class PlayerStat(models.Model):
    player_save = models.ForeignKey(PlayerSave, on_delete=models.CASCADE)
    slug = models.SlugField()
    name = models.CharField(max_length=100)
    min_value = models.IntegerField(default=0)
    max_value = models.IntegerField(default=100)
    starting_value = models.IntegerField(default=0)
    current_value = models.IntegerField(default=0)

    class Meta:
        unique_together = ('player_save', 'slug')

    def __str__(self):
        return f"{self.player_save} - {self.name}: {self.current_value}"


class PlayerItem(models.Model):
    player_save = models.ForeignKey(PlayerSave, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)

    class Meta:
        unique_together = ('player_save', 'item')

    def __str__(self):
        return f"{self.player_save} - {self.item.name}: {self.quantity}"


class VisitedPage(models.Model):
    player_save = models.ForeignKey(PlayerSave, on_delete=models.CASCADE)
    page = models.ForeignKey(Page, on_delete=models.CASCADE)
    page_vars = models.JSONField(default=dict, blank=True, help_text="copied from page vars as playing")
    visited_at = models.DateTimeField(auto_now_add=True)
    
    enemies = models.JSONField(default=list, blank=True, help_text="List of enemies encountered on this page")

    class Meta:
        unique_together = ('player_save', 'page')

    def __str__(self):
        return f"{self.player_save} - {self.page.title}"
