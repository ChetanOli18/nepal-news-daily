from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cms_dashboard.models import DashboardAuditLog
from news.models import Article


class Command(BaseCommand):
    help = 'Publish articles whose scheduled publication time has arrived.'

    def handle(self, *args, **options):
        now = timezone.now()
        due_ids = list(Article.objects.filter(
            status='scheduled',
            is_deleted=False,
            scheduled_publish_at__lte=now,
        ).order_by('scheduled_publish_at', 'pk').values_list('pk', flat=True))

        published_count = 0
        for article_id in due_ids:
            with transaction.atomic():
                updated = Article.objects.filter(
                    pk=article_id, status='scheduled', is_deleted=False, scheduled_publish_at__lte=now,
                ).update(status='published', published_at=now, scheduled_publish_at=None, updated_at=now)
                if updated:
                    article_title = Article.objects.values_list('title', flat=True).get(pk=article_id)
                    DashboardAuditLog.objects.create(
                        actor_username='system',
                        action='scheduled_article_published',
                        object_type='Article',
                        object_id=str(article_id),
                        summary=f"Automatically published scheduled article '{article_title}'.",
                    )
                    published_count += updated

        self.stdout.write(self.style.SUCCESS(f'Published {published_count} scheduled article(s).'))
