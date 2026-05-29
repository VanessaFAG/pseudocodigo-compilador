"""
errores.py
----------
Define la clase ErrorCompilador y la tabla de errores del compilador.

Cada error se clasifica por fase (LEXICA, SINTACTICA, SEMANTICA) y tiene
un código único, un mensaje descriptivo y una sugerencia de corrección.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List


class FaseError(Enum):
    LEXICA = "Léxica"
    SINTACTICA = "Sintáctica"
    SEMANTICA = "Semántica"


# Catálogo de mensajes y sugerencias por código de error.
# Estructura: codigo -> (fase, mensaje, sugerencia)
CATALOGO_ERRORES = {
    # ---- Errores léxicos ----
    "L001": (FaseError.LEXICA,
             "Carácter no reconocido en el alfabeto del lenguaje",
             "Elimine el carácter o verifique si pertenece al lenguaje"),
    "L002": (FaseError.LEXICA,
             "Cadena de caracteres sin cerrar",
             "Agregue una comilla doble de cierre antes del fin de línea"),
    "L003": (FaseError.LEXICA,
             "Número real mal formado",
             "Asegure que después del punto decimal haya al menos un dígito"),
    "L004": (FaseError.LEXICA,
             "Identificador inicia con dígito",
             "Los identificadores deben iniciar con letra o guion bajo"),
    "L005": (FaseError.LEXICA,
             "Identificador excede la longitud máxima de 32 caracteres",
             "Acorte el nombre del identificador"),
    "L006": (FaseError.LEXICA,
             "Posible palabra reservada mal escrita",
             "Verifique la ortografía. ¿Quiso escribir una palabra reservada?"),
    "L007": (FaseError.LEXICA,
             "Palabra reservada con capitalización incorrecta",
             "Las palabras reservadas distinguen mayúsculas (ej: 'Algoritmo', no 'algoritmo')"),
    "L008": (FaseError.LEXICA,
             "Comentario de bloque sin cerrar",
             "Agregue '*/' para cerrar el comentario antes del fin de archivo"),

    # ---- Errores sintácticos (se reservan para fase posterior) ----
    "S001": (FaseError.SINTACTICA,
             "Se esperaba 'Entonces' tras la condición del Si",
             "Agregue la palabra reservada 'Entonces'"),
    "S002": (FaseError.SINTACTICA,
             "Se esperaba 'FinSi' al cerrar el bloque condicional",
             "Agregue 'FinSi' al final del bloque Si"),
    "S003": (FaseError.SINTACTICA,
             "Se esperaba 'FinMientras' al cerrar el ciclo",
             "Agregue 'FinMientras' al final del ciclo"),
    "S004": (FaseError.SINTACTICA,
             "Paréntesis sin cerrar",
             "Agregue el paréntesis de cierre faltante"),
    "S005": (FaseError.SINTACTICA,
             "Se esperaba una expresión",
             "Coloque una expresión válida en este lugar"),
    "S006": (FaseError.SINTACTICA,
             "Se esperaba un identificador después de 'Definir'",
             "Indique el nombre de la variable a definir"),
    "S007": (FaseError.SINTACTICA,
             "Se esperaba 'Como' en la declaración",
             "Use la sintaxis: Definir <id> Como <tipo>"),
    "S008": (FaseError.SINTACTICA,
             "Token inesperado en este contexto",
             "Revise la sintaxis del enunciado"),
    "S009": (FaseError.SINTACTICA,
             "Se esperaba 'FinAlgoritmo' al cerrar el programa",
             "Agregue 'FinAlgoritmo' al final del programa"),
    "S010": (FaseError.SINTACTICA,
             "Se esperaba 'FinFuncion' al cerrar la función",
             "Agregue 'FinFuncion' al final de la función"),
    "S011": (FaseError.SINTACTICA,
             "El programa debe iniciar con la palabra reservada 'Algoritmo'",
             "Inicie el archivo con: Algoritmo <nombre>"),
    "S012": (FaseError.SINTACTICA,
             "Se esperaba un identificador como nombre del algoritmo",
             "Agregue un nombre válido después de 'Algoritmo'"),
    "S013": (FaseError.SINTACTICA,
             "Se esperaba un tipo de dato (Entero, Real, Cadena, Logico, Caracter)",
             "Indique el tipo de la variable después de 'Como'"),
    "S014": (FaseError.SINTACTICA,
             "Se esperaba '<-' o '(' después del identificador",
             "Use '<-' para asignar o '(' para llamar a una función"),
    "S015": (FaseError.SINTACTICA,
             "Se esperaba un identificador",
             "Indique el nombre de la variable"),
    "S016": (FaseError.SINTACTICA,
             "Se esperaba 'Hacer' tras la condición",
             "Agregue la palabra reservada 'Hacer'"),
    "S017": (FaseError.SINTACTICA,
             "Se esperaba '<-' en el ciclo Para",
             "Use la sintaxis: Para <id> <- <inicio> Hasta <fin>"),
    "S018": (FaseError.SINTACTICA,
             "Se esperaba 'Hasta' en el ciclo Para",
             "Use la sintaxis: Para <id> <- <inicio> Hasta <fin>"),
    "S019": (FaseError.SINTACTICA,
             "Se esperaba 'Paso' después de 'Con'",
             "Use la sintaxis: Con Paso <expresión>"),
    "S020": (FaseError.SINTACTICA,
             "Se esperaba 'FinPara' al cerrar el ciclo",
             "Agregue 'FinPara' al final del ciclo"),
    "S021": (FaseError.SINTACTICA,
             "Se esperaba un identificador como nombre de la función",
             "Agregue un nombre válido después de 'Funcion'"),
    "S022": (FaseError.SINTACTICA,
             "Se esperaba '(' después del nombre de la función",
             "La declaración de función requiere paréntesis"),

    # ---- Errores semánticos ----
    "M001": (FaseError.SEMANTICA,
             "Variable no declarada",
             "Declare la variable con 'Definir' antes de usarla"),
    "M002": (FaseError.SEMANTICA,
             "Identificador redeclarado en el mismo ámbito",
             "Use un nombre distinto o elimine la declaración duplicada"),
    "M003": (FaseError.SEMANTICA,
             "Tipos incompatibles en asignación",
             "Verifique que el tipo del valor coincida con el de la variable"),
    "M004": (FaseError.SEMANTICA,
             "Tipos incompatibles en operación",
             "Asegure que ambos operandos sean del tipo apropiado"),
    "M005": (FaseError.SEMANTICA,
             "Función no declarada",
             "Defina la función con 'Funcion' antes de invocarla"),
    "M006": (FaseError.SEMANTICA,
             "Número incorrecto de argumentos en llamada a función",
             "Verifique que la cantidad de argumentos coincida con la definición"),
    "M007": (FaseError.SEMANTICA,
             "Tipo de argumento incompatible",
             "Verifique que el tipo del argumento coincida con el del parámetro"),
    "M008": (FaseError.SEMANTICA,
             "Identificador usado como función pero no es función",
             "Solo se pueden invocar funciones declaradas con 'Funcion'"),
    "M009": (FaseError.SEMANTICA,
             "Operador requiere operandos numéricos",
             "Los operadores aritméticos solo aceptan Entero o Real"),
    "M010": (FaseError.SEMANTICA,
             "Operador lógico requiere operandos lógicos",
             "Los operadores Y, O, NO solo aceptan valores Lógicos"),
    "M011": (FaseError.SEMANTICA,
             "La condición debe ser de tipo Lógico",
             "Use una expresión que produzca Verdadero o Falso"),
    "M012": (FaseError.SEMANTICA,
             "El control del ciclo Para debe ser de tipo Entero",
             "Declare la variable de control como Entero"),
    "M013": (FaseError.SEMANTICA,
             "'Retornar' fuera de una función",
             "La sentencia 'Retornar' solo es válida dentro de una función"),
}


@dataclass
class ErrorCompilador:
    """Representa un error detectado durante la compilación."""
    codigo: str
    linea: int
    columna: int
    lexema: str = ""

    @property
    def fase(self) -> FaseError:
        return CATALOGO_ERRORES[self.codigo][0]

    @property
    def mensaje(self) -> str:
        return CATALOGO_ERRORES[self.codigo][1]

    @property
    def sugerencia(self) -> str:
        return CATALOGO_ERRORES[self.codigo][2]

    def formatear(self) -> str:
        partes = [f"[ERROR {self.codigo}] línea {self.linea}, columna {self.columna}"]
        if self.lexema:
            partes.append(f"  Lexema: '{self.lexema}'")
        partes.append(f"  Fase: {self.fase.value}")
        partes.append(f"  Mensaje: {self.mensaje}")
        partes.append(f"  Sugerencia: {self.sugerencia}")
        return "\n".join(partes)


@dataclass
class ReporteErrores:
    """Acumula todos los errores detectados durante la compilación."""
    errores: List[ErrorCompilador] = field(default_factory=list)

    def agregar(self, codigo: str, linea: int, columna: int, lexema: str = "") -> None:
        self.errores.append(ErrorCompilador(codigo, linea, columna, lexema))

    def hay_errores(self) -> bool:
        return len(self.errores) > 0

    def cantidad(self) -> int:
        return len(self.errores)

    def filtrar_por_fase(self, fase: FaseError) -> List[ErrorCompilador]:
        return [e for e in self.errores if e.fase == fase]

    def __iter__(self):
        return iter(self.errores)

    def __len__(self):
        return len(self.errores)
