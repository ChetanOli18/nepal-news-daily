from django.urls import path
from news import views

app_name = 'news'

urlpatterns = [
    path('', views.article_list_view, name='list'),
    path('<slug:slug>/', views.article_detail_view, name='detail'),
    path('category/<slug:slug>/', views.category_detail_view, name='category'),
    path('tag/<slug:slug>/', views.tag_detail_view, name='tag'),
    path('authors/all/', views.author_list_view, name='author_list'),
    path('author/<slug:slug>/', views.author_detail_view, name='author_detail'),
]
