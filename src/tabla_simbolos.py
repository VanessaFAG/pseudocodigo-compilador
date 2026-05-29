"""
tabla_simbolos.py
-----------------
Tabla de símbolos del compilador con soporte para ámbitos anidados.

En esta versión inicial, el llenado se realiza durante el análisis léxico
de manera básica: se registra cada identificador visto por primera vez.
La clasificación completa (variable vs función, tipo, ámbito real) se
asignará en la fase semántica del proyecto.

La estructura ya soporta pila de ámbitos para que la fase semántica solo
deba llamar abrir_ambito() y cerrar_ambito() cuando entre/salga de funciones.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict


class CategoriaSimbolo(Enum):
    VARIABLE = "Variable"
    CONSTANTE = "Constante"
    FUNCION = "Función"
    PARAMETRO = "Parámetro"
    INDETERMINADA = "Indeterminada"  # asignada en fase semántica


class TipoDato(Enum):
    ENTERO = "Entero"
    REAL = "Real"
    CADENA = "Cadena"
    LOGICO = "Lógico"
    CARACTER = "Carácter"
    VOID = "Void"
    INDETERMINADO = "Indeterminado"


@dataclass
class EntradaSimbolo:
    """Una entrada de la tabla de símbolos."""
    id: int
    lexema: str
    categoria: CategoriaSimbolo = CategoriaSimbolo.INDETERMINADA
    tipo: TipoDato = TipoDato.INDETERMINADO
    ambito: str = "global"
    nivel: int = 0
    linea_decl: int = 0
    lineas_uso: List[int] = field(default_factory=list)
    valor: Optional[object] = None
    params: List[TipoDato] = field(default_factory=list)


class TablaSimbolos:
    """
    Implementa la tabla con una pila de diccionarios. Cada diccionario
    representa un ámbito; el tope de la pila es el ámbito actual.
    """

    def __init__(self):
        # Pila de ámbitos: cada uno es un dict lexema -> EntradaSimbolo
        self._pila: List[Dict[str, EntradaSimbolo]] = [{}]
        self._nombres_ambitos: List[str] = ["global"]
        self._contador_id = 0
        # Lista plana de TODAS las entradas (para mostrar al usuario)
        self._todas: List[EntradaSimbolo] = []

    # ---------- Manejo de ámbitos ----------

    def abrir_ambito(self, nombre: str) -> None:
        self._pila.append({})
        self._nombres_ambitos.append(nombre)

    def cerrar_ambito(self) -> None:
        if len(self._pila) > 1:
            self._pila.pop()
            self._nombres_ambitos.pop()

    @property
    def ambito_actual(self) -> str:
        return self._nombres_ambitos[-1]

    @property
    def nivel_actual(self) -> int:
        return len(self._pila) - 1

    # ---------- Operaciones ----------

    def insertar(self, lexema: str, linea: int,
                 categoria: CategoriaSimbolo = CategoriaSimbolo.INDETERMINADA,
                 tipo: TipoDato = TipoDato.INDETERMINADO) -> Optional[EntradaSimbolo]:
        """
        Registra un identificador en el ámbito actual.
        Retorna None si ya existe en el mismo ámbito (duplicado).
        """
        ambito_top = self._pila[-1]
        if lexema in ambito_top:
            return None  # error semántico M002 (lo manejará la fase semántica)

        self._contador_id += 1
        entrada = EntradaSimbolo(
            id=self._contador_id,
            lexema=lexema,
            categoria=categoria,
            tipo=tipo,
            ambito=self.ambito_actual,
            nivel=self.nivel_actual,
            linea_decl=linea,
        )
        ambito_top[lexema] = entrada
        self._todas.append(entrada)
        return entrada

    def buscar(self, lexema: str) -> Optional[EntradaSimbolo]:
        """Busca el lexema desde el ámbito actual hacia el global."""
        for ambito in reversed(self._pila):
            if lexema in ambito:
                return ambito[lexema]
        return None

    def registrar_uso(self, lexema: str, linea: int) -> None:
        entrada = self.buscar(lexema)
        if entrada is not None and linea not in entrada.lineas_uso:
            entrada.lineas_uso.append(linea)

    def todas_las_entradas(self) -> List[EntradaSimbolo]:
        """Retorna todas las entradas registradas, en orden de inserción."""
        return list(self._todas)

    def cantidad(self) -> int:
        return len(self._todas)
