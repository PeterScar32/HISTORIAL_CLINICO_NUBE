import os
import sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(__file__))
from sesion_e2e import obtener_sesion, abrir_sesion, _post

WEB = os.getenv("WEB", "http://127.0.0.1:8080")
API = os.getenv("API", "http://127.0.0.1:8000")
CAPTURAS = os.getenv("CAPTURAS", "")
CI = "9999561"
NOMBRE = "JULIA PAPELERA " + "".join(chr(65 + int(c)) for c in str(__import__("time").time_ns())[-6:])
errores = []
SESION = obtener_sesion("mecondarco", "temporal-1", "clave-medico-1")
SUPER = obtener_sesion("knoya", "temporal-2", "clave-super-1")


def ok(cond, msg):
    print(("OK   " if cond else "FALLA") + " " + msg)
    if not cond:
        errores.append(msg)


def captura(page, nombre):
    if CAPTURAS:
        page.screenshot(path=os.path.join(CAPTURAS, nombre + ".png"))


def panel_a_la_derecha(page):
    caja = page.locator(".pl-panel").bounding_box()
    ancho = page.viewport_size["width"]
    return caja and abs(caja["x"] + caja["width"] - ancho) < 2 and caja["y"] == 0 and caja["x"] > ancho / 3


with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page(viewport={"width": 1366, "height": 768})

    def config(route):
        body = open("config.js", encoding="utf-8").read().replace("https://historial-clinico-nube-asa8.onrender.com", API)
        route.fulfill(status=200, content_type="application/javascript", body=body)

    page.route("**/config.js*", config)
    page.route("https://cdn.tailwindcss.com/**", lambda r: r.fulfill(status=200, body=""))
    dialogos = []
    page.on("dialog", lambda d: (dialogos.append(d.message), d.accept(CI) if d.type == "prompt" else d.accept()))
    page.on("pageerror", lambda e: errores.append("JS: " + str(e)))
    abrir_sesion(page, WEB, SESION)

    p = _post("/pacientes/", {"nombre": "Pedro", "apellido": "Oculto Ficticio", "ci": CI}, SESION["token"])
    _post("/evaluaciones/", {"paciente_id": p["id"], "tipo": "PERIODICO", "empresa": "Empresa Ficticia"}, SESION["token"])
    page.goto(f"{WEB}/lista_historial.html")
    page.wait_for_selector(f"#listaPacientes >> text={CI}")
    ok(page.locator(".btn-borrar").count() == 0 and page.locator(".btn-ocultar").count() == 0, "el médico no ve botones para eliminar ni ocultar")

    s = b.new_page(viewport={"width": 1366, "height": 768})
    s.route("**/config.js*", config)
    s.route("https://cdn.tailwindcss.com/**", lambda r: r.fulfill(status=200, body=""))
    s.on("dialog", lambda d: (dialogos.append(d.message), d.accept()))
    s.on("pageerror", lambda e: errores.append("JS: " + str(e)))
    abrir_sesion(s, WEB, SUPER)
    s.goto(f"{WEB}/lista_historial.html")
    s.wait_for_selector(f"#listaPacientes >> text={CI}")
    ok(s.is_visible("#filtro-estado"), "el súper usuario ve el filtro de pacientes activos y ocultos")
    s.locator(f"#listaPacientes tr:has-text('{CI}') .btn-ocultar").click()
    s.wait_for_selector(f"#listaPacientes tr:has-text('{CI}')", state="detached")
    ok(any("No se borra ningún dato" in m for m in dialogos), "ocultar pide confirmación y aclara que no se borran datos")
    captura(s, "p01_paciente_ocultado")
    s.select_option("#filtro-estado", "ocultos")
    s.wait_for_selector(f"#listaPacientes tr:has-text('{CI}') .etiqueta-oculto")
    ok(True, "el filtro «Ocultos» muestra al paciente con la etiqueta OCULTO")
    captura(s, "p02_filtro_ocultos")
    page.reload()
    page.wait_for_selector("#listaPacientes tr")
    page.wait_for_timeout(800)
    ok(page.locator(f"#listaPacientes tr:has-text('{CI}')").count() == 0, "los demás usuarios ya no ven al paciente oculto")
    s.locator(f"#listaPacientes tr:has-text('{CI}') .btn-ocultar").click()
    s.wait_for_selector(f"#listaPacientes tr:has-text('{CI}')", state="detached")
    s.select_option("#filtro-estado", "activos")
    s.wait_for_selector(f"#listaPacientes >> text={CI}")
    ok(True, "el súper usuario vuelve a mostrar al paciente")
    tema = s.locator("#btn-tema")
    ok(tema.is_visible() and "Modo día" in tema.inner_text(), "la barra tiene el botón de modo día")
    tema.click()
    ok(s.evaluate("document.documentElement.classList.contains('tema-claro')") and "Modo noche" in tema.inner_text(), "el modo día se activa")
    captura(s, "p03_modo_dia")
    s.reload()
    s.wait_for_selector("#btn-tema")
    ok(s.evaluate("document.documentElement.classList.contains('tema-claro')"), "el modo elegido se recuerda al recargar")
    s.click("#btn-tema")
    ok(not s.evaluate("document.documentElement.classList.contains('tema-claro')"), "se vuelve al modo noche")
    s.goto(f"{WEB}/lista_personal.html")
    s.wait_for_selector("#tabla tr:has-text('KARLA NOYA') .rol.super")
    ok(True, "el personal muestra la etiqueta SÚPER USUARIO en la cuenta de Karla")
    ok(s.locator("#tabla tr:has-text('KARLA NOYA') .btn-eliminar-personal").count() == 0, "no se ofrece eliminar a la súper usuaria")
    s.close()

    u = _post("/auth/usuarios", {"nombre": NOMBRE, "rol": "ESPECIALISTA", "especialidad": "Cardiología", "fichas_permitidas": ["cardiologia"]}, SESION["token"])
    page.goto(f"{WEB}/lista_personal.html")
    fila = page.locator(f"#tabla tr:has-text('{NOMBRE}')")
    fila.wait_for()
    captura(page, "p02_personal_boton_eliminar")
    fila.locator(".btn-eliminar-personal").click()
    page.wait_for_selector(f"#tabla tr:has-text('{NOMBRE}')", state="detached")
    ok(any("papelera" in m for m in dialogos), "eliminar personal pide confirmación")
    ok(page.locator(".btn-eliminar-personal").count() >= 1 and page.locator("#tabla tr:has-text('MARÍA ELENA CONDARCO') .btn-eliminar-personal").count() == 0,
       "no se ofrece eliminar al propio usuario")
    page.click("#btn-papelera-personal")
    page.wait_for_selector(f"#filasPapelera >> text={NOMBRE}")
    page.wait_for_timeout(400)
    ok(panel_a_la_derecha(page), "la papelera de personal se abre como panel a la derecha")
    ok(u["usuario"] in page.inner_text(".pl-panel") and "ESPECIALISTA" in page.inner_text(".pl-panel"), "muestra usuario y rol del personal eliminado")
    captura(page, "p03_papelera_personal")
    page.locator(f"#filasPapelera .pl-item:has-text('{NOMBRE}') .pl-restaurar").click()
    page.wait_for_selector(f"#filasPapelera .pl-restaurado >> text={NOMBRE}")
    ok(page.locator(f"#tabla tr:has-text('{NOMBRE}')").count() == 1, "el personal restaurado vuelve a la lista")
    captura(page, "p04_personal_restaurado")
    page.click(".pl-cerrar")
    page.wait_for_selector(".pl-panel", state="detached")

    m = b.new_page(viewport={"width": 390, "height": 844})
    m.route("**/config.js*", config)
    m.route("https://cdn.tailwindcss.com/**", lambda r: r.fulfill(status=200, body=""))
    abrir_sesion(m, WEB, SESION)
    m.goto(f"{WEB}/lista_personal.html")
    m.click("#btn-papelera-personal")
    m.wait_for_selector("#filasPapelera")
    m.wait_for_timeout(400)
    c = m.locator(".pl-panel").bounding_box()
    ok(c["x"] >= 0 and c["width"] <= 390, "en el celular el panel ocupa el ancho de la pantalla")
    captura(m, "p05_papelera_celular")
    b.close()

print("\nERRORES:", errores if errores else "ninguno")
sys.exit(1 if errores else 0)
