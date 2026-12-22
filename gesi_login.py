"""
gesi_login.py – Inicio de sesión en el nuevo login de GESI
(https://gesiapps.saludcapital.gov.co/#/login).

Lo usan crear_hc, liveValidator y ajustesBot. Si la página de login vuelve
a cambiar, solo hay que ajustar este archivo.

Página nueva (dic-2026). Es una sola tarjeta con "paneles" que se van
activando (div.card-panels__panel[data-active="true"]), así que la URL
puede seguir en #/login aunque ya se haya iniciado sesión:
  1. Panel "access":  input#username, input#password,
                      input#captcha-answer (el código viene en una IMAGEN:
                      lo escribe la persona; caduca en ~60 s),
                      button[type=submit] "Ingresar al Sistema".
  2. Panel "session": "Selección de Aplicación" -> botones
                      .application-picker__option ("GESI Forms",
                      "Talento Humano") y .panel__primary
                      "Iniciar Aplicación" (se habilita al elegir).
  3. (posible) panel "scope": otra selección; si aparece, la hace la
                      persona en Chrome.
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

LOGIN_URL = "https://gesiapps.saludcapital.gov.co/#/login"
APLICACION = "GESI Forms"

_ID_USUARIO = "username"
_ID_CLAVE = "password"
_ID_CODIGO = "captcha-answer"
_BOTON_INGRESAR = (By.XPATH,
                   "//form//button[@type='submit'][contains(., 'Ingresar')]")
_BOTON_INICIAR_APP = (By.CSS_SELECTOR,
                      ".card-panels__panel[data-panel='session'] .panel__primary")

# Devuelve el panel activo de la tarjeta de login ('access', 'session',
# 'scope', ...), 'card' si hay tarjeta sin panel activo, o 'app' si ya no
# hay tarjeta de login (se cargó la aplicación).
_JS_PANEL = """
    const p = document.querySelector('.card-panels__panel[data-active="true"]');
    if (p) return p.dataset.panel || 'card';
    return document.querySelector('.login-card') ? 'card' : 'app';
"""


def _clic_seguro(driver, localizador, timeout=15):
    """Clic para los botones de la tarjeta de login, que se DESLIZA de lado
    al cambiar de panel. Espera a que el botón esté visible, dentro de la
    pantalla y quieto (terminó la animación); si aun así algo lo tapa,
    hace el clic con JavaScript."""
    fin = time.time() + timeout
    ultimo = None
    while time.time() < fin:
        try:
            el = driver.find_element(*localizador)
            r = driver.execute_script("""
                const e = arguments[0], b = e.getBoundingClientRect();
                const dentro = b.width > 0 && b.left >= 0 &&
                               b.right <= window.innerWidth &&
                               b.top >= 0 && b.bottom <= window.innerHeight;
                return [Math.round(b.left), Math.round(b.top), dentro,
                        !e.disabled];""", el)
            pos, dentro, habilitado = (r[0], r[1]), r[2], r[3]
            if dentro and habilitado and pos == ultimo:   # quieto 2 lecturas
                try:
                    el.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", el)
                return
            ultimo = pos if dentro else None
        except Exception:
            ultimo = None
        time.sleep(0.1)
    raise RuntimeError(f"No se pudo pulsar el botón {localizador[1]}")


def panel_activo(driver):
    try:
        return driver.execute_script(_JS_PANEL) or "app"
    except Exception:
        return "card"


def en_login(driver):
    """True mientras se esté en el panel de usuario/contraseña/código."""
    return panel_activo(driver) in ("access", "card")


def abrir_y_llenar(driver, usuario, clave, timeout=30):
    """Abre el login, escribe usuario y contraseña y deja el cursor en el
    campo del código para que la persona lo escriba."""
    driver.get(LOGIN_URL)
    espera = WebDriverWait(driver, timeout, poll_frequency=0.1)

    campo = espera.until(EC.element_to_be_clickable((By.ID, _ID_USUARIO)))
    campo.clear()
    campo.send_keys(usuario)

    campo = driver.find_element(By.ID, _ID_CLAVE)
    campo.clear()
    campo.send_keys(clave)

    try:
        driver.find_element(By.ID, _ID_CODIGO).click()
    except Exception:
        pass


def esperar_codigo(driver, evento_confirmar):
    """Espera a que la persona escriba el código. Termina cuando:
      - pulsa el botón de confirmar de la app (evento_confirmar), o
      - ya pulsó "Ingresar al Sistema" / Enter en Chrome y salió del login.
    """
    while en_login(driver) and not evento_confirmar.is_set():
        time.sleep(0.2)
    evento_confirmar.clear()


def enviar_y_verificar(driver, timeout=30):
    """Pulsa "Ingresar al Sistema" (si la persona no lo hizo ya) y espera a
    salir del panel de login. Si no sale, lanza un error claro."""
    if en_login(driver):
        try:
            WebDriverWait(driver, 5, poll_frequency=0.1).until(
                EC.element_to_be_clickable(_BOTON_INGRESAR)).click()
        except Exception:
            pass  # pudo haberse enviado ya con Enter

    try:
        WebDriverWait(driver, timeout, poll_frequency=0.2).until(
            lambda d: not en_login(d))
    except Exception:
        raise RuntimeError(
            "No se pudo iniciar sesión. Revisa usuario, contraseña o el "
            "código de la imagen (caduca en unos segundos).")


def seleccionar_aplicacion(driver, log=print, nombre=APLICACION, timeout=120):
    """En "Selección de Aplicación" elige `nombre` (GESI Forms), pulsa
    "Iniciar Aplicación" y espera a que cargue la aplicación.
    Si se abre en otra pestaña, cambia a ella."""
    WebDriverWait(driver, 30, poll_frequency=0.1).until(
        lambda d: panel_activo(d) in ("session", "app"))

    if panel_activo(driver) == "session":
        opcion = (By.XPATH,
                  "//button[contains(@class,'application-picker__option')]"
                  f"[.//span[contains(@class,'visually-hidden') and normalize-space()='{nombre}']]")
        # Clic en "GESI Forms" y confirmar que quedó marcado
        # (aria-pressed pasa de "false" a "true"); si no, reintentar.
        for _ in range(3):
            _clic_seguro(driver, opcion)
            try:
                WebDriverWait(driver, 2, poll_frequency=0.1).until(
                    lambda d: d.find_element(*opcion)
                               .get_attribute("aria-pressed") == "true")
                break
            except Exception:
                continue

        pestañas = set(driver.window_handles)
        _clic_seguro(driver, _BOTON_INICIAR_APP)
        log(f"Aplicación '{nombre}' seleccionada.")

        # ¿Se abrió en una pestaña nueva?
        fin = time.time() + 5
        while time.time() < fin:
            nuevas = set(driver.window_handles) - pestañas
            if nuevas:
                driver.switch_to.window(nuevas.pop())
                break
            if panel_activo(driver) != "session":
                break
            time.sleep(0.2)

    # Esperar a que desaparezca la tarjeta de login (aplicación cargada).
    avisado = False
    fin = time.time() + timeout
    while time.time() < fin:
        panel = panel_activo(driver)
        if panel == "app":
            return
        if panel == "scope" and not avisado:
            log("⚠  Completa en Chrome la selección que aparece en pantalla.")
            avisado = True
        time.sleep(0.2)
    raise RuntimeError(
        f"La aplicación '{nombre}' no terminó de cargar. Revisa Chrome.")
