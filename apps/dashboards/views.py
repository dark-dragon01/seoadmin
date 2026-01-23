from django.views.generic import TemplateView
from web_project import TemplateLayout
from apps.projects.models import Project


"""
This file is a view controller for multiple pages as a module.
Here you can override the page view layout.
Refer to dashboards/urls.py file for more pages.
"""


class DashboardsView(TemplateView):
    # Predefined function
    def get_context_data(self, **kwargs):
        # A function to init the global layout. It is defined in web_project/__init__.py file
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))

        context['total_projects'] = Project.objects.count()
        context['active_projects'] = Project.objects.filter(status='active').count()
        context['seo_configured'] = Project.objects.filter(seo_config__isnull=False).count()
        context['recent_projects'] = Project.objects.order_by('-created_at')[:5]

        return context
