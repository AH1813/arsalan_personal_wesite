"""URL patterns for the public website."""

from django.urls import path, register_converter

from . import views
from .converters import UnicodeSlugConverter

register_converter(UnicodeSlugConverter, "uslug")

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("resume/", views.resume, name="resume"),
    path("resume/download/", views.resume_pdf, name="resume_pdf"),
    path("projects/", views.project_list, name="project_list"),
    path("projects/<uslug:slug>/", views.project_detail, name="project_detail"),
    path("journal/", views.blog_list, name="blog_list"),
    path("journal/<uslug:slug>/", views.article_detail, name="article_detail"),
    path("contact/", views.contact, name="contact"),
]
