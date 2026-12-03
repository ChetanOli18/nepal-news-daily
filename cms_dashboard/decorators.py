from functools import wraps
from django.shortcuts import render
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse


from cms_dashboard.roles import get_user_role, ROLE_SUPER_ADMIN, ROLE_EDITOR, ROLE_AUTHOR


def _is_ajax(request):
    return (
        request.headers.get('x-requested-with') == 'XMLHttpRequest' or
        'application/json' in request.headers.get('accept', '') or
        request.content_type == 'application/json'
    )


def _get_user_role(user):
    """Return the CMS role string for the user: 'super_admin', 'editor', or 'author'."""
    return get_user_role(user)


def staff_dashboard_required(view_func):
    """
    Allows Super Admin, Editor, and Author roles to access the view.
    Unauthenticated users → redirect to /login/?next=<path>
    Authenticated non-staff (no CMS role) → 403 Forbidden
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            if _is_ajax(request):
                return JsonResponse({
                    'error': 'Unauthorized',
                    'detail': 'Authentication is required to access this resource.',
                    'login_url': '/login/'
                }, status=401)
            return redirect_to_login(request.get_full_path(), login_url='/login/')

        # Must be staff/superuser (all CMS roles have is_staff=True)
        if not (request.user.is_staff or request.user.is_superuser):
            if _is_ajax(request):
                return JsonResponse({
                    'error': 'Forbidden',
                    'detail': 'Access denied: Administrative and staff privileges required.'
                }, status=403)
            return render(request, '403.html', {
                'message': 'Access denied. You do not have permission to access the CMS Dashboard.'
            }, status=403)

        return view_func(request, *args, **kwargs)

    return _wrapped_view


def editor_or_above_required(view_func):
    """
    Allows only Editor and Super Admin roles. Authors are denied.
    Use for: categories, tags, galleries, videos, media, breaking news, subscribers, contact messages, site settings.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            if _is_ajax(request):
                return JsonResponse({'error': 'Unauthorized', 'login_url': '/login/'}, status=401)
            return redirect_to_login(request.get_full_path(), login_url='/login/')

        role = _get_user_role(request.user)
        if role not in ('super_admin', 'editor'):
            if _is_ajax(request):
                return JsonResponse({
                    'error': 'Forbidden',
                    'detail': 'Access denied: Editor or Super Admin role required.'
                }, status=403)
            return render(request, '403.html', {
                'message': 'Access denied: This section requires an Editor or Super Admin role.'
            }, status=403)

        return view_func(request, *args, **kwargs)

    return _wrapped_view


def super_admin_required(view_func):
    """
    Restricts view access strictly to Super Admin accounts only.
    Editors, Authors, and normal members receive HTTP 403 Forbidden.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            if _is_ajax(request):
                return JsonResponse({'error': 'Unauthorized', 'login_url': '/login/'}, status=401)
            return redirect_to_login(request.get_full_path(), login_url='/login/')

        role = _get_user_role(request.user)
        if role != 'super_admin':
            if _is_ajax(request):
                return JsonResponse({
                    'error': 'Forbidden',
                    'detail': 'Access denied: Only Super Admins can manage editorial users and roles.'
                }, status=403)
            return render(request, '403.html', {
                'message': 'Access denied: Only Super Admins can add, edit, or remove editorial users and assign roles.'
            }, status=403)

        return view_func(request, *args, **kwargs)

    return _wrapped_view
