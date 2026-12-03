from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from accounts.models import AuthorProfile


def login_view(request):
    """
    Handles user authentication for all users (staff and regular users).
    Enforces secure authentication practices:
    - Generic error messages that do not leak username existence
    - Preserves ?next= redirect destinations
    - Authenticates normal users and staff properly
    - Restricts dashboard access to staff/superusers
    """
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            next_url = request.GET.get('next', '/dashboard/')
            return redirect(next_url)
        return redirect('/')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        user = authenticate(request, username=username, password=password)
        if user is not None:
            if not user.is_active:
                messages.error(request, "This account is inactive. Please contact administrator.")
                return render(request, 'accounts/login.html')

            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")

            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url:
                return redirect(next_url)

            if user.is_staff or user.is_superuser:
                return redirect('/dashboard/')
            return redirect('/')
        else:
            messages.error(request, "Invalid username or password. Please verify your credentials and try again.")

    return render(request, 'accounts/login.html')


def logout_view(request):
    """
    Logs out the user and invalidates the session completely.
    Subsequent access to /dashboard/ will redirect to /login/.
    """
    logout(request)
    request.session.flush()
    messages.info(request, "You have been logged out successfully.")
    return redirect('/login/')


@login_required
def profile_view(request):
    """
    Allows authenticated users to manage their public profile details.
    STRICT PRIVILEGE ESCALATION PROTECTION:
    - Users cannot modify user.is_staff, user.is_superuser, or profile.role.
    - Only white-listed profile fields (name, bio, email, social links, photo) are accepted.
    """
    user = request.user
    profile, _ = AuthorProfile.objects.get_or_create(
        user=user,
        defaults={'name': user.get_full_name() or user.username}
    )

    is_staff = user.is_staff or user.is_superuser

    if request.method == 'POST':
        # Strictly extract whitelisted fields only
        name = request.POST.get('name', '').strip()
        bio = request.POST.get('bio', '').strip()
        email = request.POST.get('email', '').strip()
        facebook_url = request.POST.get('facebook_url', '').strip()
        twitter_url = request.POST.get('twitter_url', '').strip()

        # NEVER touch user.is_staff, user.is_superuser, user.groups, or profile.role

        if name:
            profile.name = name
            profile.bio = bio
            profile.email = email
            profile.facebook_url = facebook_url
            profile.twitter_url = twitter_url

            if 'profile_photo' in request.FILES:
                profile.profile_photo = request.FILES['profile_photo']

            profile.save()

            if email:
                user.email = email
                user.save()

            messages.success(request, "Your profile settings have been updated successfully.")
            return redirect('accounts:profile')
        else:
            messages.error(request, "Name is required.")

    template_name = 'accounts/profile.html' if is_staff else 'accounts/public_profile.html'
    return render(request, template_name, {
        'profile': profile,
        'is_staff': is_staff
    })
