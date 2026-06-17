#!/usr/bin/env python3
"""
TikTok Shop - Automatizador de Muestras Gratis
Flujo real mapeado via ADB el 2026-06-17.
"""

import subprocess
import time
import os
import re
import sys
import shutil
import xml.etree.ElementTree as ET

# ─────────────────────────────────────────────
#  CONFIGURACIÓN
# ─────────────────────────────────────────────
CONFIG = {
    "max_muestras":      50,
    "pausa_tap":        0.9,
    "pausa_carga":      2.5,
    "pausa_larga":      3.5,
    "dispositivo_adb":  "R5CW601EZTB",
    # Coordenadas reales mapeadas desde el celular (1080x2316)
    "chip_y":           1386,   # fila de chips de variante en el modal
    "chip_xs":          [86, 164, 250, 350, 450, 550, 650, 730, 850],  # posiciones x (86=S chip)
    "checkbox_x":       36,     # checkbox del disclaimer
    "checkbox_y":       1750,   # posición Y del checkbox (probada, funciona)
    "solicitar_btn":    (540, 2183),  # "Solicitar muestra gratis"
    "enviar_btn":       (540, 2148),  # "Enviar"
    "volver_btn":       (540, 2012),  # "Volver" en pantalla de éxito
}

RUTAS_ADB = [
    r"C:\Users\Raúl\Documents\ADB_Forensic_Helper\assets\adb\adb.exe",
    r"C:\Users\Raul\Documents\ADB_Forensic_Helper\assets\adb\adb.exe",
    r"C:\Users\Raúl\Downloads\platform-tools-latest-windows\platform-tools\adb.exe",
    r"C:\Users\Raul\Downloads\platform-tools-latest-windows\platform-tools\adb.exe",
    os.path.expanduser(r"~\Downloads\platform-tools\adb.exe"),
]

# ─────────────────────────────────────────────
#  COLORES / LOG
# ─────────────────────────────────────────────
class C:
    OK   = "\033[92m"; WARN = "\033[93m"; ERR  = "\033[91m"
    INFO = "\033[96m"; BOLD = "\033[1m";  END  = "\033[0m"

def log(msg, tipo="info"):
    p = {"ok":f"{C.OK}[OK]{C.END}", "warn":f"{C.WARN}[!!]{C.END}",
         "err":f"{C.ERR}[XX]{C.END}", "info":f"{C.INFO}[->]{C.END}",
         "step":f"{C.BOLD}[>>]{C.END}"}
    ts = time.strftime("%H:%M:%S")
    print(f"  {ts} {p.get(tipo,'[.]')} {msg}")

# ─────────────────────────────────────────────
#  ADB
# ─────────────────────────────────────────────
class ADB:
    def __init__(self, path, serial):
        self.path   = path
        self.serial = serial
        self.prefix = [path, "-s", serial]

    def run(self, *args, timeout=25):
        try:
            r = subprocess.run(self.prefix + list(args),
                               capture_output=True, text=True, timeout=timeout,
                               encoding='utf-8', errors='replace')
            return r.stdout.strip(), r.returncode
        except subprocess.TimeoutExpired:
            log(f"Timeout: {args[:3]}", "warn")
            return "", 1
        except FileNotFoundError:
            return "", 1

    def tap(self, x, y, pausa=None):
        self.run("shell", "input", "tap", str(x), str(y))
        time.sleep(pausa if pausa is not None else CONFIG["pausa_tap"])

    def swipe(self, x1, y1, x2, y2, dur=400):
        self.run("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(dur))
        time.sleep(1.0)

    def back(self):
        self.run("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(CONFIG["pausa_tap"])

    def dump(self):
        self.run("shell", "uiautomator", "dump", timeout=20)
        out, _ = self.run("shell", "cat", "/sdcard/window_dump.xml", timeout=15)
        return out

    def devices_raw(self):
        try:
            r = subprocess.run([self.path, "devices"],
                               capture_output=True, text=True, timeout=10)
            return r.stdout.strip()
        except Exception:
            return ""

    def abrir_tiktok(self):
        for pkg in ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"]:
            out, code = self.run("shell", "monkey", "-p", pkg,
                                 "-c", "android.intent.category.LAUNCHER", "1", timeout=10)
            if code == 0 and "No activities found" not in out:
                log(f"TikTok abierto ({pkg})", "ok")
                return True
        return False

# ─────────────────────────────────────────────
#  PARSEO XML
# ─────────────────────────────────────────────
def _root(xml_str):
    if not xml_str or "<?xml" not in xml_str:
        return None
    try:
        return ET.fromstring(xml_str[xml_str.index("<?xml"):])
    except ET.ParseError:
        return None

def buscar(xml_str, *terminos, exacto=False):
    """Devuelve (cx, cy) del primer nodo que coincida con algún término."""
    root = _root(xml_str)
    if not root:
        return None
    for node in root.iter("node"):
        txt  = (node.get("text","") or "").strip()
        desc = (node.get("content-desc","") or "").strip()
        bounds = node.get("bounds","")
        for t in terminos:
            if exacto:
                match = (txt == t) or (desc == t)
            else:
                match = (t.lower() in txt.lower()) or (t.lower() in desc.lower())
            if match and bounds:
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                if m:
                    x1,y1,x2,y2 = map(int,m.groups())
                    return (x1+x2)//2, (y1+y2)//2
    return None

def buscar_todos(xml_str, *terminos):
    """Devuelve lista de (cx, cy) para todos los nodos coincidentes."""
    root = _root(xml_str)
    if not root:
        return []
    resultados = []
    for node in root.iter("node"):
        txt  = (node.get("text","") or "").strip()
        desc = (node.get("content-desc","") or "").strip()
        bounds = node.get("bounds","")
        for t in terminos:
            if (t.lower() in txt.lower()) or (t.lower() in desc.lower()):
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                if m:
                    x1,y1,x2,y2 = map(int,m.groups())
                    resultados.append(((x1+x2)//2,(y1+y2)//2))
                    break
    return resultados

def botones_validos(xml_str):
    """Botones 'Pedir muestra' que están en la zona visible (no off-screen)."""
    raw = buscar_todos(xml_str, "Pedir muestra")
    vistos = set(); resultado = []
    for b in raw:
        if b not in vistos and b[1] < 2200:
            vistos.add(b); resultado.append(b)
    resultado.sort(key=lambda b: b[1])
    return resultado

def btn_habilitado(xml_str, *terminos):
    """True si existe un botón con el texto dado Y enabled=true."""
    root = _root(xml_str)
    if not root:
        return False
    for node in root.iter("node"):
        txt  = (node.get("text","") or "").strip()
        desc = (node.get("content-desc","") or "").strip()
        enabled = node.get("enabled","true")
        label = txt or desc
        for t in terminos:
            if t.lower() in label.lower() and "disabled" not in label.lower():
                if enabled == "true":
                    return True
    return False

def detectar_pantalla(xml_str):
    """Retorna el nombre de la pantalla actual basado en texto clave (solo ASCII-safe)."""
    if not xml_str:
        return "desconocida"
    # Pantalla éxito: muestra "enviada" o el title "Solicitud de muestra"
    if "enviada" in xml_str or "Solicitud de muestra" in xml_str:
        return "exito"
    # Pantalla confirmación: tiene "Enviar" (botón) y "Solicitar muestra gratis" (title)
    # pero NO tiene "Obtener una muestra" (que es el title del modal anterior)
    if ("Enviar" in xml_str and "Solicitar muestra gratis" in xml_str
            and "Obtener una muestra" not in xml_str):
        return "confirmacion"
    # Modal variante: "Obtener una muestra" en el title
    if "Obtener una muestra" in xml_str or "Solicitar muestra gratis" in xml_str:
        return "modal_variante"
    # Lista de invitaciones
    if "Pedir muestra" in xml_str or "Invitaciones" in xml_str:
        return "lista"
    return "desconocida"

# ─────────────────────────────────────────────
#  PASOS DEL FLUJO
# ─────────────────────────────────────────────

def paso_seleccionar_variante(adb, xml):
    """
    Selecciona variante(s) en el modal 'Obtener una muestra'.
    Los chips no aparecen en XML: se tapan por coordenada.
    Maneja 1 fila (color solo) y múltiples filas (color + talla).
    Retorna (True, xml_actualizado) si el botón quedó habilitado.
    """
    if btn_habilitado(xml, "Solicitar muestra gratis"):
        log("Boton ya activo (sin variantes).", "info")
        return True, xml

    log("Seleccionando variante(s)...", "info")
    filas_y = list(range(1100, 1820, 65))   # todas las filas posibles de chips

    # ESTRATEGIA 1 (RÁPIDA): multi-fila — seleccionar primer chip en cada fila de golpe
    # Cubre tanto productos con 1 variante como con Color+Talla+etc.
    for intento_x in [86, 164, 250, 350]:
        for y_row in filas_y:
            adb.tap(intento_x, y_row, pausa=0.25)
        time.sleep(0.8)
        xml_n = adb.dump()
        if btn_habilitado(xml_n, "Solicitar muestra gratis"):
            log(f"Variante activada con x={intento_x}.", "ok")
            return True, xml_n

    # ESTRATEGIA 2 (LENTA/FALLBACK): verificar tras cada tap individual
    # Para layouts especiales donde el orden de selección importa
    log("Fallback: probando posiciones individuales...", "info")
    for y_row in [1300, CONFIG["chip_y"], 1350, 1450, 1520, 1600]:
        for x in CONFIG["chip_xs"]:
            adb.tap(x, y_row, pausa=0.6)
            xml_n = adb.dump()
            if btn_habilitado(xml_n, "Solicitar muestra gratis"):
                log(f"Variante activada en ({x},{y_row}).", "ok")
                return True, xml_n

    log("Variante irresoluble — saltando producto.", "warn")
    return False, xml

def paso_checkbox_disclaimer(adb):
    """
    En pantalla de confirmación: marca el checkbox del disclaimer.
    El checkbox es un nodo custom no detectado por XML, posición mapeada.
    Retorna True si el botón Enviar quedó habilitado.
    """
    cx = CONFIG["checkbox_x"]
    cy = CONFIG["checkbox_y"]
    log("Marcando checkbox del disclaimer...", "info")
    adb.tap(cx, cy, pausa=0.7)
    xml = adb.dump()
    if btn_habilitado(xml, "Enviar"):
        return True

    # Probar posiciones alternativas si la primera no funcionó
    for y_off in [-80, -50, -30, 30, 50, 80, 120]:
        adb.tap(cx, cy + y_off, pausa=0.5)
        xml = adb.dump()
        if btn_habilitado(xml, "Enviar"):
            log(f"Checkbox encontrado en y={cy+y_off}.", "ok")
            CONFIG["checkbox_y"] = cy + y_off  # actualizar para próximas veces
            return True

    return False

def procesar_una_muestra(adb, indice):
    log(f"-- Producto #{indice} --", "step")

    # ── PANTALLA LISTA: tocar "Pedir muestra" ──────────────────────
    xml = adb.dump()
    pantalla = detectar_pantalla(xml)

    if pantalla != "lista":
        log(f"No estoy en la lista (estoy en '{pantalla}'). Presionando Back...", "warn")
        adb.back(); time.sleep(1.5)
        adb.back(); time.sleep(1.5)
        xml = adb.dump()
        if detectar_pantalla(xml) != "lista":
            log("No se pudo volver a la lista.", "err")
            return False

    botones = botones_validos(xml)
    if not botones:
        log("No se encontraron botones 'Pedir muestra' validos en pantalla.", "warn")
        return False

    bx, by = botones[0]
    log(f"Tap 'Pedir muestra' en ({bx},{by})", "info")
    adb.tap(bx, by)
    time.sleep(CONFIG["pausa_carga"])

    # ── MODAL VARIANTE ──────────────────────────────────────────────
    xml = adb.dump()
    if detectar_pantalla(xml) != "modal_variante":
        log("No apareció el modal de variante.", "warn")
        adb.back()
        return False

    ok, xml_modal = paso_seleccionar_variante(adb, xml)
    if not ok:
        adb.back(); time.sleep(1)
        return False

    # Localizar botón dinámicamente en el XML actual
    pos_btn = buscar(xml_modal, "Solicitar muestra gratis")
    if pos_btn:
        sx, sy = pos_btn
    else:
        sx, sy = CONFIG["solicitar_btn"]  # fallback a coordenada conocida
    log(f"Tap 'Solicitar muestra gratis' en ({sx},{sy})", "info")
    adb.tap(sx, sy)
    time.sleep(CONFIG["pausa_carga"])

    # ── PANTALLA CONFIRMACIÓN ────────────────────────────────────────
    xml = adb.dump()
    if detectar_pantalla(xml) != "confirmacion":
        log(f"No llegué a confirmación, estoy en: {detectar_pantalla(xml)}", "warn")
        adb.back(); return False

    ok = paso_checkbox_disclaimer(adb)
    if not ok:
        log("No se pudo habilitar el botón Enviar.", "warn")
        adb.back(); return False

    # Tap "Enviar"
    ex, ey = CONFIG["enviar_btn"]
    log(f"Tap 'Enviar' en ({ex},{ey})", "info")
    adb.tap(ex, ey)
    time.sleep(CONFIG["pausa_larga"])

    # ── PANTALLA ÉXITO ───────────────────────────────────────────────
    xml = adb.dump()
    if detectar_pantalla(xml) == "exito":
        log(f"Producto #{indice} ¡SOLICITADO CON ÉXITO!", "ok")
        # Tap "Volver"
        volver = buscar(xml, "Volver", "Ir a mis solicitudes") or CONFIG["volver_btn"]
        if isinstance(volver, tuple):
            adb.tap(*volver)
        else:
            adb.tap(*CONFIG["volver_btn"])
        time.sleep(CONFIG["pausa_carga"])
        return True
    else:
        log(f"No llegué a la pantalla de éxito. Pantalla actual: {detectar_pantalla(xml)}", "warn")
        adb.back(); adb.back()
        return False

# ─────────────────────────────────────────────
#  ESPERAR DISPOSITIVO
# ─────────────────────────────────────────────
def esperar_autorizado(adb, serial, timeout=90):
    log("Esperando autorización del dispositivo...", "step")
    print(f"  {C.WARN}Si ves 'Permitir depuración USB' en el cel, acéptalo.{C.END}")
    t0 = time.time()
    while time.time() - t0 < timeout:
        salida = adb.devices_raw()
        for linea in salida.splitlines():
            if "List of" in linea:
                continue
            if serial in linea and "\tdevice" in linea:
                return True
        estado = "esperando USB..." if not any("\t" in l for l in salida.splitlines()) else "pendiente autorización..."
        print(f"  {C.INFO}[..]{C.END} {estado}", end="\r")
        time.sleep(2)
    print()
    return False

def localizar_adb():
    adb_en_path = shutil.which("adb")
    if adb_en_path:
        log(f"ADB en PATH: {adb_en_path}", "ok")
        return adb_en_path
    for ruta in RUTAS_ADB:
        if os.path.isfile(ruta):
            log(f"ADB en: {ruta}", "ok")
            return ruta
    for carpeta in ["Documents", "Downloads"]:
        base = os.path.join(os.path.expanduser("~"), carpeta)
        for root_d, _, files in os.walk(base):
            if "adb.exe" in files:
                r = os.path.join(root_d, "adb.exe")
                log(f"ADB encontrado: {r}", "ok")
                return r
    log("No se encontró adb.exe.", "err")
    print("\n  Descarga Android Platform Tools y colócalo en Downloads.\n")
    input("ENTER para salir...")
    sys.exit(1)

# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────
def main():
    print()
    print(f"{C.BOLD}{'='*52}{C.END}")
    print(f"{C.BOLD}  TikTok Shop — Automatizador de Muestras Gratis{C.END}")
    print(f"{C.BOLD}{'='*52}{C.END}")
    print()

    adb_path = localizar_adb()
    adb = ADB(adb_path, CONFIG["dispositivo_adb"])

    if not esperar_autorizado(adb, CONFIG["dispositivo_adb"]):
        log("Dispositivo no autorizado en 90 s. Revisa cable y acepta el popup.", "err")
        input("\nENTER para salir...")
        sys.exit(1)

    print()
    log("Dispositivo listo.", "ok")
    print()

    log("Abriendo TikTok...", "step")
    adb.abrir_tiktok()
    time.sleep(3)

    print()
    print(f"  {C.BOLD}Navega a: TikTok Shop > Creador > Muestras > Invitaciones > Pendiente{C.END}")
    print(f"  {C.INFO}(Asegúrate de estar en la vista con los botones 'Pedir muestra'){C.END}")
    print()
    input("  Cuando estés en esa lista, presiona ENTER para empezar... ")
    print()

    exitosos = 0
    fallidos_consecutivos = 0
    scrolls_vacios = 0
    num = 0
    coords_saltadas = set()   # (bx,by) de productos que ya fallaron — no reintentar

    while num < CONFIG["max_muestras"]:
        try:
            xml = adb.dump()

            # Obtener botones disponibles, excluir los ya fallidos
            bots = [b for b in botones_validos(xml) if b not in coords_saltadas]

            if not bots:
                log("Sin botones nuevos. Scroll...", "info")
                adb.swipe(540, 1700, 540, 600)
                time.sleep(2.0)
                xml = adb.dump()
                bots = [b for b in botones_validos(xml) if b not in coords_saltadas]
                if not bots:
                    scrolls_vacios += 1
                    if scrolls_vacios >= 4:
                        log("Sin mas productos disponibles.", "ok")
                        break
                    continue
                scrolls_vacios = 0

            num += 1
            bx, by = bots[0]
            ok = procesar_una_muestra(adb, num)
            if ok:
                exitosos += 1
                fallidos_consecutivos = 0
                scrolls_vacios = 0
            else:
                fallidos_consecutivos += 1
                coords_saltadas.add((bx, by))   # no volver a intentar este

        except KeyboardInterrupt:
            print()
            log("Detenido manualmente.", "warn")
            break
        except Exception as e:
            log(f"Error inesperado: {e}", "err")
            fallidos_consecutivos += 1
            try:
                adb.back(); time.sleep(1)
                adb.back(); time.sleep(1)
            except Exception:
                pass

        if fallidos_consecutivos >= 8:
            log("8 fallos seguidos — verifica que TikTok este en la lista de invitaciones.", "err")
            break

    print()
    print(f"{C.BOLD}{'='*52}{C.END}")
    log(f"Muestras solicitadas: {exitosos}", "ok")
    if fallidos:
        log(f"Fallidas/saltadas:    {fallidos}", "warn")
    print(f"{C.BOLD}{'='*52}{C.END}")
    print()
    input("ENTER para cerrar...")

if __name__ == "__main__":
    main()
