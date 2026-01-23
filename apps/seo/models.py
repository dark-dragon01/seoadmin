from django.db import models
from apps.projects.models import Project

class Location(models.Model):
    city = models.CharField(max_length=255)
    state = models.CharField(max_length=255)
    state_abbr = models.CharField(max_length=10)
    county = models.CharField(max_length=255)

    class Meta:
        indexes = [
            models.Index(fields=['state_abbr', 'county']),
            models.Index(fields=['city']),
        ]
        unique_together = ('city', 'state_abbr', 'county')

    def __str__(self):
        return f"{self.city}, {self.state_abbr}"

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
    update_slugs = models.BooleanField(default=True, help_text="Update existing pages on slug change. Uncheck to create new pages.")

    focuskw_meta_key = models.CharField(max_length=255, blank=True)

    # Content Generation fields
    title_template = models.CharField(max_length=500, blank=True, help_text="Template for SEO Title")
    description_template = models.TextField(blank=True, help_text="Template for SEO Description")
    content_template = models.TextField(blank=True, help_text="Template for content body")

    # State Fields
    state_title = models.CharField(max_length=500, blank=True)
    state_description = models.TextField(blank=True)
    state_content = models.TextField(blank=True)

    # County Fields
    county_title = models.CharField(max_length=500, blank=True)
    county_description = models.TextField(blank=True)
    county_content = models.TextField(blank=True)

    # City Fields
    city_title = models.CharField(max_length=500, blank=True)
    city_description = models.TextField(blank=True)
    city_content = models.TextField(blank=True)

    def __str__(self):
        return f"SEO Config for {self.project.name}"

class GeneratedPage(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='generated_pages')
    wp_post_id = models.IntegerField(db_index=True)
    post_type = models.CharField(max_length=20, default='page')

    # Hierarchy
    level = models.CharField(max_length=20, choices=[('state', 'State'), ('county', 'County'), ('city', 'City')])
    location_key = models.CharField(max_length=255, db_index=True, help_text="Unique key like state_abbr or state|county or state|county|city")
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='children')

    # Sync Data
    slug = models.CharField(max_length=255)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, default='publish')

    last_synced = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('project', 'wp_post_id')
        indexes = [
            models.Index(fields=['project', 'level']),
            models.Index(fields=['project', 'location_key']),
        ]

    def __str__(self):
        return f"{self.title} ({self.wp_post_id})"
