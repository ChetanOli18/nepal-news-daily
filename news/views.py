from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.utils import timezone
from news.models import Article, ArticleDailyView, Category, Tag
from accounts.models import AuthorProfile
from user_comments.models import Comment

def get_object_or_none(model, **kwargs):
    return model.objects.filter(**kwargs).first()


def article_list_view(request):
    articles_list = Article.objects.filter(status='published', is_deleted=False).order_by('-published_at')
    paginator = Paginator(articles_list, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'title': 'Latest News',
    }
    return render(request, 'news/list.html', context)


def article_detail_view(request, slug):
    if request.user.is_staff:
        article = get_object_or_none(Article, slug=slug, is_deleted=False)
    else:
        article = get_object_or_none(Article, slug=slug, status='published', is_deleted=False)

    if not article:
        return render(request, '404.html', status=404)

    # Increment view count
    Article.objects.filter(id=article.id).update(views_count=F('views_count') + 1)
    if article.status == 'published' and not request.user.is_staff:
        daily_view, _ = ArticleDailyView.objects.get_or_create(
            article=article,
            view_date=timezone.localdate(),
        )
        ArticleDailyView.objects.filter(pk=daily_view.pk).update(views=F('views') + 1)
    article.refresh_from_db()

    # Related news
    related_articles = Article.objects.filter(
        category=article.category, status='published', is_deleted=False
    ).exclude(id=article.id).order_by('-published_at')[:4]

    # Latest news sidebar
    latest_articles = Article.objects.filter(
        status='published', is_deleted=False
    ).exclude(id=article.id).order_by('-published_at')[:5]

    # Approved comments
    comments = article.comments.filter(status='approved').order_by('-created_at')

    # Comment submission
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        comment_text = request.POST.get('comment', '').strip()

        if name and email and comment_text:
            Comment.objects.create(
                article=article,
                name=name,
                email=email,
                comment=comment_text,
                status='pending'
            )
            messages.success(request, "Your comment has been submitted for moderation. It will be visible once approved.")
            return redirect('news:detail', slug=article.slug)
        else:
            messages.error(request, "Please fill in all comment fields.")

    context = {
        'article': article,
        'related_articles': related_articles,
        'latest_articles': latest_articles,
        'comments': comments,
        'comments_count': comments.count(),
    }
    return render(request, 'news/detail.html', context)


def category_detail_view(request, slug):
    category = get_object_or_none(Category, slug=slug, is_active=True)
    if not category:
        return render(request, '404.html', status=404)

    articles_list = Article.objects.filter(category=category, status='published', is_deleted=False).order_by('-published_at')
    paginator = Paginator(articles_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'category': category,
        'page_obj': page_obj,
    }
    return render(request, 'news/category.html', context)


def tag_detail_view(request, slug):
    tag = get_object_or_none(Tag, slug=slug)
    if not tag:
        return render(request, '404.html', status=404)

    articles_list = Article.objects.filter(tags=tag, status='published', is_deleted=False).order_by('-published_at')
    paginator = Paginator(articles_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'tag': tag,
        'page_obj': page_obj,
    }
    return render(request, 'news/tag.html', context)


def author_list_view(request):
    authors = AuthorProfile.objects.filter(is_active=True)
    return render(request, 'pages/authors.html', {'authors': authors})


def author_detail_view(request, slug):
    author = get_object_or_none(AuthorProfile, slug=slug, is_active=True)
    if not author:
        return render(request, '404.html', status=404)

    articles_list = Article.objects.filter(author=author.user, status='published', is_deleted=False).order_by('-published_at')
    paginator = Paginator(articles_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'author': author,
        'page_obj': page_obj,
    }
    return render(request, 'pages/author_detail.html', context)
