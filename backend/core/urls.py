from django.urls import path

from core import views

urlpatterns = [
    path('health/', views.HealthView.as_view(), name='health'),

    # M1 - ingestion
    path('ingestion/upload/', views.IngestionUploadView.as_view(),
         name='ingestion-upload'),
    path('ingestion/batches/<int:pk>/',
         views.IngestionBatchDetailView.as_view(), name='ingestion-batch'),
    path('ingestion/batches/<int:pk>/consolidate/',
         views.IngestionConsolidateView.as_view(),
         name='ingestion-consolidate'),

    # M2 - referral grids
    path('grids/', views.GridListView.as_view(), name='grid-list'),
    path('grids/upload/', views.GridUploadView.as_view(), name='grid-upload'),
    path('grids/resolve/', views.RateResolvePreviewView.as_view(),
         name='grid-resolve'),
]
