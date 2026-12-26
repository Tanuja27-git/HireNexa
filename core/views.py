
import re

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.db.models import Q

from pypdf import PdfReader

from .models import Profile, Resume, Job, Application


# =====================================================
# COMMON PROFILE
# =====================================================

def get_user_profile(user):
    profile, created = Profile.objects.get_or_create(
        user=user,
        defaults={'role': 'candidate'}
    )
    return profile


# =====================================================
# HOME PAGE
# =====================================================

def home(request):
    return render(request, 'core/home.html')


# =====================================================
# USER REGISTRATION
# =====================================================

def register(request):

    if request.method == 'POST':

        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        phone = request.POST.get('phone', '').strip()
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        role = request.POST.get('role', '')

        if not all([full_name, email, username, password]):
            messages.error(request, 'Please fill all required fields.')
            return redirect('register')

        if role not in ['candidate', 'recruiter']:
            messages.error(request, 'Please select a valid account type.')
            return redirect('register')

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return redirect('register')

        if len(password) < 8:
            messages.error(request, 'Password must contain at least 8 characters.')
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('register')

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Email already registered.')
            return redirect('register')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=full_name
        )

        Profile.objects.create(
            user=user,
            role=role,
            phone=phone
        )

        messages.success(
            request,
            'Account created successfully. Please login.'
        )

        return redirect('login')

    return render(request, 'core/register.html')


# =====================================================
# USER LOGIN
# =====================================================

def user_login(request):

    if request.method == 'POST':

        login_id = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        if not login_id or not password:
            messages.error(
                request,
                'Please enter username/email and password.'
            )
            return redirect('login')

        user_obj = User.objects.filter(
            username__iexact=login_id
        ).first()

        if not user_obj:
            user_obj = User.objects.filter(
                email__iexact=login_id
            ).first()

        if user_obj:

            user = authenticate(
                request,
                username=user_obj.username,
                password=password
            )

            if user is not None and user.is_active:
                login(request, user)
                return redirect('dashboard')

        messages.error(
            request,
            'Invalid username/email or password.'
        )

    return render(request, 'core/login.html')


# =====================================================
# DASHBOARD + RECRUITER ANALYTICS
# =====================================================

@login_required
def dashboard(request):

    profile = get_user_profile(request.user)

    resumes = Resume.objects.filter(
        user=request.user
    ).order_by('-uploaded_at')

    context = {
        'profile': profile,
        'resumes': resumes
    }

    # RECRUITER DASHBOARD
    if profile.role == 'recruiter':

        posted_jobs = Job.objects.filter(
            recruiter=request.user
        ).order_by('-created_at')

        applications = Application.objects.filter(
            job__recruiter=request.user
        )

        total_applications = applications.count()

        pending_applications = applications.filter(
            status='pending'
        ).count()

        shortlisted_candidates = applications.filter(
            status='shortlisted'
        ).count()

        rejected_applications = applications.filter(
            status='rejected'
        ).count()

        context.update({
            'posted_jobs': posted_jobs,
            'total_jobs': posted_jobs.count(),
            'total_applications': total_applications,
            'pending_applications': pending_applications,
            'shortlisted_candidates': shortlisted_candidates,
            'rejected_applications': rejected_applications,
        })

        return render(
            request,
            'core/recruiter_dashboard.html',
            context
        )

    # CANDIDATE DASHBOARD
    applications = Application.objects.filter(
        candidate=request.user
    ).select_related(
        'job', 'resume'
    ).order_by('-applied_at')

    total_applications = applications.count()

    pending_applications = applications.filter(
        status='pending'
    ).count()

    shortlisted_applications = applications.filter(
        status='shortlisted'
    ).count()

    rejected_applications = applications.filter(
        status='rejected'
    ).count()

    context.update({
        'applications': applications,
        'total_applications': total_applications,
        'pending_applications': pending_applications,
        'shortlisted_applications': shortlisted_applications,
        'rejected_applications': rejected_applications,
        'total_resumes': resumes.count(),
    })

    return render(
        request,
        'core/candidate_dashboard.html',
        context
    )


# =====================================================
# EDIT CANDIDATE PROFILE
# =====================================================

@login_required
def edit_candidate_profile(request):

    profile = get_user_profile(request.user)

    if profile.role != 'candidate':
        messages.error(
            request,
            'Only candidates can edit this profile.'
        )
        return redirect('dashboard')

    if request.method == 'POST':

        full_name = request.POST.get(
            'full_name', ''
        ).strip()

        email = request.POST.get(
            'email', ''
        ).strip().lower()

        phone = request.POST.get(
            'phone', ''
        ).strip()

        if not all([full_name, email, phone]):
            messages.error(
                request,
                'Please fill all fields.'
            )
            return redirect('edit_candidate_profile')

        email_pattern = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'

        if not re.match(email_pattern, email):
            messages.error(
                request,
                'Please enter a valid email address.'
            )
            return redirect('edit_candidate_profile')

        if User.objects.filter(
            email__iexact=email
        ).exclude(
            id=request.user.id
        ).exists():

            messages.error(
                request,
                'This email is already registered with another account.'
            )
            return redirect('edit_candidate_profile')

        if not phone.isdigit() or len(phone) != 10:
            messages.error(
                request,
                'Enter a valid 10-digit mobile number.'
            )
            return redirect('edit_candidate_profile')

        request.user.first_name = full_name
        request.user.email = email

        request.user.save(
            update_fields=['first_name', 'email']
        )

        profile.phone = phone

        profile.save(
            update_fields=['phone']
        )

        messages.success(
            request,
            'Profile updated successfully!'
        )

        return redirect('dashboard')

    context = {
        'profile': profile,
        'full_name': request.user.first_name,
        'email': request.user.email,
        'phone': profile.phone,
    }

    return render(
        request,
        'core/edit_candidate_profile.html',
        context
    )


# =====================================================
# EDIT RECRUITER PROFILE
# =====================================================

@login_required
def edit_recruiter_profile(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(
            request,
            'Only recruiters can edit this profile.'
        )
        return redirect('dashboard')

    if request.method == 'POST':

        full_name = request.POST.get(
            'full_name', ''
        ).strip()

        email = request.POST.get(
            'email', ''
        ).strip().lower()

        phone = request.POST.get(
            'phone', ''
        ).strip()

        company_name = request.POST.get(
            'company_name', ''
        ).strip()

        if not all([full_name, email, phone, company_name]):
            messages.error(
                request,
                'Please fill all fields.'
            )
            return redirect('edit_recruiter_profile')

        email_pattern = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'

        if not re.match(email_pattern, email):
            messages.error(
                request,
                'Please enter a valid email address.'
            )
            return redirect('edit_recruiter_profile')

        if User.objects.filter(
            email__iexact=email
        ).exclude(
            id=request.user.id
        ).exists():

            messages.error(
                request,
                'This email is already registered.'
            )
            return redirect('edit_recruiter_profile')

        if not phone.isdigit() or len(phone) != 10:
            messages.error(
                request,
                'Enter a valid 10-digit mobile number.'
            )
            return redirect('edit_recruiter_profile')

        request.user.first_name = full_name
        request.user.email = email

        request.user.save(
            update_fields=['first_name', 'email']
        )

        profile.phone = phone
        profile.company_name = company_name

        profile.save(
            update_fields=['phone', 'company_name']
        )

        messages.success(
            request,
            'Recruiter profile updated successfully!'
        )

        return redirect('dashboard')

    context = {
        'profile': profile,
        'full_name': request.user.first_name,
        'email': request.user.email,
        'phone': profile.phone,
        'company_name': profile.company_name,
    }

    return render(
        request,
        'core/edit_recruiter_profile.html',
        context
    )


# =====================================================
# POST JOB
# =====================================================

@login_required
def post_job(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can post jobs.')
        return redirect('dashboard')

    if request.method == 'POST':

        job_title = request.POST.get('job_title', '').strip()
        company_name = request.POST.get('company_name', '').strip()
        location = request.POST.get('location', '').strip()
        salary = request.POST.get('salary', '').strip()
        job_type = request.POST.get('job_type', '')
        skills = request.POST.get('skills', '').strip()
        description = request.POST.get('description', '').strip()
        eligibility = request.POST.get('eligibility', '').strip()

        last_date = parse_date(
            request.POST.get('last_date', '')
        )

        valid_job_types = [
            choice[0] for choice in Job.JOB_TYPE_CHOICES
        ]

        if not all([
            job_title, company_name, location, salary,
            job_type, skills, description, eligibility, last_date
        ]):
            messages.error(request, 'Please fill all job details correctly.')
            return redirect('post_job')

        if job_type not in valid_job_types:
            messages.error(request, 'Please select a valid job type.')
            return redirect('post_job')

        Job.objects.create(
            recruiter=request.user,
            job_title=job_title,
            company_name=company_name,
            location=location,
            salary=salary,
            job_type=job_type,
            skills=skills,
            description=description,
            eligibility=eligibility,
            last_date=last_date
        )

        messages.success(request, 'Job posted successfully!')
        return redirect('my_jobs')

    return render(request, 'core/post_job.html')


# =====================================================
# MY POSTED JOBS
# =====================================================

@login_required
def my_jobs(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can view posted jobs.')
        return redirect('dashboard')

    jobs = Job.objects.filter(
        recruiter=request.user
    ).order_by('-created_at')

    return render(
        request,
        'core/my_jobs.html',
        {'jobs': jobs}
    )


# =====================================================
# EDIT JOB
# =====================================================

@login_required
def edit_job(request, job_id):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can edit jobs.')
        return redirect('dashboard')

    job = get_object_or_404(
        Job,
        id=job_id,
        recruiter=request.user
    )

    if request.method == 'POST':

        job_title = request.POST.get('job_title', '').strip()
        company_name = request.POST.get('company_name', '').strip()
        location = request.POST.get('location', '').strip()
        salary = request.POST.get('salary', '').strip()
        job_type = request.POST.get('job_type', '')
        skills = request.POST.get('skills', '').strip()
        description = request.POST.get('description', '').strip()
        eligibility = request.POST.get('eligibility', '').strip()

        last_date = parse_date(
            request.POST.get('last_date', '')
        )

        valid_job_types = [
            choice[0] for choice in Job.JOB_TYPE_CHOICES
        ]

        if not all([
            job_title, company_name, location, salary,
            job_type, skills, description, eligibility, last_date
        ]):
            messages.error(request, 'Please fill all job details correctly.')
            return redirect('edit_job', job_id=job.id)

        if job_type not in valid_job_types:
            messages.error(request, 'Please select a valid job type.')
            return redirect('edit_job', job_id=job.id)

        job.job_title = job_title
        job.company_name = company_name
        job.location = location
        job.salary = salary
        job.job_type = job_type
        job.skills = skills
        job.description = description
        job.eligibility = eligibility
        job.last_date = last_date

        job.save()

        messages.success(request, 'Job updated successfully!')
        return redirect('my_jobs')

    return render(
        request,
        'core/edit_job.html',
        {
            'job': job,
            'job_type_choices': Job.JOB_TYPE_CHOICES
        }
    )


# =====================================================
# DELETE JOB
# =====================================================

@login_required
@require_POST
def delete_job(request, job_id):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can delete jobs.')
        return redirect('dashboard')

    job = get_object_or_404(
        Job,
        id=job_id,
        recruiter=request.user
    )

    job.delete()

    messages.success(
        request,
        'Job and its related applications deleted successfully!'
    )

    return redirect('my_jobs')


# =====================================================
# FIND JOBS
# =====================================================

@login_required
def find_jobs(request):

    profile = get_user_profile(request.user)

    jobs = Job.objects.filter(
        last_date__gte=timezone.localdate()
    ).order_by('-created_at')

    search = request.GET.get('search', '').strip()

    if search:
        jobs = jobs.filter(
            Q(job_title__icontains=search) |
            Q(company_name__icontains=search) |
            Q(location__icontains=search) |
            Q(skills__icontains=search)
        )

    return render(
        request,
        'core/find_jobs.html',
        {
            'jobs': jobs,
            'search': search,
            'profile': profile
        }
    )


# =====================================================
# JOB DETAILS
# =====================================================

@login_required
def job_detail(request, job_id):

    job = get_object_or_404(Job, id=job_id)

    profile = get_user_profile(request.user)

    already_applied = Application.objects.filter(
        job=job,
        candidate=request.user
    ).exists()

    return render(
        request,
        'core/job_detail.html',
        {
            'job': job,
            'profile': profile,
            'already_applied': already_applied
        }
    )


# =====================================================
# APPLY FOR JOB
# =====================================================

@login_required
@require_POST
def apply_job(request, job_id):

    profile = get_user_profile(request.user)

    if profile.role != 'candidate':
        messages.error(request, 'Only candidates can apply for jobs.')
        return redirect('dashboard')

    job = get_object_or_404(Job, id=job_id)

    if job.last_date < timezone.localdate():
        messages.error(request, 'Application deadline has passed.')
        return redirect('job_detail', job_id=job.id)

    if Application.objects.filter(
        job=job,
        candidate=request.user
    ).exists():
        messages.warning(request, 'You have already applied for this job.')
        return redirect('my_applications')

    resume = Resume.objects.filter(
        user=request.user
    ).exclude(
        resume_file=''
    ).order_by('-uploaded_at').first()

    if not resume or not resume.resume_file:
        messages.error(
            request,
            'Please upload your resume before applying.'
        )
        return redirect('dashboard')

    cover_letter = request.POST.get('cover_letter', '').strip()

    Application.objects.create(
        job=job,
        candidate=request.user,
        resume=resume,
        cover_letter=cover_letter
    )

    messages.success(
        request,
        'Your application and resume have been submitted successfully!'
    )

    return redirect('my_applications')


# =====================================================
# MY APPLICATIONS
# =====================================================

@login_required
def my_applications(request):

    profile = get_user_profile(request.user)

    if profile.role != 'candidate':
        messages.error(
            request,
            'Only candidates can view their applications.'
        )
        return redirect('dashboard')

    applications = Application.objects.filter(
        candidate=request.user
    ).select_related(
        'job', 'resume', 'job__recruiter'
    ).order_by('-applied_at')

    return render(
        request,
        'core/my_applications.html',
        {'applications': applications}
    )


# =====================================================
# FIND CANDIDATES
# =====================================================

@login_required
def find_candidates(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can find candidates.')
        return redirect('dashboard')

    candidates = Profile.objects.filter(
        role='candidate'
    ).select_related(
        'user'
    ).prefetch_related(
        'user__resumes'
    )

    search = request.GET.get('search', '').strip()

    if search:
        candidates = candidates.filter(
            Q(user__username__icontains=search) |
            Q(user__first_name__icontains=search) |
            Q(user__email__icontains=search)
        )

    return render(
        request,
        'core/find_candidates.html',
        {
            'candidates': candidates,
            'search': search
        }
    )


# =====================================================
# RESUME TEXT EXTRACTION
# =====================================================

def extract_resume_text(resume):

    if not resume or not resume.resume_file:
        return ""

    try:

        with resume.resume_file.open('rb') as pdf_file:

            reader = PdfReader(pdf_file)

            extracted_text = ""

            for page in reader.pages:
                extracted_text += (
                    page.extract_text() or ""
                ) + " "

        return extracted_text.lower()

    except Exception as error:

        print("Resume extraction error:", error)

        return ""


# =====================================================
# CALCULATE RESUME MATCH SCORE
# =====================================================

def calculate_resume_match(resume, job):

    resume_text = extract_resume_text(resume)

    required_skills = re.split(
        r'[,;\n]+',
        job.skills or ''
    )

    required_skills = [
        skill.strip().lower()
        for skill in required_skills
        if skill.strip()
    ]

    matched_skills = []
    missing_skills = []

    for skill in required_skills:

        pattern = r'\b' + re.escape(skill) + r'\b'

        if re.search(pattern, resume_text):
            matched_skills.append(skill.title())
        else:
            missing_skills.append(skill.title())

    total_skills = len(required_skills)

    if total_skills == 0:
        score = 0
    else:
        score = round(
            (len(matched_skills) / total_skills) * 100
        )

    return {
        'score': score,
        'matched_skills': matched_skills,
        'missing_skills': missing_skills,
        'total_required_skills': total_skills
    }


# =====================================================
# RESUME SCREENING + CANDIDATE RANKING
# =====================================================

@login_required
def resume_screening(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can screen resumes.')
        return redirect('dashboard')

    applications = Application.objects.filter(
        job__recruiter=request.user
    ).select_related(
        'candidate', 'job', 'resume'
    ).order_by('-applied_at')

    for application in applications:

        result = calculate_resume_match(
            application.resume,
            application.job
        )

        application.match_score = result['score']
        application.matched_skills = result['matched_skills']
        application.missing_skills = result['missing_skills']
        application.total_required_skills = result['total_required_skills']

    applications = sorted(
        applications,
        key=lambda application: application.match_score,
        reverse=True
    )

    return render(
        request,
        'core/resume_screening.html',
        {'applications': applications}
    )


# =====================================================
# AI RECOMMENDED CANDIDATES
# =====================================================

@login_required
def recommended_candidates(request):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(
            request,
            'Only recruiters can view recommendations.'
        )
        return redirect('dashboard')

    jobs = Job.objects.filter(
        recruiter=request.user
    ).order_by('-created_at')

    selected_job = None
    applications = []

    job_id = request.GET.get('job')

    if job_id:

        selected_job = get_object_or_404(
            Job,
            id=job_id,
            recruiter=request.user
        )

        applications = list(
            Application.objects.filter(
                job=selected_job
            ).select_related(
                'candidate', 'resume', 'job'
            )
        )

        for application in applications:

            result = calculate_resume_match(
                application.resume,
                selected_job
            )

            application.match_score = result['score']
            application.matched_skills = result['matched_skills']
            application.missing_skills = result['missing_skills']
            application.total_required_skills = result['total_required_skills']

        applications.sort(
            key=lambda application: application.match_score,
            reverse=True
        )

    return render(
        request,
        'core/recommended_candidates.html',
        {
            'jobs': jobs,
            'selected_job': selected_job,
            'applications': applications
        }
    )


# =====================================================
# UPDATE APPLICATION STATUS
# =====================================================

@login_required
@require_POST
def update_application_status(request, application_id):

    profile = get_user_profile(request.user)

    if profile.role != 'recruiter':
        messages.error(request, 'Only recruiters can update applications.')
        return redirect('dashboard')

    application = get_object_or_404(
        Application,
        id=application_id,
        job__recruiter=request.user
    )

    new_status = request.POST.get('status', '')

    valid_statuses = [
        choice[0] for choice in Application.STATUS_CHOICES
    ]

    if new_status not in valid_statuses:
        messages.error(request, 'Invalid application status.')
        return redirect('resume_screening')

    application.status = new_status
    application.save(update_fields=['status'])

    messages.success(
        request,
        'Application status updated successfully!'
    )

    return redirect('resume_screening')


# =====================================================
# PDF VALIDATION
# =====================================================

def valid_resume(file):

    if not file:
        return False, 'Please select a PDF file.'

    if not file.name.lower().endswith('.pdf'):
        return False, 'Only PDF files are allowed.'

    if file.size > 5 * 1024 * 1024:
        return False, 'File size must be below 5 MB.'

    if file.size == 0:
        return False, 'The selected file is empty.'

    if file.content_type != 'application/pdf':
        return False, 'Please upload a valid PDF file.'

    return True, ''


# =====================================================
# UPLOAD RESUME
# =====================================================

@login_required
@require_POST
def upload_resume(request):

    profile = get_user_profile(request.user)

    if profile.role != 'candidate':
        messages.error(
            request,
            'Only candidates can upload resumes.'
        )
        return redirect('dashboard')

    resume_file = request.FILES.get('resume_file')

    is_valid, error = valid_resume(resume_file)

    if not is_valid:
        messages.error(request, error)
        return redirect('dashboard')

    resume = Resume.objects.create(
        user=request.user,
        resume_file=resume_file
    )

    Application.objects.filter(
        candidate=request.user,
        resume__isnull=True
    ).update(
        resume=resume
    )

    messages.success(
        request,
        'Resume uploaded successfully! Your pending applications have been updated.'
    )

    return redirect('dashboard')


# =====================================================
# EDIT RESUME
# =====================================================

@login_required
def edit_resume(request, resume_id):

    resume = get_object_or_404(
        Resume,
        id=resume_id,
        user=request.user
    )

    if request.method == 'POST':

        new_file = request.FILES.get('resume_file')

        is_valid, error = valid_resume(new_file)

        if not is_valid:
            messages.error(request, error)
            return redirect('edit_resume', resume_id=resume.id)

        old_file = resume.resume_file

        resume.resume_file = new_file
        resume.save(update_fields=['resume_file'])

        if old_file:
            old_file.delete(save=False)

        messages.success(request, 'Resume updated successfully!')

        return redirect('dashboard')

    return render(
        request,
        'core/edit_resume.html',
        {'resume': resume}
    )


# =====================================================
# DELETE RESUME
# =====================================================

@login_required
@require_POST
def delete_resume(request, resume_id):

    resume = get_object_or_404(
        Resume,
        id=resume_id,
        user=request.user
    )

    if resume.resume_file:
        resume.resume_file.delete(save=False)

    resume.delete()

    messages.success(request, 'Resume deleted successfully!')

    return redirect('dashboard')


# =====================================================
# LOGOUT
# =====================================================

@login_required
@require_POST
def user_logout(request):

    logout(request)

    return redirect('home')
