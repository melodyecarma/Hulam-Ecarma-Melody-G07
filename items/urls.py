from django.urls import path
from . import views

urlpatterns = [
    path("", views.ItemListView.as_view(), name="item_list"),
    path("mine/", views.MyItemListView.as_view(), name="my_items"),
    path("new/", views.ItemCreateView.as_view(), name="item_create"),
    path("<int:pk>/", views.ItemDetailView.as_view(), name="item_detail"),
    path("<int:pk>/edit/", views.ItemUpdateView.as_view(), name="item_update"),
    path("<int:pk>/delete/", views.ItemDeleteView.as_view(), name="item_delete"),
    path("<int:pk>/borrow/", views.request_borrow, name="request_borrow"),
    path("borrowings/", views.MyBorrowingsView.as_view(), name="my_borrowings"),
    path("requests/", views.IncomingRequestsView.as_view(), name="incoming_requests"),
    path("requests/<int:pk>/approve/", views.approve_request, name="approve_request"),
    path("requests/<int:pk>/decline/", views.decline_request, name="decline_request"),
    path("requests/<int:pk>/cancel/", views.cancel_request, name="cancel_request"),
    path("requests/<int:pk>/return/", views.mark_returned, name="mark_returned"),
]