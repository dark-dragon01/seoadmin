from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.urls import reverse_lazy, reverse
from web_project import TemplateLayout
from .models import Project
from apps.seo.models import SEOConfig

class ProjectDetailView(DetailView):
    model = Project
    template_name = "project_detail.html"

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context


class ProjectListView(ListView):
    model = Project
    template_name = "project_list.html"
    context_object_name = "projects"
    paginate_by = 10

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(name__icontains=query)
        return queryset.order_by('-created_at')

class ProjectCreateView(CreateView):
    model = Project
    template_name = "project_form.html"
    fields = ['name', 'client_name', 'website_url', 'seo_status', 'development_domain', 'ahrefs_report_url', 'feedback', 'image', 'status']
    success_url = reverse_lazy('project-list')

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        # Create empty SEOConfig for the project
        SEOConfig.objects.create(project=self.object)
        return response

    def get_success_url(self):
        if self.request.GET.get('next') == 'seo_manage':
            return reverse('seo_manage', kwargs={'project_id': self.object.pk})
        return reverse('project-list')

class ProjectUpdateView(UpdateView):
    model = Project
    template_name = "project_form.html"
    fields = ['name', 'client_name', 'website_url', 'seo_status', 'development_domain', 'ahrefs_report_url', 'feedback', 'image', 'status']
    success_url = reverse_lazy('project-list')

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context

class ProjectDeleteView(DeleteView):
    model = Project
    template_name = "project_confirm_delete.html"
    success_url = reverse_lazy('project-list')

    def get_context_data(self, **kwargs):
        context = TemplateLayout.init(self, super().get_context_data(**kwargs))
        return context
