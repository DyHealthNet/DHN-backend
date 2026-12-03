from django.urls import path
import network.views.community_detection as views

urlpatterns = [
    path("api/getCommunities/", views.GetCommunitiesView.as_view(), name="get_communities"),
]
