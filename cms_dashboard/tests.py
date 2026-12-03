from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from datetime import timedelta
from django.urls import reverse
from accounts.models import AuthorProfile
from news.models import Category, Article, Tag
from cms_dashboard.models import DashboardAuditLog
from core.models import SiteSetting


class CMSDashboardSecurityTests(TestCase):
    def setUp(self):
        self.client = Client()
        
        # 1. Normal authenticated user (not staff, not superuser)
        self.normal_user = User.objects.create_user(
            username='normal_reader',
            email='reader@example.com',
            password='Password123!'
        )
        self.normal_user.is_staff = False
        self.normal_user.is_superuser = False
        self.normal_user.save()

        # 2. Staff user (is_staff=True)
        self.staff_user = User.objects.create_user(
            username='staff_editor',
            email='editor@nepalnewsdaily.com',
            password='Password123!'
        )
        self.staff_user.is_staff = True
        self.staff_user.is_superuser = False
        self.staff_user.save()

        # 3. Superuser
        self.admin_user = User.objects.create_superuser(
            username='super_admin',
            email='admin@nepalnewsdaily.com',
            password='Password123!'
        )

        # Profiles
        AuthorProfile.objects.create(user=self.normal_user, name='Normal Reader', role='author')
        AuthorProfile.objects.create(user=self.staff_user, name='Staff Editor', role='editor')
        AuthorProfile.objects.create(user=self.admin_user, name='Super Admin', role='super_admin')

        # Basic category for news test
        self.category = Category.objects.create(name='National', slug='national')

    def test_scenario_1_unauthenticated_visitor_redirected_to_login(self):
        """
        TEST 1:
        Open /dashboard/ while logged out.
        Expected: redirect to /login/
        """
        urls_to_test = [
            '/dashboard/',
            '/dashboard/news/',
            '/dashboard/categories/',
            '/dashboard/media/',
            '/dashboard/comments/',
            '/dashboard/settings/',
            '/dashboard/users/',
        ]
        for url in urls_to_test:
            response = self.client.get(url)
            self.assertEqual(
                response.status_code, 302,
                f"Expected 302 redirect for unauthenticated request to {url}, got {response.status_code}"
            )
            self.assertTrue(
                response.url.startswith('/login/'),
                f"Expected redirect to /login/, got {response.url} for {url}"
            )

    def test_scenario_2_normal_user_access_denied_403(self):
        """
        TEST 2:
        Login as normal user.
        Open /dashboard/
        Expected: access denied / 403
        """
        login_success = self.client.login(username='normal_reader', password='Password123!')
        self.assertTrue(login_success, "Normal user should be able to log in")
        
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 403, f"Expected 403 for normal user accessing /dashboard/, got {response.status_code}")
        self.assertTemplateUsed(response, '403.html')

    def test_scenario_3_staff_admin_can_access_dashboard(self):
        """
        TEST 3:
        Login as staff/admin.
        Open /dashboard/
        Expected: CMS Dashboard opens successfully (200 OK)
        """
        # Test staff user
        self.client.login(username='staff_editor', password='Password123!')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/index.html')
        self.client.logout()

        # Test super admin user
        self.client.login(username='super_admin', password='Password123!')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/index.html')

    def test_scenario_4_staff_logout_invalidates_session(self):
        """
        TEST 4:
        Staff logs out.
        Open /dashboard/
        Expected: redirect to /login/
        """
        self.client.login(username='staff_editor', password='Password123!')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)

        # Logout
        logout_response = self.client.get('/logout/')
        self.assertEqual(logout_response.status_code, 302)

        # Attempt to access dashboard again after logout
        after_logout_response = self.client.get('/dashboard/')
        self.assertEqual(after_logout_response.status_code, 302)
        self.assertTrue(after_logout_response.url.startswith('/login/'))

    def test_scenario_5_normal_user_subpaths_access_denied(self):
        """
        TEST 5:
        Normal user manually opens:
         /dashboard/news/
         /dashboard/settings/
         /dashboard/users/
        Expected: access denied (403)
        """
        self.client.login(username='normal_reader', password='Password123!')
        subpaths = [
            '/dashboard/news/',
            '/dashboard/settings/',
            '/dashboard/users/',
            '/dashboard/categories/',
            '/dashboard/media/',
            '/dashboard/comments/',
            '/dashboard/subscribers/',
            '/dashboard/breaking/',
        ]
        for url in subpaths:
            response = self.client.get(url)
            self.assertEqual(
                response.status_code, 403,
                f"Expected 403 Forbidden for normal user accessing {url}, got {response.status_code}"
            )
            self.assertTemplateUsed(response, '403.html')

    def test_scenario_6_url_manipulation_mutation_blocked(self):
        """
        TEST 6:
        Try accessing protected dashboard functionality directly through URL manipulation (POST/GET).
        Expected: authorization must still block unauthorized users.
        """
        # Unauthenticated POST attempt
        post_response = self.client.post('/dashboard/news/add/', {
            'title': 'Hacked Article',
            'category': self.category.id,
            'content': 'Malicious content',
        })
        self.assertEqual(post_response.status_code, 302)
        self.assertTrue(post_response.url.startswith('/login/'))
        self.assertEqual(Article.objects.filter(title='Hacked Article').count(), 0)

        # Normal user POST attempt
        self.client.login(username='normal_reader', password='Password123!')
        post_response_user = self.client.post('/dashboard/news/add/', {
            'title': 'Hacked Article',
            'category': self.category.id,
            'content': 'Malicious content',
        })
        self.assertEqual(post_response_user.status_code, 403)
        self.assertEqual(Article.objects.filter(title='Hacked Article').count(), 0)

    def test_ajax_dashboard_endpoints_protected(self):
        """
        TEST 7:
        AJAX/API requests receive proper JSON responses:
        401 for unauthenticated, 403 for unauthorized normal users.
        """
        # Unauthenticated AJAX
        response = self.client.get('/dashboard/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json().get('error'), 'Unauthorized')

        # Normal user AJAX
        self.client.login(username='normal_reader', password='Password123!')
        response = self.client.get('/dashboard/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json().get('error'), 'Forbidden')

    def test_privilege_escalation_prevented_in_profile(self):
        """
        TEST 8:
        Verify a normal user cannot elevate privileges via POST to profile
        (e.g., trying to set is_staff=True, is_superuser=True, or role='super_admin').
        """
        self.client.login(username='normal_reader', password='Password123!')
        response = self.client.post('/accounts/profile/', {
            'name': 'Attacker Name',
            'email': 'reader@example.com',
            'is_staff': 'True',
            'is_superuser': 'True',
            'role': 'super_admin',
        })
        self.normal_user.refresh_from_db()
        self.assertFalse(self.normal_user.is_staff, "User is_staff must NEVER be elevated via profile form")
        self.assertFalse(self.normal_user.is_superuser, "User is_superuser must NEVER be elevated via profile form")
        profile = AuthorProfile.objects.get(user=self.normal_user)
        self.assertNotEqual(profile.role, 'super_admin', "Profile role must NEVER be elevated via profile form")

    def test_public_navbar_contains_no_cms_dashboard_link(self):
        """
        TEST 9:
        Verify public homepage and navbar contain NO direct link to /dashboard/ or 'CMS Dashboard' button.
        """
        # Test as anonymous visitor
        response = self.client.get('/')
        self.assertNotContains(response, 'CMS Dashboard')
        self.assertNotContains(response, 'href="/dashboard/"')
        self.assertNotContains(response, "href='/dashboard/'")

        # Test as logged-in normal user
        self.client.login(username='normal_reader', password='Password123!')
        response = self.client.get('/')
        self.assertNotContains(response, 'CMS Dashboard')
        self.assertNotContains(response, 'href="/dashboard/"')

        # Test as logged-in staff user on the public site
        self.client.login(username='staff_editor', password='Password123!')
        response = self.client.get('/')
        self.assertNotContains(response, 'CMS Dashboard')
        self.assertNotContains(response, 'href="/dashboard/"')

    def test_super_admin_can_add_author_and_assign_role(self):
        """Test Super Admin can create new authors, editors, and assign roles."""
        self.client.login(username='super_admin', password='Password123!')
        response = self.client.post('/dashboard/authors/add/', {
            'username': 'new_journalist',
            'password': 'SecurePassword123!',
            'name': 'Gita Sharma',
            'email': 'gita@example.com',
            'role': 'editor',
            'bio': 'Senior investigative journalist.',
        })
        self.assertEqual(response.status_code, 302)
        new_user = User.objects.filter(username='new_journalist').first()
        self.assertIsNotNone(new_user)
        self.assertTrue(new_user.is_staff)
        self.assertFalse(new_user.is_superuser)
        profile = AuthorProfile.objects.get(user=new_user)
        self.assertEqual(profile.role, 'editor')
        self.assertEqual(profile.name, 'Gita Sharma')

    def test_non_super_admin_cannot_access_user_management(self):
        """Test Editors and normal users cannot add or edit authors (403 Forbidden)."""
        # Editor attempt
        self.client.login(username='staff_editor', password='Password123!')
        response = self.client.get('/dashboard/authors/add/')
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, '403.html')

    def test_super_admin_can_toggle_active_and_delete(self):
        """Test Super Admin can deactivate, activate, and delete user accounts."""
        self.client.login(username='super_admin', password='Password123!')
        editor_profile = AuthorProfile.objects.get(user=self.staff_user)

        # Deactivate
        resp = self.client.post(f'/dashboard/authors/toggle/{editor_profile.id}/')
        self.assertEqual(resp.status_code, 302)
        self.staff_user.refresh_from_db()
        self.assertFalse(self.staff_user.is_active)

        # Activate
        resp = self.client.post(f'/dashboard/authors/toggle/{editor_profile.id}/')
        self.assertEqual(resp.status_code, 302)
        self.staff_user.refresh_from_db()
        self.assertTrue(self.staff_user.is_active)

        # Self-deactivation prevention
        admin_profile = AuthorProfile.objects.get(user=self.admin_user)
        self_resp = self.client.post(f'/dashboard/authors/toggle/{admin_profile.id}/')
        self.assertEqual(self_resp.status_code, 302)
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_active, "Admin must not be able to deactivate own account")


class RoleBasedAccessControlAndWorkflowTests(TestCase):
    """
    Automated test suite verifying:
    1. All 3 roles: Super Admin, Editor, Author.
    2. Article ownership & IDOR vulnerability prevention on every request.
    3. Direct publishing permissions and restrictions for authors.
    4. Full editorial workflow: Draft -> Pending Review -> Changes Requested -> Approved -> Published -> Archived.
    5. Reviewer feedback recording and presentation to the author.
    6. Soft deletion, trash, restore, and permanent purge workflows.
    7. Direct URL access security & HTTP 403 enforcement.
    """
    def setUp(self):
        self.client = Client()

        # 1. Super Admin
        self.superadmin = User.objects.create_superuser(
            username='super_boss',
            email='boss@nepalnewsdaily.com',
            password='AdminPassword123!'
        )
        self.superadmin_profile = AuthorProfile.objects.create(
            user=self.superadmin, name='Super Boss', role='super_admin'
        )

        # 2. Editor
        self.editor = User.objects.create_user(
            username='chief_editor',
            email='editor@nepalnewsdaily.com',
            password='EditorPassword123!',
            is_staff=True
        )
        self.editor_profile = AuthorProfile.objects.create(
            user=self.editor, name='Chief Editor', role='editor'
        )

        # 3. Author 1 (Standard author without direct publish permission)
        self.author1 = User.objects.create_user(
            username='reporter_one',
            email='reporter1@nepalnewsdaily.com',
            password='AuthorPassword123!',
            is_staff=True
        )
        self.author1_profile = AuthorProfile.objects.create(
            user=self.author1, name='Reporter One', role='author', can_publish=False
        )

        # 4. Author 2 (Another author for ownership / IDOR tests)
        self.author2 = User.objects.create_user(
            username='reporter_two',
            email='reporter2@nepalnewsdaily.com',
            password='AuthorPassword123!',
            is_staff=True
        )
        self.author2_profile = AuthorProfile.objects.create(
            user=self.author2, name='Reporter Two', role='author', can_publish=False
        )

        # 5. Author with explicit publishing permission
        self.trusted_author = User.objects.create_user(
            username='trusted_reporter',
            email='trusted@nepalnewsdaily.com',
            password='AuthorPassword123!',
            is_staff=True
        )
        self.trusted_author_profile = AuthorProfile.objects.create(
            user=self.trusted_author, name='Trusted Reporter', role='author', can_publish=True
        )

        # Categories & Tags
        self.category = Category.objects.create(name='Investigation', slug='investigation')
        self.tag = Tag.objects.create(name='National', slug='national')

        # Sample articles
        self.author1_draft = Article.objects.create(
            title='Author 1 Draft Story',
            slug='author-1-draft-story',
            short_description='Draft summary',
            content='Draft content body',
            category=self.category,
            author=self.author1,
            status='draft'
        )
        self.author1_published = Article.objects.create(
            title='Author 1 Published Story',
            slug='author-1-published-story',
            short_description='Published summary',
            content='Published content body',
            category=self.category,
            author=self.author1,
            status='published'
        )
        self.author2_article = Article.objects.create(
            title='Author 2 Private Story',
            slug='author-2-private-story',
            short_description='Author 2 summary',
            content='Author 2 content body',
            category=self.category,
            author=self.author2,
            status='draft'
        )

    # ---------------- 1. ROLE-BASED DASHBOARD ACCESS ----------------

    def test_author_sees_only_own_articles_in_dashboard_list(self):
        """Author's article list view must ONLY return their own articles, never others'."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        response = self.client.get('/dashboard/news/')
        self.assertEqual(response.status_code, 200)
        articles_in_view = list(response.context['page_obj'])
        # Author 1 should see Author 1 articles, NOT Author 2's article
        self.assertIn(self.author1_draft, articles_in_view)
        self.assertIn(self.author1_published, articles_in_view)
        self.assertNotIn(self.author2_article, articles_in_view)

    def test_editor_and_superadmin_see_all_articles(self):
        """Editors and Super Admins must see all articles from all authors."""
        # Editor
        self.client.login(username='chief_editor', password='EditorPassword123!')
        response = self.client.get('/dashboard/news/')
        self.assertEqual(response.status_code, 200)
        articles_in_view = list(response.context['page_obj'])
        self.assertIn(self.author1_draft, articles_in_view)
        self.assertIn(self.author2_article, articles_in_view)
        self.client.logout()

        # Super Admin
        self.client.login(username='super_boss', password='AdminPassword123!')
        response = self.client.get('/dashboard/news/')
        self.assertEqual(response.status_code, 200)
        articles_in_view = list(response.context['page_obj'])
        self.assertIn(self.author1_draft, articles_in_view)
        self.assertIn(self.author2_article, articles_in_view)

    def test_author_statistics_contain_only_own_data(self):
        """Author dashboard index overview must only count their own articles and views."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_articles'], 2)
        self.assertEqual(response.context['published_articles'], 1)
        self.assertEqual(response.context['draft_articles'], 1)
        # Should not reveal other system stats to authors
        self.assertEqual(response.context['total_categories'], 0)
        self.assertEqual(response.context['total_authors'], 0)

    # ---------------- 2. ARTICLE OWNERSHIP & IDOR PROTECTION ----------------

    def test_idor_prevented_author_cannot_edit_other_author_article(self):
        """Author 1 attempting to GET or POST edit Author 2's article MUST return 403 Forbidden."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')

        # GET request to edit page of another author's article
        get_resp = self.client.get(f'/dashboard/news/edit/{self.author2_article.id}/')
        self.assertEqual(get_resp.status_code, 403, "GET to other author's article must return 403 Forbidden")
        self.assertTemplateUsed(get_resp, '403.html')

        # POST request attempting to tamper with another author's article
        post_resp = self.client.post(f'/dashboard/news/edit/{self.author2_article.id}/', {
            'title': 'Compromised by IDOR',
            'category': self.category.id,
            'content': 'Tampered content',
            'status': 'draft',
        })
        self.assertEqual(post_resp.status_code, 403, "POST to other author's article must return 403 Forbidden")
        self.author2_article.refresh_from_db()
        self.assertNotEqual(self.author2_article.title, 'Compromised by IDOR')

    def test_idor_prevented_author_cannot_delete_other_author_article(self):
        """Author 1 attempting to delete Author 2's article MUST return 403 Forbidden."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        resp = self.client.post(f'/dashboard/news/delete/{self.author2_article.id}/')
        self.assertEqual(resp.status_code, 403, "Author must not be able to delete another author's article")
        self.author2_article.refresh_from_db()
        self.assertFalse(self.author2_article.is_deleted, "Article must not be deleted")

    def test_editor_and_superadmin_can_edit_any_article(self):
        """Editor and Super Admin can edit any author's article."""
        self.client.login(username='chief_editor', password='EditorPassword123!')
        resp = self.client.get(f'/dashboard/news/edit/{self.author1_draft.id}/')
        self.assertEqual(resp.status_code, 200)

    # ---------------- 3. PUBLISHING PERMISSIONS ----------------

    def test_author_without_publish_perm_cannot_publish_directly(self):
        """Author without explicit publish permission cannot set status to published (403 Forbidden)."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')

        # Attempt on create
        resp = self.client.post('/dashboard/news/add/', {
            'title': 'Unauthorized Publish Attempt',
            'category': self.category.id,
            'content': 'Breaking news without permission',
            'status': 'published',
        })
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Article.objects.filter(title='Unauthorized Publish Attempt').count(), 0)

        # Attempt on edit
        edit_resp = self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': self.author1_draft.title,
            'category': self.category.id,
            'content': self.author1_draft.content,
            'status': 'published',
        })
        self.assertEqual(edit_resp.status_code, 403)
        self.author1_draft.refresh_from_db()
        self.assertNotEqual(self.author1_draft.status, 'published')

    def test_author_with_explicit_publish_perm_can_publish_directly(self):
        """Author with can_publish=True can publish directly."""
        self.client.login(username='trusted_reporter', password='AuthorPassword123!')
        resp = self.client.post('/dashboard/news/add/', {
            'title': 'Trusted Reporter News',
            'category': self.category.id,
            'content': 'Authorized news story content.',
            'status': 'published',
        })
        self.assertEqual(resp.status_code, 302)
        article = Article.objects.filter(title='Trusted Reporter News').first()
        self.assertIsNotNone(article)
        self.assertEqual(article.status, 'published')

    def test_editor_can_publish_directly(self):
        """Editor role can publish articles directly."""
        self.client.login(username='chief_editor', password='EditorPassword123!')
        resp = self.client.post('/dashboard/news/add/', {
            'title': 'Editor Breaking News',
            'category': self.category.id,
            'content': 'Editor verified news story content.',
            'status': 'published',
        })
        self.assertEqual(resp.status_code, 302)
        article = Article.objects.filter(title='Editor Breaking News').first()
        self.assertIsNotNone(article)
        self.assertEqual(article.status, 'published')

    # ---------------- 4. EDITORIAL WORKFLOW & FEEDBACK ----------------

    def test_full_editorial_workflow_with_feedback(self):
        """
        Verify the complete workflow:
        1. Author creates draft -> submits for review (pending_review)
        2. Editor requests changes with review feedback (changes_requested)
        3. Author sees reviewer feedback on edit form
        4. Author updates content and resubmits (pending_review)
        5. Editor approves article (approved)
        6. Editor publishes article (published)
        7. Editor archives article (archived)
        """
        # Step 1: Author submits draft for review
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': 'Investigative Report on Roads',
            'category': self.category.id,
            'content': 'Draft report on infrastructure...',
            'status': 'pending_review',
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'pending_review')
        self.client.logout()

        # Step 2: Editor reviews and requests changes with feedback
        self.client.login(username='chief_editor', password='EditorPassword123!')
        feedback_text = 'Please verify source citations in paragraph 3 and add quote from Ministry.'
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': self.author1_draft.title,
            'category': self.category.id,
            'content': self.author1_draft.content,
            'review_action': 'request_changes',
            'review_feedback': feedback_text,
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'changes_requested')
        self.assertEqual(self.author1_draft.review_feedback, feedback_text)
        self.assertEqual(self.author1_draft.reviewed_by, self.editor)
        self.assertIsNotNone(self.author1_draft.reviewed_at)
        self.client.logout()

        # Step 3: Author views edit page and sees reviewer feedback
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        edit_page = self.client.get(f'/dashboard/news/edit/{self.author1_draft.id}/')
        self.assertEqual(edit_page.status_code, 200)
        self.assertContains(edit_page, 'Changes Requested')
        self.assertContains(edit_page, feedback_text)

        # Step 4: Author addresses feedback and resubmits for review
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': 'Investigative Report on Roads (Revised)',
            'category': self.category.id,
            'content': 'Revised infrastructure report with verified quotes.',
            'status': 'pending_review',
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'pending_review')
        self.assertEqual(self.author1_draft.title, 'Investigative Report on Roads (Revised)')
        self.client.logout()

        # Step 5: Editor approves the article
        self.client.login(username='chief_editor', password='EditorPassword123!')
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': self.author1_draft.title,
            'category': self.category.id,
            'content': self.author1_draft.content,
            'review_action': 'approve',
            'review_feedback': 'Approved for morning publication.',
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'approved')

        # Step 6: Editor publishes the article
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': self.author1_draft.title,
            'category': self.category.id,
            'content': self.author1_draft.content,
            'review_action': 'publish',
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'published')

        # Step 7: Editor archives the article
        self.client.post(f'/dashboard/news/edit/{self.author1_draft.id}/', {
            'title': self.author1_draft.title,
            'category': self.category.id,
            'content': self.author1_draft.content,
            'review_action': 'archive',
        })
        self.author1_draft.refresh_from_db()
        self.assertEqual(self.author1_draft.status, 'archived')

    # ---------------- 5. DELETION, SOFT DELETE & RECOVERY ----------------

    def test_author_cannot_delete_published_article(self):
        """Author cannot delete their own published article (403 Forbidden)."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        resp = self.client.post(f'/dashboard/news/delete/{self.author1_published.id}/')
        self.assertEqual(resp.status_code, 403)
        self.author1_published.refresh_from_db()
        self.assertFalse(self.author1_published.is_deleted)

    def test_author_can_soft_delete_own_draft(self):
        """Author can soft-delete their own draft article."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        resp = self.client.post(f'/dashboard/news/delete/{self.author1_draft.id}/')
        self.assertEqual(resp.status_code, 302)
        self.author1_draft.refresh_from_db()
        self.assertTrue(self.author1_draft.is_deleted)
        self.assertEqual(self.author1_draft.deleted_by, self.author1)

    def test_editor_can_soft_delete_and_restore_any_article(self):
        """Editor can soft delete published article, and restore it from trash."""
        self.client.login(username='chief_editor', password='EditorPassword123!')

        # Soft delete published article
        del_resp = self.client.post(f'/dashboard/news/delete/{self.author1_published.id}/')
        self.assertEqual(del_resp.status_code, 302)
        self.author1_published.refresh_from_db()
        self.assertTrue(self.author1_published.is_deleted)
        self.assertEqual(self.author1_published.deleted_by, self.editor)

        # Trashed article must NOT appear on public news list
        pub_list = self.client.get('/news/')
        self.assertNotIn(self.author1_published, pub_list.context['page_obj'])
        self.assertNotContains(pub_list, f'/news/{self.author1_published.slug}/')

        # Restore from trash
        restore_resp = self.client.post(f'/dashboard/news/restore/{self.author1_published.id}/')
        self.assertEqual(restore_resp.status_code, 302)
        self.author1_published.refresh_from_db()
        self.assertFalse(self.author1_published.is_deleted)
        self.assertIsNone(self.author1_published.deleted_at)

    def test_only_super_admin_can_permanently_purge_article(self):
        """Only Super Admin can hard delete from trash; Editor receives 403."""
        # Trashed article
        self.author1_draft.soft_delete(user=self.editor)

        # Editor attempt to hard-delete
        self.client.login(username='chief_editor', password='EditorPassword123!')
        ed_resp = self.client.post(f'/dashboard/news/purge/{self.author1_draft.id}/')
        self.assertEqual(ed_resp.status_code, 403, "Editor must not be able to permanently purge")
        self.assertTrue(Article.objects.filter(id=self.author1_draft.id).exists())
        self.client.logout()

        # Super Admin hard-delete
        self.client.login(username='super_boss', password='AdminPassword123!')
        admin_resp = self.client.post(f'/dashboard/news/purge/{self.author1_draft.id}/')
        self.assertEqual(admin_resp.status_code, 302)
        self.assertFalse(Article.objects.filter(id=self.author1_draft.id).exists())

    # ---------------- 6. DIRECT URL ACCESS RESTRICTIONS ----------------

    def test_author_direct_url_access_to_restricted_sections_denied(self):
        """Author accessing categories, tags, media, gallery, settings, or users receives 403."""
        self.client.login(username='reporter_one', password='AuthorPassword123!')
        restricted_urls = [
            '/dashboard/categories/',
            '/dashboard/categories/delete/1/',
            '/dashboard/tags/',
            '/dashboard/tags/delete/1/',
            '/dashboard/media/',
            '/dashboard/gallery/',
            '/dashboard/gallery/add/',
            '/dashboard/videos/',
            '/dashboard/comments/',
            '/dashboard/messages/',
            '/dashboard/subscribers/',
            '/dashboard/breaking/',
            '/dashboard/settings/',
            '/dashboard/authors/',
            '/dashboard/authors/add/',
            '/dashboard/users/',
        ]
        for url in restricted_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Author access to {url} must return 403 Forbidden")
            self.assertTemplateUsed(resp, '403.html')

    def test_editor_direct_url_access_to_user_management_and_settings_denied(self):
        """Editor accessing user management or global settings receives 403."""
        self.client.login(username='chief_editor', password='EditorPassword123!')
        super_admin_only_urls = [
            '/dashboard/settings/',
            '/dashboard/authors/',
            '/dashboard/authors/add/',
            f'/dashboard/authors/edit/{self.author1_profile.id}/',
            f'/dashboard/authors/toggle/{self.author1_profile.id}/',
            f'/dashboard/authors/delete/{self.author1_profile.id}/',
            '/dashboard/users/',
        ]
        for url in super_admin_only_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Editor access to {url} must return 403 Forbidden")
            self.assertTemplateUsed(resp, '403.html')


class DashboardFeatureTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(name='Feature Tests')
        self.editor = User.objects.create_user(
            username='feature_editor',
            email='editor@example.com',
            password='EditorStrongPassword123!',
            is_staff=True,
        )
        AuthorProfile.objects.create(user=self.editor, name='Feature Editor', role='editor', can_publish=True)
        self.author = User.objects.create_user(
            username='feature_author',
            email='author@example.com',
            password='AuthorStrongPassword123!',
            is_staff=True,
        )
        AuthorProfile.objects.create(user=self.author, name='Feature Author', role='author', can_publish=False)
        self.admin = User.objects.create_superuser(
            username='feature_admin',
            email='admin@example.com',
            password='AdminStrongPassword123!',
        )
        AuthorProfile.objects.create(user=self.admin, name='Feature Admin', role='super_admin')

    def local_future_time(self, days=1):
        return timezone.localtime(timezone.now() + timedelta(days=days)).replace(
            second=0, microsecond=0,
        ).strftime('%Y-%m-%dT%H:%M')

    def test_editor_can_schedule_reschedule_and_cancel_article(self):
        self.client.force_login(self.editor)
        first_time = self.local_future_time()
        response = self.client.post(reverse('dashboard:news_add'), {
            'title': 'Scheduled item',
            'short_description': 'A future article',
            'content': '<p>Article body</p>',
            'category': self.category.pk,
            'status': 'scheduled',
            'scheduled_publish_at': first_time,
        })
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(title='Scheduled item')
        self.assertEqual(article.status, 'scheduled')
        self.assertEqual(
            timezone.localtime(article.scheduled_publish_at).strftime('%Y-%m-%dT%H:%M'),
            first_time,
        )

        second_time = self.local_future_time(days=2)
        response = self.client.post(reverse('dashboard:news_edit', args=[article.pk]), {
            'title': article.title,
            'short_description': article.short_description,
            'content': article.content,
            'category': self.category.pk,
            'status': 'scheduled',
            'scheduled_publish_at': second_time,
        })
        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(
            timezone.localtime(article.scheduled_publish_at).strftime('%Y-%m-%dT%H:%M'),
            second_time,
        )

        response = self.client.post(reverse('dashboard:news_edit', args=[article.pk]), {
            'title': article.title,
            'short_description': article.short_description,
            'content': article.content,
            'category': self.category.pk,
            'status': 'draft',
        })
        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.status, 'draft')
        self.assertIsNone(article.scheduled_publish_at)

    def test_authors_cannot_schedule_and_past_schedule_is_rejected(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse('dashboard:news_add'), {
            'title': 'Unauthorized schedule',
            'short_description': 'A future article',
            'content': '<p>Article body</p>',
            'category': self.category.pk,
            'status': 'scheduled',
            'scheduled_publish_at': self.local_future_time(),
        })
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Article.objects.filter(title='Unauthorized schedule').exists())

        self.client.force_login(self.editor)
        response = self.client.post(reverse('dashboard:news_add'), {
            'title': 'Past schedule',
            'short_description': 'A past-dated article',
            'content': '<p>Article body</p>',
            'category': self.category.pk,
            'status': 'scheduled',
            'scheduled_publish_at': timezone.localtime(
                timezone.now() - timedelta(days=1)
            ).strftime('%Y-%m-%dT%H:%M'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.filter(title='Past schedule').exists())

    def test_admin_creation_rejects_weak_passwords(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('dashboard:author_add'), {
            'username': 'weak_password_user',
            'password': '123456',
            'name': 'Weak Password',
            'email': 'weak@example.com',
            'role': 'author',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='weak_password_user').exists())

    def test_super_admin_can_change_editor_username(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse(
            'dashboard:author_edit',
            args=[self.editor.profile.pk],
        ), {
            'username': 'renamed_editor',
            'name': 'Feature Editor',
            'email': 'editor@example.com',
            'role': 'editor',
        })

        self.assertEqual(response.status_code, 302)
        self.editor.refresh_from_db()
        self.assertEqual(self.editor.username, 'renamed_editor')
        self.assertTrue(self.client.login(
            username='renamed_editor',
            password='EditorStrongPassword123!',
        ))

    def test_super_admin_cannot_change_username_to_an_existing_username(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse(
            'dashboard:author_edit',
            args=[self.editor.profile.pk],
        ), {
            'username': self.author.username,
            'name': 'Feature Editor',
            'email': 'editor@example.com',
            'role': 'editor',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already taken')
        self.editor.refresh_from_db()
        self.assertEqual(self.editor.username, 'feature_editor')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_super_admin_can_send_password_reset_email(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse(
            'dashboard:author_send_password_reset',
            args=[self.editor.profile.pk],
        ))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('password-reset/confirm/', mail.outbox[0].body)
        self.assertTrue(DashboardAuditLog.objects.filter(action='password_reset_sent').exists())

    def test_site_settings_save_maps_and_analytics_and_rejects_invalid_id(self):
        self.client.force_login(self.admin)
        site = SiteSetting.get_settings()
        response = self.client.post(reverse('dashboard:site_settings'), {
            'site_name': 'Feature News',
            'google_maps_url': 'https://maps.google.com/?q=Kathmandu',
            'google_site_verification': 'verification-token',
            'google_analytics_id': 'G-ABC123',
        })
        self.assertEqual(response.status_code, 302)
        site.refresh_from_db()
        self.assertEqual(site.google_maps_url, 'https://maps.google.com/?q=Kathmandu')
        self.assertEqual(site.google_analytics_id, 'G-ABC123')
        self.assertTrue(DashboardAuditLog.objects.filter(action='site_settings_updated').exists())

        response = self.client.post(reverse('dashboard:site_settings'), {
            'google_analytics_id': '<script>alert(1)</script>',
        })
        self.assertEqual(response.status_code, 200)
        site.refresh_from_db()
        self.assertEqual(site.google_analytics_id, 'G-ABC123')

