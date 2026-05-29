"""
generador.py
------------
Generador de código Python a partir del AST.

Recorre el árbol sintáctico producido por el parser y emite código Python
equivalente que puede ejecutarse directamente con cualquier intérprete
Python 3 estándar.

Reglas de traducción principales:
    Algoritmo X ... FinAlgoritmo  →  def main(): ...; main()
    Definir x Como Entero          →  x = 0 (con inicialización por tipo)
    x <- expr                      →  x = expr
    Escribir a, b, c               →  print(a, b, c, sep="")
    Leer x                         →  x = leer_tipo(x_tipo)  (función auxiliar)
    Si cond Entonces ... FinSi     →  if cond: ...
    Mientras cond Hacer ...        →  while cond: ...
    Para i <- a Hasta b Hacer ...  →  for i in range(a, b+1): ...
    Funcion f(x Como T) ... FinFuncion → def f(x): ...
    Retornar e                     →  return e

Operadores:
    <-      →  =
    =       →  ==
    <>      →  !=
    Y, O, NO → and, or, not
    MOD     →  %
    ^       →  **
    Verdadero, Falso → True, False
"""

from typing import List
from . import ast_nodos as ast
from .tabla_simbolos import TablaSimbolos, TipoDato, CategoriaSimbolo


# Valores por defecto según tipo declarado
VALORES_INICIALES = {
    "Entero": "0",
    "Real": "0.0",
    "Cadena": '""',
    "Logico": "False",
    "Caracter": '""',
}

# Conversión de operadores de pseudocódigo a Python
OPERADORES_BIN = {
    "+": "+", "-": "-", "*": "*", "/": "/",
    "^": "**", "MOD": "%",
    "=": "==", "<>": "!=", "<": "<", ">": ">",
    "<=": "<=", ">=": ">=",
    "Y": "and", "O": "or",
}

OPERADORES_UN = {
    "NO": "not ",
    "+": "+",
    "-": "-",
}


class GeneradorPython:
    """
    Recorre el AST y produce código Python equivalente.

    Uso:
        gen = GeneradorPython(tabla_simbolos)
        codigo = gen.generar(arbol_ast)
    """

    def __init__(self, tabla: TablaSimbolos):
        self.tabla = tabla
        self.lineas: List[str] = []
        self.indent = 0
        # Diccionario nombre -> tipo declarado (para Leer y conversiones)
        self._tipos_variables = {}

    # ---------- API ----------

    def generar(self, programa: ast.Programa) -> str:
        """Retorna el código Python como cadena, listo para escribir a archivo."""
        self.lineas = []
        self.indent = 0

        self._emitir_encabezado(programa)
        self._construir_mapa_tipos()
        self._emitir_helpers()
        self._emitir_funciones(programa)
        self._emitir_main(programa)
        self._emitir_pie()

        return "\n".join(self.lineas) + "\n"

    # ---------- Emisión de partes principales ----------

    def _emitir_encabezado(self, programa: ast.Programa) -> None:
        self._linea("# -*- coding: utf-8 -*-")
        self._linea("# Código Python generado automáticamente por el")
        self._linea("# Compilador de Pseudocódigo en Español a Python")
        self._linea(f"# Programa fuente: {programa.nombre}")
        self._linea("")

    def _construir_mapa_tipos(self) -> None:
        """Pre-procesa la tabla de símbolos para conocer el tipo de cada variable."""
        for entrada in self.tabla.todas_las_entradas():
            if entrada.categoria in (CategoriaSimbolo.VARIABLE,
                                      CategoriaSimbolo.PARAMETRO):
                self._tipos_variables[entrada.lexema] = entrada.tipo

    def _emitir_helpers(self) -> None:
        """Funciones auxiliares para Leer con conversión de tipo."""
        self._linea("# ----- Funciones auxiliares de entrada -----")
        self._linea("def _leer_entero(prompt=''):")
        self.indent += 1
        self._linea("try: return int(input(prompt))")
        self._linea("except (ValueError, EOFError): return 0")
        self.indent -= 1
        self._linea("")
        self._linea("def _leer_real(prompt=''):")
        self.indent += 1
        self._linea("try: return float(input(prompt))")
        self._linea("except (ValueError, EOFError): return 0.0")
        self.indent -= 1
        self._linea("")
        self._linea("def _leer_cadena(prompt=''):")
        self.indent += 1
        self._linea("try: return input(prompt)")
        self._linea("except EOFError: return ''")
        self.indent -= 1
        self._linea("")
        self._linea("def _leer_logico(prompt=''):")
        self.indent += 1
        self._linea("try: return input(prompt).strip().lower() in ('verdadero','true','1','si','sí')")
        self._linea("except EOFError: return False")
        self.indent -= 1
        self._linea("")

    def _emitir_funciones(self, programa: ast.Programa) -> None:
        """Emite todas las funciones definidas a nivel global."""
        funciones = [s for s in programa.sentencias
                       if isinstance(s, ast.DefinirFuncion)]
        if not funciones:
            return
        self._linea("# ----- Funciones definidas por el usuario -----")
        for f in funciones:
            self._emitir_funcion(f)
            self._linea("")

    def _emitir_funcion(self, nodo: ast.DefinirFuncion) -> None:
        params = ", ".join(nombre for nombre, _ in nodo.parametros)
        self._linea(f"def {nodo.nombre}({params}):")
        self.indent += 1

        # Registrar tipos de parámetros (sobreescriben en este scope)
        for nombre, tipo_nombre in nodo.parametros:
            tipo_real = {"Entero": TipoDato.ENTERO, "Real": TipoDato.REAL,
                          "Cadena": TipoDato.CADENA, "Logico": TipoDato.LOGICO,
                          "Caracter": TipoDato.CARACTER}.get(
                              tipo_nombre, TipoDato.INDETERMINADO)
            self._tipos_variables[nombre] = tipo_real

        if not nodo.bloque:
            self._linea("pass")
        else:
            for s in nodo.bloque:
                self._emitir_sentencia(s)
        self.indent -= 1

    def _emitir_main(self, programa: ast.Programa) -> None:
        """Emite la función main() con el cuerpo del Algoritmo principal."""
        self._linea("# ----- Programa principal -----")
        self._linea("def main():")
        self.indent += 1

        # Cuerpo: todo lo que no sea una función
        cuerpo = [s for s in programa.sentencias
                    if not isinstance(s, ast.DefinirFuncion)]

        if not cuerpo:
            self._linea("pass")
        else:
            for s in cuerpo:
                self._emitir_sentencia(s)

        self.indent -= 1
        self._linea("")

    def _emitir_pie(self) -> None:
        self._linea('if __name__ == "__main__":')
        self.indent += 1
        self._linea("main()")
        self.indent -= 1

    # ---------- Sentencias ----------

    def _emitir_sentencia(self, s) -> None:
        if isinstance(s, ast.Declaracion):
            self._emitir_declaracion(s)
        elif isinstance(s, ast.Asignacion):
            self._emitir_asignacion(s)
        elif isinstance(s, ast.Escribir):
            self._emitir_escribir(s)
        elif isinstance(s, ast.Leer):
            self._emitir_leer(s)
        elif isinstance(s, ast.Si):
            self._emitir_si(s)
        elif isinstance(s, ast.Mientras):
            self._emitir_mientras(s)
        elif isinstance(s, ast.Para):
            self._emitir_para(s)
        elif isinstance(s, ast.Retornar):
            self._emitir_retornar(s)
        elif isinstance(s, ast.DefinirFuncion):
            # Las funciones globales ya se emitieron al inicio.
            # Si por alguna razón aparece anidada, también se emite.
            self._emitir_funcion(s)
        # otros nodos se ignoran

    def _emitir_declaracion(self, s: ast.Declaracion) -> None:
        """Definir x, y Como Entero  →  x = 0; y = 0"""
        valor = VALORES_INICIALES.get(s.tipo, "None")
        for nombre in s.identificadores:
            self._linea(f"{nombre} = {valor}")

    def _emitir_asignacion(self, s: ast.Asignacion) -> None:
        # Caso especial: llamada a función como sentencia (id = "_")
        if s.identificador == "_":
            self._linea(self._expr(s.expresion))
            return
        self._linea(f"{s.identificador} = {self._expr(s.expresion)}")

    def _emitir_escribir(self, s: ast.Escribir) -> None:
        partes = [self._expr(e) for e in s.expresiones]
        # Usar sep="" para que la concatenación sea natural (estilo PSeInt)
        if len(partes) == 1:
            self._linea(f"print({partes[0]})")
        else:
            args = ", ".join(partes)
            self._linea(f'print({args}, sep="")')

    def _emitir_leer(self, s: ast.Leer) -> None:
        tipo = self._tipos_variables.get(s.identificador, TipoDato.INDETERMINADO)
        if tipo == TipoDato.ENTERO:
            funcion = "_leer_entero"
        elif tipo == TipoDato.REAL:
            funcion = "_leer_real"
        elif tipo == TipoDato.LOGICO:
            funcion = "_leer_logico"
        else:
            funcion = "_leer_cadena"
        self._linea(f"{s.identificador} = {funcion}()")

    def _emitir_si(self, s: ast.Si) -> None:
        cond = self._expr(s.condicion)
        self._linea(f"if {cond}:")
        self.indent += 1
        if s.bloque_si:
            for ss in s.bloque_si:
                self._emitir_sentencia(ss)
        else:
            self._linea("pass")
        self.indent -= 1

        if s.bloque_sino:
            self._linea("else:")
            self.indent += 1
            for ss in s.bloque_sino:
                self._emitir_sentencia(ss)
            self.indent -= 1

    def _emitir_mientras(self, s: ast.Mientras) -> None:
        cond = self._expr(s.condicion)
        self._linea(f"while {cond}:")
        self.indent += 1
        if s.bloque:
            for ss in s.bloque:
                self._emitir_sentencia(ss)
        else:
            self._linea("pass")
        self.indent -= 1

    def _emitir_para(self, s: ast.Para) -> None:
        """
        Para i <- ini Hasta fin Con Paso paso Hacer ... FinPara
        →  i = ini
            while i <= fin:       (o >= si paso negativo)
                ...
                i = i + paso
        Implementación con while para soportar paso variable o negativo.
        """
        ini = self._expr(s.inicio)
        fin = self._expr(s.fin)
        paso = self._expr(s.paso) if s.paso is not None else "1"

        # Inicialización
        self._linea(f"{s.identificador} = {ini}")

        # Condición depende del signo del paso. Lo dejamos genérico:
        # mientras (paso >= 0 y i <= fin) o (paso < 0 y i >= fin)
        self._linea(
            f"while ({paso} >= 0 and {s.identificador} <= {fin}) or "
            f"({paso} < 0 and {s.identificador} >= {fin}):"
        )
        self.indent += 1
        if s.bloque:
            for ss in s.bloque:
                self._emitir_sentencia(ss)
        self._linea(f"{s.identificador} = {s.identificador} + {paso}")
        self.indent -= 1

    def _emitir_retornar(self, s: ast.Retornar) -> None:
        if s.expresion is not None:
            self._linea(f"return {self._expr(s.expresion)}")
        else:
            self._linea("return")

    # ---------- Expresiones ----------

    def _expr(self, e) -> str:
        if e is None:
            return "None"
        if isinstance(e, ast.LitEntero):
            return str(e.valor)
        if isinstance(e, ast.LitReal):
            return str(e.valor)
        if isinstance(e, ast.LitCadena):
            # Escape de comillas dobles y backslashes
            valor_escapado = e.valor.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{valor_escapado}"'
        if isinstance(e, ast.LitLogico):
            return "True" if e.valor else "False"
        if isinstance(e, ast.Identificador):
            return e.nombre
        if isinstance(e, ast.LlamadaFuncion):
            args = ", ".join(self._expr(a) for a in e.argumentos)
            return f"{e.nombre}({args})"
        if isinstance(e, ast.UnOp):
            op = OPERADORES_UN.get(e.op, e.op)
            operando = self._expr(e.operando)
            if e.op == "NO":
                return f"(not {operando})"
            return f"({op}{operando})"
        if isinstance(e, ast.BinOp):
            izq = self._expr(e.izq)
            der = self._expr(e.der)
            op_py = OPERADORES_BIN.get(e.op, e.op)
            return f"({izq} {op_py} {der})"
        return "None"

    # ---------- Utilidades ----------

    def _linea(self, texto: str) -> None:
        self.lineas.append("    " * self.indent + texto)
