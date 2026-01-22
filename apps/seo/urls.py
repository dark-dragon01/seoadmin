from django.urls import path
from . import views

urlpatterns = [
    path('manage/<int:project_id>/', views.SEOManageView.as_view(), name='seo_manage'),
]
