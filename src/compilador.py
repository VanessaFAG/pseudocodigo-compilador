"""
compilador.py
-------------
Coordinador principal: orquesta las cuatro fases del compilador.

Fase 1: Análisis léxico (lexer)
Fase 2: Análisis sintáctico (parser) → produce AST
Fase 3: Análisis semántico (semantico) → llena tabla de símbolos
        y verifica reglas de tipo y ámbito.
Fase 4: Generación de código Python (generador) → produce código ejecutable.
        Solo se ejecuta si no hubo errores en fases anteriores.
"""

from typing import List, Tuple, Optional
from .lexer import AnalizadorLexico
from .parser import AnalizadorSintactico
from .semantico import AnalizadorSemantico
from .generador import GeneradorPython
from .tokens import Token, TipoToken
from .errores import ReporteErrores
from .tabla_simbolos import TablaSimbolos
from . import ast_nodos as ast


class Compilador:
    """Punto de entrada único para compilar un programa fuente."""

    def __init__(self, codigo_fuente: str):
        self.codigo_fuente = codigo_fuente
        self.tokens: List[Token] = []
        self.reporte = ReporteErrores()
        self.tabla = TablaSimbolos()
        self.arbol: Optional[ast.Programa] = None
        self.codigo_python: Optional[str] = None

    def compilar(self) -> Tuple[List[Token], ReporteErrores, TablaSimbolos]:
        # Fase 1: Análisis léxico
        lexer = AnalizadorLexico(self.codigo_fuente)
        self.tokens, self.reporte = lexer.analizar()

        # Fase 2: Análisis sintáctico
        parser = AnalizadorSintactico(self.tokens, self.reporte)
        self.arbol = parser.analizar()

        # Fase 3: Análisis semántico
        semantico = AnalizadorSemantico(self.reporte, self.tabla)
        semantico.analizar(self.arbol)

        # Fase 4: Generación de código (solo si no hay errores)
        if not self.reporte.hay_errores() and self.arbol is not None:
            try:
                generador = GeneradorPython(self.tabla)
                self.codigo_python = generador.generar(self.arbol)
            except Exception:
                # Si la generación falla por algún caso límite, no abortamos:
                # el análisis estuvo OK, solo no producimos código
                self.codigo_python = None

        return self.tokens, self.reporte, self.tabla

