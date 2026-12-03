from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from cms_dashboard.models import DashboardAuditLog
from news.models import Article, ArticleDailyView, Category


class ScheduledPublishingTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Scheduled News')

    def make_article(self, title, *, publish_at, status='scheduled', is_deleted=False):
        return Article.objects.create(
            title=title,
            short_description='Scheduled article summary',
            content='<p>Scheduled article body</p>',
            category=self.category,
            status=status,
            scheduled_publish_at=publish_at,
            is_deleted=is_deleted,
        )

    def test_command_publishes_due_articles_once_and_records_audit(self):
        due_article = self.make_article(
            'Due article',
            publish_at=timezone.now() - timedelta(minutes=1),
        )
        output = StringIO()

        call_command('publish_scheduled_articles', stdout=output)
        due_article.refresh_from_db()

        self.assertEqual(due_article.status, 'published')
        self.assertIsNone(due_article.scheduled_publish_at)
        self.assertTrue(timezone.is_aware(due_article.published_at))
        self.assertEqual(DashboardAuditLog.objects.filter(
            action='scheduled_article_published',
            object_id=str(due_article.pk),
        ).count(), 1)
        self.assertIn('Published 1 scheduled article(s).', output.getvalue())

        call_command('publish_scheduled_articles', stdout=StringIO())
        self.assertEqual(DashboardAuditLog.objects.filter(
            action='scheduled_article_published',
            object_id=str(due_article.pk),
        ).count(), 1)

    def test_command_does_not_publish_future_cancelled_or_deleted_articles(self):
        future_article = self.make_article(
            'Future article',
            publish_at=timezone.now() + timedelta(days=1),
        )
        cancelled_article = self.make_article(
            'Cancelled article',
            publish_at=timezone.now() - timedelta(minutes=1),
            status='draft',
        )
        deleted_article = self.make_article(
            'Deleted article',
            publish_at=timezone.now() - timedelta(minutes=1),
            is_deleted=True,
        )

        call_command('publish_scheduled_articles', stdout=StringIO())

        for article in (future_article, cancelled_article, deleted_article):
            article.refresh_from_db()
            self.assertNotEqual(article.status, 'published')


class AggregateArticleViewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Views News')
        self.article = Article.objects.create(
            title='Public article',
            short_description='A public article',
            content='<p>Article body</p>',
            category=self.category,
            status='published',
        )

    def test_public_page_views_are_aggregated_without_visitor_identifiers(self):
        response = self.client.get(f'/news/{self.article.slug}/')

        self.assertEqual(response.status_code, 200)
        daily_view = ArticleDailyView.objects.get(article=self.article, view_date=timezone.localdate())
        self.assertEqual(daily_view.views, 1)
        self.assertFalse(hasattr(daily_view, 'ip_address'))
        self.assertFalse(hasattr(daily_view, 'visitor_cookie'))

# Create your tests here.
