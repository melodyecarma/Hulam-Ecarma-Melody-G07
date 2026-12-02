from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BorrowRequest, Category, Item

User = get_user_model()
PASSWORD = "Pass#12345"
DT_FORMAT = "%Y-%m-%dT%H:%M"


class BaseTestCase(TestCase):
    def setUp(self):
        self.lender = User.objects.create_user("lender", "lender@example.com", PASSWORD, role="STUDENT")
        self.borrower = User.objects.create_user("borrower", "borrower@example.com", PASSWORD, role="STUDENT")
        self.admin = User.objects.create_user("adminuser", "admin@example.com", PASSWORD, role="ADMIN")
        self.category = Category.objects.create(name="Charger")
        self.item = Item.objects.create(
            owner=self.lender, category=self.category, name="Phone charger"
        )

    def login(self, username):
        self.client.login(username=username, password=PASSWORD)

    def make_request(self, status=BorrowRequest.Status.PENDING, return_due=None):
        return BorrowRequest.objects.create(
            item=self.item, borrower=self.borrower, status=status, return_due=return_due
        )

    def future_str(self, days=2):
        return (timezone.localtime(timezone.now()) + timedelta(days=days)).strftime(DT_FORMAT)

    def past_str(self):
        return (timezone.localtime(timezone.now()) - timedelta(days=1)).strftime(DT_FORMAT)


class LoginRequiredTests(BaseTestCase):
    def test_item_list_requires_login(self):
        response = self.client.get(reverse("item_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_item_create_requires_login(self):
        response = self.client.get(reverse("item_create"))
        self.assertEqual(response.status_code, 302)

    def test_borrow_request_requires_login(self):
        response = self.client.post(reverse("request_borrow", args=[self.item.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(BorrowRequest.objects.count(), 0)


class ItemFormTests(BaseTestCase):
    def item_data(self, **overrides):
        data = {
            "name": "Scientific calculator",
            "category": self.category.pk,
            "description": "Casio fx-991",
            "condition": "GOOD",
            "status": "AVAILABLE",
        }
        data.update(overrides)
        return data

    def test_valid_item_is_saved_with_owner(self):
        self.login("lender")
        response = self.client.post(reverse("item_create"), self.item_data())
        self.assertRedirects(response, reverse("my_items"))
        item = Item.objects.get(name="Scientific calculator")
        self.assertEqual(item.owner, self.lender)

    def test_invalid_item_name_is_rejected(self):
        self.login("lender")
        response = self.client.post(reverse("item_create"), self.item_data(name="ab"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Item.objects.count(), 1)  # only the setUp item

    def test_item_without_category_is_rejected(self):
        self.login("lender")
        response = self.client.post(reverse("item_create"), self.item_data(category=""))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Item.objects.count(), 1)

    def test_status_cannot_be_changed_while_borrowed(self):
        self.item.status = Item.Status.BORROWED
        self.item.save()
        self.login("lender")
        self.client.post(
            reverse("item_update", args=[self.item.pk]),
            self.item_data(name="Phone charger", status="AVAILABLE"),
        )
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Item.Status.BORROWED)


class AccessControlTests(BaseTestCase):
    def test_other_user_cannot_edit_item(self):
        self.login("borrower")
        response = self.client.post(
            reverse("item_update", args=[self.item.pk]),
            {"name": "Hacked", "category": self.category.pk, "condition": "GOOD", "status": "AVAILABLE"},
        )
        self.assertEqual(response.status_code, 403)
        self.item.refresh_from_db()
        self.assertEqual(self.item.name, "Phone charger")

    def test_other_user_cannot_delete_item(self):
        self.login("borrower")
        response = self.client.post(reverse("item_delete", args=[self.item.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Item.objects.filter(pk=self.item.pk).exists())

    def test_owner_can_delete_item(self):
        self.login("lender")
        self.client.post(reverse("item_delete", args=[self.item.pk]))
        self.assertFalse(Item.objects.filter(pk=self.item.pk).exists())

    def test_admin_can_delete_any_item(self):
        self.login("adminuser")
        self.client.post(reverse("item_delete", args=[self.item.pk]))
        self.assertFalse(Item.objects.filter(pk=self.item.pk).exists())

    def test_item_with_borrow_history_is_protected(self):
        self.make_request(status=BorrowRequest.Status.RETURNED)
        self.login("lender")
        self.client.post(reverse("item_delete", args=[self.item.pk]))
        self.assertTrue(Item.objects.filter(pk=self.item.pk).exists())

    def test_unknown_item_returns_404(self):
        self.login("lender")
        response = self.client.get(reverse("item_detail", args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_non_owner_cannot_approve_request(self):
        borrow = self.make_request()
        self.login("borrower")
        response = self.client.post(
            reverse("approve_request", args=[borrow.pk]), {"return_due": self.future_str()}
        )
        self.assertEqual(response.status_code, 404)
        borrow.refresh_from_db()
        self.assertEqual(borrow.status, BorrowRequest.Status.PENDING)

    def test_only_borrower_can_cancel_request(self):
        borrow = self.make_request()
        self.login("lender")
        response = self.client.post(reverse("cancel_request", args=[borrow.pk]))
        self.assertEqual(response.status_code, 404)
        borrow.refresh_from_db()
        self.assertEqual(borrow.status, BorrowRequest.Status.PENDING)


class BorrowWorkflowTests(BaseTestCase):
    def test_student_can_request_available_item(self):
        self.login("borrower")
        response = self.client.post(reverse("request_borrow", args=[self.item.pk]), {"note": "Please"})
        self.assertRedirects(response, reverse("my_borrowings"))
        borrow = BorrowRequest.objects.get()
        self.assertEqual(borrow.borrower, self.borrower)
        self.assertEqual(borrow.status, BorrowRequest.Status.PENDING)

    def test_cannot_borrow_own_item(self):
        self.login("lender")
        self.client.post(reverse("request_borrow", args=[self.item.pk]), {"note": ""})
        self.assertEqual(BorrowRequest.objects.count(), 0)

    def test_admin_cannot_borrow(self):
        self.login("adminuser")
        self.client.post(reverse("request_borrow", args=[self.item.pk]), {"note": ""})
        self.assertEqual(BorrowRequest.objects.count(), 0)

    def test_duplicate_pending_request_is_blocked(self):
        self.make_request()
        self.login("borrower")
        self.client.post(reverse("request_borrow", args=[self.item.pk]), {"note": "again"})
        self.assertEqual(BorrowRequest.objects.count(), 1)

    def test_approval_rejects_past_return_date(self):
        borrow = self.make_request()
        self.login("lender")
        response = self.client.post(
            reverse("approve_request", args=[borrow.pk]), {"return_due": self.past_str()}
        )
        self.assertEqual(response.status_code, 200)
        borrow.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(borrow.status, BorrowRequest.Status.PENDING)
        self.assertEqual(self.item.status, Item.Status.AVAILABLE)

    def test_approval_marks_item_borrowed(self):
        borrow = self.make_request()
        self.login("lender")
        self.client.post(reverse("approve_request", args=[borrow.pk]), {"return_due": self.future_str()})
        borrow.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(borrow.status, BorrowRequest.Status.APPROVED)
        self.assertEqual(self.item.status, Item.Status.BORROWED)

    def test_mark_returned_makes_item_available(self):
        self.item.status = Item.Status.BORROWED
        self.item.save()
        borrow = self.make_request(
            status=BorrowRequest.Status.APPROVED, return_due=timezone.now() + timedelta(days=1)
        )
        self.login("lender")
        self.client.post(reverse("mark_returned", args=[borrow.pk]))
        borrow.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(borrow.status, BorrowRequest.Status.RETURNED)
        self.assertEqual(self.item.status, Item.Status.AVAILABLE)