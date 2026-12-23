from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import LoginForm, RegisterForm


def register_view(request):
    """Register a new user account and sign them in."""
    if request.user.is_authenticated:
        return redirect("analyzer:dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = form.cleaned_data["email"]
            user.first_name = form.cleaned_data["first_name"].strip()
            user.last_name = form.cleaned_data["last_name"].strip()
            user.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.first_name or user.username}! Your account is ready.")
            return redirect("analyzer:dashboard")
        messages.error(request, "Please correct the highlighted errors to create your account.")
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    """Authenticate an existing user."""
    if request.user.is_authenticated:
        return redirect("analyzer:dashboard")

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect("analyzer:dashboard")
        messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = LoginForm(request)

    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@login_required
def logout_view(request):
    """Sign out the current user via POST (or gracefully redirect on GET)."""
    if request.method == "POST":
        logout(request)
        messages.info(request, "You have been signed out successfully.")
        return redirect("analyzer:home")
    return redirect("analyzer:dashboard")
