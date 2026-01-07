"""
URL configuration for airline project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from bookings.views import FlightViewSet, BookingViewSet,AirportViewSet
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
    openapi.Info(title="API Docs", default_version="v1"),
    public=True,
)

router = DefaultRouter()
router.register(r'flights', FlightViewSet, basename='flight')
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'airports', AirportViewSet, basename='airport')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
    path("swagger/", schema_view.with_ui("swagger")),
    path("redoc/", schema_view.with_ui("redoc")),
]



