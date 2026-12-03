from core.models import SiteSetting, BreakingNews, EPaper
from news.models import Category, Article
from django.utils import timezone
import nepali_datetime

def global_site_context(request):
    try:
        site_settings = SiteSetting.get_settings()
    except Exception:
        site_settings = None

    try:
        nav_categories = Category.objects.filter(is_active=True).order_by('order', 'name')
    except Exception:
        nav_categories = []

    try:
        breaking_news_list = BreakingNews.objects.filter(is_active=True).order_by('-created_at')[:5]
    except Exception:
        breaking_news_list = []

    try:
        trending_sidebar = Article.objects.filter(status='published', is_deleted=False).order_by('-views_count', '-published_at')[:5]
    except Exception:
        trending_sidebar = []

    try:
        footer_articles = Article.objects.filter(status='published', is_deleted=False).order_by('-published_at')[:3]
    except Exception:
        footer_articles = []

    try:
        latest_epaper = EPaper.objects.filter(is_active=True).order_by('-edition_date', '-created_at').first()
        epaper_archive = EPaper.objects.filter(is_active=True).order_by('-edition_date', '-created_at')[1:6]
    except Exception:
        latest_epaper = None
        epaper_archive = []

    return {
        'site_settings': site_settings,
        'nav_categories': nav_categories,
        'breaking_news_list': breaking_news_list,
        'trending_sidebar': trending_sidebar,
        'footer_articles': footer_articles,
        'latest_epaper': latest_epaper,
        'epaper_archive': epaper_archive,
        'current_date': timezone.now(),
        'current_nepali_date': nepali_datetime.date.today().strftime('%K %N %D, %G'),
    }
