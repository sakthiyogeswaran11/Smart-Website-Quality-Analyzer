from django.contrib import admin
from django.urls import path
from analyzer.views import analyze,login_view, register_view, logout_view,home

urlpatterns = [
    path("admin/", admin.site.urls),

    # ---------- AUTH ----------
    path("login/", login_view, name="login"),
    path("register/", register_view, name="register"),
    path("logout/", logout_view, name="logout"),
    path('home/', home, name='home1'),

    # ---------- ANALYZER ----------
    path("", analyze, name="home"),          # Home = Analyzer input
    path("analyze/", analyze, name="analyze")  # Analyzer dashboard
]
