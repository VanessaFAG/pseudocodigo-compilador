"""
tokens.py
---------
Define los tipos de tokens del lenguaje y la clase Token.

Cada token producido por el analizador léxico es una instancia de la clase
Token con cuatro campos: tipo, lexema, línea y columna. La columna apunta
al primer carácter del lexema en su línea.
"""

from enum import Enum, auto
from dataclasses import dataclass


class TipoToken(Enum):
    """Catálogo completo de tipos de token que emite el scanner."""

    # ---- Palabras reservadas: estructura del programa ----
    PR_ALGORITMO = auto()
    PR_FINALGORITMO = auto()
    PR_PROCESO = auto()
    PR_FINPROCESO = auto()

    # ---- Palabras reservadas: declaración ----
    PR_DEFINIR = auto()
    PR_COMO = auto()
    PR_ENTERO = auto()
    PR_REAL = auto()
    PR_CADENA = auto()
    PR_LOGICO = auto()
    PR_CARACTER = auto()

    # ---- Palabras reservadas: I/O ----
    PR_LEER = auto()
    PR_ESCRIBIR = auto()

    # ---- Palabras reservadas: selección ----
    PR_SI = auto()
    PR_ENTONCES = auto()
    PR_SINO = auto()
    PR_FINSI = auto()

    # ---- Palabras reservadas: repetición ----
    PR_MIENTRAS = auto()
    PR_FINMIENTRAS = auto()
    PR_HACER = auto()
    PR_PARA = auto()
    PR_HASTA = auto()
    PR_CON = auto()
    PR_PASO = auto()
    PR_FINPARA = auto()
    PR_REPETIR = auto()

    # ---- Palabras reservadas: funciones ----
    PR_FUNCION = auto()
    PR_FINFUNCION = auto()
    PR_RETORNAR = auto()

    # ---- Palabras reservadas: lógicos y constantes ----
    PR_VERDADERO = auto()
    PR_FALSO = auto()
    OP_Y = auto()
    OP_O = auto()
    OP_NO = auto()
    OP_MOD = auto()

    # ---- Identificadores y literales ----
    ID = auto()
    LIT_ENTERO = auto()
    LIT_REAL = auto()
    LIT_CADENA = auto()

    # ---- Operadores aritméticos ----
    OP_SUMA = auto()        # +
    OP_RESTA = auto()       # -
    OP_MULT = auto()        # *
    OP_DIV = auto()         # /
    OP_POT = auto()         # ^

    # ---- Operadores relacionales ----
    OP_IGUAL = auto()       # =
    DISTINTO = auto()       # <>
    MENOR = auto()          # <
    MAYOR = auto()          # >
    MENOR_IGUAL = auto()    # <=
    MAYOR_IGUAL = auto()    # >=

    # ---- Asignación ----
    ASIGNACION = auto()     # <-

    # ---- Delimitadores ----
    PAR_IZQ = auto()        # (
    PAR_DER = auto()        # )
    COMA = auto()           # ,
    PUNTO_COMA = auto()     # ;

    # ---- Marcador especial ----
    FIN_ARCHIVO = auto()


# Tabla de palabras reservadas: lexema → tipo de token
PALABRAS_RESERVADAS = {
    "Algoritmo":      TipoToken.PR_ALGORITMO,
    "FinAlgoritmo":   TipoToken.PR_FINALGORITMO,
    "Proceso":        TipoToken.PR_PROCESO,
    "FinProceso":     TipoToken.PR_FINPROCESO,
    "Definir":        TipoToken.PR_DEFINIR,
    "Como":           TipoToken.PR_COMO,
    "Entero":         TipoToken.PR_ENTERO,
    "Real":           TipoToken.PR_REAL,
    "Cadena":         TipoToken.PR_CADENA,
    "Logico":         TipoToken.PR_LOGICO,
    "Caracter":       TipoToken.PR_CARACTER,
    "Leer":           TipoToken.PR_LEER,
    "Escribir":       TipoToken.PR_ESCRIBIR,
    "Si":             TipoToken.PR_SI,
    "Entonces":       TipoToken.PR_ENTONCES,
    "Sino":           TipoToken.PR_SINO,
    "FinSi":          TipoToken.PR_FINSI,
    "Mientras":       TipoToken.PR_MIENTRAS,
    "FinMientras":    TipoToken.PR_FINMIENTRAS,
    "Hacer":          TipoToken.PR_HACER,
    "Para":           TipoToken.PR_PARA,
    "Hasta":          TipoToken.PR_HASTA,
    "Con":            TipoToken.PR_CON,
    "Paso":           TipoToken.PR_PASO,
    "FinPara":        TipoToken.PR_FINPARA,
    "Repetir":        TipoToken.PR_REPETIR,
    "Funcion":        TipoToken.PR_FUNCION,
    "FinFuncion":     TipoToken.PR_FINFUNCION,
    "Retornar":       TipoToken.PR_RETORNAR,
    "Verdadero":      TipoToken.PR_VERDADERO,
    "Falso":          TipoToken.PR_FALSO,
    "Y":              TipoToken.OP_Y,
    "O":              TipoToken.OP_O,
    "NO":             TipoToken.OP_NO,
    "MOD":            TipoToken.OP_MOD,
}


@dataclass
class Token:
    """Representa un token reconocido por el analizador léxico."""
    tipo: TipoToken
    lexema: str
    linea: int
    columna: int

    def __str__(self) -> str:
        return f"<{self.tipo.name}, '{self.lexema}', L{self.linea}:C{self.columna}>"
