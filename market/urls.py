from django.urls import path

from . import views

app_name = 'market'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('stock/<int:stock_id>/', views.stock_detail, name='stock_detail'),
    path('stock/<int:stock_id>/analyze/', views.start_ai_analysis, name='start_ai_analysis'),
    path('stock/<int:stock_id>/add_review/', views.add_review, name='add_review'),
    path('analysis/tasks/', views.analysis_tasks, name='analysis_tasks'),
    path('analysis/tasks/<int:pk>/status/', views.ai_task_status, name='ai_task_status'),
    path('reviews/', views.review_list, name='review_list'),
    path('reviews/create/', views.review_create, name='review_create'),
    path('reviews/<int:pk>/edit/', views.review_edit, name='review_edit'),
    path('register/', views.register, name='register'),
]
