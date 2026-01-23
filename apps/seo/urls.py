from django.urls import path
from . import views

urlpatterns = [
    path('list/', views.SEOListView.as_view(), name='seo-list'),
    path('manage/<int:project_id>/', views.SEOManageView.as_view(), name='seo_manage'),
    path('ajax/locations/', views.LocationAjaxView.as_view(), name='seo_location_ajax'),
    path('ajax/gen/<int:project_id>/', views.LocationAjaxView.as_view(), name='seo_gen_ajax'),
]
