from django.urls import re_path
from .consumers import ActivityFeedConsumer

websocket_urlpatterns = [
    re_path(r"^ws/portfolio/(?P<portfolio_id>\d+)/$", ActivityFeedConsumer.as_asgi()),
]
