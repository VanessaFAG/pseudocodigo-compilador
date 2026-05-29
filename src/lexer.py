"""
lexer.py
--------
Analizador léxico (scanner) del compilador.

Implementa el AFD maestro que despacha a sub-autómatas especializados según
el primer carácter del lexema:

    - AFD de identificador y palabra reservada (sección 3.3 del documento)
    - AFD de número entero y real (sección 3.4)
    - AFD de cadena (sección 3.5)
    - AFD de operadores que inician con < (sección 3.6)
    - Reconocimiento directo de operadores y delimitadores simples

Cada AFD consume caracteres del buffer de entrada usando peek() y avanzar(),
manteniendo actualizados los contadores de línea y columna para el reporte
de errores.
"""

from typing import List, Optional
from .tokens import Token, TipoToken, PALABRAS_RESERVADAS
from .errores import ReporteErrores


LONGITUD_MAX_ID = 32

# Distancia máxima permitida para sugerir una palabra reservada como
# corrección. 1 = un solo carácter cambiado/agregado/eliminado (ej: "Algoritmoo").
# 2 = hasta dos cambios (ej: "Algorritmoo"). Más alto produce falsos positivos.
DISTANCIA_MAX_SUGERENCIA = 2

# Lista en minúsculas para detectar palabras reservadas con capitalización
# incorrecta (ej: "algoritmo" en lugar de "Algoritmo").
# Excluimos las reservadas muy cortas (Y, O, NO, Si, Como) porque sus
# minúsculas coinciden con identificadores comunes (y, o, no, si, como)
# y producirían demasiados falsos positivos.
RESERVADAS_LOWER = {
    p.lower(): p for p in PALABRAS_RESERVADAS.keys() if len(p) >= 4
}


def distancia_levenshtein(a: str, b: str) -> int:
    """
    Calcula la distancia de edición entre dos cadenas.
    Mide cuántas inserciones, eliminaciones o sustituciones de caracteres
    se necesitan para convertir 'a' en 'b'.
    """
    if len(a) < len(b):
        return distancia_levenshtein(b, a)
    if len(b) == 0:
        return len(a)
    fila_anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        fila_actual = [i + 1]
        for j, cb in enumerate(b):
            inserciones = fila_anterior[j + 1] + 1
            eliminaciones = fila_actual[j] + 1
            sustituciones = fila_anterior[j] + (ca != cb)
            fila_actual.append(min(inserciones, eliminaciones, sustituciones))
        fila_anterior = fila_actual
    return fila_anterior[-1]


def sugerir_palabra_reservada(lexema: str) -> Optional[str]:
    """
    Si el lexema se parece mucho a una palabra reservada, retorna esa
    palabra como sugerencia. De lo contrario retorna None.

    Estrategia conservadora para evitar falsos positivos:
    - Distancia 1 siempre se sugiere (ej: "Algoritmoo" -> "Algoritmo")
    - Distancia 2 solo se sugiere si la palabra es larga (>=6 chars)
    - Identificadores cortos (<=3 chars) nunca se sugieren
    - No se sugiere si ya es reservada o es L007 (capitalización)
    """
    if lexema in PALABRAS_RESERVADAS:
        return None
    if lexema.lower() in RESERVADAS_LOWER:
        return None  # Es L007 (capitalización), no L006

    # Identificadores cortos no son confundibles con reservadas largas
    if len(lexema) <= 3:
        return None

    mejor_candidato = None
    mejor_distancia = DISTANCIA_MAX_SUGERENCIA + 1

    for reservada in PALABRAS_RESERVADAS.keys():
        # Solo comparar con reservadas de longitud comparable
        if abs(len(lexema) - len(reservada)) > DISTANCIA_MAX_SUGERENCIA:
            continue
        # Las reservadas muy cortas (Y, O, NO, Si) no se sugieren para
        # identificadores largos
        if len(reservada) <= 3:
            continue

        d = distancia_levenshtein(lexema, reservada)
        if d < mejor_distancia:
            mejor_distancia = d
            mejor_candidato = reservada

    # Aceptamos siempre distancia 1 (claramente una falta de ortografía)
    if mejor_distancia == 1:
        return mejor_candidato
    # Distancia 2 solo si la reservada es larga (evita falsos positivos
    # como "Demo" -> "Como" donde la distancia 2 es engañosa)
    if mejor_distancia == 2 and mejor_candidato and len(mejor_candidato) >= 6:
        return mejor_candidato

    return None


class AnalizadorLexico:
    """
    Recorre la cadena de entrada y produce una lista de tokens.

    Uso típico:
        lexer = AnalizadorLexico(codigo_fuente)
        tokens, reporte = lexer.analizar()
    """

    def __init__(self, fuente: str):
        self.fuente = fuente
        self.pos = 0
        self.linea = 1
        self.columna = 1
        self.tokens: List[Token] = []
        self.reporte = ReporteErrores()

    # ---------- Operaciones primitivas sobre el buffer ----------

    def _hay_mas(self) -> bool:
        """¿Quedan caracteres por leer?"""
        return self.pos < len(self.fuente)

    def _peek(self, offset: int = 0) -> str:
        """Mira el carácter en la posición actual + offset sin consumirlo."""
        p = self.pos + offset
        if p < len(self.fuente):
            return self.fuente[p]
        return ""  # cadena vacía representa EOF

    def _avanzar(self) -> str:
        """Consume y retorna el carácter actual, actualizando línea/columna."""
        if not self._hay_mas():
            return ""
        c = self.fuente[self.pos]
        self.pos += 1
        if c == "\n":
            self.linea += 1
            self.columna = 1
        else:
            self.columna += 1
        return c

    # ---------- Función principal ----------

    def analizar(self):
        """Procesa toda la entrada y retorna (tokens, reporte_errores)."""
        while self._hay_mas():
            self._saltar_blancos()
            if not self._hay_mas():
                break

            c = self._peek()
            linea_inicio = self.linea
            col_inicio = self.columna

            # ----- AFD maestro: despachar según el primer carácter -----
            if c.isalpha() or c == "_":
                self._afd_identificador(linea_inicio, col_inicio)
            elif c.isdigit():
                self._afd_numero(linea_inicio, col_inicio)
            elif c == '"':
                self._afd_cadena(linea_inicio, col_inicio)
            elif c == "<":
                self._afd_menor_asignacion(linea_inicio, col_inicio)
            elif c == ">":
                self._afd_mayor(linea_inicio, col_inicio)
            elif c in "+-*/^=":
                self._operador_simple(linea_inicio, col_inicio, c)
            elif c in "(),;":
                self._delimitador(linea_inicio, col_inicio, c)
            else:
                # Carácter no reconocido: error L001
                self.reporte.agregar("L001", linea_inicio, col_inicio, c)
                self._avanzar()

        # Token virtual de fin de archivo
        self.tokens.append(Token(TipoToken.FIN_ARCHIVO, "", self.linea, self.columna))
        return self.tokens, self.reporte

    # ---------- Manejo de blancos y comentarios ----------

    def _saltar_blancos(self) -> None:
        """Descarta espacios, tabuladores, saltos de línea y comentarios.

        Sintaxis de comentarios reconocida:
            //   comentario hasta fin de línea (estilo C/PSeInt)
            /* */ comentario de bloque, puede abarcar varias líneas
        """
        while self._hay_mas():
            c = self._peek()
            if c in " \t\r\n":
                self._avanzar()
            elif c == "/" and self._peek(1) == "/":
                self._saltar_comentario_linea()
            elif c == "/" and self._peek(1) == "*":
                self._saltar_comentario_bloque()
            else:
                break

    def _saltar_comentario_linea(self) -> None:
        """Consume desde '//' hasta el siguiente salto de línea (sin incluirlo)."""
        self._avanzar()  # '/'
        self._avanzar()  # '/'
        while self._hay_mas() and self._peek() != "\n":
            self._avanzar()

    def _saltar_comentario_bloque(self) -> None:
        """Consume desde '/*' hasta el primer '*/'. Reporta L008 si no se cierra."""
        linea_apertura = self.linea
        columna_apertura = self.columna
        self._avanzar()  # '/'
        self._avanzar()  # '*'
        while self._hay_mas():
            if self._peek() == "*" and self._peek(1) == "/":
                self._avanzar()  # '*'
                self._avanzar()  # '/'
                return
            self._avanzar()
        # EOF sin haber visto '*/'
        self.reporte.agregar("L008", linea_apertura, columna_apertura, "/*")

    # ---------- AFD: identificador y palabra reservada ----------

    def _afd_identificador(self, linea: int, columna: int) -> None:
        """
        Reconoce: [A-Za-z_][A-Za-z0-9_]*
        Estados q0 -> q1 -> q2 según el documento (sección 3.3).
        Al aceptar, consulta la tabla de reservadas para clasificar.
        """
        lexema = ""

        # q0 -> q1: primer carácter (letra o _)
        lexema += self._avanzar()

        # q1 -> q1: letras, dígitos, _
        while self._hay_mas():
            c = self._peek()
            if c.isalnum() or c == "_":
                lexema += self._avanzar()
            else:
                break  # transición a q2 (no se consume el carácter)

        # Validar longitud (regla léxica adicional del proyecto)
        if len(lexema) > LONGITUD_MAX_ID:
            self.reporte.agregar("L005", linea, columna, lexema)
            return

        # Consultar tabla de reservadas
        if lexema in PALABRAS_RESERVADAS:
            tipo = PALABRAS_RESERVADAS[lexema]
            self.tokens.append(Token(tipo, lexema, linea, columna))
            return

        # ¿Es una palabra reservada con capitalización incorrecta? (L007)
        # Ej: "algoritmo" en lugar de "Algoritmo", "SI" en lugar de "Si"
        if lexema.lower() in RESERVADAS_LOWER:
            forma_correcta = RESERVADAS_LOWER[lexema.lower()]
            self.reporte.agregar("L007", linea, columna,
                                 f"{lexema} (¿quiso decir '{forma_correcta}'?)")
            # Continuamos emitiendo el token como ID para no romper el análisis
            self.tokens.append(Token(TipoToken.ID, lexema, linea, columna))
            return

        # ¿Se parece mucho a una palabra reservada? (L006, falta de ortografía)
        # Ej: "Algoritmoo", "Escrbir", "Mientars"
        sugerencia = sugerir_palabra_reservada(lexema)
        if sugerencia is not None:
            self.reporte.agregar("L006", linea, columna,
                                 f"{lexema} (¿quiso decir '{sugerencia}'?)")
            # Continuamos como ID para que el análisis no se corte
            self.tokens.append(Token(TipoToken.ID, lexema, linea, columna))
            return

        # Identificador normal (definido por el programador)
        self.tokens.append(Token(TipoToken.ID, lexema, linea, columna))

    # ---------- AFD: número entero y real ----------

    def _afd_numero(self, linea: int, columna: int) -> None:
        """
        Reconoce enteros y reales según el documento (sección 3.4).
        Estados q0 -> q1 (entero, aceptación) -> q2 (punto) -> q3 (real, aceptación).
        Si tras el punto no hay dígito, dispara error L003.
        """
        lexema = ""

        # q0 -> q1: primer dígito
        lexema += self._avanzar()

        # q1 -> q1: más dígitos
        while self._hay_mas() and self._peek().isdigit():
            lexema += self._avanzar()

        # ¿Hay punto decimal? Posible transición a real
        if self._hay_mas() and self._peek() == "." and self._peek(1).isdigit():
            # q1 -> q2 -> q3 (consumimos punto y al menos un dígito)
            lexema += self._avanzar()  # punto
            while self._hay_mas() and self._peek().isdigit():
                lexema += self._avanzar()
            self.tokens.append(Token(TipoToken.LIT_REAL, lexema, linea, columna))
            return

        # ¿Punto sin dígito subsecuente? Error
        if self._hay_mas() and self._peek() == ".":
            lexema += self._avanzar()
            self.reporte.agregar("L003", linea, columna, lexema)
            return

        # Caso normal: entero
        self.tokens.append(Token(TipoToken.LIT_ENTERO, lexema, linea, columna))

    # ---------- AFD: cadena de caracteres ----------

    def _afd_cadena(self, linea: int, columna: int) -> None:
        """
        Reconoce cadenas delimitadas por comilla doble (sección 3.5).
        Si encuentra salto de línea o EOF antes del cierre, dispara L002.
        El lexema final NO incluye las comillas delimitadoras.
        """
        self._avanzar()  # consume la comilla de apertura
        contenido = ""

        while self._hay_mas():
            c = self._peek()
            if c == '"':
                self._avanzar()  # consume comilla de cierre
                self.tokens.append(Token(TipoToken.LIT_CADENA, contenido, linea, columna))
                return
            if c == "\n":
                # Cadena sin cerrar: error L002 y abortar reconocimiento
                self.reporte.agregar("L002", linea, columna, contenido)
                return
            contenido += self._avanzar()

        # Llegamos a EOF sin cerrar la cadena
        self.reporte.agregar("L002", linea, columna, contenido)

    # ---------- AFD: operadores que inician con < ----------

    def _afd_menor_asignacion(self, linea: int, columna: int) -> None:
        """
        Reconoce <, <=, <>, <- según el documento (sección 3.6).
        Usa lookahead de un carácter para decidir el token.
        """
        self._avanzar()  # consume '<', estamos en q1

        siguiente = self._peek()
        if siguiente == "=":
            self._avanzar()
            self.tokens.append(Token(TipoToken.MENOR_IGUAL, "<=", linea, columna))
        elif siguiente == ">":
            self._avanzar()
            self.tokens.append(Token(TipoToken.DISTINTO, "<>", linea, columna))
        elif siguiente == "-":
            self._avanzar()
            self.tokens.append(Token(TipoToken.ASIGNACION, "<-", linea, columna))
        else:
            # q1 acepta por defecto: emitir MENOR sin consumir el siguiente
            self.tokens.append(Token(TipoToken.MENOR, "<", linea, columna))

    # ---------- AFD: operadores que inician con > ----------

    def _afd_mayor(self, linea: int, columna: int) -> None:
        """Reconoce > o >= con lookahead."""
        self._avanzar()  # consume '>'

        if self._peek() == "=":
            self._avanzar()
            self.tokens.append(Token(TipoToken.MAYOR_IGUAL, ">=", linea, columna))
        else:
            self.tokens.append(Token(TipoToken.MAYOR, ">", linea, columna))

    # ---------- Reconocimiento directo: operadores simples ----------

    def _operador_simple(self, linea: int, columna: int, c: str) -> None:
        """Operadores aritméticos y el = de comparación."""
        self._avanzar()
        mapa = {
            "+": TipoToken.OP_SUMA,
            "-": TipoToken.OP_RESTA,
            "*": TipoToken.OP_MULT,
            "/": TipoToken.OP_DIV,
            "^": TipoToken.OP_POT,
            "=": TipoToken.OP_IGUAL,
        }
        self.tokens.append(Token(mapa[c], c, linea, columna))

    # ---------- Reconocimiento directo: delimitadores ----------

    def _delimitador(self, linea: int, columna: int, c: str) -> None:
        self._avanzar()
        mapa = {
            "(": TipoToken.PAR_IZQ,
            ")": TipoToken.PAR_DER,
            ",": TipoToken.COMA,
            ";": TipoToken.PUNTO_COMA,
        }
        self.tokens.append(Token(mapa[c], c, linea, columna))
