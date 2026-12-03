from django.urls import path
from cms_dashboard import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_index, name='index'),
    
    # News
    path('news/', views.news_list, name='news_list'),
    path('news/add/', views.news_add, name='news_add'),
    path('news/edit/<int:article_id>/', views.news_edit, name='news_edit'),
    path('news/delete/<int:article_id>/', views.news_delete, name='news_delete'),
    path('news/restore/<int:article_id>/', views.news_restore, name='news_restore'),
    path('news/purge/<int:article_id>/', views.news_hard_delete, name='news_hard_delete'),
    
    # Categories
    path('categories/', views.category_list, name='category_list'),
    path('categories/delete/<int:cat_id>/', views.category_delete, name='category_delete'),
    
    # Tags
    path('tags/', views.tag_list, name='tag_list'),
    path('tags/delete/<int:tag_id>/', views.tag_delete, name='tag_delete'),
    
    # Authors & Users
    path('authors/', views.author_list, name='author_list'),
    path('users/', views.author_list, name='user_list'),
    path('authors/add/', views.author_add, name='author_add'),
    path('authors/edit/<int:author_id>/', views.author_edit, name='author_edit'),
    path('authors/toggle/<int:author_id>/', views.author_toggle_active, name='author_toggle_active'),
    path('authors/<int:author_id>/send-password-reset/', views.author_send_password_reset, name='author_send_password_reset'),
    path('authors/delete/<int:author_id>/', views.author_delete, name='author_delete'),
    path('audit-log/', views.audit_log_list, name='audit_log'),
    path('system-health/', views.system_health, name='system_health'),
    
    # Media Library
    path('media/', views.media_library, name='media_library'),
    path('media/delete/<int:item_id>/', views.media_delete, name='media_delete'),
    
    # Photo Gallery
    path('gallery/', views.gallery_list, name='gallery_list'),
    path('gallery/add/', views.gallery_add, name='gallery_add'),
    path('gallery/edit/<int:gallery_id>/', views.gallery_edit, name='gallery_edit'),
    path('gallery/delete/<int:gallery_id>/', views.gallery_delete, name='gallery_delete'),
    path('gallery/image/delete/<int:image_id>/', views.gallery_image_delete, name='gallery_image_delete'),
    
    # Video News
    path('videos/', views.video_list, name='video_list'),
    path('videos/delete/<int:video_id>/', views.video_delete, name='video_delete'),
    
    # Engagement
    path('comments/', views.comments_list, name='comments_list'),
    path('comments/<int:comment_id>/<str:action>/', views.comment_action, name='comment_action'),
    path('messages/', views.contact_messages_list, name='messages_list'),
    path('messages/<int:msg_id>/<str:action>/', views.message_action, name='message_action'),
    path('subscribers/', views.subscribers_list, name='subscribers_list'),
    
    # Website Settings & Ticker
    path('breaking/', views.breaking_list, name='breaking_list'),
    path('breaking/toggle/<int:ticker_id>/', views.breaking_toggle, name='breaking_toggle'),
    path('breaking/delete/<int:ticker_id>/', views.breaking_delete, name='breaking_delete'),
    
    # E-Paper (ई-कागज)
    path('epaper/', views.epaper_list, name='epaper_list'),
    path('epaper/toggle/<int:epaper_id>/', views.epaper_toggle, name='epaper_toggle'),
    path('epaper/delete/<int:epaper_id>/', views.epaper_delete, name='epaper_delete'),
    
    path('settings/', views.site_settings_edit, name='site_settings'),
]
