import logging
import re
from datetime import datetime, timedelta
from smtplib import SMTPException
from PIL import Image, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.forms import PasswordResetForm
from django.db import DatabaseError
from django.db.models import Sum, Q
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest
from django.contrib.auth.models import User
from django.conf import settings
from django.db import connection
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.core.validators import URLValidator
from cms_dashboard.decorators import staff_dashboard_required, editor_or_above_required, super_admin_required, _get_user_role
from cms_dashboard.models import DashboardAuditLog
from cms_dashboard.roles import (
    get_user_role,
    can_user_publish,
    can_user_review,
    can_user_edit_article,
    can_user_delete_article,
    can_user_restore_article,
    can_user_hard_delete_article,
    sync_user_role_and_permissions,
    ROLE_SUPER_ADMIN,
    ROLE_EDITOR,
    ROLE_AUTHOR,
)
from django.contrib import messages
from news.models import Article, ArticleDailyView, ArticleRevision, Category, Tag, ArticleImage
from accounts.models import AuthorProfile
from media_gallery.models import PhotoGallery, GalleryImage, Video, MediaLibraryItem
from user_comments.models import Comment
from contact_us.models import ContactMessage, Subscriber
from core.models import SiteSetting, BreakingNews

logger = logging.getLogger('cms_dashboard')


def record_dashboard_audit(actor, action, summary, obj=None):
    DashboardAuditLog.objects.create(
        actor=actor,
        actor_username=actor.get_username() if actor else 'system',
        action=action,
        object_type=obj.__class__.__name__ if obj else '',
        object_id=str(obj.pk) if obj else '',
        summary=summary[:255],
    )


def parse_scheduled_publish_at(value):
    if not value:
        return None, None
    try:
        scheduled_at = datetime.fromisoformat(value)
    except ValueError:
        return None, 'Enter a valid scheduled date and time.'
    if timezone.is_naive(scheduled_at):
        scheduled_at = timezone.make_aware(scheduled_at, timezone.get_current_timezone())
    if scheduled_at <= timezone.now():
        return None, 'Scheduled publication must be set to a future date and time.'
    return scheduled_at, None


def validate_image_upload(upload, allowed_formats, max_size=5 * 1024 * 1024):
    if upload.size > max_size:
        raise ValidationError('Images must be 5 MB or smaller.')
    try:
        image = Image.open(upload)
        image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValidationError('Upload a valid image file.') from exc
    finally:
        upload.seek(0)
    if image.format not in allowed_formats:
        raise ValidationError(f'Use one of these image formats: {", ".join(allowed_formats)}.')


def get_object_or_none(model, **kwargs):
    return model.objects.filter(**kwargs).first()


def get_posted_category(category_id):
    try:
        category_id = int(category_id)
    except (TypeError, ValueError):
        return None
    return Category.objects.filter(pk=category_id).first()


def is_staff_user(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


@staff_dashboard_required
def dashboard_index(request):
    user_role = get_user_role(request.user)
    is_author_only = (user_role == ROLE_AUTHOR)

    # Authors only see their own active articles in the summary
    if is_author_only:
        articles_qs = Article.objects.filter(author=request.user, is_deleted=False)
    else:
        articles_qs = Article.objects.filter(is_deleted=False)

    total_articles = articles_qs.count()
    published_articles = articles_qs.filter(status='published').count()
    draft_articles = articles_qs.filter(status='draft').count()
    scheduled_articles = articles_qs.filter(status='scheduled', is_deleted=False).count()
    pending_review_count = Article.objects.filter(status='pending_review', is_deleted=False).count() if not is_author_only else articles_qs.filter(status='pending_review').count()
    changes_requested_count = articles_qs.filter(status='changes_requested').count()
    approved_count = articles_qs.filter(status='approved').count()
    total_views = articles_qs.aggregate(Sum('views_count'))['views_count__sum'] or 0

    if is_author_only:
        total_categories = 0
        total_authors = 0
        total_comments = 0
        pending_comments = 0
        total_galleries = 0
        total_videos = 0
        total_subscribers = 0
        unread_messages = 0
        trash_count = Article.objects.filter(author=request.user, is_deleted=True).count()
        recent_comments = []
        recent_messages = []
    else:
        total_categories = Category.objects.filter(is_active=True).count()
        total_authors = AuthorProfile.objects.count()
        total_comments = Comment.objects.count()
        pending_comments = Comment.objects.filter(status='pending').count()
        total_galleries = PhotoGallery.objects.count()
        total_videos = Video.objects.count()
        total_subscribers = Subscriber.objects.count()
        unread_messages = ContactMessage.objects.filter(is_read=False).count()
        trash_count = Article.objects.filter(is_deleted=True).count()
        recent_comments = Comment.objects.select_related('article').order_by('-created_at')[:5]
        recent_messages = ContactMessage.objects.order_by('-created_at')[:3]

    recent_articles = articles_qs.select_related('category', 'author').order_by('-created_at')[:5]
    today = timezone.localdate()
    first_chart_day = today - timedelta(days=6)
    daily_view_totals = {
        row['view_date']: row['total_views']
        for row in ArticleDailyView.objects.filter(
            article__in=articles_qs,
            view_date__gte=first_chart_day,
            view_date__lte=today,
        ).values('view_date').annotate(total_views=Sum('views'))
    }
    view_chart = [
        {'label': (first_chart_day + timedelta(days=index)).strftime('%b %d'),
         'views': daily_view_totals.get(first_chart_day + timedelta(days=index), 0)}
        for index in range(7)
    ]
    max_daily_views = max((day['views'] for day in view_chart), default=0)
    for day in view_chart:
        day['bar_height'] = max(5, round(day['views'] * 100 / max_daily_views)) if max_daily_views else 5
    top_articles = articles_qs.filter(status='published').annotate(
        recent_views=Sum(
            'daily_views__views',
            filter=Q(daily_views__view_date__gte=first_chart_day, daily_views__view_date__lte=today),
        )
    ).order_by('-recent_views', '-views_count')[:5]

    context = {
        'total_articles': total_articles,
        'published_articles': published_articles,
        'draft_articles': draft_articles,
        'scheduled_articles': scheduled_articles,
        'pending_review_count': pending_review_count,
        'changes_requested_count': changes_requested_count,
        'approved_count': approved_count,
        'trash_count': trash_count,
        'total_categories': total_categories,
        'total_authors': total_authors,
        'total_comments': total_comments,
        'pending_comments': pending_comments,
        'total_views': total_views,
        'total_galleries': total_galleries,
        'total_videos': total_videos,
        'total_subscribers': total_subscribers,
        'unread_messages': unread_messages,
        'recent_articles': recent_articles,
        'recent_comments': recent_comments,
        'recent_messages': recent_messages,
        'user_role': user_role,
        'is_author_only': is_author_only,
        'can_publish': can_user_publish(request.user),
        'view_chart': view_chart,
        'views_last_7_days': sum(day['views'] for day in view_chart),
        'top_articles': top_articles,
    }
    return render(request, 'dashboard/index.html', context)


# ---------------- NEWS MANAGEMENT ----------------

@staff_dashboard_required
def news_list(request):
    user_role = get_user_role(request.user)
    is_author_only = (user_role == ROLE_AUTHOR)

    query = request.GET.get('q', '').strip()
    cat_id = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()

    # Authors only see their own articles
    if is_author_only:
        base_qs = Article.objects.filter(author=request.user)
    else:
        base_qs = Article.objects.all()

    # Pre-calculate counts for quick status filtering tabs
    counts = {
        'all': base_qs.filter(is_deleted=False).count(),
        'published': base_qs.filter(is_deleted=False, status='published').count(),
        'draft': base_qs.filter(is_deleted=False, status='draft').count(),
        'pending_review': base_qs.filter(is_deleted=False, status='pending_review').count(),
        'changes_requested': base_qs.filter(is_deleted=False, status='changes_requested').count(),
        'approved': base_qs.filter(is_deleted=False, status='approved').count(),
        'scheduled': base_qs.filter(is_deleted=False, status='scheduled').count(),
        'archived': base_qs.filter(is_deleted=False, status='archived').count(),
        'trash': base_qs.filter(is_deleted=True).count(),
    }

    if status_filter == 'trash':
        articles = base_qs.filter(is_deleted=True).select_related('category', 'author', 'deleted_by').order_by('-deleted_at')
    else:
        articles = base_qs.filter(is_deleted=False).select_related('category', 'author').order_by('-created_at')
        if status_filter:
            articles = articles.filter(status=status_filter)

    if query:
        articles = articles.filter(Q(title__icontains=query) | Q(short_description__icontains=query))
    if cat_id:
        articles = articles.filter(category_id=cat_id)

    categories = Category.objects.all()
    paginator = Paginator(articles, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'categories': categories,
        'query': query,
        'cat_id': cat_id,
        'status_filter': status_filter,
        'user_role': user_role,
        'is_author_only': is_author_only,
        'counts': counts,
        'can_publish': can_user_publish(request.user),
        'can_review': can_user_review(request.user),
    }
    return render(request, 'dashboard/news/list.html', context)


@staff_dashboard_required
def news_add(request):
    user_role = get_user_role(request.user)
    is_author_only = (user_role == ROLE_AUTHOR)
    user_can_publish = can_user_publish(request.user)
    can_schedule = user_role in (ROLE_SUPER_ADMIN, ROLE_EDITOR)
    categories = Category.objects.filter(is_active=True)
    tags_list = Tag.objects.all()

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        short_description = request.POST.get('short_description', '').strip()
        content = request.POST.get('content', '').strip()
        category_id = request.POST.get('category')
        requested_status = request.POST.get('status', 'draft').strip()
        scheduled_at, schedule_error = parse_scheduled_publish_at(
            request.POST.get('scheduled_publish_at', '').strip()
        )
        is_featured = 'is_featured' in request.POST
        is_breaking = 'is_breaking' in request.POST
        seo_title = request.POST.get('seo_title', '').strip()
        seo_description = request.POST.get('seo_description', '').strip()
        selected_tags = request.POST.getlist('tags')

        valid_statuses = {value for value, _ in Article.STATUS_CHOICES}
        if requested_status not in valid_statuses:
            return HttpResponseBadRequest('Invalid article status.')
        if requested_status == 'scheduled':
            if not can_schedule:
                return render(request, '403.html', {
                    'message': 'Only Editors and Super Admins can schedule articles.'
                }, status=403)
            if schedule_error:
                messages.error(request, schedule_error)
                return render(request, 'dashboard/news/form.html', {
                    'categories': categories,
                    'tags_list': tags_list,
                    'user_role': user_role,
                    'is_author_only': is_author_only,
                    'can_publish': user_can_publish,
                    'can_review': can_user_review(request.user),
                    'can_schedule': can_schedule,
                })
            if scheduled_at is None:
                messages.error(request, 'Choose a future date and time to schedule this article.')
                return render(request, 'dashboard/news/form.html', {
                    'categories': categories,
                    'tags_list': tags_list,
                    'user_role': user_role,
                    'is_author_only': is_author_only,
                    'can_publish': user_can_publish,
                    'can_review': can_user_review(request.user),
                    'can_schedule': can_schedule,
                })

        # SECURITY: If user lacks direct publish permission, forbid unauthorized statuses
        if not user_can_publish:
            if requested_status in ('published', 'approved', 'archived', 'scheduled'):
                return render(request, '403.html', {
                    'message': 'Access denied: You do not have permission to publish or archive articles directly. Please save as draft or submit for review.'
                }, status=403)
            if requested_status not in ('draft', 'pending_review'):
                requested_status = 'draft'
            is_featured = False
            is_breaking = False

        category = get_posted_category(category_id)
        if title and category and content:
            article = Article.objects.create(
                title=title,
                short_description=short_description,
                content=content,
                category=category,
                author=request.user,
                created_by=request.user,
                updated_by=request.user,
                status=requested_status,
                scheduled_publish_at=scheduled_at if requested_status == 'scheduled' else None,
                is_featured=is_featured,
                is_breaking=is_breaking,
                seo_title=seo_title or title,
                seo_description=seo_description or short_description[:160]
            )

            if 'featured_image' in request.FILES:
                article.featured_image = request.FILES['featured_image']
                article.save()

            if selected_tags:
                article.tags.set(selected_tags)

            logger.info(
                "[CMS] Article CREATED: '%s' (id=%s) status='%s' by user='%s' (role=%s)",
                title, article.id, requested_status, request.user.username, user_role
            )
            record_dashboard_audit(
                request.user,
                'article_created',
                f"Created article '{title}' with status {requested_status}.",
                article,
            )
            if requested_status == 'pending_review':
                messages.success(request, f"Article '{title}' submitted for Editor review.")
            elif requested_status == 'scheduled':
                messages.success(request, f"Article '{title}' scheduled for {timezone.localtime(scheduled_at):%b %d, %Y %H:%M}.")
            elif requested_status == 'published':
                messages.success(request, f"Article '{title}' published successfully!")
            else:
                messages.success(request, f"Article '{title}' saved successfully as draft!")
            return redirect('dashboard:news_list')
        else:
            messages.error(request, "Title, Category, and Content are required.")

    context = {
        'categories': categories,
        'tags_list': tags_list,
        'user_role': user_role,
        'is_author_only': is_author_only,
        'can_publish': user_can_publish,
        'can_review': can_user_review(request.user),
        'can_schedule': can_schedule,
    }
    return render(request, 'dashboard/news/form.html', context)


@staff_dashboard_required
def news_edit(request, article_id):
    user_role = get_user_role(request.user)
    is_author_only = (user_role == ROLE_AUTHOR)
    user_can_publish = can_user_publish(request.user)
    user_can_review = can_user_review(request.user)
    can_schedule = user_role in (ROLE_SUPER_ADMIN, ROLE_EDITOR)

    # Fetch article
    article = get_object_or_none(Article, id=article_id)
    if not article:
        return render(request, '404.html', status=404)

    # PREVENT IDOR: Authors can ONLY view and edit their own articles
    if is_author_only and article.author_id != request.user.id:
        return render(request, '403.html', {
            'message': 'Access denied: You can only edit your own articles.'
        }, status=403)

    if article.is_deleted:
        messages.warning(request, f"Article '{article.title}' is currently in Trash. Please restore it to edit.")
        return redirect('dashboard:news_list')

    categories = Category.objects.filter(is_active=True)
    tags_list = Tag.objects.all()

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        short_description = request.POST.get('short_description', '').strip()
        content = request.POST.get('content', '').strip()
        category_id = request.POST.get('category')
        requested_status = request.POST.get('status', article.status).strip()
        schedule_text = request.POST.get('scheduled_publish_at', '').strip()
        scheduled_at, schedule_error = parse_scheduled_publish_at(schedule_text)
        review_action = request.POST.get('review_action', '').strip()
        review_feedback = request.POST.get('review_feedback', '').strip()
        is_featured = 'is_featured' in request.POST
        is_breaking = 'is_breaking' in request.POST
        seo_title = request.POST.get('seo_title', '').strip()
        seo_description = request.POST.get('seo_description', '').strip()
        selected_tags = request.POST.getlist('tags')

        # Handle quick review action buttons for Editors/Admins
        if user_can_review and review_action:
            if review_action == 'approve':
                requested_status = 'approved'
            elif review_action == 'request_changes':
                requested_status = 'changes_requested'
            elif review_action == 'publish':
                requested_status = 'published'
            elif review_action == 'unpublish':
                requested_status = 'draft'
            elif review_action == 'archive':
                requested_status = 'archived'

        valid_statuses = {value for value, _ in Article.STATUS_CHOICES}
        if requested_status not in valid_statuses:
            return HttpResponseBadRequest('Invalid article status.')
        if requested_status == 'scheduled':
            if not can_schedule:
                return render(request, '403.html', {
                    'message': 'Only Editors and Super Admins can schedule articles.'
                }, status=403)
            if schedule_error or scheduled_at is None:
                messages.error(
                    request,
                    schedule_error or 'Choose a future date and time to schedule this article.',
                )
                return render(request, 'dashboard/news/form.html', {
                    'article': article,
                    'categories': categories,
                    'tags_list': tags_list,
                    'article_tag_ids': list(article.tags.values_list('id', flat=True)),
                    'user_role': user_role,
                    'is_author_only': is_author_only,
                    'can_publish': user_can_publish,
                    'can_review': user_can_review,
                    'can_schedule': can_schedule,
                })

        # SECURITY: Authors without publish permission cannot set published/approved/archived
        if is_author_only and not user_can_publish:
            if requested_status in ('published', 'approved', 'archived', 'scheduled'):
                return render(request, '403.html', {
                    'message': 'Access denied: Authors cannot publish, approve, or archive articles directly.'
                }, status=403)
            # Allowed for author: draft, pending_review, or keeping changes_requested while in progress
            if requested_status not in ('draft', 'pending_review', 'changes_requested'):
                requested_status = 'draft'
            is_featured = article.is_featured
            is_breaking = article.is_breaking

        old_status = article.status
        old_scheduled_at = article.scheduled_publish_at

        category = get_posted_category(category_id)
        if title and category and content:
            previous_snapshot = {
                'title': article.title,
                'short_description': article.short_description,
                'content': article.content,
                'category_id': article.category_id,
                'seo_title': article.seo_title,
                'seo_description': article.seo_description,
            }
            updated_snapshot = {
                'title': title,
                'short_description': short_description,
                'content': content,
                'category_id': category.id,
                'seo_title': seo_title,
                'seo_description': seo_description,
            }
            if previous_snapshot != updated_snapshot:
                ArticleRevision.objects.create(
                    article=article,
                    created_by=request.user,
                    snapshot=previous_snapshot,
                )
            article.title = title
            article.short_description = short_description
            article.content = content
            article.category = category
            article.status = requested_status
            article.scheduled_publish_at = scheduled_at if requested_status == 'scheduled' else None
            article.is_featured = is_featured
            article.is_breaking = is_breaking
            article.seo_title = seo_title
            article.seo_description = seo_description
            article.updated_by = request.user

            # If editor or admin reviewed or gave feedback
            if user_can_review:
                if review_feedback:
                    article.review_feedback = review_feedback
                if requested_status in ('changes_requested', 'approved', 'published') or review_action:
                    article.reviewed_by = request.user
                    article.reviewed_at = timezone.now()

            # If article is being published for the first time or republished
            if requested_status == 'published' and old_status != 'published':
                article.published_at = timezone.now()

            if 'featured_image' in request.FILES:
                article.featured_image = request.FILES['featured_image']

            article.save()

            if selected_tags:
                article.tags.set(selected_tags)
            else:
                article.tags.clear()

            # Status transition logging and user notification
            if requested_status != old_status:
                logger.info(
                    "[CMS] Article STATUS CHANGE: '%s' (id=%s) '%s'→'%s' by user='%s' (role=%s)",
                    title, article.id, old_status, requested_status, request.user.username, user_role
                )
            if (
                previous_snapshot != updated_snapshot
                or requested_status != old_status
                or article.scheduled_publish_at != old_scheduled_at
            ):
                record_dashboard_audit(
                    request.user,
                    'article_updated',
                    f"Updated article '{title}' ({old_status} to {requested_status}).",
                    article,
                )

            if requested_status == 'pending_review' and old_status != 'pending_review':
                messages.success(request, f"Article '{title}' submitted for Editor review.")
            elif requested_status == 'scheduled':
                messages.success(request, f"Article '{title}' scheduled for {timezone.localtime(scheduled_at):%b %d, %Y %H:%M}.")
            elif requested_status == 'changes_requested':
                messages.warning(request, f"Revision requested for '{title}'. Feedback has been recorded for the author.")
            elif requested_status == 'approved':
                messages.success(request, f"Article '{title}' has been approved.")
            elif requested_status == 'published' and old_status != 'published':
                messages.success(request, f"Article '{title}' published successfully.")
            else:
                messages.success(request, f"Article '{title}' updated successfully.")
            return redirect('dashboard:news_list')
        else:
            messages.error(request, "Please fill in all required fields.")

    context = {
        'article': article,
        'categories': categories,
        'tags_list': tags_list,
        'article_tag_ids': list(article.tags.values_list('id', flat=True)),
        'user_role': user_role,
        'is_author_only': is_author_only,
        'can_publish': user_can_publish,
        'can_review': user_can_review,
        'can_schedule': can_schedule,
        'revisions': article.revisions.select_related('created_by')[:10],
    }
    return render(request, 'dashboard/news/form.html', context)


@staff_dashboard_required
def news_delete(request, article_id):
    if request.method != 'POST':
        return redirect('dashboard:news_list')

    article = get_object_or_none(Article, id=article_id)
    if not article:
        return render(request, '404.html', status=404)

    user_role = get_user_role(request.user)

    # Permission check:
    # 1. Author cannot delete other authors' articles (IDOR protection)
    # 2. Author cannot delete published articles
    # 3. Editors and Super Admins can soft-delete any article
    if not can_user_delete_article(request.user, article):
        if user_role == ROLE_AUTHOR and article.author_id != request.user.id:
            return render(request, '403.html', {
                'message': 'Access denied: You cannot delete articles written by other authors.'
            }, status=403)
        if user_role == ROLE_AUTHOR and article.status == 'published':
            return render(request, '403.html', {
                'message': 'Access denied: Authors cannot delete published articles.'
            }, status=403)
        return render(request, '403.html', {
            'message': 'Access denied: You do not have permission to delete this article.'
        }, status=403)

    title = article.title
    article.soft_delete(user=request.user)
    record_dashboard_audit(request.user, 'article_trashed', f"Moved article '{title}' to trash.", article)
    logger.info(
        "[CMS] Article SOFT-DELETED: '%s' (id=%s) by user='%s' (role=%s)",
        title, article_id, request.user.username, user_role
    )
    messages.success(request, f"Article '{title}' has been moved to Trash.")
    return redirect('dashboard:news_list')


@staff_dashboard_required
def news_restore(request, article_id):
    if request.method != 'POST':
        return redirect('dashboard:news_list')

    article = get_object_or_none(Article, id=article_id)
    if not article:
        return render(request, '404.html', status=404)

    user_role = get_user_role(request.user)
    if not can_user_restore_article(request.user, article):
        return render(request, '403.html', {
            'message': 'Access denied: You do not have permission to restore this article from Trash.'
        }, status=403)

    article.restore(user=request.user)
    record_dashboard_audit(request.user, 'article_restored', f"Restored article '{article.title}' from trash.", article)
    logger.info(
        "[CMS] Article RESTORED: '%s' (id=%s) by user='%s' (role=%s)",
        article.title, article_id, request.user.username, user_role
    )
    messages.success(request, f"Article '{article.title}' has been restored from Trash.")
    return redirect('dashboard:news_list')


@super_admin_required
def news_hard_delete(request, article_id):
    if request.method != 'POST':
        return redirect('dashboard:news_list')

    article = get_object_or_none(Article, id=article_id)
    if not article:
        return render(request, '404.html', status=404)

    title = article.title
    record_dashboard_audit(request.user, 'article_purged', f"Permanently deleted article '{title}'.", article)
    article.delete()
    logger.info(
        "[CMS] Article PERMANENTLY DELETED: '%s' (id=%s) by superadmin='%s'",
        title, article_id, request.user.username
    )
    messages.success(request, f"Article '{title}' has been permanently deleted from the database.")
    return redirect(f"{reverse('dashboard:news_list')}?status=trash")


# ---------------- CATEGORIES ----------------

@editor_or_above_required
def category_list(request):
    categories = Category.objects.all().order_by('order', 'name')
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        order = request.POST.get('order', 0)
        is_active = 'is_active' in request.POST

        if name:
            cat = Category.objects.create(
                name=name, description=description, order=order, is_active=is_active
            )
            if 'icon_or_image' in request.FILES:
                cat.icon_or_image = request.FILES['icon_or_image']
                cat.save()
            messages.success(request, f"Category '{name}' created successfully.")
            return redirect('dashboard:category_list')
        else:
            messages.error(request, "Category name is required.")

    return render(request, 'dashboard/categories/list.html', {'categories': categories})


@editor_or_above_required
def category_delete(request, cat_id):
    category = get_object_or_none(Category, id=cat_id)
    if category and request.method == 'POST':
        name = category.name
        category.delete()
        messages.success(request, f"Category '{name}' deleted.")
    return redirect('dashboard:category_list')


# ---------------- TAGS ----------------

@editor_or_above_required
def tag_list(request):
    tags = Tag.objects.all()
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            Tag.objects.get_or_create(name=name)
            messages.success(request, f"Tag #{name} added.")
            return redirect('dashboard:tag_list')
    return render(request, 'dashboard/tags/list.html', {'tags': tags})


@editor_or_above_required
def tag_delete(request, tag_id):
    tag = get_object_or_none(Tag, id=tag_id)
    if tag and request.method == 'POST':
        tag.delete()
        messages.success(request, "Tag deleted.")
    return redirect('dashboard:tag_list')


# ---------------- AUTHORS & USERS MANAGEMENT ----------------

@super_admin_required
def author_list(request):
    authors = AuthorProfile.objects.select_related('user').all().order_by('-created_at')
    return render(request, 'dashboard/authors/list.html', {
        'authors': authors,
        'is_super_admin': True
    })


@super_admin_required
def author_add(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        role = request.POST.get('role', 'author').strip()
        bio = request.POST.get('bio', '').strip()
        facebook_url = request.POST.get('facebook_url', '').strip()
        twitter_url = request.POST.get('twitter_url', '').strip()

        if not (username and password and name and email):
            messages.error(request, "Username, password, full name, and email are required.")
            return render(request, 'dashboard/authors/form.html', {
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST
            })

        if User.objects.filter(username=username).exists():
            messages.error(request, f"Username '{username}' is already taken.")
            return render(request, 'dashboard/authors/form.html', {
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST
            })

        if role not in dict(AuthorProfile.ROLE_CHOICES):
            messages.error(request, "Choose a valid editorial role.")
            return render(request, 'dashboard/authors/form.html', {
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST
            })

        candidate_user = User(username=username, email=email, first_name=name)
        try:
            validate_password(password, user=candidate_user)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return render(request, 'dashboard/authors/form.html', {
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST
            })

        can_publish = ('can_publish' in request.POST) or (role in ('super_admin', 'editor'))

        # Set permissions
        is_superuser = (role == 'super_admin')
        is_staff = True

        user = User.objects.create_user(
            username=username,
            password=password,
            email=email,
            first_name=name
        )
        user.is_staff = is_staff
        user.is_superuser = is_superuser
        user.save()

        # Create author profile
        profile, _ = AuthorProfile.objects.get_or_create(
            user=user,
            defaults={
                'name': name,
                'email': email,
                'role': role,
                'can_publish': can_publish,
                'bio': bio,
                'facebook_url': facebook_url,
                'twitter_url': twitter_url,
                'is_active': True
            }
        )
        profile.name = name
        profile.email = email
        profile.role = role
        profile.can_publish = can_publish
        profile.bio = bio
        profile.facebook_url = facebook_url
        profile.twitter_url = twitter_url
        if 'profile_photo' in request.FILES:
            profile.profile_photo = request.FILES['profile_photo']
        profile.save()

        sync_user_role_and_permissions(user)
        record_dashboard_audit(
            request.user,
            'user_created',
            f"Created editorial account '{username}' with role {role}.",
            user,
        )

        logger.info(
            "[CMS] User CREATED: username='%s' role='%s' by admin='%s'",
            username, role, request.user.username
        )
        messages.success(request, f"New editorial user '{name}' ({profile.get_role_display()}) created successfully.")
        return redirect('dashboard:author_list')

    return render(request, 'dashboard/authors/form.html', {
        'role_choices': AuthorProfile.ROLE_CHOICES
    })


@super_admin_required
def author_edit(request, author_id):
    author = get_object_or_none(AuthorProfile, id=author_id)
    if not author:
        return render(request, '404.html', status=404)

    if request.method == 'POST':
        username = request.POST.get('username', author.user.username).strip()
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        role = request.POST.get('role', author.role).strip()
        bio = request.POST.get('bio', '').strip()
        facebook_url = request.POST.get('facebook_url', '').strip()
        twitter_url = request.POST.get('twitter_url', '').strip()
        new_password = request.POST.get('new_password', '')
        can_publish = ('can_publish' in request.POST) or (role in ('super_admin', 'editor'))

        try:
            User._meta.get_field('username').clean(username, author.user)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return render(request, 'dashboard/authors/form.html', {
                'author': author,
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST,
            })

        if User.objects.filter(username__iexact=username).exclude(pk=author.user.pk).exists():
            messages.error(request, f"Username '{username}' is already taken.")
            return render(request, 'dashboard/authors/form.html', {
                'author': author,
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST,
            })

        if not name:
            messages.error(request, "Full Name is required.")
            return render(request, 'dashboard/authors/form.html', {
                'author': author,
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST,
            })
        if role not in dict(AuthorProfile.ROLE_CHOICES):
            messages.error(request, "Choose a valid editorial role.")
            return render(request, 'dashboard/authors/form.html', {
                'author': author,
                'role_choices': AuthorProfile.ROLE_CHOICES,
                'form_data': request.POST,
            })

        # Self-demotion check
        if author.user == request.user and role != 'super_admin':
            messages.error(request, "You cannot remove your own Super Admin role.")
            role = 'super_admin'

        user = author.user
        user.username = username
        user.first_name = name
        user.email = email

        if role == 'super_admin':
            user.is_superuser = True
            user.is_staff = True
        else:
            user.is_superuser = False
            user.is_staff = True

        if new_password:
            try:
                validate_password(new_password, user=user)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
                return render(request, 'dashboard/authors/form.html', {
                    'author': author,
                    'role_choices': AuthorProfile.ROLE_CHOICES,
                    'form_data': request.POST,
                })
            user.set_password(new_password)
            messages.info(request, "User password was updated successfully.")

        user.save()

        author.name = name
        author.email = email
        author.role = role
        author.can_publish = can_publish
        author.bio = bio
        author.facebook_url = facebook_url
        author.twitter_url = twitter_url
        if 'profile_photo' in request.FILES:
            author.profile_photo = request.FILES['profile_photo']
        author.save()

        sync_user_role_and_permissions(user)
        record_dashboard_audit(
            request.user,
            'user_updated',
            f"Updated editorial account '{user.username}' and its role.",
            user,
        )

        logger.info(
            "[CMS] User UPDATED: username='%s' role='%s' by admin='%s'",
            user.username, role, request.user.username
        )
        messages.success(request, f"User profile for '{name}' updated successfully.")
        return redirect('dashboard:author_list')

    return render(request, 'dashboard/authors/form.html', {
        'author': author,
        'role_choices': AuthorProfile.ROLE_CHOICES
    })


@super_admin_required
def author_toggle_active(request, author_id):
    author = get_object_or_none(AuthorProfile, id=author_id)
    if not author:
        return render(request, '404.html', status=404)

    if request.method == 'POST':
        if author.user == request.user:
            messages.error(request, "You cannot deactivate your own account.")
            return redirect('dashboard:author_list')

        new_status = not author.user.is_active
        author.user.is_active = new_status
        author.user.save()

        author.is_active = new_status
        author.save()
        record_dashboard_audit(
            request.user,
            'user_status_changed',
            f"{'Activated' if new_status else 'Deactivated'} editorial account '{author.user.username}'.",
            author.user,
        )

        status_text = "activated" if new_status else "deactivated"
        messages.success(request, f"User account '{author.name}' has been {status_text}.")

    return redirect('dashboard:author_list')


@super_admin_required
def author_delete(request, author_id):
    author = get_object_or_none(AuthorProfile, id=author_id)
    if not author:
        return render(request, '404.html', status=404)

    if request.method == 'POST':
        if author.user == request.user:
            messages.error(request, "You cannot delete your own account.")
            return redirect('dashboard:author_list')

        user_name = author.name
        record_dashboard_audit(
            request.user,
            'user_deleted',
            f"Deleted editorial account '{author.user.username}'.",
            author.user,
        )
        author.user.delete()
        messages.success(request, f"User account '{user_name}' deleted successfully.")

    return redirect('dashboard:author_list')


@super_admin_required
def author_send_password_reset(request, author_id):
    author = get_object_or_none(AuthorProfile, id=author_id)
    if not author:
        return render(request, '404.html', status=404)
    if request.method != 'POST':
        return redirect('dashboard:author_list')
    if not author.user.is_active:
        messages.error(request, "Activate this account before sending a password reset link.")
        return redirect('dashboard:author_list')
    if not author.user.email:
        messages.error(request, f"Add an email address to '{author.user.username}' before sending a reset link.")
        return redirect('dashboard:author_list')

    form = PasswordResetForm({'email': author.user.email})
    if not form.is_valid():
        messages.error(request, "The account email address is invalid.")
        return redirect('dashboard:author_list')
    try:
        form.save(
            request=request,
            use_https=request.is_secure(),
            email_template_name='accounts/password_reset_email.html',
            subject_template_name='accounts/password_reset_subject.txt',
        )
    except (SMTPException, OSError) as exc:
        logger.error("Password reset email failed for editorial user %s: %s", author.user.username, exc)
        messages.error(request, "Email delivery failed. Check the email configuration and try again.")
        return redirect('dashboard:author_list')
    record_dashboard_audit(
        request.user,
        'password_reset_sent',
        f"Sent a password reset link to editorial account '{author.user.username}'.",
        author.user,
    )
    messages.success(request, f"Password reset instructions sent to {author.user.email}.")
    return redirect('dashboard:author_list')


@super_admin_required
def audit_log_list(request):
    query = request.GET.get('q', '').strip()
    logs = DashboardAuditLog.objects.select_related('actor')
    if query:
        logs = logs.filter(
            Q(actor_username__icontains=query)
            | Q(action__icontains=query)
            | Q(summary__icontains=query)
        )
    page_obj = Paginator(logs, 30).get_page(request.GET.get('page'))
    return render(request, 'dashboard/audit_log/list.html', {
        'page_obj': page_obj,
        'query': query,
    })


@super_admin_required
def system_health(request):
    database_available = True
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except DatabaseError:
        logger.exception('Dashboard health check could not connect to the database.')
        database_available = False

    return render(request, 'dashboard/system_health.html', {
        'database_available': database_available,
        'debug_enabled': settings.DEBUG,
        'email_backend': settings.EMAIL_BACKEND,
        'email_host_configured': bool(settings.EMAIL_HOST),
        'allowed_hosts': settings.ALLOWED_HOSTS,
    })


# ---------------- MEDIA GALLERY ----------------

@editor_or_above_required
def media_library(request):
    if request.method == 'POST' and 'file' in request.FILES:
        title = request.POST.get('title', '').strip() or request.FILES['file'].name
        MediaLibraryItem.objects.create(title=title, file=request.FILES['file'])
        messages.success(request, "Media uploaded successfully.")
        return redirect('dashboard:media_library')

    media_items = MediaLibraryItem.objects.all()
    return render(request, 'dashboard/media/library.html', {'media_items': media_items})


@editor_or_above_required
def media_delete(request, item_id):
    item = get_object_or_none(MediaLibraryItem, id=item_id)
    if item and request.method == 'POST':
        item.delete()
        messages.success(request, "Media item deleted.")
    return redirect('dashboard:media_library')


# ---------------- PHOTO GALLERIES ----------------

@editor_or_above_required
def gallery_list(request):
    galleries = PhotoGallery.objects.all()
    return render(request, 'dashboard/gallery/list.html', {'galleries': galleries})


@editor_or_above_required
def gallery_add(request):
    categories = Category.objects.all()
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        category_id = request.POST.get('category')
        status = request.POST.get('status', 'published')

        if title and 'cover_image' in request.FILES:
            category = Category.objects.filter(id=category_id).first() if category_id else None
            gal = PhotoGallery.objects.create(
                title=title,
                description=description,
                cover_image=request.FILES['cover_image'],
                category=category,
                status=status
            )
            # Upload additional gallery photos
            gallery_files = request.FILES.getlist('gallery_images')
            for img_file in gallery_files:
                GalleryImage.objects.create(gallery=gal, image=img_file)

            messages.success(request, f"Gallery '{title}' created successfully with {len(gallery_files)} photos.")
            return redirect('dashboard:gallery_list')
        else:
            messages.error(request, "Title and Cover Image are required.")

    return render(request, 'dashboard/gallery/form.html', {'categories': categories})


@editor_or_above_required
def gallery_edit(request, gallery_id):
    gal = get_object_or_none(PhotoGallery, id=gallery_id)
    if not gal:
        return render(request, '404.html', status=404)

    categories = Category.objects.all()
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        category_id = request.POST.get('category')
        status = request.POST.get('status', 'published')

        if title:
            gal.title = title
            gal.description = description
            gal.category = Category.objects.filter(id=category_id).first() if category_id else None
            gal.status = status

            if 'cover_image' in request.FILES:
                gal.cover_image = request.FILES['cover_image']

            gal.save()

            # Upload additional gallery photos
            new_files = request.FILES.getlist('gallery_images')
            for img_file in new_files:
                GalleryImage.objects.create(gallery=gal, image=img_file)

            messages.success(request, f"Gallery '{title}' updated successfully.")
            return redirect('dashboard:gallery_list')
        else:
            messages.error(request, "Title is required.")

    return render(request, 'dashboard/gallery/form.html', {
        'gallery': gal,
        'categories': categories,
        'images': gal.images.all()
    })


@editor_or_above_required
def gallery_image_delete(request, image_id):
    img = get_object_or_none(GalleryImage, id=image_id)
    gallery_id = img.gallery_id if img else None
    if img and request.method == 'POST':
        img.delete()
        messages.success(request, "Photo removed from gallery.")
    if gallery_id:
        return redirect('dashboard:gallery_edit', gallery_id=gallery_id)
    return redirect('dashboard:gallery_list')


@editor_or_above_required
def gallery_delete(request, gallery_id):
    gal = get_object_or_none(PhotoGallery, id=gallery_id)
    if gal and request.method == 'POST':
        gal.delete()
        messages.success(request, "Gallery deleted.")
    return redirect('dashboard:gallery_list')


# ---------------- VIDEOS ----------------

@editor_or_above_required
def video_list(request):
    videos = Video.objects.all()
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        youtube_url = request.POST.get('youtube_url', '').strip()
        description = request.POST.get('description', '').strip()
        cat_id = request.POST.get('category')

        if title and youtube_url:
            category = Category.objects.filter(id=cat_id).first() if cat_id else None
            Video.objects.create(
                title=title,
                youtube_url=youtube_url,
                description=description,
                category=category,
                is_published=True
            )
            messages.success(request, "Video news created successfully.")
            return redirect('dashboard:video_list')
        else:
            messages.error(request, "Title and YouTube URL are required.")

    categories = Category.objects.all()
    return render(request, 'dashboard/videos/list.html', {'videos': videos, 'categories': categories})


@editor_or_above_required
def video_delete(request, video_id):
    video = get_object_or_none(Video, id=video_id)
    if video and request.method == 'POST':
        video.delete()
        messages.success(request, "Video deleted.")
    return redirect('dashboard:video_list')


# ---------------- COMMENTS MODERATION ----------------

@editor_or_above_required
def comments_list(request):
    status_filter = request.GET.get('status', 'all')
    comments = Comment.objects.select_related('article').all()

    if status_filter != 'all':
        comments = comments.filter(status=status_filter)

    paginator = Paginator(comments, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'dashboard/comments/list.html', {
        'page_obj': page_obj,
        'status_filter': status_filter
    })


@editor_or_above_required
def comment_action(request, comment_id, action):
    comment = get_object_or_none(Comment, id=comment_id)
    if comment and request.method == 'POST':
        if action == 'approve':
            comment.status = 'approved'
            comment.save()
            messages.success(request, "Comment approved.")
        elif action == 'reject':
            comment.status = 'rejected'
            comment.save()
            messages.info(request, "Comment rejected.")
        elif action == 'spam':
            comment.status = 'spam'
            comment.save()
            messages.warning(request, "Comment marked as spam.")
        elif action == 'delete':
            comment.delete()
            messages.success(request, "Comment deleted.")
    return redirect('dashboard:comments_list')


# ---------------- CONTACT MESSAGES ----------------

@editor_or_above_required
def contact_messages_list(request):
    contact_msgs = ContactMessage.objects.all()
    return render(request, 'dashboard/contact_messages/list.html', {'contact_msgs': contact_msgs})


@editor_or_above_required
def message_action(request, msg_id, action):
    msg = get_object_or_none(ContactMessage, id=msg_id)
    if msg and request.method == 'POST':
        if action == 'read':
            msg.is_read = True
            msg.save()
        elif action == 'unread':
            msg.is_read = False
            msg.save()
        elif action == 'delete':
            msg.delete()
            messages.success(request, "Message deleted.")
    return redirect('dashboard:messages_list')


# ---------------- SUBSCRIBERS ----------------

@editor_or_above_required
def subscribers_list(request):
    subscribers = Subscriber.objects.all()
    return render(request, 'dashboard/subscribers/list.html', {'subscribers': subscribers})


# ---------------- BREAKING NEWS TICKER ----------------

@editor_or_above_required
def breaking_list(request):
    tickers = BreakingNews.objects.all()
    articles = Article.objects.filter(status='published')

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        article_id = request.POST.get('article')
        custom_link = request.POST.get('custom_link', '').strip()

        if title:
            article = Article.objects.filter(id=article_id).first() if article_id else None
            BreakingNews.objects.create(title=title, article=article, custom_link=custom_link, is_active=True)
            messages.success(request, "Breaking news item added.")
            return redirect('dashboard:breaking_list')

    return render(request, 'dashboard/breaking/list.html', {'tickers': tickers, 'articles': articles})


@editor_or_above_required
def breaking_toggle(request, ticker_id):
    ticker = get_object_or_none(BreakingNews, id=ticker_id)
    if ticker and request.method == 'POST':
        ticker.is_active = not ticker.is_active
        ticker.save()
        messages.success(request, "Breaking news ticker status updated.")
    return redirect('dashboard:breaking_list')


@editor_or_above_required
def breaking_delete(request, ticker_id):
    ticker = get_object_or_none(BreakingNews, id=ticker_id)
    if ticker and request.method == 'POST':
        ticker.delete()
        messages.success(request, "Breaking news item deleted.")
    return redirect('dashboard:breaking_list')


# ---------------- SITE SETTINGS ----------------

@super_admin_required
def site_settings_edit(request):
    site = SiteSetting.get_settings()
    if request.method == 'POST':
        analytics_id = request.POST.get('google_analytics_id', '').strip().upper()
        verification_token = request.POST.get('google_site_verification', '').strip()
        maps_url = request.POST.get('google_maps_url', site.google_maps_url).strip()
        if analytics_id and not re.fullmatch(r'G-[A-Z0-9]+', analytics_id):
            messages.error(request, "Google Analytics ID must use the format G-XXXXXXXXXX.")
            return render(request, 'dashboard/settings/form.html', {'site': site})
        if len(verification_token) > 255:
            messages.error(request, "The search verification token must be 255 characters or fewer.")
            return render(request, 'dashboard/settings/form.html', {'site': site})
        if maps_url:
            try:
                URLValidator(schemes=('http', 'https'))(maps_url)
            except ValidationError:
                messages.error(request, "Enter a valid HTTP or HTTPS Google Maps link.")
                return render(request, 'dashboard/settings/form.html', {'site': site})

        uploads = {
            'logo': (request.FILES.get('logo'), ('PNG', 'JPEG', 'WEBP')),
            'favicon': (request.FILES.get('favicon'), ('PNG', 'JPEG', 'WEBP', 'ICO')),
            'header_cover': (request.FILES.get('header_cover'), ('PNG', 'JPEG', 'WEBP')),
        }
        try:
            for upload, allowed_formats in uploads.values():
                if upload:
                    validate_image_upload(upload, allowed_formats)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return render(request, 'dashboard/settings/form.html', {'site': site})

        fields = (
            'site_name', 'tagline', 'site_description', 'contact_email',
            'contact_phone', 'contact_address', 'facebook_url', 'twitter_url',
            'instagram_url', 'youtube_url', 'tiktok_url', 'footer_copyright',
            'google_maps_url',
        )
        changed_fields = []
        for field in fields:
            value = request.POST.get(field, getattr(site, field)).strip()
            if value != getattr(site, field):
                changed_fields.append(field)
            setattr(site, field, value)
        for field, value in (
            ('google_analytics_id', analytics_id),
            ('google_site_verification', verification_token),
        ):
            if value != getattr(site, field):
                changed_fields.append(field)
            setattr(site, field, value)

        files_to_delete = []
        fields_to_clear = []
        for field, (upload, _) in uploads.items():
            remove_field = f'remove_{field}' in request.POST
            if upload:
                previous_file = getattr(site, field)
                if previous_file and previous_file.name:
                    files_to_delete.append((previous_file.storage, previous_file.name))
                setattr(site, field, upload)
                changed_fields.append(field)
            elif remove_field and getattr(site, field):
                previous_file = getattr(site, field)
                files_to_delete.append((previous_file.storage, previous_file.name))
                fields_to_clear.append(field)
                changed_fields.append(f'{field} removed')

        try:
            site.full_clean()
        except ValidationError as exc:
            messages.error(request, " ".join(
                error for errors in exc.message_dict.values() for error in errors
            ))
            return render(request, 'dashboard/settings/form.html', {'site': site})

        for field in fields_to_clear:
            setattr(site, field, None)
        site.save()
        for storage, file_name in files_to_delete:
            storage.delete(file_name)
        if changed_fields:
            record_dashboard_audit(
                request.user,
                'site_settings_updated',
                f"Updated site settings: {', '.join(changed_fields)}.",
                site,
            )
        messages.success(request, "Site settings and social media URLs updated successfully.")
        return redirect('dashboard:site_settings')

    return render(request, 'dashboard/settings/form.html', {'site': site})


# ---------------- E-PAPER (ई-कागज) ----------------

@editor_or_above_required
def epaper_list(request):
    from core.models import EPaper
    epapers = EPaper.objects.all().order_by('-edition_date', '-created_at')

    if request.method == 'POST':
        title = request.POST.get('title', 'नेपाल न्युज दैनिक - मुख्य संस्करण').strip()
        edition_date = request.POST.get('edition_date')
        nepali_date = request.POST.get('nepali_date', '').strip()
        total_pages = request.POST.get('total_pages', 8)
        pdf_file = request.FILES.get('pdf_file')
        cover_image = request.FILES.get('cover_image')

        if edition_date:
            try:
                pages_val = int(total_pages) if total_pages else 8
            except ValueError:
                pages_val = 8

            epaper = EPaper.objects.create(
                title=title or "नेपाल न्युज दैनिक - मुख्य संस्करण",
                edition_date=edition_date,
                nepali_date=nepali_date,
                total_pages=pages_val,
                pdf_file=pdf_file,
                cover_image=cover_image,
                is_active=True
            )
            messages.success(request, f"ई-कागज संस्करण '{epaper.title}' सफलतापुर्वक अपलोड भयो।")
            return redirect('dashboard:epaper_list')
        else:
            messages.error(request, "कृपया संस्करण मिति (Edition Date) छनोट गर्नुहोस्।")

    return render(request, 'dashboard/epaper/list.html', {'epapers': epapers})


@editor_or_above_required
def epaper_toggle(request, epaper_id):
    from core.models import EPaper
    epaper = get_object_or_none(EPaper, id=epaper_id)
    if epaper and request.method == 'POST':
        epaper.is_active = not epaper.is_active
        epaper.save()
        messages.success(request, "ई-कागज स्थिति अपडेट भयो।")
    return redirect('dashboard:epaper_list')


@editor_or_above_required
def epaper_delete(request, epaper_id):
    from core.models import EPaper
    epaper = get_object_or_none(EPaper, id=epaper_id)
    if epaper and request.method == 'POST':
        epaper.delete()
        messages.success(request, "ई-कागज संस्करण मेटाइयो।")
    return redirect('dashboard:epaper_list')
