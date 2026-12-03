from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.urls import reverse_lazy
from django.conf import settings
from django.conf.urls.static import static
from news import views as news_views
from accounts import views as accounts_views
from core import views as core_views

from django.http import HttpResponse

def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /dashboard/",
        "Disallow: /accounts/",
        "Disallow: /login/",
        "Disallow: /staff-login/",
        "Allow: /",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")

handler403 = 'core.views.custom_403_view'

urlpatterns = [
    path('robots.txt', robots_txt),
    # Built-in Django admin (kept for superuser maintenance)

    path('admin/', admin.site.urls),
    
    # Custom Admin CMS Dashboard (Protected routes)
    path('dashboard/', include('cms_dashboard.urls')),
    
    # User authentication & Discreet staff login
    path('login/', accounts_views.login_view, name='login'),
    path('staff-login/', accounts_views.login_view, name='staff_login'),
    path('logout/', accounts_views.logout_view, name='logout'),
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='accounts/password_reset_form.html',
            email_template_name='accounts/password_reset_email.html',
            subject_template_name='accounts/password_reset_subject.txt',
            success_url=reverse_lazy('password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='accounts/password_reset_done.html',
        ),
        name='password_reset_done',
    ),
    path(
        'password-reset/confirm/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='accounts/password_reset_confirm.html',
            success_url=reverse_lazy('password_reset_complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'password-reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='accounts/password_reset_complete.html',
        ),
        name='password_reset_complete',
    ),
    path('accounts/', include('accounts.urls')),
    
    # SEO friendly root paths for Category, Tag, Author
    path('category/<slug:slug>/', news_views.category_detail_view, name='category_detail'),
    path('tag/<slug:slug>/', news_views.tag_detail_view, name='tag_detail'),
    path('author/<slug:slug>/', news_views.author_detail_view, name='author_detail'),
    path('authors/', news_views.author_list_view, name='authors_list'),
    
    # Media gallery & video routes (/gallery/, /videos/)
    path('', include('media_gallery.urls')),
    
    # News articles routes (/news/, /news/<slug>/)
    path('news/', include('news.urls')),
    
    # Core app routes (/, /search/, /about/, /contact/, /subscribe/)
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
