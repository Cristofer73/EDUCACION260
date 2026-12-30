import unittest

from app import create_app
from models import Rol, Usuario, db


class AuthRouteTests(unittest.TestCase):
	def setUp(self):
		self.app = create_app(
			test_config={
				"TESTING": True,
				"SECRET_KEY": "unit-test-secret-key",
				"SQLALCHEMY_DATABASE_URI": "sqlite://",
				"WTF_CSRF_ENABLED": False,
			}
		)
		self.context = self.app.app_context()
		self.context.push()
		db.create_all()
		self.manager_role = Rol(nombre="Gestor")
		self.student_role = Rol(nombre="Estudiante")
		db.session.add_all((self.manager_role, self.student_role))
		db.session.flush()
		self.manager = self._create_user("gestor@example.test", self.manager_role)
		self.student = self._create_user("estudiante@example.test", self.student_role)
		db.session.add_all((self.manager, self.student))
		db.session.commit()
		self.client = self.app.test_client()

	def tearDown(self):
		db.session.remove()
		db.drop_all()
		self.context.pop()

	@staticmethod
	def _create_user(correo, rol, activo=True):
		usuario = Usuario(
			documento=f"DOC-{correo}",
			nombres="Cuenta",
			apellidos="Prueba",
			correo=correo,
			id_rol=rol.id_rol,
			activo=activo,
		)
		usuario.establecer_contrasena("clave-segura-123")
		return usuario

	def test_login_page_is_available(self):
		respuesta = self.client.get("/login")
		self.assertEqual(respuesta.status_code, 200)
		self.assertIn(b"Inicia sesi", respuesta.data)

	def test_protected_manager_page_redirects_anonymous_user(self):
		respuesta = self.client.get("/gestor/")
		self.assertEqual(respuesta.status_code, 302)
		self.assertIn("/login", respuesta.headers["Location"])

	def test_manager_can_authenticate(self):
		respuesta = self.client.post(
			"/login",
			data={"correo": self.manager.correo, "contrasena": "clave-segura-123"},
		)
		self.assertEqual(respuesta.status_code, 302)
		self.assertTrue(respuesta.headers["Location"].endswith("/gestor/"))

	def test_student_cannot_open_manager_area(self):
		self.client.post(
			"/login",
			data={"correo": self.student.correo, "contrasena": "clave-segura-123"},
		)
		respuesta = self.client.get("/gestor/")
		self.assertEqual(respuesta.status_code, 403)

	def test_inactive_user_cannot_authenticate(self):
		inactive = self._create_user("inactivo@example.test", self.student_role, activo=False)
		db.session.add(inactive)
		db.session.commit()
		respuesta = self.client.post(
			"/login",
			data={"correo": inactive.correo, "contrasena": "clave-segura-123"},
		)
		self.assertEqual(respuesta.status_code, 200)
		self.assertIn(b"cuenta inactiva", respuesta.data)

	def test_student_activation_is_blocked_without_credential_setup(self):
		inactive_student = self._create_user("estudiante-inactivo@example.test", self.student_role, activo=False)
		db.session.add(inactive_student)
		db.session.commit()
		self.client.post(
			"/login",
			data={"correo": self.manager.correo, "contrasena": "clave-segura-123"},
		)
		respuesta = self.client.post(f"/gestor/usuarios/{inactive_student.id_usuario}/activar")
		db.session.refresh(inactive_student)
		self.assertEqual(respuesta.status_code, 302)
		self.assertFalse(inactive_student.activo)


if __name__ == "__main__":
	unittest.main()
