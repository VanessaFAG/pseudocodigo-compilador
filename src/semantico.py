"""
semantico.py
------------
Analizador semántico.

Recorre el AST producido por el parser y realiza verificaciones que no
pueden expresarse en la gramática:

- Declaración previa al uso de variables (M001)
- Redeclaración de identificadores en el mismo ámbito (M002)
- Compatibilidad de tipos en asignaciones (M003)
- Compatibilidad de tipos en operaciones (M004, M009, M010)
- Funciones no declaradas (M005)
- Número y tipo de argumentos en llamadas (M006, M007)
- Uso de variable como función (M008)
- Tipo Lógico en condiciones (M011)
- Tipo Entero en control de ciclo Para (M012)
- 'Retornar' solo dentro de funciones (M013)

Llena la tabla de símbolos con la información completa: categorías reales,
tipos, ámbitos correctos.
"""

from typing import List, Optional, Set
from . import ast_nodos as ast
from .errores import ReporteErrores
from .tabla_simbolos import (TablaSimbolos, CategoriaSimbolo, TipoDato,
                              EntradaSimbolo)


# Mapa de nombres de tipo (BNF) a TipoDato del AST/tabla
NOMBRES_A_TIPO = {
    "Entero": TipoDato.ENTERO,
    "Real": TipoDato.REAL,
    "Cadena": TipoDato.CADENA,
    "Logico": TipoDato.LOGICO,
    "Caracter": TipoDato.CARACTER,
}

# Tipos numéricos
TIPOS_NUMERICOS = {TipoDato.ENTERO, TipoDato.REAL}


class AnalizadorSemantico:
    """
    Recorre el AST verificando reglas semánticas.

    Uso:
        sem = AnalizadorSemantico(reporte, tabla)
        sem.analizar(arbol_ast)
    """

    def __init__(self, reporte: ReporteErrores, tabla: TablaSimbolos):
        self.reporte = reporte
        self.tabla = tabla
        self._funcion_actual: Optional[str] = None  # nombre o None si está fuera

    # ---------- Punto de entrada ----------

    def analizar(self, programa: ast.Programa) -> None:
        # Registrar el nombre del programa como función "global" (categoría INDETERMINADA)
        if programa.nombre:
            self.tabla.insertar(programa.nombre, programa.linea,
                                 categoria=CategoriaSimbolo.INDETERMINADA,
                                 tipo=TipoDato.VOID)

        # PRIMERA PASADA: registrar todas las funciones globales
        # Esto permite invocar funciones antes de su declaración textual
        for sentencia in programa.sentencias:
            if isinstance(sentencia, ast.DefinirFuncion):
                self._registrar_funcion(sentencia)

        # SEGUNDA PASADA: analizar el cuerpo del programa
        self._analizar_bloque(programa.sentencias)

    # ---------- Registro previo de funciones ----------

    def _registrar_funcion(self, nodo: ast.DefinirFuncion) -> None:
        existente = self.tabla.buscar(nodo.nombre)
        if existente is not None and existente.ambito == "global":
            self.reporte.agregar("M002", nodo.linea, nodo.columna, nodo.nombre)
            return

        params_tipos = []
        for _, tipo_nombre in nodo.parametros:
            params_tipos.append(NOMBRES_A_TIPO.get(tipo_nombre, TipoDato.INDETERMINADO))

        # Inferir tipo de retorno buscando un Retornar en el cuerpo
        tipo_retorno = self._inferir_tipo_retorno(nodo)

        entrada = self.tabla.insertar(
            nodo.nombre, nodo.linea,
            categoria=CategoriaSimbolo.FUNCION,
            tipo=tipo_retorno,
        )
        if entrada is not None:
            entrada.params = params_tipos

    def _inferir_tipo_retorno(self, nodo: ast.DefinirFuncion) -> TipoDato:
        """
        Recorre superficialmente el cuerpo de la función buscando un
        'Retornar' y deduce el tipo del valor retornado de manera básica.
        Si no encuentra, retorna VOID.
        """
        # Crear un mini-mapa de tipos de parámetros para inferir desde ID
        tipos_locales = {}
        for nombre_param, tipo_nombre in nodo.parametros:
            tipos_locales[nombre_param] = NOMBRES_A_TIPO.get(tipo_nombre, TipoDato.INDETERMINADO)

        return self._buscar_retorno(nodo.bloque, tipos_locales)

    def _buscar_retorno(self, sentencias, tipos_locales) -> TipoDato:
        for s in sentencias:
            if isinstance(s, ast.Retornar):
                return self._tipo_simple(s.expresion, tipos_locales)
            if isinstance(s, ast.Si):
                t = self._buscar_retorno(s.bloque_si, tipos_locales)
                if t != TipoDato.VOID:
                    return t
                t = self._buscar_retorno(s.bloque_sino, tipos_locales)
                if t != TipoDato.VOID:
                    return t
            if isinstance(s, (ast.Mientras, ast.Para)):
                t = self._buscar_retorno(s.bloque, tipos_locales)
                if t != TipoDato.VOID:
                    return t
        return TipoDato.VOID

    def _tipo_simple(self, expr, tipos_locales) -> TipoDato:
        """Inferencia ligera de tipos sin tabla de símbolos completa."""
        if expr is None:
            return TipoDato.VOID
        if isinstance(expr, ast.LitEntero):
            return TipoDato.ENTERO
        if isinstance(expr, ast.LitReal):
            return TipoDato.REAL
        if isinstance(expr, ast.LitCadena):
            return TipoDato.CADENA
        if isinstance(expr, ast.LitLogico):
            return TipoDato.LOGICO
        if isinstance(expr, ast.Identificador):
            return tipos_locales.get(expr.nombre, TipoDato.INDETERMINADO)
        if isinstance(expr, ast.BinOp):
            ti = self._tipo_simple(expr.izq, tipos_locales)
            td = self._tipo_simple(expr.der, tipos_locales)
            if expr.op in ("Y", "O"):
                return TipoDato.LOGICO
            if expr.op in ("=", "<>", "<", ">", "<=", ">="):
                return TipoDato.LOGICO
            if expr.op == "/":
                return TipoDato.REAL
            if expr.op == "MOD":
                return TipoDato.ENTERO
            if ti == TipoDato.REAL or td == TipoDato.REAL:
                return TipoDato.REAL
            if ti == TipoDato.CADENA and td == TipoDato.CADENA and expr.op == "+":
                return TipoDato.CADENA
            return TipoDato.ENTERO
        return TipoDato.INDETERMINADO

    # ---------- Análisis de bloques ----------

    def _analizar_bloque(self, sentencias: List[ast.Sentencia]) -> None:
        for s in sentencias:
            self._analizar_sentencia(s)

    def _analizar_sentencia(self, s: ast.Sentencia) -> None:
        if isinstance(s, ast.Declaracion):
            self._analizar_declaracion(s)
        elif isinstance(s, ast.Asignacion):
            self._analizar_asignacion(s)
        elif isinstance(s, ast.Escribir):
            self._analizar_escribir(s)
        elif isinstance(s, ast.Leer):
            self._analizar_leer(s)
        elif isinstance(s, ast.Si):
            self._analizar_si(s)
        elif isinstance(s, ast.Mientras):
            self._analizar_mientras(s)
        elif isinstance(s, ast.Para):
            self._analizar_para(s)
        elif isinstance(s, ast.DefinirFuncion):
            self._analizar_funcion(s)
        elif isinstance(s, ast.Retornar):
            self._analizar_retornar(s)

    # ---------- Sentencias específicas ----------

    def _analizar_declaracion(self, s: ast.Declaracion) -> None:
        tipo = NOMBRES_A_TIPO.get(s.tipo, TipoDato.INDETERMINADO)
        for nombre in s.identificadores:
            entrada = self.tabla.insertar(
                nombre, s.linea,
                categoria=CategoriaSimbolo.VARIABLE,
                tipo=tipo,
            )
            if entrada is None:
                # Ya existía en el ámbito actual
                self.reporte.agregar("M002", s.linea, s.columna, nombre)

    def _analizar_asignacion(self, s: ast.Asignacion) -> None:
        # Caso especial: llamada a función como sentencia (id ficticio "_")
        if s.identificador == "_":
            self._tipo_de(s.expresion)  # solo verifica
            return

        entrada = self.tabla.buscar(s.identificador)
        if entrada is None:
            self.reporte.agregar("M001", s.linea, s.columna, s.identificador)
            return

        if entrada.categoria == CategoriaSimbolo.FUNCION:
            self.reporte.agregar("M008", s.linea, s.columna, s.identificador)
            return

        self.tabla.registrar_uso(s.identificador, s.linea)

        tipo_expr = self._tipo_de(s.expresion)
        if not self._tipos_compatibles(entrada.tipo, tipo_expr):
            self.reporte.agregar("M003", s.linea, s.columna, s.identificador)

    def _analizar_escribir(self, s: ast.Escribir) -> None:
        for expr in s.expresiones:
            self._tipo_de(expr)

    def _analizar_leer(self, s: ast.Leer) -> None:
        entrada = self.tabla.buscar(s.identificador)
        if entrada is None:
            self.reporte.agregar("M001", s.linea, s.columna, s.identificador)
            return
        self.tabla.registrar_uso(s.identificador, s.linea)

    def _analizar_si(self, s: ast.Si) -> None:
        tipo_cond = self._tipo_de(s.condicion)
        if tipo_cond not in (TipoDato.LOGICO, TipoDato.INDETERMINADO):
            self.reporte.agregar("M011", s.linea, s.columna, "")
        self._analizar_bloque(s.bloque_si)
        self._analizar_bloque(s.bloque_sino)

    def _analizar_mientras(self, s: ast.Mientras) -> None:
        tipo_cond = self._tipo_de(s.condicion)
        if tipo_cond not in (TipoDato.LOGICO, TipoDato.INDETERMINADO):
            self.reporte.agregar("M011", s.linea, s.columna, "")
        self._analizar_bloque(s.bloque)

    def _analizar_para(self, s: ast.Para) -> None:
        entrada = self.tabla.buscar(s.identificador)
        if entrada is None:
            self.reporte.agregar("M001", s.linea, s.columna, s.identificador)
        else:
            if entrada.tipo not in (TipoDato.ENTERO, TipoDato.INDETERMINADO):
                self.reporte.agregar("M012", s.linea, s.columna, s.identificador)
            self.tabla.registrar_uso(s.identificador, s.linea)

        # Verificar tipos de inicio, fin y paso
        for nombre_expr, expr in [("inicio", s.inicio), ("fin", s.fin), ("paso", s.paso)]:
            if expr is not None:
                tipo = self._tipo_de(expr)
                if tipo not in (TipoDato.ENTERO, TipoDato.REAL,
                                  TipoDato.INDETERMINADO):
                    self.reporte.agregar("M009", s.linea, s.columna, "")

        self._analizar_bloque(s.bloque)

    def _analizar_funcion(self, s: ast.DefinirFuncion) -> None:
        # La función ya fue registrada en la primera pasada.
        # Aquí abrimos un ámbito para sus parámetros y cuerpo.
        self.tabla.abrir_ambito(s.nombre)

        for nombre_param, tipo_nombre in s.parametros:
            tipo_param = NOMBRES_A_TIPO.get(tipo_nombre, TipoDato.INDETERMINADO)
            entrada = self.tabla.insertar(
                nombre_param, s.linea,
                categoria=CategoriaSimbolo.PARAMETRO,
                tipo=tipo_param,
            )
            if entrada is None:
                self.reporte.agregar("M002", s.linea, s.columna, nombre_param)

        # Marcamos que estamos dentro de una función
        funcion_anterior = self._funcion_actual
        self._funcion_actual = s.nombre

        self._analizar_bloque(s.bloque)

        self._funcion_actual = funcion_anterior
        self.tabla.cerrar_ambito()

    def _analizar_retornar(self, s: ast.Retornar) -> None:
        if self._funcion_actual is None:
            self.reporte.agregar("M013", s.linea, s.columna, "")
        if s.expresion is not None:
            self._tipo_de(s.expresion)

    # ============================================================
    # Inferencia de tipos en expresiones
    # ============================================================

    def _tipo_de(self, expr: Optional[ast.Expresion]) -> TipoDato:
        if expr is None:
            return TipoDato.INDETERMINADO

        if isinstance(expr, ast.LitEntero):
            return TipoDato.ENTERO
        if isinstance(expr, ast.LitReal):
            return TipoDato.REAL
        if isinstance(expr, ast.LitCadena):
            return TipoDato.CADENA
        if isinstance(expr, ast.LitLogico):
            return TipoDato.LOGICO

        if isinstance(expr, ast.Identificador):
            entrada = self.tabla.buscar(expr.nombre)
            if entrada is None:
                self.reporte.agregar("M001", expr.linea, expr.columna, expr.nombre)
                return TipoDato.INDETERMINADO
            if entrada.categoria == CategoriaSimbolo.FUNCION:
                self.reporte.agregar("M008", expr.linea, expr.columna, expr.nombre)
                return TipoDato.INDETERMINADO
            self.tabla.registrar_uso(expr.nombre, expr.linea)
            return entrada.tipo

        if isinstance(expr, ast.LlamadaFuncion):
            return self._tipo_llamada(expr)

        if isinstance(expr, ast.UnOp):
            return self._tipo_unop(expr)

        if isinstance(expr, ast.BinOp):
            return self._tipo_binop(expr)

        return TipoDato.INDETERMINADO

    def _tipo_llamada(self, expr: ast.LlamadaFuncion) -> TipoDato:
        entrada = self.tabla.buscar(expr.nombre)
        if entrada is None:
            self.reporte.agregar("M005", expr.linea, expr.columna, expr.nombre)
            # Aún así inferimos tipos de argumentos para reportar más errores
            for arg in expr.argumentos:
                self._tipo_de(arg)
            return TipoDato.INDETERMINADO

        if entrada.categoria != CategoriaSimbolo.FUNCION:
            self.reporte.agregar("M008", expr.linea, expr.columna, expr.nombre)
            return TipoDato.INDETERMINADO

        self.tabla.registrar_uso(expr.nombre, expr.linea)

        # Verificar aridad
        if len(expr.argumentos) != len(entrada.params):
            self.reporte.agregar("M006", expr.linea, expr.columna, expr.nombre)

        # Verificar tipos de argumentos
        for i, arg in enumerate(expr.argumentos):
            tipo_arg = self._tipo_de(arg)
            if i < len(entrada.params):
                if not self._tipos_compatibles(entrada.params[i], tipo_arg):
                    self.reporte.agregar("M007", expr.linea, expr.columna,
                                          expr.nombre)

        return entrada.tipo

    def _tipo_unop(self, expr: ast.UnOp) -> TipoDato:
        tipo_op = self._tipo_de(expr.operando)
        if expr.op == "NO":
            if tipo_op not in (TipoDato.LOGICO, TipoDato.INDETERMINADO):
                self.reporte.agregar("M010", expr.linea, expr.columna, expr.op)
            return TipoDato.LOGICO
        if expr.op in ("+", "-"):
            if tipo_op not in TIPOS_NUMERICOS and tipo_op != TipoDato.INDETERMINADO:
                self.reporte.agregar("M009", expr.linea, expr.columna, expr.op)
            return tipo_op
        return TipoDato.INDETERMINADO

    def _tipo_binop(self, expr: ast.BinOp) -> TipoDato:
        tipo_izq = self._tipo_de(expr.izq)
        tipo_der = self._tipo_de(expr.der)
        op = expr.op

        # Operadores lógicos
        if op in ("Y", "O"):
            if (tipo_izq not in (TipoDato.LOGICO, TipoDato.INDETERMINADO) or
                tipo_der not in (TipoDato.LOGICO, TipoDato.INDETERMINADO)):
                self.reporte.agregar("M010", expr.linea, expr.columna, op)
            return TipoDato.LOGICO

        # Operadores relacionales
        if op in ("=", "<>", "<", ">", "<=", ">="):
            # Ambos operandos deben ser comparables (mismo tipo o ambos numéricos)
            if not self._tipos_comparables(tipo_izq, tipo_der):
                self.reporte.agregar("M004", expr.linea, expr.columna, op)
            return TipoDato.LOGICO

        # Operadores aritméticos
        if op in ("+", "-", "*", "/", "^", "MOD"):
            # Caso especial: '+' entre cadenas (concatenación) — opcional
            if op == "+" and tipo_izq == TipoDato.CADENA and tipo_der == TipoDato.CADENA:
                return TipoDato.CADENA

            if (tipo_izq not in TIPOS_NUMERICOS and tipo_izq != TipoDato.INDETERMINADO):
                self.reporte.agregar("M009", expr.linea, expr.columna, op)
            if (tipo_der not in TIPOS_NUMERICOS and tipo_der != TipoDato.INDETERMINADO):
                self.reporte.agregar("M009", expr.linea, expr.columna, op)

            # Si alguno es Real, el resultado es Real; si ambos Entero, Entero.
            # MOD siempre produce Entero (los operandos deberían ser enteros).
            if op == "MOD":
                return TipoDato.ENTERO
            if op == "/":
                return TipoDato.REAL  # división produce real
            if tipo_izq == TipoDato.REAL or tipo_der == TipoDato.REAL:
                return TipoDato.REAL
            return TipoDato.ENTERO

        return TipoDato.INDETERMINADO

    # ---------- Compatibilidad de tipos ----------

    def _tipos_compatibles(self, esperado: TipoDato, dado: TipoDato) -> bool:
        """¿Se puede asignar 'dado' a una variable de tipo 'esperado'?"""
        if esperado == TipoDato.INDETERMINADO or dado == TipoDato.INDETERMINADO:
            return True  # no podemos verificar, no marcamos error
        if esperado == dado:
            return True
        # Coerción Entero -> Real
        if esperado == TipoDato.REAL and dado == TipoDato.ENTERO:
            return True
        return False

    def _tipos_comparables(self, t1: TipoDato, t2: TipoDato) -> bool:
        """¿Se pueden comparar dos valores de estos tipos con =, <>, <, >, etc.?"""
        if t1 == TipoDato.INDETERMINADO or t2 == TipoDato.INDETERMINADO:
            return True
        if t1 == t2:
            return True
        if t1 in TIPOS_NUMERICOS and t2 in TIPOS_NUMERICOS:
            return True
        return False
