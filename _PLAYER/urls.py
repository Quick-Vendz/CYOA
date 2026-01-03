# urls
from django.urls import path
from . import views

urlpatterns = [
    path('story/<int:story_id>/', views.story_detail, name='story_detail'),
    path('story/<int:story_id>/page/<int:page_id>/', views.page_detail, name='page_detail'),
    path('story/<int:story_id>/choose/<choice_id>/', views.choose_option, name='choose_option'),
]