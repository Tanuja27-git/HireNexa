
from django.urls import path
from . import views

urlpatterns = [

    # HOME
    path('', views.home, name='home'),

    # AUTHENTICATION
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    # DASHBOARD
    path('dashboard/', views.dashboard, name='dashboard'),

    # CANDIDATE PROFILE
    path(
        'edit-candidate-profile/',
        views.edit_candidate_profile,
        name='edit_candidate_profile'
    ),

    # RECRUITER PROFILE
    path(
        'edit-recruiter-profile/',
        views.edit_recruiter_profile,
        name='edit_recruiter_profile'
    ),

    # RESUME
    path('upload-resume/', views.upload_resume, name='upload_resume'),
    path('edit-resume/<int:resume_id>/', views.edit_resume, name='edit_resume'),
    path('delete-resume/<int:resume_id>/', views.delete_resume, name='delete_resume'),

    # JOB POSTING
    path('post-job/', views.post_job, name='post_job'),
    path('my-jobs/', views.my_jobs, name='my_jobs'),
    path('edit-job/<int:job_id>/', views.edit_job, name='edit_job'),
    path('delete-job/<int:job_id>/', views.delete_job, name='delete_job'),

    # FIND JOBS
    path('find-jobs/', views.find_jobs, name='find_jobs'),
    path('job/<int:job_id>/', views.job_detail, name='job_detail'),

    # JOB APPLICATION
    path('apply/<int:job_id>/', views.apply_job, name='apply_job'),
    path('my-applications/', views.my_applications, name='my_applications'),

    # RECRUITER
    path('find-candidates/', views.find_candidates, name='find_candidates'),
    path('resume-screening/', views.resume_screening, name='resume_screening'),
    path(
        'recommended-candidates/',
        views.recommended_candidates,
        name='recommended_candidates'
    ),

    # APPLICATION MANAGEMENT
    path(
        'application/<int:application_id>/status/',
        views.update_application_status,
        name='update_application_status'
    ),
]
