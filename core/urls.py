from django.urls import path
from core import views

app_name = 'core'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('date-converter/', views.date_converter_view, name='date_converter'),
    path('api/daily-market-data/', views.daily_market_data_view, name='daily_market_data'),
    path('search/', views.search_view, name='search'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
    path('subscribe/', views.subscribe_view, name='subscribe'),
]
