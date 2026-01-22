from django.db import models
from apps.projects.models import Project

class SEOConfig(models.Model):
    project = models.OneToOneField(Project, on_delete=models.CASCADE, related_name='seo_config')

    # Config.yaml fields
    site_url = models.URLField(blank=True)
    table_prefix = models.CharField(max_length=50, blank=True, default="wp_")

    # Database
    db_host = models.CharField(max_length=255, blank=True)
    db_user = models.CharField(max_length=255, blank=True)
    db_password = models.CharField(max_length=255, blank=True)
    db_name = models.CharField(max_length=255, blank=True)
    db_port = models.IntegerField(default=3306)
    db_charset = models.CharField(max_length=50, default="utf8mb4")

    # Gen settings
    root_page_id = models.IntegerField(null=True, blank=True)
    base_path = models.CharField(max_length=255, blank=True)

    # Patterns
    state_slug_pattern = models.CharField(max_length=255, default="{state_abbr}")
    county_slug_pattern = models.CharField(max_length=255, default="{county_slug}")
    city_slug_pattern = models.CharField(max_length=255, default="car-donation-{city_slug}-{state_abbr}")

    template_path = models.CharField(max_length=255, default="content.txt", blank=True)
    publish_status = models.CharField(max_length=50, default="publish", blank=True)
    seo_plugin = models.CharField(max_length=50, default="rankmath", blank=True)

    sitemap_dir = models.CharField(max_length=255, default=".", blank=True)
    sitemap_chunk_size = models.IntegerField(default=45000, blank=True)
    ping_google = models.BooleanField(default=False)

    focuskw_meta_key = models.CharField(max_length=255, blank=True)

    # Content Generation fields
    title_template = models.CharField(max_length=500, blank=True, help_text="Template for SEO Title")
    description_template = models.TextField(blank=True, help_text="Template for SEO Description")
    content_template = models.TextField(blank=True, help_text="Template for content body")

    def __str__(self):
        return f"SEO Config for {self.project.name}"
