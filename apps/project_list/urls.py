from django.urls import path
from .views import PagesView



urlpatterns = [
    path(
        "project-list/",
        PagesView.as_view(template_name="project_list.html"),
        name="project-list",
    )
]
