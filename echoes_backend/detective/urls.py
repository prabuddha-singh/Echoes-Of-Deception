from django.urls import path
from . import views

urlpatterns = [
    path('health/', views.health_check, name="health_check"),
    path('cases/generate/', views.generate_case,name="generate_case"),
    path("cases/<str:case_id>/", views.get_case, name="get_case"),
    path("cases/<uuid:case_id>/investigation/", views.investigation, name="investigation"),
    path("cases/<uuid:case_id>/interrogate/", views.play, {"action": "interrogate"}, name="interrogate"),
    path("cases/<uuid:case_id>/accuse/", views.play, {"action": "accuse"}, name="accuse"),
]
