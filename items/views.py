from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import ApproveRequestForm, BorrowRequestForm, ItemForm
from .models import BorrowRequest, Category, Item


class OwnerOrAdminMixin(UserPassesTestMixin):
    """Only the item's owner or an ADMIN can edit/delete."""

    def test_func(self):
        item = self.get_object()
        user = self.request.user
        return item.owner == user or user.role == "ADMIN"


class ItemListView(LoginRequiredMixin, ListView):
    model = Item
    template_name = "items/item_list.html"
    context_object_name = "items"

    def get_queryset(self):
        qs = Item.objects.select_related("owner", "category")
        q = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "")
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        if category:
            qs = qs.filter(category_id=category)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        context["q"] = self.request.GET.get("q", "")
        context["selected_category"] = self.request.GET.get("category", "")
        return context


class MyItemListView(LoginRequiredMixin, ListView):
    model = Item
    template_name = "items/my_items.html"
    context_object_name = "items"

    def get_queryset(self):
        return Item.objects.filter(owner=self.request.user).select_related("category")


class ItemDetailView(LoginRequiredMixin, DetailView):
    model = Item
    template_name = "items/item_detail.html"


class ItemCreateView(LoginRequiredMixin, CreateView):
    model = Item
    form_class = ItemForm
    template_name = "items/item_form.html"
    success_url = reverse_lazy("my_items")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, "Item posted successfully.")
        return super().form_valid(form)


class ItemUpdateView(LoginRequiredMixin, OwnerOrAdminMixin, UpdateView):
    model = Item
    form_class = ItemForm
    template_name = "items/item_form.html"
    success_url = reverse_lazy("my_items")

    def form_valid(self, form):
        messages.success(self.request, "Item updated successfully.")
        return super().form_valid(form)


class ItemDeleteView(LoginRequiredMixin, OwnerOrAdminMixin, DeleteView):
    model = Item
    template_name = "items/item_confirm_delete.html"
    success_url = reverse_lazy("my_items")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "This item has borrow history and can't be deleted. "
                "Set its status to Unavailable instead.",
            )
            return redirect("my_items")
        messages.success(self.request, "Item deleted.")
        return response

@login_required
def request_borrow(request, pk):
    item = get_object_or_404(Item, pk=pk)

    if request.user.role != "STUDENT":
        messages.error(request, "Only students can borrow items.")
        return redirect("item_detail", pk=pk)

    if item.owner == request.user:
        messages.error(request, "You can't borrow your own item.")
        return redirect("item_detail", pk=pk)
    if item.status != Item.Status.AVAILABLE:
        messages.error(request, "This item is not available right now.")
        return redirect("item_detail", pk=pk)
    if BorrowRequest.objects.filter(
        item=item, borrower=request.user, status=BorrowRequest.Status.PENDING
    ).exists():
        messages.error(request, "You already have a pending request for this item.")
        return redirect("my_borrowings")

    if request.method == "POST":
        form = BorrowRequestForm(request.POST)
        if form.is_valid():
            borrow = form.save(commit=False)
            borrow.item = item
            borrow.borrower = request.user
            try:
                borrow.save()
            except IntegrityError:
                messages.error(request, "You already have a pending request for this item.")
                return redirect("my_borrowings")
            messages.success(request, "Borrow request sent to the lender.")
            return redirect("my_borrowings")
    else:
        form = BorrowRequestForm()
    return render(request, "items/request_form.html", {"form": form, "item": item})


class MyBorrowingsView(LoginRequiredMixin, ListView):
    model = BorrowRequest
    template_name = "items/my_borrowings.html"
    context_object_name = "requests"

    def get_queryset(self):
        return BorrowRequest.objects.filter(borrower=self.request.user).select_related(
            "item", "item__owner"
        )


class IncomingRequestsView(LoginRequiredMixin, ListView):
    model = BorrowRequest
    template_name = "items/incoming_requests.html"
    context_object_name = "requests"

    def get_queryset(self):
        return BorrowRequest.objects.filter(item__owner=self.request.user).select_related(
            "item", "borrower"
        )


@login_required
def approve_request(request, pk):
    # Only the item's owner can reach this (others get a 404)
    borrow = get_object_or_404(
        BorrowRequest.objects.select_related("item"), pk=pk, item__owner=request.user
    )
    if borrow.status != BorrowRequest.Status.PENDING:
        messages.error(request, "This request is no longer pending.")
        return redirect("incoming_requests")
    if borrow.item.status != Item.Status.AVAILABLE:
        messages.error(request, "This item is not available to lend right now.")
        return redirect("incoming_requests")

    form = ApproveRequestForm(request.POST or None, instance=borrow)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            borrow = form.save(commit=False)
            borrow.status = BorrowRequest.Status.APPROVED
            borrow.save()
            borrow.item.status = Item.Status.BORROWED
            borrow.item.save()
            # Other pending requests for this item can no longer be fulfilled
            BorrowRequest.objects.filter(
                item=borrow.item, status=BorrowRequest.Status.PENDING
            ).exclude(pk=borrow.pk).update(status=BorrowRequest.Status.DECLINED)
        messages.success(request, "Request approved. The borrower can now see the return date.")
        return redirect("incoming_requests")
    return render(request, "items/approve_form.html", {"form": form, "borrow": borrow})


@login_required
@require_POST
def decline_request(request, pk):
    borrow = get_object_or_404(BorrowRequest, pk=pk, item__owner=request.user)
    if borrow.status != BorrowRequest.Status.PENDING:
        messages.error(request, "This request is no longer pending.")
    else:
        borrow.status = BorrowRequest.Status.DECLINED
        borrow.save()
        messages.success(request, "Request declined.")
    return redirect("incoming_requests")


@login_required
@require_POST
def cancel_request(request, pk):
    borrow = get_object_or_404(BorrowRequest, pk=pk, borrower=request.user)
    if borrow.status != BorrowRequest.Status.PENDING:
        messages.error(request, "Only pending requests can be cancelled.")
    else:
        borrow.status = BorrowRequest.Status.CANCELLED
        borrow.save()
        messages.success(request, "Request cancelled.")
    return redirect("my_borrowings")


@login_required
@require_POST
def mark_returned(request, pk):
    borrow = get_object_or_404(
        BorrowRequest.objects.select_related("item"), pk=pk, item__owner=request.user
    )
    if borrow.status != BorrowRequest.Status.APPROVED:
        messages.error(request, "Only approved (active) borrows can be marked as returned.")
        return redirect("incoming_requests")
    with transaction.atomic():
        borrow.status = BorrowRequest.Status.RETURNED
        borrow.returned_at = timezone.now()
        borrow.save()
        borrow.item.status = Item.Status.AVAILABLE
        borrow.item.save()
    messages.success(request, "Item marked as returned and available again.")
    return redirect("incoming_requests")