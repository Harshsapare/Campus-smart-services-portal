
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError


class SuperuserAdminAuthenticationForm(AdminAuthenticationForm):

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not user.is_superuser:
            raise ValidationError(
                "Only the Campus Administrator can access Django Admin.",
                code="not_superuser",
            )
