import threading
import time
from pathlib import Path
from datetime import datetime, timedelta
from openpyxl import load_workbook

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

try:
    import gesi_login
except ImportError:  # ejecutado directo (python crear_hc/crear.py)
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    import gesi_login


def crear_driver_chrome(options):
    """Crea el driver de Chrome usando Selenium Manager (detecta la version
    instalada de Chrome y descarga el ChromeDriver correcto). Si falla,
    recurre a webdriver_manager como respaldo."""
    try:
        return webdriver.Chrome(options=options)
    except Exception as e_sm:
        try:
            return webdriver.Chrome(
                service=Service(ChromeDriverManager().install()), options=options)
        except Exception:
            raise e_sm
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    StaleElementReferenceException, ElementClickInterceptedException)

import customtkinter as ctk
from tkinter import filedialog, messagebox

# ── Paleta azul cobalto ────────────────────────────────────────────────────────
C = {
    "bg":           ("#F4F7FB", "#0B1220"),
    "sidebar":      ("#FFFFFF", "#080F1C"),
    "card":         ("#FFFFFF", "#0F1A2E"),
    "card2":        ("#F0F5FF", "#111D30"),
    "accent":       ("#1B6ECC", "#4A9EE8"),
    "accent_soft":  ("#EBF3FF", "#0D2040"),
    "btn":          ("#1B6ECC", "#3B8DD4"),
    "btn_hover":    ("#1558A8", "#2A78C0"),
    "btn2":         ("#E8F0FE", "#142236"),
    "btn2_hover":   ("#D4E4FC", "#1B3050"),
    "success":      ("#0F7B4F", "#2ECC8A"),
    "danger":       ("#C0392B", "#E05555"),
    "text1":        ("#0A1628", "#EDF2FF"),
    "text2":        ("#3B5070", "#7EA8D4"),
    "text3":        ("#6B85A0", "#3D6080"),
    "border":       ("#D8E5F5", "#162035"),
    "divider":      ("#E8EFF8", "#111D2E"),
    "log_bg":       ("#F8FAFF", "#070E1A"),
    "log_fg":       ("#1B3A6B", "#4A9EE8"),
}

def _divider(parent, px=0, py=4):
    ctk.CTkFrame(parent, height=1, fg_color=C["divider"],
                 corner_radius=0).pack(fill="x", padx=px, pady=py)

def _section_lbl(parent, text):
    ctk.CTkLabel(parent, text=text.upper(),
                 font=ctk.CTkFont("Consolas", 9),
                 text_color=C["text3"]).pack(anchor="w", padx=0, pady=(14, 4))


class GesiApp(ctk.CTkFrame):
    def __init__(self, master=None):
        super().__init__(master, fg_color=C["bg"])

        # ── Estado interno (sin cambios) ──
        self.nombres         = None
        self.driver          = None
        self.captcha_listo   = threading.Event()
        self.confirmacion_si = threading.Event()
        self.start_time      = None

        self._build()

    # ── Layout principal ──────────────────────────────────────────────────────
    def _build(self):
        # 1. Topbar con logo + credenciales + controles
        self._build_topbar()

        # Divisor
        ctk.CTkFrame(self, height=1, fg_color=C["border"],
                     corner_radius=0).pack(fill="x")

        # 2. Área de contenido — ocupa todo el ancho restante
        self._build_main()

    # ── Topbar horizontal ─────────────────────────────────────────────────────
    def _build_topbar(self):
        # Altura fija: pack_propagate(False) impide que los hijos la expandan
        tb = ctk.CTkFrame(self, fg_color=C["sidebar"],
                          height=52, corner_radius=0)
        tb.pack(fill="x")
        tb.pack_propagate(False)

        # ── Credenciales ──────────────────────────────────────────────────────
        self._saved_user, self._saved_pass = "", ""
        try:
            from credentials_store import cargar_credenciales, credenciales_guardadas
            if credenciales_guardadas():
                self._saved_user, self._saved_pass = cargar_credenciales()
        except Exception:
            pass

        _tiene_guardadas = bool(self._saved_user)
        self._usar_guardadas = ctk.BooleanVar(value=_tiene_guardadas)

        if _tiene_guardadas:
            tog = ctk.CTkFrame(tb, fg_color="transparent")
            tog.pack(side="left", padx=(16, 8))
            ctk.CTkLabel(tog, text="Credenciales",
                         font=ctk.CTkFont("Segoe UI", 9),
                         text_color=C["text3"]).pack(anchor="w")
            ctk.CTkSwitch(tog, text="Guardadas",
                          variable=self._usar_guardadas,
                          fg_color=C["card2"], progress_color=C["btn"],
                          button_color=C["accent"], button_hover_color=C["btn_hover"],
                          font=ctk.CTkFont("Segoe UI", 9),
                          text_color=C["text2"],
                          width=36, height=18,
                          command=self._toggle_credenciales).pack()

        # Usuario
        u_col = ctk.CTkFrame(tb, fg_color="transparent")
        u_col.pack(side="left", padx=((0 if _tiene_guardadas else 16), 8))
        ctk.CTkLabel(u_col, text="Usuario",
                     font=ctk.CTkFont("Segoe UI", 9),
                     text_color=C["text3"]).pack(anchor="w")
        self.user_var = ctk.StringVar(value=self._saved_user if _tiene_guardadas else "")
        self._entry_user = ctk.CTkEntry(u_col, textvariable=self.user_var,
                     placeholder_text="usuario@dominio.com",
                     fg_color=C["card2"], border_color=C["border"],
                     text_color=C["text1"],
                     font=ctk.CTkFont("Segoe UI", 11),
                     width=180, height=28)
        self._entry_user.pack()
        if _tiene_guardadas:
            self._entry_user.configure(state="disabled")

        # Contraseña
        p_col = ctk.CTkFrame(tb, fg_color="transparent")
        p_col.pack(side="left", padx=(0, 0))
        ctk.CTkLabel(p_col, text="Contraseña",
                     font=ctk.CTkFont("Segoe UI", 9),
                     text_color=C["text3"]).pack(anchor="w")
        self.pass_var = ctk.StringVar(value=self._saved_pass if _tiene_guardadas else "")
        self._entry_pass = ctk.CTkEntry(p_col, textvariable=self.pass_var,
                     placeholder_text="••••••••",
                     show="•",
                     fg_color=C["card2"], border_color=C["border"],
                     text_color=C["text1"],
                     font=ctk.CTkFont("Segoe UI", 11),
                     width=150, height=28)
        self._entry_pass.pack()
        if _tiene_guardadas:
            self._entry_pass.configure(state="disabled")

        # Divisor vertical
        ctk.CTkFrame(tb, width=1, fg_color=C["border"],
                     corner_radius=0).pack(side="left", fill="y",
                                           padx=14, pady=10)

        # ── Botones de control ────────────────────────────────────────────────
        ctrl = ctk.CTkFrame(tb, fg_color="transparent")
        ctrl.pack(side="left")
        ctk.CTkLabel(ctrl, text="Control",
                     font=ctk.CTkFont("Segoe UI", 9),
                     text_color=C["text3"]).pack(anchor="w")

        btns = ctk.CTkFrame(ctrl, fg_color="transparent")
        btns.pack()

        self.btn_captcha = ctk.CTkButton(
            btns, text="✔  Confirmar Captcha",
            fg_color=C["btn2"], hover_color=C["btn2_hover"],
            text_color=C["text2"],
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            width=155, height=28, state="disabled",
            command=self.captcha_listo.set)
        self.btn_captcha.pack(side="left", padx=(0, 6))

        self.btn_proceso_si = ctk.CTkButton(
            btns, text="▶  Iniciar",
            fg_color=C["btn"], hover_color=C["btn_hover"],
            text_color="white",
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            width=100, height=28, state="disabled",
            command=self.confirmacion_si.set)
        self.btn_proceso_si.pack(side="left")

        # ── Badge de estado ───────────────────────────────────────────────────
        self._status_badge = ctk.CTkFrame(tb, fg_color=C["accent_soft"],
                                           corner_radius=6)
        self._status_badge.pack(side="right", padx=16)
        self._status_lbl = ctk.CTkLabel(
            self._status_badge, text="En espera",
            font=ctk.CTkFont("Consolas", 9),
            text_color=C["accent"])
        self._status_lbl.pack(padx=10, pady=4)

    # ── Panel principal ───────────────────────────────────────────────────────
    def _build_main(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                         scrollbar_button_color=C["border"])
        scroll.pack(fill="both", expand=True, padx=20, pady=16)

        self._file_card(scroll)
        self._progress_card(scroll)
        self._log_card(scroll)

        self.btn_action = ctk.CTkButton(
            scroll, text="▶  Inicializar motor de automatización",
            fg_color=C["btn"], hover_color=C["btn_hover"],
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            height=42, corner_radius=8,
            command=self.start_thread)
        self.btn_action.pack(fill="x", pady=(4, 8))

    # ── Tarjeta: selector de archivo ──────────────────────────────────────────
    def _file_card(self, parent):
        card = ctk.CTkFrame(parent, fg_color=C["card"],
                            border_color=C["border"], border_width=1,
                            corner_radius=8, height=46)
        card.pack(fill="x", pady=(0, 8))
        card.pack_propagate(False)

        ctk.CTkFrame(card, width=3, fg_color=C["accent"],
                     corner_radius=0).pack(side="left", fill="y")

        self.btn_file = ctk.CTkButton(
            card,
            text="📂  Seleccionar base de datos Excel (.xlsx)",
            fg_color="transparent", hover_color=C["card2"],
            text_color=C["text2"],
            font=ctk.CTkFont("Segoe UI", 11),
            anchor="w",
            command=self.seleccionar_archivo)
        self.btn_file.pack(side="left", fill="both", expand=True, padx=6)

    # ── Tarjeta: progreso ─────────────────────────────────────────────────────
    def _progress_card(self, parent):
        card = ctk.CTkFrame(parent, fg_color=C["card"],
                            border_color=C["border"], border_width=1,
                            corner_radius=8)
        card.pack(fill="x", pady=(0, 8))

        ctk.CTkFrame(card, height=2, fg_color=C["accent"],
                     corner_radius=0).pack(fill="x")

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x", pady=(0, 6))

        self.lbl_progress = ctk.CTkLabel(
            row, text="Progreso: 0%",
            font=ctk.CTkFont("Consolas", 10, "bold"),
            text_color=C["text1"])
        self.lbl_progress.pack(side="left")

        self.lbl_eta = ctk.CTkLabel(
            row, text="ETA: --:--:--",
            font=ctk.CTkFont("Consolas", 10),
            text_color=C["text2"])
        self.lbl_eta.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            inner,
            fg_color=C["card2"],
            progress_color=C["accent"],
            height=6, corner_radius=3)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x")

    # ── Tarjeta: log ──────────────────────────────────────────────────────────
    def _log_card(self, parent):
        card = ctk.CTkFrame(parent, fg_color=C["card"],
                            border_color=C["border"], border_width=1,
                            corner_radius=8)
        card.pack(fill="x", pady=(0, 8))

        ctk.CTkFrame(card, height=2, fg_color=C["card2"],
                     corner_radius=0).pack(fill="x")

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(8, 4))
        ctk.CTkLabel(header, text="LOG DEL SISTEMA",
                     font=ctk.CTkFont("Consolas", 9),
                     text_color=C["text3"]).pack(side="left")

        self.txt_log = ctk.CTkTextbox(
            card,
            fg_color=C["log_bg"],
            border_width=0,
            font=ctk.CTkFont("Consolas", 10),
            text_color=C["log_fg"],
            corner_radius=0,
            height=200)
        self.txt_log.pack(fill="x")
        self.txt_log.configure(state="disabled")

    # ── Helpers UI ────────────────────────────────────────────────────────────
    def _toggle_credenciales(self):
        if self._usar_guardadas.get():
            self.user_var.set(self._saved_user)
            self.pass_var.set(self._saved_pass)
            self._entry_user.configure(state="disabled")
            self._entry_pass.configure(state="disabled")
        else:
            self.user_var.set("")
            self.pass_var.set("")
            self._entry_user.configure(state="normal")
            self._entry_pass.configure(state="normal")

    def _set_status(self, text, color_key="accent"):
        self._status_lbl.configure(text=text, text_color=C[color_key])

    def log(self, message, is_success=False):
        t = datetime.now().strftime("%H:%M:%S")
        prefix = "✔" if is_success else "›"
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", f"[{t}] {prefix}  {message}\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")
        self.update_idletasks()

    def update_metrics(self, current, total):
        if current == 0:
            return
        pct = current / total
        self.progress_bar.set(pct)
        self.lbl_progress.configure(
            text=f"Progreso: {int(pct*100)}%  ({current}/{total})")
        elapsed = time.time() - self.start_time
        eta_sec = (elapsed / current) * (total - current)
        self.lbl_eta.configure(
            text=f"ETA: {str(timedelta(seconds=int(eta_sec)))}")

    # ── Lógica de negocio (sin cambios) ───────────────────────────────────────
    def seleccionar_archivo(self):
        archivo = filedialog.askopenfilename(
            title="Seleccionar Excel",
            filetypes=[("Excel", "*.xlsx;*.xls")])
        if archivo:
            try:
                wb = load_workbook(archivo)
                self.nombres = wb['Hoja1']
                self.log(f"Base cargada: {Path(archivo).name}", True)
                self.btn_file.configure(
                    text=f"✔  {Path(archivo).name}",
                    text_color=C["success"])
                self._set_status("Archivo listo", "success")
            except Exception as e:
                self.log(f"Error al cargar Excel: {e}")

    # Frecuencia con la que se revisa si un elemento ya está listo.
    # Selenium usa 0.5 s por defecto; con 0.1 s reacciona casi al instante.
    POLL = 0.1

    def wait_for_element(self, by, value, timeout=15):
        return WebDriverWait(self.driver, timeout, poll_frequency=self.POLL).until(
            EC.presence_of_element_located((by, value)))

    # Revisa las opciones del <select> dentro del navegador en una sola
    # llamada (antes se leía opción por opción, una llamada por cada una).
    _JS_HAS_OPTION = """
        const sel = document.getElementById(arguments[0]);
        if (!sel) return false;
        return Array.from(sel.options).some(o => o.text.trim() === arguments[1]);
    """

    def wait_option_available(self, select_id, text, timeout=10):
        def _has_option(driver):
            try:
                return driver.execute_script(self._JS_HAS_OPTION, select_id, text)
            except Exception:
                return False
        WebDriverWait(self.driver, timeout, poll_frequency=self.POLL).until(_has_option)

    def wait_and_click(self, by, value, timeout=15, retries=3):
        last_exc = None
        for _ in range(retries):
            try:
                el = WebDriverWait(self.driver, timeout, poll_frequency=self.POLL).until(
                    EC.element_to_be_clickable((by, value)))
                el.click()
                return
            except (TimeoutException, StaleElementReferenceException,
                    ElementClickInterceptedException) as e:
                last_exc = e
                # Si algo tapó el clic, es la ventana SweetAlert: se espera
                # a que se vaya (cerrándola si tiene botón) y se reintenta.
                if isinstance(e, ElementClickInterceptedException):
                    self.esperar_sin_modal()
                else:
                    time.sleep(0.3)
        raise last_exc

    # La ventana emergente de la página es un SweetAlert2. Se busca por su
    # clase (no por posición en la página), así funciona aunque cambie el HTML.
    SWAL_CONTAINER = '.swal2-container'
    SWAL_CONFIRM   = '.swal2-container .swal2-confirm'

    # Una sola llamada al navegador. Devuelve:
    #   'none'     -> no hay ventana (o es un aviso pequeño que no tapa nada)
    #   'clicked'  -> había ventana y se pulsó su botón OK
    #   'closed'   -> había ventana sin botón y se cerró con Swal.close()
    #   'closing'  -> la ventana ya se está cerrando (animación de salida)
    #   'loading'  -> la ventana está cargando (spinner): hay que esperar
    _JS_SWAL = """
        const c = document.querySelector(arguments[0]);
        if (!c) return 'none';
        const st = getComputedStyle(c);
        if (st.display === 'none' || st.visibility === 'hidden') return 'none';
        // Los "toast" (avisos pequeños en una esquina) no tapan la página
        if (c.querySelector('.swal2-toast')) return 'none';
        if (c.classList.contains('swal2-backdrop-hide')) return 'closing';
        const S = window.Swal || window.swal || window.Sweetalert2;
        if (c.querySelector('.swal2-loading') ||
            (S && typeof S.isLoading === 'function' && S.isLoading())) return 'loading';
        // Cualquier botón visible: primero OK/Confirmar, si no, el que haya
        const btns = [...c.querySelectorAll(
                '.swal2-confirm, .swal2-actions button, .swal2-close')]
            .filter(b => b.offsetParent !== null && !b.disabled);
        if (btns.length) { btns[0].click(); return 'clicked'; }
        // Sin botón visible (p. ej. aviso con temporizador): cerrarlo ya
        if (S && typeof S.close === 'function') { S.close(); return 'closed'; }
        return 'closing';
    """

    def cerrar_modal_si_hay(self):
        """Revisión instantánea (0 s de espera): si hay una ventana SweetAlert
        la cierra; si no hay, no pierde tiempo. Devuelve el estado."""
        try:
            estado = self.driver.execute_script(
                self._JS_SWAL, self.SWAL_CONTAINER, self.SWAL_CONFIRM)
        except Exception:
            return 'none'
        if estado in ('clicked', 'closed'):
            self.log("   ↳ ventana emergente cerrada")
        return estado

    def esperar_sin_modal(self, timeout=15):
        """Espera a que no haya ninguna ventana SweetAlert en pantalla.
        Si no hay ninguna, vuelve al instante. Si la hay, la cierra (si tiene
        botón) o espera a que se cierre sola (las de tiempo / animación)."""
        fin = time.time() + timeout
        while time.time() < fin:
            if self.cerrar_modal_si_hay() == 'none':
                return True
            # 'clicked'/'closed'/'closing': la animación de cierre dura
            # ~0.1-0.3 s. 'loading': la página sigue procesando.
            time.sleep(self.POLL)
        self.log("   ⚠ la ventana emergente no se cerró a tiempo; se continúa")
        return False

    def start_thread(self):
        if not self.nombres:
            return messagebox.showwarning("Sistema", "Carga un archivo Excel primero.")
        if not self.user_var.get() or not self.pass_var.get():
            return messagebox.showwarning("Sistema", "Las credenciales son obligatorias.")
        threading.Thread(target=self.hc_crear, daemon=True).start()

    def hc_crear(self):
        self.btn_action.configure(state="disabled")
        self._set_status("Iniciando...", "accent")
        try:
            self.log("Iniciando motor Selenium...")
            options = webdriver.ChromeOptions()
            options.add_argument('--start-maximized')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            # 'eager': continúa cuando el HTML está listo, sin esperar
            # imágenes ni estilos (acelera cada guardado que recarga la página).
            options.page_load_strategy = 'eager'
            self.driver = crear_driver_chrome(options)

            self.log("Inyectando credenciales...")
            gesi_login.abrir_y_llenar(
                self.driver, self.user_var.get(), self.pass_var.get())

            self.log("⚠  Escribe en Chrome el código de la imagen y pulsa "
                     "'Confirmar Captcha' (o 'Ingresar al Sistema')")
            self._set_status("Esperando código", "accent")
            self.btn_captcha.configure(state="normal",
                                        fg_color=C["btn"],
                                        text_color="white")
            gesi_login.esperar_codigo(self.driver, self.captcha_listo)
            self.btn_captcha.configure(state="disabled",
                                        fg_color=C["btn2"],
                                        text_color=C["text2"])
            gesi_login.enviar_y_verificar(self.driver)
            gesi_login.seleccionar_aplicacion(self.driver, self.log)
            self.log("Sesión iniciada.", True)
            self.next_step()

        except Exception as e:
            self.log(f"Error crítico: {e}")
            self._set_status("Error", "danger")
            self.btn_action.configure(state="normal")

    def next_step(self):
        try:
            self.log("Navegando al módulo de Historias Clínicas...")
            # En vez de pausas fijas (time.sleep), se espera a que cada
            # elemento esté listo para clic: avanza apenas la página responde.
            # (El clic en el botón de ingresar del login viejo ya no va aquí:
            # el inicio de sesión lo hace gesi_login.)
            self.wait_and_click(By.XPATH,
                '/html/body/div/div/nav/div/div[4]/ul/li[7]', timeout=30)
            self.wait_and_click(By.XPATH,
                '/html/body/div/div/nav/div/div[4]/ul/li[7]/div/ul/li[1]/a')
            self.wait_and_click(By.XPATH, self.BOTON_NUEVO, timeout=30)

            # Modal opcional: revisión instantánea, sin esperar
            self.cerrar_modal_si_hay()

            self.log("Sistema listo. Pulsa 'Iniciar digitación' para comenzar.")
            self._set_status("Listo para iniciar", "success")
            self.btn_proceso_si.configure(state="normal")

            self.confirmacion_si.wait()
            self.confirmacion_si.clear()
            self.btn_proceso_si.configure(state="disabled")
            self._set_status("Digitando...", "accent")
            self.si_proceso()

        except Exception as e:
            self.log(f"Error de navegación: {e}")
            self._set_status("Error de navegación", "danger")

    def si_proceso(self):
        total_filas = self.nombres.max_row
        self.start_time = time.time()
        try:
            for i in range(1, total_filas + 1):
                fila = self.nombres[f'A{i}:F{i}'][0]
                ficha_val = fila[0].value
                fecha_val = fila[1].value
                formato = fecha_val.strftime('%d/%m/%Y') if fecha_val else ""
                datos = [ficha_val, formato,
                         fila[2].value, fila[3].value,
                         fila[4].value, fila[5].value]
                self.log(f"Fila {i}/{total_filas}: Ficha {ficha_val}")
                t0 = time.time()
                self.esperar_sin_modal()   # instantáneo si no hay ventana
                try:
                    self.DatosCrearSi(datos)
                except ElementClickInterceptedException:
                    # Una ventana SweetAlert apareció y tapó el formulario:
                    # se espera a que se vaya y se vuelve a llenar la fila.
                    self.esperar_sin_modal()
                    self.DatosCrearSi(datos)
                # Tras guardar puede salir (o no) una ventana SweetAlert.
                # Si no hay, sigue al instante; si hay, la cierra o espera a
                # que desaparezca antes de pulsar "Nuevo".
                self.esperar_sin_modal()
                self.wait_and_click(By.XPATH, self.BOTON_NUEVO)
                self.log(f"   ↳ guardada en {time.time() - t0:.1f} s")
                self.update_metrics(i, total_filas)

            self.log("✅  Todos los registros procesados.", True)
            self._set_status("Completado", "success")
            messagebox.showinfo("Éxito", "Proceso completado correctamente.")
        except Exception as e:
            self.log(f"Error en fila {i}: {e}")
            self._set_status("Error en proceso", "danger")
        finally:
            self.btn_action.configure(state="normal")

    # Botón "Nuevo" del módulo (cambió en dic-2026). Se busca SOLO por su
    # texto: la ruta absoluta (.../form/button) después de guardar apunta al
    # botón "Regresar", así que nunca se usa una ruta por posición.
    BOTON_NUEVO = ("//button[contains(normalize-space(.), 'Nuevo')"
                   " and not(contains(normalize-space(.), 'Regresar'))]"
                   " | //input[(@type='submit' or @type='button') and contains(@value, 'Nuevo')]")
    # Botón de guardar del formulario (antes: div[12]/div/center/input)
    BOTON_GUARDAR = ("//form[@name='formularioNuevoFormato']//button[@type='submit']"
                     " | //form[@name='formularioNuevoFormato']//input[@type='submit']")

    # Elige una opción de un <select> de forma tolerante (una sola llamada):
    #  - compara el texto sin importar espacios, saltos de línea ni mayúsculas
    #    ("1 |⏎ Hogar |⏎ Caracterizacion..." == "1 | Hogar | Caracterizacion...")
    #  - acepta también el value ("1617"), el número inicial ("1" -> "1 |...")
    #    o el texto sin el número ("Hogar" -> "1 -Hogar")
    #  - dispara "change" para que la página reaccione (p. ej. Espacio_fic
    #    filtra las bases con configurarBasesPorEspacio()).
    _JS_SELECT = r"""
        const sel = document.getElementById(arguments[0]);
        if (!sel) return false;
        const raw = String(arguments[1]).trim();
        const n = t => String(t).replace(/\s+/g, ' ').trim().toLowerCase();
        const w = n(raw), sinNum = t => n(t).replace(/^\d+\s*[-|]\s*/, '');
        const ops = [...sel.options];
        const o = ops.find(o => n(o.text) === w)
               || ops.find(o => o.value === raw)
               || ops.find(o => n(o.text).startsWith(w + ' |') ||
                                n(o.text).startsWith(w + ' -') ||
                                n(o.text).startsWith(w + '-'))
               || ops.find(o => sinNum(o.text) === w);
        if (!o) return false;
        sel.value = o.value;
        sel.dispatchEvent(new Event('change', {bubbles: true}));
        return true;
    """

    @staticmethod
    def _txt(v):
        """Valor de Excel a texto: 1617.0 -> '1617', None -> ''."""
        if v is None:
            return ''
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        return str(v).strip()

    def seleccionar(self, select_id, valor, timeout=10):
        """Selecciona `valor` en el <select> `select_id`, esperando (cada
        0.1 s) a que la opción exista. Si no aparece, error claro."""
        valor = self._txt(valor)
        try:
            WebDriverWait(self.driver, timeout, poll_frequency=self.POLL).until(
                lambda d: d.execute_script(self._JS_SELECT, select_id, valor))
        except TimeoutException:
            raise RuntimeError(
                f"No existe la opción '{valor}' en la lista '{select_id}'")

    def DatosCrearSi(self, Datos):
        self.seleccionar('Digitado', 'Si')
        for field in ['Fecha_entrega_tecnologo',
                      'Fecha_actualizacion',
                      'Fecha_entrega_digitacion']:
            el = self.wait_for_element(By.ID, field)
            el.clear(); el.send_keys(Datos[1])   # clear: evita texto duplicado si se reintenta
        el = self.wait_for_element(By.ID, 'Nro_actualizacion')
        el.clear(); el.send_keys('1')
        self.llenar(Datos)
        self.wait_and_click(By.XPATH, self.BOTON_GUARDAR)

    def llenar(self, Datos):
        e = self.wait_for_element(By.ID, 'Ficha_fic')
        e.clear(); e.send_keys(Datos[0])

        p = self.wait_for_element(By.ID, 'Nombre_profesional')
        p.clear(); p.send_keys(Datos[2])

        for field in ['Fecha_ingreso', 'Fecha_entrega_profesional']:
            el = self.wait_for_element(By.ID, field)
            el.clear(); el.send_keys(Datos[1])

        self.seleccionar('Id_perfil', Datos[5])

        # Primero el espacio: al cambiarlo, la página filtra las bases.
        self.seleccionar('Espacio_fic', Datos[3])
        # Luego la base; seleccionar() espera a que la opción esté disponible.
        self.seleccionar('Id_Base', Datos[4])


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    root.title("GESI — Intelligence Automation System")
    root.geometry("1100x820")
    root.minsize(1000, 750)
    app = GesiApp(root)
    app.pack(fill="both", expand=True)
    root.mainloop()
