from django.contrib import messages
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST
from .models import Project, Article, ContactMessage

def home(request):
    return render(request, "portfolio/home.html", {
        "projects": Project.objects.all()[:6],
        "articles": Article.objects.filter(published=True)[:3],
    })

@require_POST
def contact(request):
    name = request.POST.get("name", "").strip()
    email = request.POST.get("email", "").strip()
    subject = request.POST.get("subject", "").strip()
    message = request.POST.get("message", "").strip()
    if name and email and message:
        ContactMessage.objects.create(name=name, email=email, subject=subject, message=message)
        messages.success(request, "Your message has been received. Thank you.")
    else:
        messages.error(request, "Please complete your name, email, and message.")
    return redirect("home")
