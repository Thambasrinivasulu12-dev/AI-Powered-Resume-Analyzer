from django.urls import path

from . import views

app_name = "analyzer"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("resumes/upload/", views.upload_resume_view, name="upload_resume"),
    path("resumes/<int:pk>/", views.resume_detail_view, name="resume_detail"),
    path("resumes/<int:pk>/delete/", views.delete_resume_view, name="delete_resume"),
    path("analyze/", views.analyze_view, name="analyze"),
    path("reports/<int:pk>/", views.analysis_detail_view, name="analysis_detail"),
    path("reports/<int:pk>/export/", views.download_analysis_json_view, name="export_analysis_json"),
    path("reports/<int:pk>/delete/", views.delete_analysis_view, name="delete_analysis"),
    path("history/", views.history_view, name="history"),
]
