from django.db import models

class WebsiteAnalysis(models.Model):
    url = models.URLField()
    analyzed_at = models.DateTimeField(auto_now_add=True)

    overall_score = models.FloatField()
    status = models.CharField(max_length=20)

    performance = models.FloatField()
    seo = models.FloatField()
    security = models.FloatField()
    accessibility = models.FloatField()
    content = models.FloatField()

    # Key Metrics (summary page)
    page_load_time = models.FloatField()
    page_size = models.FloatField()
    total_requests = models.IntegerField()

    alt_missing = models.IntegerField()
    broken_links = models.IntegerField(default=0)

    https_enabled = models.BooleanField()
    mixed_content = models.BooleanField()

    text_ratio = models.FloatField()

    def __str__(self):
        return f"{self.url} - {self.overall_score}%"

# accounts/models.py
from django.contrib.auth.models import User
from django.db import models

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    email = models.EmailField(unique=True)

    def __str__(self):
        return self.user.username
