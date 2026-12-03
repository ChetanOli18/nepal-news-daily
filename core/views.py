from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.core.paginator import Paginator
from django.db.models import Q
from news.models import Article, Category, Tag
from media_gallery.models import PhotoGallery, Video
from contact_us.models import ContactMessage, Subscriber
from core.models import SiteSetting, BreakingNews
from core.daily_market_data import get_daily_market_data
import nepali_datetime


@require_GET
def daily_market_data_view(request):
    return JsonResponse(get_daily_market_data())


def date_converter_view(request):
    months = [
        (1, 'बैशाख'), (2, 'जेठ'), (3, 'असार'), (4, 'साउन'),
        (5, 'भदौ'), (6, 'असोज'), (7, 'कार्तिक'), (8, 'मंसिर'),
        (9, 'पुस'), (10, 'माघ'), (11, 'फागुन'), (12, 'चैत'),
    ]
    context = {
        'bs_months': months,
        'bs_year': request.GET.get('bs_year', ''),
        'bs_month': request.GET.get('bs_month', ''),
        'bs_day': request.GET.get('bs_day', ''),
        'ad_date': request.GET.get('ad_date', ''),
    }
    conversion = request.GET.get('convert', '')

    if conversion:
        try:
            if conversion == 'bs_to_ad':
                bs_date = nepali_datetime.date(
                    int(context['bs_year']),
                    int(context['bs_month']),
                    int(context['bs_day']),
                )
                converted_date = bs_date.to_datetime_date()
                context['result'] = {
                    'source_label': 'नेपाली मिति (वि.सं.)',
                    'source_date': bs_date.strftime('%K %N %D'),
                    'target_label': 'अंग्रेजी मिति (ई.सं.)',
                    'target_date': converted_date.strftime('%A, %B %d, %Y'),
                    'iso_date': converted_date.isoformat(),
                }
            elif conversion == 'ad_to_bs':
                ad_date = date.fromisoformat(context['ad_date'])
                converted_date = nepali_datetime.date.from_datetime_date(ad_date)
                context['result'] = {
                    'source_label': 'अंग्रेजी मिति (ई.सं.)',
                    'source_date': ad_date.strftime('%A, %B %d, %Y'),
                    'target_label': 'नेपाली मिति (वि.सं.)',
                    'target_date': converted_date.strftime('%K %N %D'),
                    'iso_date': converted_date.strftime('%Y-%m-%d'),
                }
            else:
                context['error'] = 'कृपया मिति रूपान्तरणको प्रकार छान्नुहोस्।'
        except (ValueError, TypeError, OverflowError):
            context['error'] = 'यो मिति मान्य छैन वा उपलब्ध रूपान्तरण दायराभन्दा बाहिर छ। कृपया मिति जाँच्नुहोस्।'

    return render(request, 'pages/date_converter.html', context)


def home_view(request):
    # Featured news
    featured_articles = Article.objects.filter(status='published', is_featured=True, is_deleted=False).order_by('-published_at')
    main_featured = featured_articles.first() if featured_articles.exists() else Article.objects.filter(status='published', is_deleted=False).first()
    sub_featured = featured_articles[1:5] if featured_articles.count() > 1 else Article.objects.filter(status='published', is_deleted=False).exclude(id=main_featured.id if main_featured else None)[:4]

    # Latest news
    latest_news = Article.objects.filter(status='published', is_deleted=False).order_by('-published_at')[:8]

    # Category specific news sections
    categories_keys = ['Politics', 'Business', 'Technology', 'Sports', 'Entertainment', 'Health']
    category_sections = []
    for cat_name in categories_keys:
        cat = Category.objects.filter(name=cat_name, is_active=True).first()
        if cat:
            articles = Article.objects.filter(category=cat, status='published', is_deleted=False).order_by('-published_at')[:4]
            if articles.exists():
                category_sections.append({'category': cat, 'articles': articles})

    # Trending news by view count
    trending_news = Article.objects.filter(status='published', is_deleted=False).order_by('-views_count', '-published_at')[:5]

    # Editor's picks - featured articles with high views
    editors_picks = Article.objects.filter(
        status='published', is_featured=True, is_deleted=False
    ).order_by('-views_count')[:5]
    # If not enough featured, fall back to top-viewed
    if editors_picks.count() < 3:
        editors_picks = Article.objects.filter(status='published', is_deleted=False).order_by('-views_count')[:5]

    # Most read today - top 5 by views
    most_read = Article.objects.filter(status='published', is_deleted=False).order_by('-views_count')[:5]

    # Media section previews
    latest_galleries = PhotoGallery.objects.filter(status='published').order_by('-created_at')[:4]
    latest_videos = Video.objects.filter(is_published=True).order_by('-created_at')[:6]

    context = {
        'main_featured': main_featured,
        'sub_featured': sub_featured,
        'latest_news': latest_news,
        'category_sections': category_sections,
        'trending_news': trending_news,
        'editors_picks': editors_picks,
        'most_read': most_read,
        'latest_galleries': latest_galleries,
        'latest_videos': latest_videos,
    }
    return render(request, 'home/index.html', context)


def search_view(request):
    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()

    articles_list = Article.objects.filter(status='published', is_deleted=False)

    if query:
        articles_list = articles_list.filter(
            Q(title__icontains=query) |
            Q(short_description__icontains=query) |
            Q(content__icontains=query) |
            Q(category__name__icontains=query) |
            Q(tags__name__icontains=query)
        ).distinct()

    if category_slug:
        articles_list = articles_list.filter(category__slug=category_slug)

    articles_list = articles_list.order_by('-published_at')

    paginator = Paginator(articles_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'query': query,
        'page_obj': page_obj,
        'total_results': articles_list.count(),
    }
    return render(request, 'news/search.html', context)


def about_view(request):
    site_settings = SiteSetting.get_settings()
    return render(request, 'pages/about.html', {'site_settings': site_settings})


def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()

        if name and email and subject and message:
            ContactMessage.objects.create(
                name=name,
                email=email,
                subject=subject,
                message=message
            )
            messages.success(request, "Thank you! Your message has been sent successfully. Our editorial team will get back to you soon.")
            return redirect('core:contact')
        else:
            messages.error(request, "Please fill in all required fields.")

    return render(request, 'pages/contact.html')


def subscribe_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if email:
            sub, created = Subscriber.objects.get_or_create(email=email)
            if created:
                messages.success(request, "Thank you for subscribing to Nepal News Daily newsletter!")
            else:
                messages.info(request, "You are already subscribed to our newsletter.")
        else:
            messages.error(request, "Please enter a valid email address.")
    
    referrer = request.META.get('HTTP_REFERER', '/')
    return redirect(referrer)


def custom_403_view(request, exception=None):
    return render(request, '403.html', {
        'message': 'Access denied. Administrative or staff privileges are required.'
    }, status=403)
