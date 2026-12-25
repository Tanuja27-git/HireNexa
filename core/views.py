
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date

from .models import Profile, Resume, Job


# HOME PAGE

def home(request):
    return render(request, 'core/home.html')


# USER REGISTRATION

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

        if User.objects.filter(email=email).exists():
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


# USER LOGIN (USERNAME OR EMAIL)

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

            if user is not None:

                if not user.is_active:
                    messages.error(request, 'Your account is inactive.')
                    return redirect('login')

                login(request, user)
                return redirect('dashboard')

        messages.error(
            request,
            'Invalid username/email or password.'
        )

    return render(request, 'core/login.html')


# DASHBOARD

@login_required
def dashboard(request):

    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'candidate'}
    )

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

        context['posted_jobs'] = posted_jobs
        context['total_jobs'] = posted_jobs.count()

        return render(
            request,
            'core/recruiter_dashboard.html',
            context
        )

    # CANDIDATE DASHBOARD

    return render(
        request,
        'core/candidate_dashboard.html',
        context
    )


# RECRUITER JOB POSTING

@login_required
def post_job(request):

    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'candidate'}
    )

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
            job_title,
            company_name,
            location,
            salary,
            job_type,
            skills,
            description,
            eligibility,
            last_date
        ]):

            messages.error(
                request,
                'Please fill all job details correctly.'
            )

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


# RECRUITER MY JOBS

@login_required
def my_jobs(request):

    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'candidate'}
    )

    if profile.role != 'recruiter':
        messages.error(
            request,
            'Only recruiters can view posted jobs.'
        )
        return redirect('dashboard')

    jobs = Job.objects.filter(
        recruiter=request.user
    ).order_by('-created_at')

    return render(
        request,
        'core/my_jobs.html',
        {'jobs': jobs}
    )


# PDF VALIDATION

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


# UPLOAD RESUME

@login_required
@require_POST
def upload_resume(request):

    resume_file = request.FILES.get('resume_file')

    is_valid, error = valid_resume(resume_file)

    if not is_valid:
        messages.error(request, error)
        return redirect('dashboard')

    Resume.objects.create(
        user=request.user,
        resume_file=resume_file
    )

    messages.success(request, 'Resume uploaded successfully!')

    return redirect('dashboard')


# EDIT RESUME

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
            return redirect(
                'edit_resume',
                resume_id=resume.id
            )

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


# DELETE RESUME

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


# LOGOUT

@login_required
@require_POST
def user_logout(request):

    logout(request)

    return redirect('home')