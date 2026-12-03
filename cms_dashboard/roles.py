import logging
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

logger = logging.getLogger('cms_dashboard')

ROLE_SUPER_ADMIN = 'super_admin'
ROLE_EDITOR = 'editor'
ROLE_AUTHOR = 'author'

GROUP_SUPER_ADMIN = 'Super Admin'
GROUP_EDITOR = 'Editor'
GROUP_AUTHOR = 'Author'


def get_user_role(user):
    """Return 'super_admin', 'editor', 'author', or None."""
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return ROLE_SUPER_ADMIN
    if hasattr(user, 'profile') and user.profile:
        return user.profile.role
    return None


def can_user_publish(user):
    """
    Check if the user is authorized to publish articles directly.
    - Super Admins and Editors can always publish.
    - Authors can only publish if explicitly granted permission via:
      profile.can_publish or Django permission 'news.can_publish_article'.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = get_user_role(user)
    if role in (ROLE_SUPER_ADMIN, ROLE_EDITOR):
        return True
    if user.has_perm('news.can_publish_article'):
        return True
    if hasattr(user, 'profile') and getattr(user.profile, 'can_publish', False):
        return True
    return False


def can_user_review(user):
    """Check if the user can review, approve, or request changes on articles."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = get_user_role(user)
    if role in (ROLE_SUPER_ADMIN, ROLE_EDITOR):
        return True
    if user.has_perm('news.can_review_article'):
        return True
    return False


def can_user_edit_article(user, article):
    """
    Check if user can view/edit the given article.
    - Super Admin & Editor: Can edit any article.
    - Author: Can edit ONLY their own articles.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = get_user_role(user)
    if role in (ROLE_SUPER_ADMIN, ROLE_EDITOR):
        return True
    if role == ROLE_AUTHOR and article.author_id == user.id:
        return True
    return False


def can_user_delete_article(user, article):
    """
    Check if user can soft-delete the given article:
    - Super Admin & Editor: Can soft-delete any article.
    - Author:
      - Cannot delete another author's article (IDOR protection).
      - Cannot delete published articles.
      - Can delete own unpublished articles (draft, pending_review, changes_requested, approved, archived).
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = get_user_role(user)
    if role in (ROLE_SUPER_ADMIN, ROLE_EDITOR):
        return True
    if role == ROLE_AUTHOR:
        if article.author_id != user.id:
            return False
        if article.status == 'published':
            return False
        return True
    return False


def can_user_restore_article(user, article):
    """
    Check if user can restore a soft-deleted article:
    - Super Admin & Editor: Can restore any article.
    - Author: Can restore their own article, unless it was published and they lack publish permission.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = get_user_role(user)
    if role in (ROLE_SUPER_ADMIN, ROLE_EDITOR):
        return True
    if role == ROLE_AUTHOR and article.author_id == user.id:
        if article.status == 'published' and not can_user_publish(user):
            return False
        return True
    return False


def can_user_hard_delete_article(user, article=None):
    """Permanent purge from database: restricted strictly to Super Admin."""
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or get_user_role(user) == ROLE_SUPER_ADMIN


def setup_roles_and_groups():
    """
    Create or update standard Django Groups and assign appropriate Django Permissions.
    """
    groups_config = {
        GROUP_AUTHOR: [
            ('news', 'article', ['add_article', 'change_article', 'view_article']),
            ('news', 'category', ['view_category']),
            ('news', 'tag', ['view_tag']),
        ],
        GROUP_EDITOR: [
            ('news', 'article', [
                'add_article', 'change_article', 'delete_article', 'view_article',
                'can_publish_article', 'can_review_article', 'can_soft_delete_article', 'can_restore_article'
            ]),
            ('news', 'category', ['add_category', 'change_category', 'delete_category', 'view_category']),
            ('news', 'tag', ['add_tag', 'change_tag', 'delete_tag', 'view_tag']),
            ('media_gallery', 'photogallery', ['add_photogallery', 'change_photogallery', 'delete_photogallery', 'view_photogallery']),
            ('media_gallery', 'galleryimage', ['add_galleryimage', 'change_galleryimage', 'delete_galleryimage', 'view_galleryimage']),
            ('media_gallery', 'video', ['add_video', 'change_video', 'delete_video', 'view_video']),
            ('media_gallery', 'medialibraryitem', ['add_medialibraryitem', 'change_medialibraryitem', 'delete_medialibraryitem', 'view_medialibraryitem']),
            ('user_comments', 'comment', ['add_comment', 'change_comment', 'delete_comment', 'view_comment']),
            ('contact_us', 'contactmessage', ['add_contactmessage', 'change_contactmessage', 'delete_contactmessage', 'view_contactmessage']),
            ('contact_us', 'subscriber', ['add_subscriber', 'change_subscriber', 'delete_subscriber', 'view_subscriber']),
            ('core', 'breakingnews', ['add_breakingnews', 'change_breakingnews', 'delete_breakingnews', 'view_breakingnews']),
        ],
        GROUP_SUPER_ADMIN: [],  # Super admin has all permissions via is_superuser
    }

    created_groups = {}
    for group_name, perms_list in groups_config.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        created_groups[group_name] = group

        if perms_list:
            permissions_to_add = []
            for app_label, model_name, codenames in perms_list:
                try:
                    ct = ContentType.objects.get(app_label=app_label, model=model_name)
                    perms = Permission.objects.filter(content_type=ct, codename__in=codenames)
                    permissions_to_add.extend(perms)
                except ContentType.DoesNotExist:
                    continue
            if permissions_to_add:
                group.permissions.set(permissions_to_add)

    return created_groups


def sync_user_role_and_permissions(user):
    """
    Ensure the user's groups, is_staff, is_superuser, and custom permissions match their AuthorProfile.
    """
    if not user or not user.is_authenticated:
        return

    setup_roles_and_groups()
    role = get_user_role(user)

    author_group = Group.objects.filter(name=GROUP_AUTHOR).first()
    editor_group = Group.objects.filter(name=GROUP_EDITOR).first()
    superadmin_group = Group.objects.filter(name=GROUP_SUPER_ADMIN).first()

    all_groups = [g for g in [author_group, editor_group, superadmin_group] if g is not None]

    # Remove all role groups first
    for g in all_groups:
        user.groups.remove(g)

    publish_perm = Permission.objects.filter(codename='can_publish_article').first()

    if role == ROLE_SUPER_ADMIN:
        user.is_staff = True
        user.is_superuser = True
        if superadmin_group:
            user.groups.add(superadmin_group)
    elif role == ROLE_EDITOR:
        user.is_staff = True
        user.is_superuser = False
        if editor_group:
            user.groups.add(editor_group)
    elif role == ROLE_AUTHOR:
        user.is_staff = True
        user.is_superuser = False
        if author_group:
            user.groups.add(author_group)

        # Grant or revoke explicit publish permission
        can_pub = hasattr(user, 'profile') and getattr(user.profile, 'can_publish', False)
        if publish_perm:
            if can_pub:
                user.user_permissions.add(publish_perm)
            else:
                user.user_permissions.remove(publish_perm)

    user.save()
