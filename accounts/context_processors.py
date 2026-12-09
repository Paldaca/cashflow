from accounts.models import Profile, SystemUpdateNotice
from CashFlow.debug import debug_event

def user_permissions(request):
    context = {
        'user_is_viewer': False,
        'user_is_editor': False,
        'user_role': None,
    }
    
    if request.user.is_authenticated:
        try:
            profile = request.user.profile
        except Profile.DoesNotExist:
            profile, _ = Profile.objects.get_or_create(user=request.user)
        
        profile_role = (profile.edit or "").strip()
        context['user_role'] = profile_role
        # Un superusuario NUNCA es visor, siempre tiene todos los permisos
        if request.user.is_superuser:
            context['user_is_viewer'] = False
            context['user_is_editor'] = True
        else:
            context['user_is_viewer'] = (profile_role.lower() == 'viewer')
            context['user_is_editor'] = (profile_role.lower() == 'editor')
        
        debug_event(
            "context_processor.permissions",
            user=request.user.username,
            role=profile.edit,
            is_viewer=context['user_is_viewer']
        )
        
    return context


def system_update_toast(request):
    """Expone el aviso de actualización vigente si el usuario regular aún no lo cerró."""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated or user.is_superuser:
        return {}

    notice = (
        SystemUpdateNotice.objects.filter(is_active=True)
        .exclude(dismissals__user=user)
        .order_by('-created_at', '-id')
        .first()
    )
    return {'system_update_notice': notice}
