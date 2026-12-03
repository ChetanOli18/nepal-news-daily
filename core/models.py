from django.db import models
from news.models import Article

class SiteSetting(models.Model):
    site_name = models.CharField(max_length=150, default="Nepal News Daily")
    tagline = models.CharField(max_length=255, default="Truth, Integrity & Instant Coverage")
    logo = models.ImageField(upload_to='site/', blank=True, null=True)
    favicon = models.ImageField(upload_to='site/', blank=True, null=True)
    header_cover = models.ImageField(upload_to='site/', blank=True, null=True, help_text="Background cover photo displayed behind the header logo area")
    site_description = models.TextField(default="Leading digital news portal providing latest news, politics, business, technology, sports, lifestyle, photo galleries and video news from Nepal and across the world.")
    contact_email = models.EmailField(default="info@nepalnewsdaily.com")
    contact_phone = models.CharField(max_length=50, default="+977 1 4220000 / +977 9801000000")
    contact_address = models.CharField(max_length=255, default="New Road, Kathmandu, Nepal")
    facebook_url = models.URLField(blank=True, default="https://facebook.com")
    twitter_url = models.URLField(blank=True, default="https://x.com")
    instagram_url = models.URLField(blank=True, default="https://instagram.com")
    youtube_url = models.URLField(blank=True, default="https://youtube.com")
    tiktok_url = models.URLField(blank=True, default="https://tiktok.com")
    footer_copyright = models.CharField(max_length=255, default="© 2026 Nepal News Daily. All Rights Reserved.")
    google_maps_url = models.TextField(blank=True, default="https://maps.google.com")
    google_site_verification = models.CharField(max_length=255, blank=True)
    google_analytics_id = models.CharField(max_length=32, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        # Enforce single object pattern
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_settings(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.site_name


class BreakingNews(models.Model):
    title = models.CharField(max_length=255)
    article = models.ForeignKey(Article, on_delete=models.SET_NULL, null=True, blank=True, related_name='breaking_items')
    custom_link = models.CharField(max_length=255, blank=True, help_text="Optional custom URL if not linking to a local article")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Breaking News Tickers'

    def get_link(self):
        if self.article:
            return f"/news/{self.article.slug}/"
        elif self.custom_link:
            return self.custom_link
        return "#"

    def __str__(self):
        return self.title


class EPaper(models.Model):
    title = models.CharField(max_length=200, default="नेपाल न्युज दैनिक - मुख्य संस्करण")
    edition_date = models.DateField(help_text="The publication date of this newspaper edition")
    nepali_date = models.CharField(max_length=150, blank=True, help_text="e.g. वि.सं. २०८३ कार्तिक १२, बुधबार")
    pdf_file = models.FileField(upload_to='epaper/pdf/', blank=True, null=True, help_text="Full PDF copy of today's newspaper")
    cover_image = models.ImageField(upload_to='epaper/covers/', blank=True, null=True, help_text="Front page / cover preview image")
    total_pages = models.PositiveIntegerField(default=8, help_text="Total pages in this edition")
    is_active = models.BooleanField(default=True, help_text="Whether this edition is published and visible to readers")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-edition_date', '-created_at']
        verbose_name = 'ई-कागज (E-Paper)'
        verbose_name_plural = 'ई-कागज संस्करणहरू (E-Papers)'

    def __str__(self):
        return f"{self.title} ({self.edition_date})"
