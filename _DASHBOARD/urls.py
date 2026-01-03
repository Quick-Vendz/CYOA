# dashboard urls
from django.urls import path
from .views.editing_views import *
from .views.dashboard_views import *
from .views.database_views import *

urlpatterns = [
    path('', dashboard_home_view, name='dashboard_home_view'),
    path('search/', search_view, name='search_view'),
    path('random/', random_view, name='random_view'),
    path('newest/', newest_view, name='newest_view'),
    path('popular/', popular_view, name='popular_view'),
    path('genre/<int:genre_id>/', genre_view, name='genre_view'),
    
    path('published/', published_view, name='published_view'),
    path('drafts/', drafts_view, name='drafts_view'),
    
    path('stat-database/', stat_database_view, name='stat_database_view'),
    path('item-database/', item_database_view, name='item_database_view'),
    
    path('story/create/', story_create_view, name='story_create_view'),
    path('story/edit/<int:story_id>/', story_edit_view, name='story_edit_view'),
    
    path('page/create/<int:story_id>/' , page_create_view, name='page_create_view'),
    path('page/edit/<int:page_id>/', page_edit_view, name='page_edit_view'),
    
    path('choice/create/<int:page_id>/', choice_create_view, name='choice_create_view'),
    path('choice/edit/<int:choice_id>/', choice_edit_view, name='choice_edit_view'),
    path('choice/delete/<int:choice_id>/', choice_delete_view, name='choice_delete_view'),
    path('choice/move_up/<int:choice_id>/', choice_move_up_view, name='choice_move_up_view'),
    path('choice/move_down/<int:choice_id>/', choice_move_down_view, name='choice_move_down_view'),
    
    path('stat/create/', stat_create_view, name='stat_create_view'),
    path('stat/edit/<int:stat_id>/', stat_edit_view, name='stat_edit_view'),
    path('stat/delete/<int:stat_id>/', stat_delete_view, name='stat_delete_view'),
        
    path('item/create/', item_create_view, name='item_create_view'),
    path('item/edit/<int:item_id>/', item_edit_view, name='item_edit_view'),
    path('item/delete/<int:item_id>/', item_delete_view, name='item_delete_view'),
    
    path('terms/', terms_view, name='terms_view'),
    path('privacy-policy/', privacy_policy_view, name='privacy_policy_view'),
]