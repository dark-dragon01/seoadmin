from django.db import models

class Project(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('archived', 'Archived'),
    ]

    SEO_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ]

    name = models.CharField(max_length=255)
    client_name = models.CharField(max_length=255, blank=True)
    website_url = models.URLField(blank=True)

    seo_status = models.CharField(max_length=20, choices=SEO_STATUS_CHOICES, default='pending')
    development_domain = models.URLField(blank=True)

    # Using FileField but allowing blank if they want to just paste a URL in feedback or similar.
    # User said "URL or file". I'll add both options or just a CharField for URL and FileField.
    ahrefs_report_url = models.URLField(blank=True, verbose_name="Ahrefs Report URL")
    ahrefs_report_file = models.FileField(upload_to='reports/', blank=True, verbose_name="Ahrefs Report File")

    feedback = models.TextField(blank=True)
    image = models.ImageField(upload_to='project_images/', blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
