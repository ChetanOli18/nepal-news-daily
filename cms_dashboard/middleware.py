from django.shortcuts import render
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse


class DashboardSecurityMiddleware:
    """
    Middleware providing defense-in-depth protection for all CMS dashboard routes.
    Intercepts any request targeting /dashboard/ or sub-paths:
    - If unauthenticated: redirects to /login/?next=<path> (or returns 401 for AJAX)
    - If authenticated non-staff: returns HTTP 403 Forbidden using custom 403.html (or 403 for AJAX)
    - If staff/admin: permits request through to view
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        
        # Check if the requested path is the dashboard or any dashboard subpath
        if path == '/dashboard' or path.startswith('/dashboard/'):
            is_ajax_or_json = (
                request.headers.get('x-requested-with') == 'XMLHttpRequest' or
                'application/json' in request.headers.get('accept', '') or
                request.content_type == 'application/json'
            )

            # 1. Unauthenticated check
            if not request.user.is_authenticated:
                if is_ajax_or_json:
                    return JsonResponse({
                        'error': 'Unauthorized',
                        'detail': 'Authentication required to access dashboard.',
                        'login_url': '/login/'
                    }, status=401)
                return redirect_to_login(request.get_full_path(), login_url='/login/')

            # 2. Authorization check
            if not (request.user.is_staff or request.user.is_superuser):
                if is_ajax_or_json:
                    return JsonResponse({
                        'error': 'Forbidden',
                        'detail': 'Access denied: Staff privileges required.'
                    }, status=403)
                return render(request, '403.html', {
                    'message': 'Access denied. You do not have permission to access the CMS Dashboard.'
                }, status=403)

        return self.get_response(request)
