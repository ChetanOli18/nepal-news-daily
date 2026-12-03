from django.contrib import admin
from core.models import SiteSetting, BreakingNews, EPaper

@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ('site_name', 'contact_email', 'contact_phone', 'updated_at')

@admin.register(BreakingNews)
class BreakingNewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'article', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('title',)

@admin.register(EPaper)
class EPaperAdmin(admin.ModelAdmin):
    list_display = ('title', 'edition_date', 'nepali_date', 'total_pages', 'is_active', 'created_at')
    list_filter = ('is_active', 'edition_date')
    search_fields = ('title', 'nepali_date')
