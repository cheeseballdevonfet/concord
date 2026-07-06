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

    # M4 - reconciliation
    path('recon/upload/', views.ReconciliationUploadView.as_view(),
         name='recon-upload'),
    path('recon/runs/', views.ReconciliationRunListView.as_view(),
         name='recon-run-list'),
    path('recon/runs/<int:pk>/', views.ReconciliationRunDetailView.as_view(),
         name='recon-run'),
    path('recon/holds/', views.HoldQueueView.as_view(), name='recon-holds'),
    path('recon/items/<int:pk>/release/',
         views.ReconciliationReleaseView.as_view(), name='recon-release'),
]
