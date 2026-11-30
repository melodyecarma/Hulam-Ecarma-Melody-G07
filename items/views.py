from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import ItemForm
from .models import Category, Item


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
        messages.success(self.request, "Item deleted.")
        return super().form_valid(form)