from django.urls import path
from media_gallery import views

app_name = 'media_gallery'

urlpatterns = [
    path('gallery/', views.gallery_list_view, name='gallery_list'),
    path('gallery/<slug:slug>/', views.gallery_detail_view, name='gallery_detail'),
    path('videos/', views.video_list_view, name='video_list'),
]
