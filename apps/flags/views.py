# INTERVIEW TALKING POINT: Feature flags loaded at Angular app init via
# APP_INITIALIZER enable dark launches and A/B testing without deployments.
# The *featureFlag directive conditionally renders DOM based on flag state.

from django.db import models
from rest_framework import serializers, generics, permissions
from django.urls import path


class FeatureFlag(models.Model):
    key = models.CharField(max_length=100, unique=True)
    enabled = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "feature_flags"

    def __str__(self):
        return f"{self.key}: {'on' if self.enabled else 'off'}"


class FeatureFlagSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeatureFlag
        fields = ["key", "enabled"]


class FeatureFlagListView(generics.ListAPIView):
    """
    GET /api/v1/flags/
    Returns all flags as {key: enabled} dict — Angular FeatureFlagService
    fetches this on app init.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = FeatureFlagSerializer
    queryset = FeatureFlag.objects.all()

    def list(self, request, *args, **kwargs):
        from rest_framework.response import Response
        flags = {f.key: f.enabled for f in self.get_queryset()}
        return Response(flags)


urlpatterns = [
    path("", FeatureFlagListView.as_view(), name="flag-list"),
]
