from django.urls import path
import network.views.annotation as views

urlpatterns = [
    path("api/annotateNodeSet/", views.AnnotateNodeSetView.as_view(), name="annotate_node_set"),
    path("api/runCommunityAnnotation", views.RunCommunityAnnotationView.as_view(), name="run_community_annotation"),
    path("api/runCommunityAnnotationStatus", views.CommunityAnnotationStatusView.as_view(), name="run_community_annotation_status"),
]
