from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

router = DefaultRouter()
router.register("categorias", views.CategoriaViewSet, basename="categoria")
router.register("metas", views.MetaViewSet, basename="meta")
router.register("noticias", views.NoticiaViewSet, basename="noticia")
router.register("videos", views.VideoViewSet, basename="video")
router.register("instagram", views.PostInstagramViewSet, basename="instagram")
router.register("doacoes", views.DoacaoViewSet, basename="doacao")
router.register("badges", views.BadgeViewSet, basename="badge")
router.register("impacto", views.ImpactoLogViewSet, basename="impacto")
router.register("mensagens", views.MensagemViewSet, basename="mensagem")
router.register("doadores", views.DoadorViewSet, basename="doador")

urlpatterns = [
    path("health/", views.HealthCheckView.as_view(), name="health"),

    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", TokenObtainPairView.as_view(), name="token-obtain"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/senha/", views.ChangePasswordView.as_view(), name="change-password"),
    path("auth/senha/recuperar/", views.PasswordResetView.as_view(), name="password-reset"),
    path(
        "auth/senha/redefinir/",
        views.PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),

    path("me/", views.MeView.as_view(), name="me"),
    path("doadores/me/", views.DoadorMeView.as_view(), name="doador-me"),

    path("ranking/", views.RankingView.as_view(), name="ranking"),
    path("socios/", views.SociosView.as_view(), name="socios"),
    path("dashboard/publico/", views.DashboardPublicoView.as_view(), name="dashboard-publico"),
    path("dashboard/admin/", views.AdminStatsView.as_view(), name="dashboard-admin"),

    path("", include(router.urls)),
]
