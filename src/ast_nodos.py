"""
ast_nodos.py
------------
Nodos del Árbol Sintáctico Abstracto (AST).

Cada construcción del lenguaje se representa como una clase. El parser
construye un árbol de estos nodos y el analizador semántico los recorre.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Union


# ===== Nodo base =====
@dataclass
class Nodo:
    linea: int = 0
    columna: int = 0


# ===== Programa =====
@dataclass
class Programa(Nodo):
    nombre: str = ""
    sentencias: List["Sentencia"] = field(default_factory=list)


# ===== Sentencias =====
@dataclass
class Declaracion(Nodo):
    """Definir <id1>, <id2>, ... Como <tipo>"""
    identificadores: List[str] = field(default_factory=list)
    tipo: str = ""  # "Entero", "Real", "Cadena", etc.


@dataclass
class Asignacion(Nodo):
    """<id> <- <expresion>"""
    identificador: str = ""
    expresion: Optional["Expresion"] = None


@dataclass
class Escribir(Nodo):
    """Escribir <expr1>, <expr2>, ..."""
    expresiones: List["Expresion"] = field(default_factory=list)


@dataclass
class Leer(Nodo):
    """Leer <id>"""
    identificador: str = ""


@dataclass
class Si(Nodo):
    """Si <expr> Entonces <bloque> [Sino <bloque>] FinSi"""
    condicion: Optional["Expresion"] = None
    bloque_si: List["Sentencia"] = field(default_factory=list)
    bloque_sino: List["Sentencia"] = field(default_factory=list)


@dataclass
class Mientras(Nodo):
    """Mientras <expr> Hacer <bloque> FinMientras"""
    condicion: Optional["Expresion"] = None
    bloque: List["Sentencia"] = field(default_factory=list)


@dataclass
class Para(Nodo):
    """Para <id> <- <ini> Hasta <fin> [Con Paso <paso>] Hacer <bloque> FinPara"""
    identificador: str = ""
    inicio: Optional["Expresion"] = None
    fin: Optional["Expresion"] = None
    paso: Optional["Expresion"] = None
    bloque: List["Sentencia"] = field(default_factory=list)


@dataclass
class DefinirFuncion(Nodo):
    """Funcion <id>(<params>) <bloque> FinFuncion"""
    nombre: str = ""
    parametros: List[tuple] = field(default_factory=list)  # [(nombre, tipo), ...]
    bloque: List["Sentencia"] = field(default_factory=list)


@dataclass
class Retornar(Nodo):
    """Retornar <expr>"""
    expresion: Optional["Expresion"] = None


# ===== Expresiones =====
@dataclass
class BinOp(Nodo):
    """Operación binaria: izq OP der"""
    izq: Optional["Expresion"] = None
    op: str = ""
    der: Optional["Expresion"] = None


@dataclass
class UnOp(Nodo):
    """Operación unaria: OP operando (NO, signo)"""
    op: str = ""
    operando: Optional["Expresion"] = None


@dataclass
class LitEntero(Nodo):
    valor: int = 0


@dataclass
class LitReal(Nodo):
    valor: float = 0.0


@dataclass
class LitCadena(Nodo):
    valor: str = ""


@dataclass
class LitLogico(Nodo):
    valor: bool = False


@dataclass
class Identificador(Nodo):
    nombre: str = ""


@dataclass
class LlamadaFuncion(Nodo):
    nombre: str = ""
    argumentos: List["Expresion"] = field(default_factory=list)


# Alias de tipo
Sentencia = Union[Declaracion, Asignacion, Escribir, Leer, Si, Mientras,
                   Para, DefinirFuncion, Retornar]
Expresion = Union[BinOp, UnOp, LitEntero, LitReal, LitCadena, LitLogico,
                   Identificador, LlamadaFuncion]
