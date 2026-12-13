import re
import unittest

from app import User, create_app, db
from werkzeug.security import generate_password_hash


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-key-not-for-production",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()
        page = self.client.get("/")
        self.csrf_token = re.search(
            r'<meta name="csrf-token" content="([^"]+)"', page.get_data(as_text=True)
        ).group(1)

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def post_json(self, path, payload, csrf=True):
        headers = {"Content-Type": "application/json"}
        if csrf:
            headers["X-CSRFToken"] = self.csrf_token
        return self.client.post(path, json=payload, headers=headers)

    def post_form(self, path, payload, csrf=True):
        if csrf:
            payload["csrf_token"] = self.csrf_token
        return self.client.post(path, data=payload)

    def test_customer_registration_creates_hashed_customer_session(self):
        response = self.post_json(
            "/api/auth/register",
            {
                "role": "customer",
                "name": "Customer",
                "email": "customer@example.test",
                "password": "a-strong-test-password",
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/customer/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/vendor/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)
        user = User.query.filter_by(email="customer@example.test").one()
        self.assertNotEqual(user.password_hash, "a-strong-test-password")
        self.assertEqual(user.role, "customer")

    def test_vendor_waits_for_admin_approval_and_admin_signup_is_blocked(self):
        denied_admin_signup = self.post_json(
            "/api/auth/register",
            {
                "role": "admin",
                "name": "Not an admin",
                "email": "public-admin@example.test",
                "password": "a-strong-test-password",
            },
        )
        self.assertEqual(denied_admin_signup.status_code, 400)

        registration = self.post_json(
            "/api/auth/register",
            {
                "role": "vendor",
                "name": "Vendor",
                "business": "Velsa Decor",
                "services": "Decorations",
                "email": "vendor@example.test",
                "password": "a-strong-test-password",
            },
        )
        self.assertEqual(registration.status_code, 201)
        self.assertEqual(self.client.get("/vendor/dashboard").status_code, 403)
        login = self.post_json(
            "/api/auth/login",
            {
                "role": "vendor",
                "email": "vendor@example.test",
                "password": "a-strong-test-password",
            },
        )
        self.assertEqual(login.status_code, 403)
        vendor = User.query.filter_by(email="vendor@example.test").one()
        self.assertEqual(vendor.status, "pending")

    def test_private_admin_login_is_role_and_status_protected(self):
        admin = User(
            name="Admin",
            email="admin@example.test",
            password_hash=generate_password_hash("a-strong-admin-password"),
            role="admin",
            status="active",
        )
        db.session.add(admin)
        db.session.commit()

        login = self.post_form(
            "/admin/login",
            {
                "email": "admin@example.test",
                "password": "a-strong-admin-password",
            },
        )
        self.assertEqual(login.status_code, 302)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 200)

    def test_disabled_admin_login_is_denied(self):
        admin = User(
            name="Disabled Admin",
            email="disabled-admin@example.test",
            password_hash=generate_password_hash("a-strong-admin-password"),
            role="admin",
            status="disabled",
        )
        db.session.add(admin)
        db.session.commit()
        denied = self.post_form(
            "/admin/login",
            {
                "email": "disabled-admin@example.test",
                "password": "a-strong-admin-password",
            },
        )
        self.assertEqual(denied.status_code, 302)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)

    def test_csrf_is_required_for_authentication_posts(self):
        response = self.post_json(
            "/api/auth/register",
            {
                "role": "customer",
                "name": "Customer",
                "email": "customer@example.test",
                "password": "a-strong-test-password",
            },
            csrf=False,
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
