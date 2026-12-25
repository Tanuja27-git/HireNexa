
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),

    # Resume URLs
    path('upload-resume/', views.upload_resume, name='upload_resume'),
    path('edit-resume/<int:resume_id>/', views.edit_resume, name='edit_resume'),
    path('delete-resume/<int:resume_id>/', views.delete_resume, name='delete_resume'),

    # Job Posting URLs
    path('post-job/', views.post_job, name='post_job'),
    path('my-jobs/', views.my_jobs, name='my_jobs'),

    # Logout
    path('logout/', views.user_logout, name='logout'),
]
