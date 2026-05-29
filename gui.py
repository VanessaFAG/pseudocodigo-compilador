"""
gui.py
------
Interfaz gráfica del compilador con Tkinter.

Diseño básico pero cuidado:
- Barra superior con acciones principales
- Editor con números de línea
- Panel inferior con pestañas (Tokens, Símbolos, Errores, AST)
- Tarjetas con conteos de estadísticas
- Resaltado de errores por fila
"""

import os
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
if RUTA_BASE not in sys.path:
    sys.path.insert(0, RUTA_BASE)

from src.compilador import Compilador
from src.errores import FaseError
from src import ast_nodos as ast
from src.tokens import PALABRAS_RESERVADAS, TipoToken


# ===== Paleta de colores =====
COLOR_FONDO = "#F5F5F5"
COLOR_PANEL = "#FFFFFF"
COLOR_BORDE = "#D0D0D0"
COLOR_PRIMARIO = "#1976D2"
COLOR_PRIMARIO_HOVER = "#1565C0"
COLOR_TEXTO = "#212121"
COLOR_TEXTO_SEC = "#757575"
COLOR_EXITO = "#2E7D32"
COLOR_ERROR = "#C62828"
COLOR_ADVERT = "#F57F17"
COLOR_INFO = "#0277BD"

COLOR_FILA_ALT = "#FAFAFA"
COLOR_FILA_LEX = "#FFEBEE"
COLOR_FILA_SIN = "#FFF3E0"
COLOR_FILA_SEM = "#E3F2FD"

# ===== Colores de resaltado de sintaxis (editor) =====
# Cada categoría de palabra reservada tiene su propio color para que el
# usuario distinga visualmente la estructura del programa.
COLOR_SX_ESTRUCTURA = "#7B1FA2"   # Algoritmo, FinAlgoritmo, Proceso...
COLOR_SX_CONTROL    = "#1565C0"   # Si, Entonces, Sino, Mientras, Para, Hacer...
COLOR_SX_DECL       = "#00838F"   # Definir, Como
COLOR_SX_TIPO       = "#00695C"   # Entero, Real, Cadena, Logico, Caracter
COLOR_SX_IO         = "#EF6C00"   # Leer, Escribir
COLOR_SX_FUNCION    = "#AD1457"   # Funcion, FinFuncion, Retornar
COLOR_SX_LOGICO     = "#C62828"   # Y, O, NO, MOD, Verdadero, Falso
COLOR_SX_CADENA     = "#2E7D32"   # "texto"
COLOR_SX_NUMERO     = "#6A1B9A"   # 123, 4.56
COLOR_SX_COMENTARIO = "#9E9E9E"   # // ...   /* ... */


def _clasificar_reservadas():
    """Agrupa las palabras reservadas por categoría para el resaltado.

    Devuelve un dict {categoria: [palabra, ...]}. Se calcula una sola vez
    al importar el módulo.
    """
    estructura = {TipoToken.PR_ALGORITMO, TipoToken.PR_FINALGORITMO,
                  TipoToken.PR_PROCESO, TipoToken.PR_FINPROCESO}
    control = {TipoToken.PR_SI, TipoToken.PR_ENTONCES, TipoToken.PR_SINO,
               TipoToken.PR_FINSI, TipoToken.PR_MIENTRAS,
               TipoToken.PR_FINMIENTRAS, TipoToken.PR_HACER,
               TipoToken.PR_PARA, TipoToken.PR_HASTA, TipoToken.PR_CON,
               TipoToken.PR_PASO, TipoToken.PR_FINPARA, TipoToken.PR_REPETIR}
    declaracion = {TipoToken.PR_DEFINIR, TipoToken.PR_COMO}
    tipos = {TipoToken.PR_ENTERO, TipoToken.PR_REAL, TipoToken.PR_CADENA,
             TipoToken.PR_LOGICO, TipoToken.PR_CARACTER}
    io = {TipoToken.PR_LEER, TipoToken.PR_ESCRIBIR}
    funcion = {TipoToken.PR_FUNCION, TipoToken.PR_FINFUNCION,
               TipoToken.PR_RETORNAR}
    logico = {TipoToken.OP_Y, TipoToken.OP_O, TipoToken.OP_NO,
              TipoToken.OP_MOD, TipoToken.PR_VERDADERO, TipoToken.PR_FALSO}

    grupos = {"estructura": [], "control": [], "decl": [], "tipo": [],
              "io": [], "funcion": [], "logico": []}
    for palabra, tipo in PALABRAS_RESERVADAS.items():
        if tipo in estructura:
            grupos["estructura"].append(palabra)
        elif tipo in control:
            grupos["control"].append(palabra)
        elif tipo in declaracion:
            grupos["decl"].append(palabra)
        elif tipo in tipos:
            grupos["tipo"].append(palabra)
        elif tipo in io:
            grupos["io"].append(palabra)
        elif tipo in funcion:
            grupos["funcion"].append(palabra)
        elif tipo in logico:
            grupos["logico"].append(palabra)
    return grupos


_GRUPOS_RESERVADAS = _clasificar_reservadas()


class EditorConNumeros(tk.Frame):
    """Editor de texto con columna de números de línea sincronizada."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.configure(bg=COLOR_PANEL, bd=1, relief="solid",
                        highlightbackground=COLOR_BORDE,
                        highlightthickness=0)

        self.numeros = tk.Text(self, width=4, padx=6, pady=8, takefocus=0,
                                 border=0, background="#ECEFF1",
                                 foreground=COLOR_TEXTO_SEC,
                                 font=("Consolas", 11), state="disabled",
                                 cursor="arrow")
        self.numeros.pack(side=tk.LEFT, fill=tk.Y)

        self.editor = tk.Text(self, wrap=tk.NONE, undo=True, bd=0,
                                font=("Consolas", 11), padx=8, pady=8,
                                background=COLOR_PANEL,
                                foreground=COLOR_TEXTO,
                                insertbackground=COLOR_PRIMARIO,
                                selectbackground="#BBDEFB")

        scroll_y = tk.Scrollbar(self, command=self._scroll_y)
        scroll_x = tk.Scrollbar(self, orient=tk.HORIZONTAL,
                                  command=self.editor.xview)
        self.editor.configure(yscrollcommand=self._on_y_scroll,
                                xscrollcommand=scroll_x.set)

        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._configurar_tags_sintaxis()
        # Patrón único precompilado para localizar comentarios, cadenas, números y reservadas.
        # IMPORTANTE: los comentarios van primero para que '//' o '/*' dentro de una
        # cadena no se confundan, y para que una cadena dentro de un comentario no
        # gane el match. re.DOTALL hace que '.' case también con saltos de línea
        # (necesario para bloques /* ... */ multilínea).
        self._patron_sintaxis = re.compile(
            r'/\*.*?\*/'                      # comentario de bloque (no-greedy)
            r'|//[^\n]*'                      # comentario de línea
            r'|"[^"\n]*"'                     # cadenas (sin saltos de línea)
            r'|\b\d+\.\d+\b'                  # reales
            r'|\b\d+\b'                       # enteros
            r'|[A-Za-z_][A-Za-z0-9_]*',       # identificadores / reservadas
            re.DOTALL,
        )
        # Re-resaltado diferido para no recorrer todo en cada tecla
        self._job_resaltado = None

        self.editor.bind("<KeyRelease>", self._on_key_release)
        self.editor.bind("<MouseWheel>", lambda e: self._actualizar_numeros())
        self.editor.bind("<Button-1>", lambda e: self.after(10, self._actualizar_numeros))

        self._actualizar_numeros()

    def _on_y_scroll(self, *args):
        self.numeros.yview_moveto(args[0])
        return self._scroll_y_set(*args)

    def _scroll_y(self, *args):
        self.editor.yview(*args)
        self.numeros.yview(*args)

    def _scroll_y_set(self, *args):
        # Lo usa la scrollbar
        return None

    def _actualizar_numeros(self):
        contenido = self.editor.get("1.0", "end-1c")
        n_lineas = max(1, contenido.count("\n") + 1)
        nums = "\n".join(str(i) for i in range(1, n_lineas + 1))
        self.numeros.configure(state="normal")
        self.numeros.delete("1.0", tk.END)
        self.numeros.insert("1.0", nums)
        self.numeros.configure(state="disabled")
        # Sincronizar scroll
        self.numeros.yview_moveto(self.editor.yview()[0])

    def get_text(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def set_text(self, texto: str) -> None:
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", texto)
        self._actualizar_numeros()
        self._resaltar_sintaxis()

    def resaltar_linea(self, linea: int, color: str = "#FFCDD2") -> None:
        """Resalta toda la línea con el color dado."""
        self.editor.tag_add("highlight", f"{linea}.0", f"{linea}.end+1c")
        self.editor.tag_config("highlight", background=color)

    def limpiar_resaltado(self) -> None:
        self.editor.tag_remove("highlight", "1.0", tk.END)

    # ---------- Resaltado de sintaxis ----------

    def _configurar_tags_sintaxis(self) -> None:
        """Crea los tags de color para cada categoría léxica.

        Mapa palabra → tag se construye una sola vez aquí para que el
        ciclo de resaltado sea solo un lookup por coincidencia.
        """
        self.editor.tag_configure("sx_estructura",
                                    foreground=COLOR_SX_ESTRUCTURA,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_control",
                                    foreground=COLOR_SX_CONTROL,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_decl",
                                    foreground=COLOR_SX_DECL,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_tipo",
                                    foreground=COLOR_SX_TIPO,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_io",
                                    foreground=COLOR_SX_IO,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_funcion",
                                    foreground=COLOR_SX_FUNCION,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_logico",
                                    foreground=COLOR_SX_LOGICO,
                                    font=("Consolas", 11, "bold"))
        self.editor.tag_configure("sx_cadena",
                                    foreground=COLOR_SX_CADENA)
        self.editor.tag_configure("sx_numero",
                                    foreground=COLOR_SX_NUMERO)
        self.editor.tag_configure("sx_comentario",
                                    foreground=COLOR_SX_COMENTARIO,
                                    font=("Consolas", 11, "italic"))

        # Mapa palabra reservada → nombre del tag a aplicar
        self._palabra_a_tag = {}
        mapa_grupo_tag = {
            "estructura": "sx_estructura",
            "control":    "sx_control",
            "decl":       "sx_decl",
            "tipo":       "sx_tipo",
            "io":         "sx_io",
            "funcion":    "sx_funcion",
            "logico":     "sx_logico",
        }
        for grupo, palabras in _GRUPOS_RESERVADAS.items():
            tag = mapa_grupo_tag[grupo]
            for p in palabras:
                self._palabra_a_tag[p] = tag

        # Las tags de error de compilación (resaltar_linea con "highlight")
        # deben tener prioridad visual sobre la sintaxis: las elevamos al
        # configurarlas más tarde en resaltar_linea (Tk respeta el orden).

    def _on_key_release(self, _evento) -> None:
        """Actualiza números y agenda un re-resaltado diferido."""
        self._actualizar_numeros()
        # Cancelar trabajo anterior y reprogramar con debounce de 120 ms
        if self._job_resaltado is not None:
            try:
                self.after_cancel(self._job_resaltado)
            except Exception:
                pass
        self._job_resaltado = self.after(120, self._resaltar_sintaxis)

    def _resaltar_sintaxis(self) -> None:
        """Recorre el texto y aplica los tags de color a las coincidencias."""
        self._job_resaltado = None
        # Limpiar tags de sintaxis previos
        for tag in ("sx_estructura", "sx_control", "sx_decl", "sx_tipo",
                     "sx_io", "sx_funcion", "sx_logico", "sx_cadena",
                     "sx_numero", "sx_comentario"):
            self.editor.tag_remove(tag, "1.0", tk.END)

        texto = self.editor.get("1.0", "end-1c")
        if not texto:
            return

        # Calcular offsets de cada inicio de línea para mapear pos→Tk index
        offsets_linea = [0]
        for i, ch in enumerate(texto):
            if ch == "\n":
                offsets_linea.append(i + 1)

        def idx(pos: int) -> str:
            """Convierte un offset absoluto en un índice Tk 'linea.col'."""
            # búsqueda binaria sencilla; lista corta para programas típicos
            lo, hi = 0, len(offsets_linea) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if offsets_linea[mid] <= pos:
                    lo = mid
                else:
                    hi = mid - 1
            return f"{lo + 1}.{pos - offsets_linea[lo]}"

        for m in self._patron_sintaxis.finditer(texto):
            lexema = m.group()
            ini, fin = m.start(), m.end()

            if lexema.startswith("//") or lexema.startswith("/*"):
                tag = "sx_comentario"
            elif lexema.startswith('"'):
                tag = "sx_cadena"
            elif lexema[0].isdigit():
                tag = "sx_numero"
            else:
                tag = self._palabra_a_tag.get(lexema)
                if tag is None:
                    continue  # identificador normal: no se colorea

            self.editor.tag_add(tag, idx(ini), idx(fin))


class TarjetaEstadistica(tk.Frame):
    """Pequeña tarjeta que muestra un número con etiqueta."""

    def __init__(self, master, etiqueta: str, color: str = COLOR_PRIMARIO):
        super().__init__(master, bg=COLOR_PANEL, bd=1, relief="solid",
                          highlightbackground=COLOR_BORDE)
        self._color = color
        self.numero = tk.Label(self, text="0", bg=COLOR_PANEL, fg=color,
                                 font=("Segoe UI", 18, "bold"))
        self.numero.pack(pady=(8, 0))
        self.etiqueta = tk.Label(self, text=etiqueta, bg=COLOR_PANEL,
                                    fg=COLOR_TEXTO_SEC, font=("Segoe UI", 9))
        self.etiqueta.pack(pady=(0, 8), padx=12)

    def actualizar(self, valor: int) -> None:
        self.numero.config(text=str(valor))


class VentanaPrincipal:
    def __init__(self, raiz: tk.Tk):
        self.raiz = raiz
        self.raiz.title("Compilador Pseudocódigo a Python — v2.0")
        self.raiz.geometry("1200x800")
        self.raiz.configure(bg=COLOR_FONDO)
        self.raiz.minsize(900, 600)

        self.archivo_actual = None

        self._configurar_estilos()
        self._crear_menu()
        self._crear_layout()

    def _configurar_estilos(self):
        estilo = ttk.Style()
        # Probar usar 'clam' si está disponible (mejor look-and-feel multiplataforma)
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass

        estilo.configure("Treeview",
                          background=COLOR_PANEL,
                          fieldbackground=COLOR_PANEL,
                          foreground=COLOR_TEXTO,
                          rowheight=24,
                          font=("Segoe UI", 9))
        estilo.configure("Treeview.Heading",
                          background="#E3E8EE",
                          foreground=COLOR_TEXTO,
                          font=("Segoe UI", 9, "bold"),
                          padding=4)
        estilo.map("Treeview",
                    background=[("selected", "#BBDEFB")],
                    foreground=[("selected", COLOR_TEXTO)])
        estilo.configure("TNotebook",
                          background=COLOR_FONDO,
                          tabmargins=[4, 4, 0, 0])
        estilo.configure("TNotebook.Tab",
                          padding=[14, 6],
                          font=("Segoe UI", 9))

    def _crear_menu(self):
        barra = tk.Menu(self.raiz)
        self.raiz.config(menu=barra)

        m_archivo = tk.Menu(barra, tearoff=False)
        barra.add_cascade(label="Archivo", menu=m_archivo)
        m_archivo.add_command(label="Nuevo", accelerator="Ctrl+N",
                               command=self._nuevo)
        m_archivo.add_command(label="Abrir...", accelerator="Ctrl+O",
                               command=self._abrir)
        m_archivo.add_command(label="Guardar", accelerator="Ctrl+S",
                               command=self._guardar)
        m_archivo.add_command(label="Guardar como...",
                               command=self._guardar_como)
        m_archivo.add_separator()
        m_archivo.add_command(label="Salir", command=self.raiz.quit)

        m_comp = tk.Menu(barra, tearoff=False)
        barra.add_cascade(label="Compilar", menu=m_comp)
        m_comp.add_command(label="Compilar todo", accelerator="F5",
                            command=self._compilar)
        m_comp.add_command(label="Limpiar resultados",
                            command=self._limpiar_resultados)

        m_ej = tk.Menu(barra, tearoff=False)
        barra.add_cascade(label="Ejemplos", menu=m_ej)
        carpeta_ej = os.path.join(RUTA_BASE, "ejemplos")
        if os.path.isdir(carpeta_ej):
            for archivo in sorted(os.listdir(carpeta_ej)):
                if archivo.endswith(".psc"):
                    ruta = os.path.join(carpeta_ej, archivo)
                    m_ej.add_command(
                        label=archivo,
                        command=lambda r=ruta: self._cargar_archivo(r)
                    )

        m_ayuda = tk.Menu(barra, tearoff=False)
        barra.add_cascade(label="Ayuda", menu=m_ayuda)
        m_ayuda.add_command(label="Acerca de...", command=self._acerca_de)

        self.raiz.bind("<Control-n>", lambda e: self._nuevo())
        self.raiz.bind("<Control-o>", lambda e: self._abrir())
        self.raiz.bind("<Control-s>", lambda e: self._guardar())
        self.raiz.bind("<F5>", lambda e: self._compilar())

    def _crear_layout(self):
        # Marco superior con título y botones
        encabezado = tk.Frame(self.raiz, bg=COLOR_FONDO)
        encabezado.pack(fill=tk.X, padx=10, pady=(10, 4))

        titulo = tk.Label(encabezado,
                            text="Compilador de Pseudocódigo a Python",
                            bg=COLOR_FONDO, fg=COLOR_TEXTO,
                            font=("Segoe UI", 14, "bold"))
        titulo.pack(side=tk.LEFT)

        subtitulo = tk.Label(encabezado, text="versión 2.0",
                              bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                              font=("Segoe UI", 9))
        subtitulo.pack(side=tk.LEFT, padx=(8, 0), pady=(6, 0))

        # Tarjetas de estadísticas
        marco_stats = tk.Frame(self.raiz, bg=COLOR_FONDO)
        marco_stats.pack(fill=tk.X, padx=10, pady=4)

        self.stat_tokens = TarjetaEstadistica(marco_stats, "Tokens", COLOR_PRIMARIO)
        self.stat_simbolos = TarjetaEstadistica(marco_stats, "Símbolos", COLOR_INFO)
        self.stat_errores_l = TarjetaEstadistica(marco_stats, "Errores léxicos", COLOR_ERROR)
        self.stat_errores_s = TarjetaEstadistica(marco_stats, "Errores sintácticos", COLOR_ADVERT)
        self.stat_errores_m = TarjetaEstadistica(marco_stats, "Errores semánticos", "#7B1FA2")

        for stat in (self.stat_tokens, self.stat_simbolos,
                       self.stat_errores_l, self.stat_errores_s,
                       self.stat_errores_m):
            stat.pack(side=tk.LEFT, padx=(0, 8), fill=tk.Y)

        # Barra de botones
        barra_botones = tk.Frame(self.raiz, bg=COLOR_FONDO)
        barra_botones.pack(fill=tk.X, padx=10, pady=4)

        self._crear_boton(barra_botones, "Abrir", self._abrir, COLOR_PANEL)
        self._crear_boton(barra_botones, "Guardar", self._guardar, COLOR_PANEL)
        self._crear_boton(barra_botones, "Compilar (F5)", self._compilar,
                            COLOR_PRIMARIO, fg="white")
        self._crear_boton(barra_botones, "Limpiar", self._limpiar_resultados,
                            COLOR_PANEL)

        self.lbl_estado = tk.Label(barra_botones, text="Listo",
                                      bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                                      font=("Segoe UI", 9))
        self.lbl_estado.pack(side=tk.RIGHT, padx=8)

        # Panel divisible
        panel = tk.PanedWindow(self.raiz, orient=tk.VERTICAL,
                                  sashwidth=8, bg=COLOR_FONDO,
                                  bd=0)
        panel.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        # Sección superior: editor
        marco_editor = tk.Frame(panel, bg=COLOR_FONDO)
        panel.add(marco_editor, minsize=200, height=320)

        tk.Label(marco_editor, text="Código fuente",
                  bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                  font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 4))

        self.editor = EditorConNumeros(marco_editor)
        self.editor.pack(fill=tk.BOTH, expand=True)
        self._cargar_programa_inicial()

        # Sección inferior: resultados
        marco_res = tk.Frame(panel, bg=COLOR_FONDO)
        panel.add(marco_res, minsize=200)

        tk.Label(marco_res, text="Resultados del análisis",
                  bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                  font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 4))

        self.notebook = ttk.Notebook(marco_res)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._crear_pestana_tokens()
        self._crear_pestana_simbolos()
        self._crear_pestana_errores()
        self._crear_pestana_arbol()
        self._crear_pestana_python()

    def _crear_boton(self, padre, texto, comando, bg, fg=None):
        if fg is None:
            fg = COLOR_TEXTO
        b = tk.Button(padre, text=texto, command=comando,
                       bg=bg, fg=fg, bd=1, relief="solid",
                       activebackground=COLOR_PRIMARIO_HOVER if bg == COLOR_PRIMARIO else "#EEEEEE",
                       activeforeground="white" if bg == COLOR_PRIMARIO else COLOR_TEXTO,
                       font=("Segoe UI", 9), padx=14, pady=4,
                       cursor="hand2", highlightthickness=0)
        b.pack(side=tk.LEFT, padx=(0, 6))
        return b

    def _crear_pestana_tokens(self):
        marco = tk.Frame(self.notebook, bg=COLOR_PANEL)
        self.notebook.add(marco, text="  Tokens  ")

        cols = ("num", "tipo", "lexema", "linea", "columna")
        self.tabla_tokens = ttk.Treeview(marco, columns=cols, show="headings")
        for col, ancho, txt, anchor in [
            ("num", 50, "#", "center"),
            ("tipo", 200, "Tipo", "w"),
            ("lexema", 280, "Lexema", "w"),
            ("linea", 70, "Línea", "center"),
            ("columna", 80, "Columna", "center"),
        ]:
            self.tabla_tokens.heading(col, text=txt)
            self.tabla_tokens.column(col, width=ancho, anchor=anchor)

        self.tabla_tokens.tag_configure("alt", background=COLOR_FILA_ALT)

        scr = ttk.Scrollbar(marco, orient="vertical",
                              command=self.tabla_tokens.yview)
        self.tabla_tokens.configure(yscrollcommand=scr.set)
        scr.pack(side=tk.RIGHT, fill=tk.Y)
        self.tabla_tokens.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

    def _crear_pestana_simbolos(self):
        marco = tk.Frame(self.notebook, bg=COLOR_PANEL)
        self.notebook.add(marco, text="  Tabla de símbolos  ")

        cols = ("id", "lexema", "categoria", "tipo", "ambito",
                "nivel", "linea", "usos")
        self.tabla_simbolos = ttk.Treeview(marco, columns=cols, show="headings")
        for col, ancho, txt, anchor in [
            ("id", 50, "ID", "center"),
            ("lexema", 180, "Lexema", "w"),
            ("categoria", 130, "Categoría", "w"),
            ("tipo", 110, "Tipo", "w"),
            ("ambito", 130, "Ámbito", "w"),
            ("nivel", 60, "Nivel", "center"),
            ("linea", 80, "Línea decl.", "center"),
            ("usos", 200, "Líneas de uso", "w"),
        ]:
            self.tabla_simbolos.heading(col, text=txt)
            self.tabla_simbolos.column(col, width=ancho, anchor=anchor)

        self.tabla_simbolos.tag_configure("alt", background=COLOR_FILA_ALT)
        self.tabla_simbolos.tag_configure("funcion", background="#FFF8E1")
        self.tabla_simbolos.tag_configure("parametro", background="#F1F8E9")

        scr = ttk.Scrollbar(marco, orient="vertical",
                              command=self.tabla_simbolos.yview)
        self.tabla_simbolos.configure(yscrollcommand=scr.set)
        scr.pack(side=tk.RIGHT, fill=tk.Y)
        self.tabla_simbolos.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

    def _crear_pestana_errores(self):
        marco = tk.Frame(self.notebook, bg=COLOR_PANEL)
        self.notebook.add(marco, text="  Errores  ")

        cols = ("codigo", "fase", "linea", "columna", "lexema", "mensaje")
        self.tabla_errores = ttk.Treeview(marco, columns=cols, show="headings")
        for col, ancho, txt, anchor in [
            ("codigo", 70, "Código", "center"),
            ("fase", 100, "Fase", "w"),
            ("linea", 70, "Línea", "center"),
            ("columna", 80, "Columna", "center"),
            ("lexema", 200, "Lexema", "w"),
            ("mensaje", 470, "Mensaje", "w"),
        ]:
            self.tabla_errores.heading(col, text=txt)
            self.tabla_errores.column(col, width=ancho, anchor=anchor)

        self.tabla_errores.tag_configure("lex", background=COLOR_FILA_LEX)
        self.tabla_errores.tag_configure("sin", background=COLOR_FILA_SIN)
        self.tabla_errores.tag_configure("sem", background=COLOR_FILA_SEM)

        scr = ttk.Scrollbar(marco, orient="vertical",
                              command=self.tabla_errores.yview)
        self.tabla_errores.configure(yscrollcommand=scr.set)
        scr.pack(side=tk.RIGHT, fill=tk.Y)
        self.tabla_errores.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.tabla_errores.bind("<Double-1>", self._mostrar_detalle_error)

    def _crear_pestana_arbol(self):
        marco = tk.Frame(self.notebook, bg=COLOR_PANEL)
        self.notebook.add(marco, text="  Árbol sintáctico  ")

        self.area_ast = tk.Text(marco, wrap=tk.NONE, bd=0,
                                  font=("Consolas", 10), padx=8, pady=8,
                                  bg=COLOR_PANEL, fg=COLOR_TEXTO,
                                  state="disabled")
        scr_y = ttk.Scrollbar(marco, orient="vertical",
                                command=self.area_ast.yview)
        scr_x = ttk.Scrollbar(marco, orient="horizontal",
                                command=self.area_ast.xview)
        self.area_ast.configure(yscrollcommand=scr_y.set,
                                  xscrollcommand=scr_x.set)
        scr_y.pack(side=tk.RIGHT, fill=tk.Y)
        scr_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.area_ast.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

    def _crear_pestana_python(self):
        marco = tk.Frame(self.notebook, bg=COLOR_PANEL)
        self.notebook.add(marco, text="  Código Python  ")

        # Barra superior de acciones para el código generado
        barra = tk.Frame(marco, bg=COLOR_PANEL)
        barra.pack(fill=tk.X, padx=4, pady=4)

        self.btn_guardar_py = tk.Button(
            barra, text="Guardar .py", command=self._guardar_python,
            bg=COLOR_PANEL, fg=COLOR_TEXTO, bd=1, relief="solid",
            activebackground="#EEEEEE", font=("Segoe UI", 9),
            padx=12, pady=3, cursor="hand2",
            state="disabled",
        )
        self.btn_guardar_py.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_ejecutar_py = tk.Button(
            barra, text="▶ Ejecutar", command=self._ejecutar_python,
            bg=COLOR_EXITO, fg="white", bd=1, relief="solid",
            activebackground="#1B5E20", activeforeground="white",
            font=("Segoe UI", 9, "bold"), padx=14, pady=3, cursor="hand2",
            state="disabled",
        )
        self.btn_ejecutar_py.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_copiar_py = tk.Button(
            barra, text="Copiar al portapapeles", command=self._copiar_python,
            bg=COLOR_PANEL, fg=COLOR_TEXTO, bd=1, relief="solid",
            activebackground="#EEEEEE", font=("Segoe UI", 9),
            padx=12, pady=3, cursor="hand2",
            state="disabled",
        )
        self.btn_copiar_py.pack(side=tk.LEFT)

        # Etiqueta de info
        self.lbl_py_info = tk.Label(
            barra, text="(Compila el programa para generar código Python)",
            bg=COLOR_PANEL, fg=COLOR_TEXTO_SEC, font=("Segoe UI", 9),
        )
        self.lbl_py_info.pack(side=tk.RIGHT, padx=6)

        # Área de texto con el código generado
        marco_codigo = tk.Frame(marco, bg=COLOR_PANEL)
        marco_codigo.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        self.area_python = tk.Text(marco_codigo, wrap=tk.NONE, bd=1,
                                     relief="solid",
                                     font=("Consolas", 10), padx=8, pady=8,
                                     bg="#FAFAFA", fg=COLOR_TEXTO,
                                     state="disabled",
                                     highlightbackground=COLOR_BORDE,
                                     highlightthickness=0)
        py_scr_y = ttk.Scrollbar(marco_codigo, orient="vertical",
                                   command=self.area_python.yview)
        py_scr_x = ttk.Scrollbar(marco_codigo, orient="horizontal",
                                   command=self.area_python.xview)
        self.area_python.configure(yscrollcommand=py_scr_y.set,
                                     xscrollcommand=py_scr_x.set)
        py_scr_y.pack(side=tk.RIGHT, fill=tk.Y)
        py_scr_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.area_python.pack(fill=tk.BOTH, expand=True)

    # ---------- Acciones ----------

    def _cargar_programa_inicial(self):
        ejemplo = (
            "Algoritmo CalculoPromedio\n"
            "    Definir n1, n2, n3 Como Real\n"
            "    Definir promedio Como Real\n"
            "    Escribir \"Ingrese tres calificaciones:\"\n"
            "    Leer n1\n"
            "    Leer n2\n"
            "    Leer n3\n"
            "    promedio <- (n1 + n2 + n3) / 3\n"
            "    Si promedio >= 7 Y promedio <= 10 Entonces\n"
            "        Escribir \"Aprobado con \", promedio\n"
            "    Sino\n"
            "        Si promedio < 0 O promedio > 10 Entonces\n"
            "            Escribir \"Calificacion fuera de rango\"\n"
            "        Sino\n"
            "            Escribir \"Reprobado con \", promedio\n"
            "        FinSi\n"
            "    FinSi\n"
            "FinAlgoritmo\n"
        )
        self.editor.set_text(ejemplo)

    def _nuevo(self):
        self.editor.set_text("")
        self.archivo_actual = None
        self.raiz.title("Compilador Pseudocódigo a Python — v2.0")
        self._limpiar_resultados()

    def _abrir(self):
        ruta = filedialog.askopenfilename(
            title="Abrir archivo de pseudocódigo",
            initialdir=os.path.join(RUTA_BASE, "ejemplos"),
            filetypes=[("Pseudocódigo", "*.psc *.txt"), ("Todos", "*.*")],
        )
        if ruta:
            self._cargar_archivo(ruta)

    def _cargar_archivo(self, ruta: str) -> None:
        try:
            with open(ruta, encoding="utf-8") as f:
                contenido = f.read()
            self.editor.set_text(contenido)
            self.archivo_actual = ruta
            self.raiz.title(f"Compilador Pseudocódigo a Python — {os.path.basename(ruta)}")
            self._limpiar_resultados()
            self.lbl_estado.config(text=f"Cargado: {os.path.basename(ruta)}",
                                     fg=COLOR_EXITO)
        except Exception as ex:
            messagebox.showerror("Error al abrir", str(ex))

    def _guardar(self):
        if self.archivo_actual:
            try:
                with open(self.archivo_actual, "w", encoding="utf-8") as f:
                    f.write(self.editor.get_text())
                self.lbl_estado.config(
                    text=f"Guardado: {os.path.basename(self.archivo_actual)}",
                    fg=COLOR_EXITO)
            except Exception as ex:
                messagebox.showerror("Error al guardar", str(ex))
        else:
            self._guardar_como()

    def _guardar_como(self):
        ruta = filedialog.asksaveasfilename(
            title="Guardar como",
            defaultextension=".psc",
            filetypes=[("Pseudocódigo", "*.psc"), ("Texto", "*.txt")],
        )
        if ruta:
            self.archivo_actual = ruta
            self._guardar()
            self.raiz.title(f"Compilador Pseudocódigo a Python — {os.path.basename(ruta)}")

    def _limpiar_resultados(self):
        for tabla in (self.tabla_tokens, self.tabla_simbolos, self.tabla_errores):
            for item in tabla.get_children():
                tabla.delete(item)
        self.area_ast.configure(state="normal")
        self.area_ast.delete("1.0", tk.END)
        self.area_ast.configure(state="disabled")
        self.area_python.configure(state="normal")
        self.area_python.delete("1.0", tk.END)
        self.area_python.configure(state="disabled")
        self.btn_guardar_py.config(state="disabled")
        self.btn_ejecutar_py.config(state="disabled")
        self.btn_copiar_py.config(state="disabled")
        self.lbl_py_info.config(
            text="(Compila el programa para generar código Python)",
            fg=COLOR_TEXTO_SEC)
        self._codigo_python_actual = None
        self.editor.limpiar_resaltado()
        for stat in (self.stat_tokens, self.stat_simbolos,
                       self.stat_errores_l, self.stat_errores_s,
                       self.stat_errores_m):
            stat.actualizar(0)
        self.lbl_estado.config(text="Resultados limpiados", fg=COLOR_TEXTO_SEC)

    def _compilar(self):
        codigo = self.editor.get_text()
        if not codigo.strip():
            messagebox.showinfo("Vacío", "El editor no contiene código fuente.")
            return

        self._limpiar_resultados()

        try:
            comp = Compilador(codigo)
            tokens, reporte, tabla = comp.compilar()
            arbol = comp.arbol
            codigo_python = comp.codigo_python
        except Exception as ex:
            messagebox.showerror("Error interno",
                                  f"Excepción inesperada en el compilador:\n\n{ex}")
            import traceback
            traceback.print_exc()
            return

        # Tokens
        for i, tok in enumerate(tokens, start=1):
            if tok.tipo.name == "FIN_ARCHIVO":
                continue
            tag = "alt" if i % 2 == 0 else ""
            self.tabla_tokens.insert("", tk.END, values=(
                i, tok.tipo.name, tok.lexema, tok.linea, tok.columna
            ), tags=(tag,))

        # Símbolos
        for i, e in enumerate(tabla.todas_las_entradas(), start=1):
            usos = ", ".join(str(l) for l in e.lineas_uso) if e.lineas_uso else "—"
            cat = e.categoria.value
            if cat == "Función":
                tag = "funcion"
            elif cat == "Parámetro":
                tag = "parametro"
            else:
                tag = "alt" if i % 2 == 0 else ""
            self.tabla_simbolos.insert("", tk.END, values=(
                e.id, e.lexema, e.categoria.value, e.tipo.value,
                e.ambito, e.nivel, e.linea_decl, usos,
            ), tags=(tag,))

        # Errores
        for err in reporte:
            tag = ""
            if err.fase == FaseError.LEXICA:
                tag = "lex"
            elif err.fase == FaseError.SINTACTICA:
                tag = "sin"
            elif err.fase == FaseError.SEMANTICA:
                tag = "sem"
            self.tabla_errores.insert("", tk.END, values=(
                err.codigo, err.fase.value, err.linea, err.columna,
                err.lexema, err.mensaje,
            ), tags=(tag,))

        # Resaltar líneas con errores en el editor
        for err in reporte:
            color = "#FFCDD2" if err.fase == FaseError.LEXICA else \
                    "#FFE0B2" if err.fase == FaseError.SINTACTICA else \
                    "#BBDEFB"
            self.editor.resaltar_linea(err.linea, color)

        # Árbol AST
        if arbol is not None:
            self._mostrar_arbol_ast(arbol)

        # Código Python generado
        self._codigo_python_actual = codigo_python
        if codigo_python is not None:
            self.area_python.configure(state="normal")
            self.area_python.delete("1.0", tk.END)
            self.area_python.insert("1.0", codigo_python)
            self.area_python.configure(state="disabled")
            self.btn_guardar_py.config(state="normal")
            self.btn_ejecutar_py.config(state="normal")
            self.btn_copiar_py.config(state="normal")
            n_lineas = codigo_python.count("\n")
            self.lbl_py_info.config(
                text=f"✓ Código generado ({n_lineas} líneas) — listo para guardar y ejecutar",
                fg=COLOR_EXITO)
        else:
            self.area_python.configure(state="normal")
            self.area_python.delete("1.0", tk.END)
            if reporte.cantidad() > 0:
                msg = "# No se generó código Python.\n# Primero corrija los errores reportados en la pestaña Errores."
            else:
                msg = "# No se pudo generar código Python."
            self.area_python.insert("1.0", msg)
            self.area_python.configure(state="disabled")
            self.lbl_py_info.config(
                text="(El código Python solo se genera si no hay errores)",
                fg=COLOR_TEXTO_SEC)

        # Estadísticas
        n_tokens = len([t for t in tokens if t.tipo.name != "FIN_ARCHIVO"])
        n_lex = len(reporte.filtrar_por_fase(FaseError.LEXICA))
        n_sin = len(reporte.filtrar_por_fase(FaseError.SINTACTICA))
        n_sem = len(reporte.filtrar_por_fase(FaseError.SEMANTICA))

        self.stat_tokens.actualizar(n_tokens)
        self.stat_simbolos.actualizar(tabla.cantidad())
        self.stat_errores_l.actualizar(n_lex)
        self.stat_errores_s.actualizar(n_sin)
        self.stat_errores_m.actualizar(n_sem)

        # Mensaje de estado
        total_errores = reporte.cantidad()
        if total_errores == 0:
            self.lbl_estado.config(
                text=f"✓ Compilación exitosa: {n_tokens} tokens, {tabla.cantidad()} símbolos",
                fg=COLOR_EXITO)
            self.notebook.select(0)
        else:
            self.lbl_estado.config(
                text=f"✗ Compilación con {total_errores} error(es)",
                fg=COLOR_ERROR)
            self.notebook.select(2)

    def _mostrar_arbol_ast(self, programa: ast.Programa) -> None:
        """Imprime el AST en formato de árbol indentado."""
        lineas = [f"Programa: {programa.nombre}"]
        for s in programa.sentencias:
            lineas.extend(self._formatear_nodo(s, 1))
        self.area_ast.configure(state="normal")
        self.area_ast.delete("1.0", tk.END)
        self.area_ast.insert("1.0", "\n".join(lineas))
        self.area_ast.configure(state="disabled")

    def _formatear_nodo(self, nodo, nivel: int) -> list:
        prefijo = "│  " * (nivel - 1) + "├─ "
        lineas = []

        if isinstance(nodo, ast.Declaracion):
            lineas.append(f"{prefijo}Declaración: {', '.join(nodo.identificadores)} : {nodo.tipo}")
        elif isinstance(nodo, ast.Asignacion):
            lineas.append(f"{prefijo}Asignación: {nodo.identificador} <-")
            lineas.extend(self._formatear_expr(nodo.expresion, nivel + 1))
        elif isinstance(nodo, ast.Escribir):
            lineas.append(f"{prefijo}Escribir")
            for e in nodo.expresiones:
                lineas.extend(self._formatear_expr(e, nivel + 1))
        elif isinstance(nodo, ast.Leer):
            lineas.append(f"{prefijo}Leer: {nodo.identificador}")
        elif isinstance(nodo, ast.Si):
            lineas.append(f"{prefijo}Si")
            lineas.append("│  " * nivel + "├─ Condición:")
            lineas.extend(self._formatear_expr(nodo.condicion, nivel + 2))
            lineas.append("│  " * nivel + "├─ Entonces:")
            for s in nodo.bloque_si:
                lineas.extend(self._formatear_nodo(s, nivel + 2))
            if nodo.bloque_sino:
                lineas.append("│  " * nivel + "├─ Sino:")
                for s in nodo.bloque_sino:
                    lineas.extend(self._formatear_nodo(s, nivel + 2))
        elif isinstance(nodo, ast.Mientras):
            lineas.append(f"{prefijo}Mientras")
            lineas.append("│  " * nivel + "├─ Condición:")
            lineas.extend(self._formatear_expr(nodo.condicion, nivel + 2))
            lineas.append("│  " * nivel + "├─ Cuerpo:")
            for s in nodo.bloque:
                lineas.extend(self._formatear_nodo(s, nivel + 2))
        elif isinstance(nodo, ast.Para):
            lineas.append(f"{prefijo}Para {nodo.identificador}")
            lineas.append("│  " * nivel + "├─ Inicio:")
            lineas.extend(self._formatear_expr(nodo.inicio, nivel + 2))
            lineas.append("│  " * nivel + "├─ Fin:")
            lineas.extend(self._formatear_expr(nodo.fin, nivel + 2))
            if nodo.paso is not None:
                lineas.append("│  " * nivel + "├─ Paso:")
                lineas.extend(self._formatear_expr(nodo.paso, nivel + 2))
            lineas.append("│  " * nivel + "├─ Cuerpo:")
            for s in nodo.bloque:
                lineas.extend(self._formatear_nodo(s, nivel + 2))
        elif isinstance(nodo, ast.DefinirFuncion):
            params = ", ".join(f"{n}:{t}" for n, t in nodo.parametros)
            lineas.append(f"{prefijo}Función: {nodo.nombre}({params})")
            for s in nodo.bloque:
                lineas.extend(self._formatear_nodo(s, nivel + 1))
        elif isinstance(nodo, ast.Retornar):
            lineas.append(f"{prefijo}Retornar")
            lineas.extend(self._formatear_expr(nodo.expresion, nivel + 1))
        else:
            lineas.append(f"{prefijo}{type(nodo).__name__}")
        return lineas

    def _formatear_expr(self, expr, nivel: int) -> list:
        prefijo = "│  " * (nivel - 1) + "└─ "
        if expr is None:
            return [f"{prefijo}(vacío)"]
        if isinstance(expr, ast.LitEntero):
            return [f"{prefijo}Entero: {expr.valor}"]
        if isinstance(expr, ast.LitReal):
            return [f"{prefijo}Real: {expr.valor}"]
        if isinstance(expr, ast.LitCadena):
            return [f'{prefijo}Cadena: "{expr.valor}"']
        if isinstance(expr, ast.LitLogico):
            return [f"{prefijo}Lógico: {expr.valor}"]
        if isinstance(expr, ast.Identificador):
            return [f"{prefijo}Id: {expr.nombre}"]
        if isinstance(expr, ast.LlamadaFuncion):
            lineas = [f"{prefijo}Llamada: {expr.nombre}"]
            for arg in expr.argumentos:
                lineas.extend(self._formatear_expr(arg, nivel + 1))
            return lineas
        if isinstance(expr, ast.UnOp):
            lineas = [f"{prefijo}{expr.op}"]
            lineas.extend(self._formatear_expr(expr.operando, nivel + 1))
            return lineas
        if isinstance(expr, ast.BinOp):
            lineas = [f"{prefijo}{expr.op}"]
            lineas.extend(self._formatear_expr(expr.izq, nivel + 1))
            lineas.extend(self._formatear_expr(expr.der, nivel + 1))
            return lineas
        return [f"{prefijo}?"]

    def _mostrar_detalle_error(self, _evento):
        seleccion = self.tabla_errores.selection()
        if not seleccion:
            return
        valores = self.tabla_errores.item(seleccion[0])["values"]
        codigo, fase, linea, columna, lexema, mensaje = valores

        from src.errores import CATALOGO_ERRORES
        sugerencia = CATALOGO_ERRORES.get(codigo, (None, None, "—"))[2]

        detalle = (
            f"Código: {codigo}\n"
            f"Fase: {fase}\n"
            f"Ubicación: línea {linea}, columna {columna}\n"
            f"Lexema: {lexema or '(sin lexema)'}\n\n"
            f"Mensaje:\n{mensaje}\n\n"
            f"Sugerencia:\n{sugerencia}"
        )
        messagebox.showwarning(f"Detalle del error {codigo}", detalle)

    def _guardar_python(self):
        """Guarda el código Python generado en un archivo .py."""
        if not getattr(self, "_codigo_python_actual", None):
            return
        # Sugerir nombre basado en el archivo fuente actual
        nombre_sugerido = "programa.py"
        if self.archivo_actual:
            base = os.path.splitext(os.path.basename(self.archivo_actual))[0]
            nombre_sugerido = f"{base}.py"

        ruta = filedialog.asksaveasfilename(
            title="Guardar código Python generado",
            initialfile=nombre_sugerido,
            defaultextension=".py",
            filetypes=[("Archivo Python", "*.py"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        try:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(self._codigo_python_actual)
            messagebox.showinfo(
                "Guardado",
                f"Código Python guardado correctamente en:\n{ruta}\n\n"
                f"Para ejecutarlo, abra una terminal y escriba:\n"
                f"python \"{ruta}\""
            )
        except Exception as ex:
            messagebox.showerror("Error al guardar", str(ex))

    def _ejecutar_python(self):
        """Ejecuta el código Python generado en una ventana auxiliar."""
        if not getattr(self, "_codigo_python_actual", None):
            return

        import tempfile
        import subprocess

        # Guardar a archivo temporal
        try:
            tmpdir = tempfile.gettempdir()
            ruta_tmp = os.path.join(tmpdir, "compilador_pseudo_run.py")
            with open(ruta_tmp, "w", encoding="utf-8") as f:
                f.write(self._codigo_python_actual)
        except Exception as ex:
            messagebox.showerror("Error", f"No se pudo crear archivo temporal:\n{ex}")
            return

        # Abrir ventana de ejecución interactiva
        self._abrir_ventana_ejecucion(ruta_tmp)

    def _abrir_ventana_ejecucion(self, ruta_script: str):
        """Ventana de ejecución interactiva del programa generado.

        Implementación robusta:
        - Lee la salida del subproceso por líneas (no carácter por carácter)
          para evitar problemas con el buffering de stdout.
        - Usa una cola thread-safe (queue.Queue) para pasar líneas del hilo
          lector a la UI, que se actualiza periódicamente.
        - Lanza Python con el flag -u (sin buffering) para que la salida
          aparezca inmediatamente sin esperar a que se llene un buffer.
        """
        import subprocess
        import threading
        import queue

        ventana = tk.Toplevel(self.raiz)
        ventana.title("Ejecución del programa")
        ventana.geometry("720x520")
        ventana.configure(bg=COLOR_FONDO)

        tk.Label(ventana, text="Salida del programa",
                  bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                  font=("Segoe UI", 9)).pack(anchor="w", padx=10, pady=(10, 4))

        marco_salida = tk.Frame(ventana, bg=COLOR_FONDO)
        marco_salida.pack(fill=tk.BOTH, expand=True, padx=10)

        salida = tk.Text(marco_salida, wrap=tk.WORD, bd=1, relief="solid",
                          font=("Consolas", 10), bg="#1E1E1E", fg="#E0E0E0",
                          insertbackground="white",
                          highlightthickness=0)
        sb = ttk.Scrollbar(marco_salida, orient="vertical",
                            command=salida.yview)
        salida.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        salida.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Etiqueta de instrucciones
        tk.Label(ventana,
                  text="Entrada (cuando el programa pida un Leer, escriba aquí y presione Enter):",
                  bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                  font=("Segoe UI", 9)).pack(anchor="w", padx=10, pady=(8, 2))

        marco_entrada = tk.Frame(ventana, bg=COLOR_FONDO)
        marco_entrada.pack(fill=tk.X, padx=10, pady=(0, 6))

        entrada = tk.Entry(marco_entrada, font=("Consolas", 10),
                            bd=1, relief="solid",
                            highlightbackground=COLOR_BORDE)
        entrada.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)

        # Estado compartido entre el hilo lector y la UI
        estado = {
            "proceso": None,
            "terminado": False,
            "cola": queue.Queue(),  # líneas pendientes de mostrar
        }

        def escribir_salida(texto: str) -> None:
            salida.configure(state="normal")
            salida.insert(tk.END, texto)
            salida.see(tk.END)

        def enviar_entrada(event=None):
            if estado["proceso"] is None or estado["terminado"]:
                return
            valor = entrada.get()
            entrada.delete(0, tk.END)
            # Eco visual de lo que el usuario escribió (en verde)
            salida.configure(state="normal")
            salida.insert(tk.END, valor + "\n", ("usuario",))
            salida.tag_configure("usuario", foreground="#81C784")
            salida.see(tk.END)
            try:
                estado["proceso"].stdin.write(valor + "\n")
                estado["proceso"].stdin.flush()
            except (BrokenPipeError, OSError):
                pass

        entrada.bind("<Return>", enviar_entrada)

        btn_enviar = tk.Button(marco_entrada, text="Enviar",
                                 command=enviar_entrada,
                                 bg=COLOR_PRIMARIO, fg="white",
                                 bd=1, relief="solid",
                                 font=("Segoe UI", 9), padx=14, pady=2,
                                 cursor="hand2")
        btn_enviar.pack(side=tk.LEFT, padx=(6, 0))

        # Botones inferiores
        marco_bot = tk.Frame(ventana, bg=COLOR_FONDO)
        marco_bot.pack(fill=tk.X, padx=10, pady=(2, 10))

        def detener():
            if estado["proceso"] is not None and not estado["terminado"]:
                try:
                    estado["proceso"].terminate()
                except Exception:
                    pass

        btn_detener = tk.Button(marco_bot, text="⏹ Detener",
                                  command=detener,
                                  bg=COLOR_PANEL, fg=COLOR_ERROR,
                                  bd=1, relief="solid",
                                  font=("Segoe UI", 9), padx=14, pady=2,
                                  cursor="hand2")
        btn_detener.pack(side=tk.LEFT)

        btn_cerrar = tk.Button(marco_bot, text="Cerrar",
                                 command=ventana.destroy,
                                 bg=COLOR_PANEL, fg=COLOR_TEXTO,
                                 bd=1, relief="solid",
                                 font=("Segoe UI", 9), padx=14, pady=2,
                                 cursor="hand2")
        btn_cerrar.pack(side=tk.RIGHT)

        # ----- Hilo lector -----
        def hilo_lector():
            """Lee la salida del subproceso línea por línea y la encola."""
            try:
                proc = subprocess.Popen(
                    [sys.executable, "-u", ruta_script],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,           # buffering por línea
                    encoding="utf-8",
                    errors="replace",
                )
                estado["proceso"] = proc
                estado["cola"].put(("info", "--- Ejecutando programa ---\n"))

                # Lectura por líneas: readline() bloquea hasta tener una línea
                # completa o hasta que el proceso cierre stdout.
                for linea in iter(proc.stdout.readline, ""):
                    estado["cola"].put(("out", linea))

                proc.stdout.close()
                proc.wait()
                estado["terminado"] = True
                estado["cola"].put(
                    ("info", f"\n--- Programa terminado (código {proc.returncode}) ---\n")
                )
            except Exception as ex:
                estado["cola"].put(("error", f"\nError de ejecución: {ex}\n"))
                estado["terminado"] = True

        # ----- Poll de la cola desde la UI -----
        def procesar_cola():
            """Vacía la cola de mensajes pendientes hacia el widget de salida."""
            try:
                while True:
                    tipo, contenido = estado["cola"].get_nowait()
                    if tipo == "info":
                        salida.configure(state="normal")
                        salida.insert(tk.END, contenido, ("info",))
                        salida.tag_configure("info", foreground="#4CAF50")
                    elif tipo == "error":
                        salida.configure(state="normal")
                        salida.insert(tk.END, contenido, ("err",))
                        salida.tag_configure("err", foreground="#EF5350")
                    else:
                        escribir_salida(contenido)
                    salida.see(tk.END)
            except queue.Empty:
                pass

            # Reprogramar el poll cada 50ms mientras la ventana exista
            if ventana.winfo_exists():
                ventana.after(50, procesar_cola)

        # Lanzar lector e iniciar el polling
        threading.Thread(target=hilo_lector, daemon=True).start()
        ventana.after(50, procesar_cola)
        entrada.focus()

    def _copiar_python(self):
        """Copia el código Python al portapapeles."""
        if not getattr(self, "_codigo_python_actual", None):
            return
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(self._codigo_python_actual)
        self.lbl_estado.config(text="Código Python copiado al portapapeles",
                                 fg=COLOR_EXITO)

    # ----- Integrantes del equipo (nombre, archivo de foto, color de avatar) -----
    EQUIPO = [
        ("Juan Diego Tamayo de la Cruz",       "juan_diego.png", "#1976D2"),
        ("Uriel Alejandro Martínez Martínez",  "uriel.png",      "#2E7D32"),
        ("Vanessa Fernanda Arreola García",    "vanessa.png",    "#AD1457"),
    ]
    FOTO_TAM = 140  # tamaño objetivo en píxeles (cuadrado)

    def _acerca_de(self):
        ventana = tk.Toplevel(self.raiz)
        ventana.title("Acerca de")
        ventana.configure(bg=COLOR_FONDO)
        ventana.geometry("760x720")
        ventana.minsize(640, 520)
        ventana.transient(self.raiz)

        # Mantenemos referencias a las PhotoImage para que el GC no las libere.
        ventana._fotos_refs = []

        # ---------- Área desplazable ----------
        # Envolvemos todo el contenido en un Canvas con scrollbar para que
        # quepa en pantallas pequeñas sin recortar secciones.
        contenedor = tk.Frame(ventana, bg=COLOR_FONDO)
        contenedor.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(contenedor, bg=COLOR_FONDO, bd=0,
                            highlightthickness=0)
        scroll = ttk.Scrollbar(contenedor, orient="vertical",
                                command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)

        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        contenido = tk.Frame(canvas, bg=COLOR_FONDO)
        canvas.create_window((0, 0), window=contenido, anchor="nw",
                              tags="contenido")

        def _ajustar_scroll(_e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        contenido.bind("<Configure>", _ajustar_scroll)

        def _ajustar_ancho(e):
            # Hacer que el frame interno ocupe todo el ancho del canvas
            canvas.itemconfig("contenido", width=e.width)
        canvas.bind("<Configure>", _ajustar_ancho)

        def _on_mousewheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        ventana.bind("<Destroy>",
                      lambda _e: canvas.unbind_all("<MouseWheel>"))

        # ============================================================
        # SECCIÓN 1 — Encabezado
        # ============================================================
        tk.Label(contenido,
                  text="Compilador de Pseudocódigo a Python",
                  bg=COLOR_FONDO, fg=COLOR_TEXTO,
                  font=("Segoe UI", 16, "bold")
                  ).pack(padx=24, pady=(20, 2))
        tk.Label(contenido,
                  text="Versión 2.0 — Compilador completo",
                  bg=COLOR_FONDO, fg=COLOR_PRIMARIO,
                  font=("Segoe UI", 10, "bold")
                  ).pack(pady=(0, 4))
        tk.Label(contenido,
                  text=("Herramienta didáctica que traduce pseudocódigo en español\n"
                        "a un programa Python ejecutable, mostrando explícitamente\n"
                        "las cuatro fases clásicas de un compilador."),
                  bg=COLOR_FONDO, fg=COLOR_TEXTO_SEC,
                  font=("Segoe UI", 10), justify="center"
                  ).pack(pady=(0, 14))

        ttk.Separator(contenido, orient="horizontal").pack(
            fill=tk.X, padx=40, pady=(0, 12))

        # ============================================================
        # SECCIÓN 2 — Datos académicos
        # ============================================================
        self._seccion_titulo(contenido, "Información académica")
        marco_info = tk.Frame(contenido, bg=COLOR_FONDO)
        marco_info.pack(pady=(0, 12))
        info_rows = [
            ("Asignatura:",    "Lenguajes y Autómatas II"),
            ("Institución:",   "Tecnológico Nacional de México — IT Celaya"),
            ("Carrera:",       "Ingeniería en Sistemas Computacionales"),
            ("Proyecto:",      "Compilador completo (entregable final)"),
        ]
        for etiqueta, valor in info_rows:
            fila = tk.Frame(marco_info, bg=COLOR_FONDO)
            fila.pack(anchor="center", pady=1)
            tk.Label(fila, text=etiqueta, bg=COLOR_FONDO,
                      fg=COLOR_TEXTO_SEC, font=("Segoe UI", 9, "bold"),
                      width=14, anchor="e"
                      ).pack(side=tk.LEFT, padx=(0, 8))
            tk.Label(fila, text=valor, bg=COLOR_FONDO, fg=COLOR_TEXTO,
                      font=("Segoe UI", 9), anchor="w"
                      ).pack(side=tk.LEFT)

        ttk.Separator(contenido, orient="horizontal").pack(
            fill=tk.X, padx=40, pady=(8, 12))

        # ============================================================
        # SECCIÓN 3 — Equipo de desarrollo (tarjetas con foto)
        # ============================================================
        self._seccion_titulo(contenido, "Equipo de desarrollo")
        marco_equipo = tk.Frame(contenido, bg=COLOR_FONDO)
        marco_equipo.pack(padx=20, pady=(0, 14))

        carpeta_fotos = os.path.join(RUTA_BASE, "assets", "equipo")
        for nombre, archivo, color in self.EQUIPO:
            ruta_foto = os.path.join(carpeta_fotos, archivo)
            tarjeta = self._tarjeta_integrante(marco_equipo, nombre,
                                                ruta_foto, color, ventana)
            tarjeta.pack(side=tk.LEFT, padx=8)

        ttk.Separator(contenido, orient="horizontal").pack(
            fill=tk.X, padx=40, pady=(0, 12))

        # ============================================================
        # SECCIÓN 4 — Características principales
        # ============================================================
        self._seccion_titulo(contenido, "Características principales")
        caracteristicas = [
            "Análisis léxico mediante autómatas finitos deterministas (AFD)",
            "Análisis sintáctico LL(1) descendente recursivo con recuperación de errores",
            "Análisis semántico con tabla de símbolos por ámbitos",
            "Generación de código Python 3 ejecutable",
            "Editor con resaltado de sintaxis por categoría léxica",
            "Ejecución integrada del programa generado (entrada y salida en vivo)",
            "Catálogo de 43 códigos de error con sugerencias de corrección",
            "Soporte para condiciones compuestas con Y, O, NO",
            "Soporte para comentarios de línea (//) y de bloque (/* */)",
        ]
        marco_carac = tk.Frame(contenido, bg=COLOR_FONDO)
        marco_carac.pack(padx=40, pady=(0, 12), anchor="w", fill=tk.X)
        for c in caracteristicas:
            fila = tk.Frame(marco_carac, bg=COLOR_FONDO)
            fila.pack(anchor="w", fill=tk.X)
            tk.Label(fila, text="•", bg=COLOR_FONDO, fg=COLOR_PRIMARIO,
                      font=("Segoe UI", 10, "bold")
                      ).pack(side=tk.LEFT, padx=(0, 6))
            tk.Label(fila, text=c, bg=COLOR_FONDO, fg=COLOR_TEXTO,
                      font=("Segoe UI", 9), anchor="w", justify="left"
                      ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Separator(contenido, orient="horizontal").pack(
            fill=tk.X, padx=40, pady=(8, 12))

        # ============================================================
        # SECCIÓN 5 — Lenguaje soportado (resumen rápido)
        # ============================================================
        self._seccion_titulo(contenido, "Lenguaje soportado")
        marco_lang = tk.Frame(contenido, bg=COLOR_FONDO)
        marco_lang.pack(padx=40, pady=(0, 12), fill=tk.X)
        lang_rows = [
            ("Tipos de dato",        "Entero, Real, Cadena, Logico, Caracter"),
            ("Estructuras",          "Si/Sino/FinSi, Mientras/FinMientras, Para/FinPara"),
            ("Funciones",            "Funcion / FinFuncion / Retornar"),
            ("E/S",                  "Leer, Escribir"),
            ("Operadores lógicos",   "Y, O, NO"),
            ("Operadores aritm.",    "+   −   *   /   ^   MOD"),
            ("Operadores relac.",    "=   <>   <   >   <=   >="),
            ("Asignación",           "<-"),
        ]
        for etiqueta, valor in lang_rows:
            fila = tk.Frame(marco_lang, bg=COLOR_FONDO)
            fila.pack(anchor="w", fill=tk.X, pady=1)
            tk.Label(fila, text=etiqueta, bg=COLOR_FONDO,
                      fg=COLOR_TEXTO_SEC, font=("Segoe UI", 9, "bold"),
                      width=20, anchor="w"
                      ).pack(side=tk.LEFT, padx=(0, 8))
            tk.Label(fila, text=valor, bg=COLOR_FONDO, fg=COLOR_TEXTO,
                      font=("Consolas", 10), anchor="w"
                      ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Separator(contenido, orient="horizontal").pack(
            fill=tk.X, padx=40, pady=(8, 12))

        # ============================================================
        # SECCIÓN 6 — Implementación
        # ============================================================
        self._seccion_titulo(contenido, "Implementación")
        tk.Label(contenido,
                  text=("Escrito íntegramente en Python 3 con la biblioteca\n"
                        "estándar (Tkinter, subprocess, threading, queue). Sin\n"
                        "dependencias externas: el proyecto se ejecuta con un\n"
                        "intérprete de Python recién instalado.\n\n"
                        "El código Python que genera el compilador se guarda en\n"
                        "un archivo y se lanza como subproceso aislado, capturando\n"
                        "su entrada y salida en vivo desde la propia interfaz."),
                  bg=COLOR_FONDO, fg=COLOR_TEXTO,
                  font=("Segoe UI", 9), justify="center"
                  ).pack(padx=40, pady=(0, 16))

        # ============================================================
        # Botón de cierre (fuera del área scrollable)
        # ============================================================
        marco_btn = tk.Frame(ventana, bg=COLOR_FONDO)
        marco_btn.pack(fill=tk.X, pady=(0, 14))
        tk.Button(marco_btn, text="Cerrar", command=ventana.destroy,
                   bg=COLOR_PRIMARIO, fg="white",
                   activebackground=COLOR_PRIMARIO_HOVER,
                   activeforeground="white",
                   bd=0, font=("Segoe UI", 9, "bold"),
                   padx=22, pady=5, cursor="hand2").pack()

        # Centrar la ventana sobre la principal
        ventana.update_idletasks()
        x = self.raiz.winfo_rootx() + (self.raiz.winfo_width() - ventana.winfo_width()) // 2
        y = self.raiz.winfo_rooty() + (self.raiz.winfo_height() - ventana.winfo_height()) // 2
        ventana.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _seccion_titulo(self, padre, texto: str) -> None:
        """Etiqueta de cabecera para una sección del diálogo Acerca de."""
        tk.Label(padre, text=texto, bg=COLOR_FONDO, fg=COLOR_PRIMARIO,
                  font=("Segoe UI", 11, "bold")
                  ).pack(pady=(0, 8))

    def _tarjeta_integrante(self, padre, nombre: str, ruta_foto: str,
                              color_fallback: str, ventana_owner) -> tk.Frame:
        """Crea una tarjeta vertical con foto (o placeholder) y nombre."""
        tarjeta = tk.Frame(padre, bg=COLOR_PANEL, bd=1, relief="solid",
                            highlightbackground=COLOR_BORDE,
                            highlightthickness=0)

        foto = self._cargar_foto(ruta_foto)
        if foto is not None:
            # PhotoImage existente: la guardamos como referencia para que el GC
            # no la libere mientras la ventana esté abierta.
            ventana_owner._fotos_refs.append(foto)
            lbl_foto = tk.Label(tarjeta, image=foto, bg=COLOR_PANEL,
                                  bd=0)
        else:
            # Placeholder: cuadrado de color con las iniciales del integrante
            iniciales = self._iniciales(nombre)
            lbl_foto = tk.Label(tarjeta, text=iniciales,
                                  bg=color_fallback, fg="white",
                                  font=("Segoe UI", 28, "bold"),
                                  width=4, height=2)
        lbl_foto.pack(padx=10, pady=(10, 6))

        # Nombre en dos líneas si es muy largo
        tk.Label(tarjeta, text=nombre, bg=COLOR_PANEL, fg=COLOR_TEXTO,
                  font=("Segoe UI", 9, "bold"),
                  wraplength=self.FOTO_TAM + 20, justify="center"
                  ).pack(padx=10, pady=(0, 10))
        return tarjeta

    def _cargar_foto(self, ruta: str):
        """Carga una foto y la redimensiona a FOTO_TAM × FOTO_TAM.

        Estrategia de carga:
        1. Si Pillow está instalada, se usa para abrir cualquier formato común
           (PNG, JPG, JPEG, GIF, BMP, WebP) y se redimensiona con calidad
           bilineal manteniendo proporciones. Esto también tolera el caso
           común de archivos con extensión .png que internamente son JPEG.
        2. Sin Pillow, se cae al PhotoImage nativo (solo PNG/GIF real,
           con redimensionado por factor entero usando subsample()).
        Si todo falla, retorna None y la tarjeta muestra un placeholder.
        """
        if not os.path.isfile(ruta):
            return None

        # --- Camino preferido: Pillow ---
        try:
            from PIL import Image, ImageTk
            img = Image.open(ruta)
            # Recorte cuadrado central (para que todas las fotos queden iguales)
            ancho, alto = img.size
            lado = min(ancho, alto)
            izq = (ancho - lado) // 2
            arr = (alto - lado) // 2
            img = img.crop((izq, arr, izq + lado, arr + lado))
            img = img.resize((self.FOTO_TAM, self.FOTO_TAM),
                              Image.LANCZOS)
            return ImageTk.PhotoImage(img)
        except ImportError:
            pass  # Pillow no está instalada — probamos con Tk nativo
        except Exception:
            return None  # archivo corrupto o formato extraño

        # --- Camino de respaldo: PhotoImage nativo de Tk ---
        try:
            img = tk.PhotoImage(file=ruta)
            ancho, alto = img.width(), img.height()
            mayor = max(ancho, alto)
            if mayor > self.FOTO_TAM:
                factor = max(1, mayor // self.FOTO_TAM)
                img = img.subsample(factor, factor)
            return img
        except tk.TclError:
            return None

    @staticmethod
    def _iniciales(nombre_completo: str) -> str:
        """Extrae iniciales del nombre y primer apellido para el placeholder."""
        partes = [p for p in nombre_completo.split() if p]
        if not partes:
            return "?"
        if len(partes) == 1:
            return partes[0][0].upper()
        return (partes[0][0] + partes[1][0]).upper()


def main():
    raiz = tk.Tk()
    VentanaPrincipal(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
