from django.urls import path

from .views import CommitView, ExportView, PreviewView, TemplateView

urlpatterns = [
    path("import-export/templates/", TemplateView.as_view(), name="import-export-templates"),
    path("import-export/preview/", PreviewView.as_view(), name="import-export-preview"),
    path("import-export/commit/", CommitView.as_view(), name="import-export-commit"),
    path("import-export/export/", ExportView.as_view(), name="import-export-export"),
]