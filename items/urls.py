from django.urls import path
from . import views

urlpatterns = [
    path("", views.ItemListView.as_view(), name="item_list"),
    path("mine/", views.MyItemListView.as_view(), name="my_items"),
    path("new/", views.ItemCreateView.as_view(), name="item_create"),
    path("<int:pk>/", views.ItemDetailView.as_view(), name="item_detail"),
    path("<int:pk>/edit/", views.ItemUpdateView.as_view(), name="item_update"),
    path("<int:pk>/delete/", views.ItemDeleteView.as_view(), name="item_delete"),
]