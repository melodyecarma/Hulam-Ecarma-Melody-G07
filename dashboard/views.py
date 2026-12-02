from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect
from django.views.generic import TemplateView
from accounts.models import CustomUser
from datetime import timedelta
from django.utils import timezone
from items.models import BorrowRequest, Item


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    required_role = None

    def test_func(self):
        return self.request.user.role == self.required_role

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "You don't have permission to open that page.")
        return redirect("dashboard_redirect")


@login_required
def dashboard_redirect(request):
    if request.user.role == CustomUser.Role.ADMIN:
        return redirect("admin_dashboard")
    return redirect("student_dashboard")


class StudentDashboardView(RoleRequiredMixin, TemplateView):
    template_name = "dashboard/student_dashboard.html"
    required_role = CustomUser.Role.STUDENT

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        now = timezone.now()
        soon = now + timedelta(hours=24)

        active = BorrowRequest.objects.filter(
            borrower=user, status=BorrowRequest.Status.APPROVED
        ).select_related("item", "item__owner")

        context["overdue"] = active.filter(return_due__lt=now)
        context["due_soon"] = active.filter(return_due__gte=now, return_due__lte=soon)
        context["active_borrows"] = active.filter(return_due__gt=soon)
        context["pending_incoming"] = BorrowRequest.objects.filter(
            item__owner=user, status=BorrowRequest.Status.PENDING
        ).count()
        context["lent_overdue"] = BorrowRequest.objects.filter(
            item__owner=user, status=BorrowRequest.Status.APPROVED, return_due__lt=now
        ).select_related("item", "borrower")
        return context


class AdminDashboardView(RoleRequiredMixin, TemplateView):
    template_name = "dashboard/admin_dashboard.html"
    required_role = CustomUser.Role.ADMIN

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["users"] = CustomUser.objects.order_by("-date_joined")
        context["total_items"] = Item.objects.count()
        context["borrowed_items"] = Item.objects.filter(status=Item.Status.BORROWED).count()
        context["pending_requests"] = BorrowRequest.objects.filter(
            status=BorrowRequest.Status.PENDING
        ).count()
        context["overdue_borrows"] = BorrowRequest.objects.filter(
            status=BorrowRequest.Status.APPROVED, return_due__lt=timezone.now()
        ).count()
        context["recent_items"] = Item.objects.select_related("owner", "category")[:5]
        return context