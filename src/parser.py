"""
parser.py
---------
Analizador sintáctico descendente recursivo LL(1).

Implementa la gramática del lenguaje con una función por cada no-terminal.
Construye un árbol sintáctico (AST) que será consumido por el analizador
semántico y posteriormente por el generador de código.

Gramática implementada (resumen):
    <programa>      ::= 'Algoritmo' ID <bloque> 'FinAlgoritmo'
    <bloque>        ::= { <sentencia> }
    <sentencia>     ::= <declaracion> | <asignacion> | <escribir> | <leer>
                      | <si> | <mientras> | <para> | <funcion> | <retornar>
    <expresion>     ::= <termino_l> { 'O' <termino_l> }
    <termino_l>     ::= <factor_l> { 'Y' <factor_l> }
    <factor_l>      ::= ['NO'] <relacion>
    <relacion>      ::= <suma> [ <op_rel> <suma> ]
    <suma>          ::= <termino> { ('+' | '-') <termino> }
    <termino>       ::= <potencia> { ('*' | '/' | 'MOD') <potencia> }
    <potencia>      ::= <factor> [ '^' <potencia> ]
    <factor>        ::= ID [ '(' [ <args> ] ')' ]
                      | LIT_ENTERO | LIT_REAL | LIT_CADENA
                      | 'Verdadero' | 'Falso' | '(' <expresion> ')'
                      | ('-' | '+') <factor>
"""

from typing import List, Optional
from .tokens import Token, TipoToken
from .errores import ReporteErrores
from . import ast_nodos as ast


# Conjuntos auxiliares para el parser
TIPOS_VALIDOS = {
    TipoToken.PR_ENTERO: "Entero",
    TipoToken.PR_REAL: "Real",
    TipoToken.PR_CADENA: "Cadena",
    TipoToken.PR_LOGICO: "Logico",
    TipoToken.PR_CARACTER: "Caracter",
}

OPERADORES_RELACIONALES = {
    TipoToken.OP_IGUAL: "=",
    TipoToken.DISTINTO: "<>",
    TipoToken.MENOR: "<",
    TipoToken.MAYOR: ">",
    TipoToken.MENOR_IGUAL: "<=",
    TipoToken.MAYOR_IGUAL: ">=",
}

# Tokens que pueden iniciar una sentencia (FIRST de <sentencia>)
FIRST_SENTENCIA = {
    TipoToken.PR_DEFINIR,
    TipoToken.PR_ESCRIBIR,
    TipoToken.PR_LEER,
    TipoToken.PR_SI,
    TipoToken.PR_MIENTRAS,
    TipoToken.PR_PARA,
    TipoToken.PR_FUNCION,
    TipoToken.PR_RETORNAR,
    TipoToken.ID,  # asignación o llamada como sentencia
}


class AnalizadorSintactico:
    """
    Parser LL(1) descendente recursivo.

    Uso:
        parser = AnalizadorSintactico(tokens, reporte)
        arbol = parser.analizar()
    """

    def __init__(self, tokens: List[Token], reporte: ReporteErrores):
        self.tokens = tokens
        self.reporte = reporte
        self.pos = 0

    # ---------- Operaciones primitivas ----------

    def _actual(self) -> Token:
        """Token actual sin consumir."""
        return self.tokens[self.pos]

    def _siguiente(self, offset: int = 1) -> Token:
        """Token a 'offset' posiciones adelante."""
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def _consumir(self) -> Token:
        """Consume el token actual y avanza."""
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _esperar(self, tipo: TipoToken, codigo_error: str) -> Optional[Token]:
        """
        Si el token actual es del tipo esperado, lo consume y retorna.
        En caso contrario, registra el error indicado y retorna None.
        """
        if self._actual().tipo == tipo:
            return self._consumir()
        self._error(codigo_error)
        return None

    def _error(self, codigo: str) -> None:
        """Registra un error sintáctico en la posición actual."""
        tok = self._actual()
        self.reporte.agregar(codigo, tok.linea, tok.columna, tok.lexema)

    def _sincronizar(self, tokens_recuperacion: set) -> None:
        """
        Recuperación en modo pánico: descarta tokens hasta encontrar uno
        del conjunto de sincronización (típicamente inicio de sentencia o
        cierre de bloque).
        """
        while (self._actual().tipo != TipoToken.FIN_ARCHIVO
               and self._actual().tipo not in tokens_recuperacion):
            self._consumir()

    # ---------- Punto de entrada ----------

    def analizar(self) -> ast.Programa:
        """Analiza el flujo completo de tokens y retorna el AST."""
        return self._programa()

    # ---------- <programa> ::= 'Algoritmo' ID <bloque> 'FinAlgoritmo' ----------

    def _programa(self) -> ast.Programa:
        prog = ast.Programa(linea=1, columna=1)

        if self._actual().tipo != TipoToken.PR_ALGORITMO:
            self._error("S011")
            # Intentar continuar igualmente
        else:
            self._consumir()

        if self._actual().tipo == TipoToken.ID:
            tok_nombre = self._consumir()
            prog.nombre = tok_nombre.lexema
            prog.linea = tok_nombre.linea
            prog.columna = tok_nombre.columna
        else:
            self._error("S012")

        # Cuerpo del programa
        prog.sentencias = self._bloque({TipoToken.PR_FINALGORITMO,
                                         TipoToken.FIN_ARCHIVO})

        # Cierre
        if self._actual().tipo == TipoToken.PR_FINALGORITMO:
            self._consumir()
        else:
            self._error("S009")

        return prog

    # ---------- <bloque> ::= { <sentencia> } ----------

    def _bloque(self, tokens_cierre: set) -> List[ast.Sentencia]:
        sentencias = []
        while (self._actual().tipo != TipoToken.FIN_ARCHIVO
               and self._actual().tipo not in tokens_cierre):
            if self._actual().tipo not in FIRST_SENTENCIA:
                # Token inesperado: reportar y descartar para no entrar en bucle
                self._error("S008")
                self._consumir()
                continue
            sentencia = self._sentencia()
            if sentencia is not None:
                sentencias.append(sentencia)
        return sentencias

    # ---------- <sentencia> ----------

    def _sentencia(self) -> Optional[ast.Sentencia]:
        tipo = self._actual().tipo
        if tipo == TipoToken.PR_DEFINIR:
            return self._declaracion()
        if tipo == TipoToken.PR_ESCRIBIR:
            return self._escribir()
        if tipo == TipoToken.PR_LEER:
            return self._leer()
        if tipo == TipoToken.PR_SI:
            return self._si()
        if tipo == TipoToken.PR_MIENTRAS:
            return self._mientras()
        if tipo == TipoToken.PR_PARA:
            return self._para()
        if tipo == TipoToken.PR_FUNCION:
            return self._definir_funcion()
        if tipo == TipoToken.PR_RETORNAR:
            return self._retornar()
        if tipo == TipoToken.ID:
            return self._asignacion_o_llamada()
        return None

    # ---------- <declaracion> ::= 'Definir' <lista_id> 'Como' <tipo> ----------

    def _declaracion(self) -> ast.Declaracion:
        tok_def = self._consumir()  # 'Definir'
        nodo = ast.Declaracion(linea=tok_def.linea, columna=tok_def.columna)

        # Lista de identificadores
        if self._actual().tipo == TipoToken.ID:
            nodo.identificadores.append(self._consumir().lexema)
            while self._actual().tipo == TipoToken.COMA:
                self._consumir()
                if self._actual().tipo == TipoToken.ID:
                    nodo.identificadores.append(self._consumir().lexema)
                else:
                    self._error("S006")
                    break
        else:
            self._error("S006")

        # 'Como'
        if self._actual().tipo == TipoToken.PR_COMO:
            self._consumir()
        else:
            self._error("S007")
            return nodo

        # Tipo
        if self._actual().tipo in TIPOS_VALIDOS:
            tok_tipo = self._consumir()
            nodo.tipo = TIPOS_VALIDOS[tok_tipo.tipo]
        else:
            self._error("S013")

        return nodo

    # ---------- <asignacion> | llamada como sentencia ----------

    def _asignacion_o_llamada(self) -> Optional[ast.Sentencia]:
        tok_id = self._consumir()  # ID

        # ¿Es asignación?
        if self._actual().tipo == TipoToken.ASIGNACION:
            self._consumir()
            expr = self._expresion()
            return ast.Asignacion(
                linea=tok_id.linea, columna=tok_id.columna,
                identificador=tok_id.lexema, expresion=expr
            )

        # ¿Es llamada a función como sentencia?
        if self._actual().tipo == TipoToken.PAR_IZQ:
            self._consumir()
            args = []
            if self._actual().tipo != TipoToken.PAR_DER:
                args.append(self._expresion())
                while self._actual().tipo == TipoToken.COMA:
                    self._consumir()
                    args.append(self._expresion())
            if self._actual().tipo == TipoToken.PAR_DER:
                self._consumir()
            else:
                self._error("S004")
            llamada = ast.LlamadaFuncion(
                linea=tok_id.linea, columna=tok_id.columna,
                nombre=tok_id.lexema, argumentos=args
            )
            # Envuelvo en asignación nula para tratarla como sentencia
            return ast.Asignacion(
                linea=tok_id.linea, columna=tok_id.columna,
                identificador="_", expresion=llamada
            )

        self._error("S014")
        return None

    # ---------- <escribir> ::= 'Escribir' <expresion> { ',' <expresion> } ----------

    def _escribir(self) -> ast.Escribir:
        tok = self._consumir()  # 'Escribir'
        nodo = ast.Escribir(linea=tok.linea, columna=tok.columna)
        nodo.expresiones.append(self._expresion())
        while self._actual().tipo == TipoToken.COMA:
            self._consumir()
            nodo.expresiones.append(self._expresion())
        return nodo

    # ---------- <leer> ::= 'Leer' ID ----------

    def _leer(self) -> ast.Leer:
        tok = self._consumir()  # 'Leer'
        nodo = ast.Leer(linea=tok.linea, columna=tok.columna)
        if self._actual().tipo == TipoToken.ID:
            nodo.identificador = self._consumir().lexema
        else:
            self._error("S015")
        return nodo

    # ---------- <si> ----------

    def _si(self) -> ast.Si:
        tok = self._consumir()  # 'Si'
        nodo = ast.Si(linea=tok.linea, columna=tok.columna)
        nodo.condicion = self._expresion()

        if self._actual().tipo == TipoToken.PR_ENTONCES:
            self._consumir()
        else:
            self._error("S001")

        nodo.bloque_si = self._bloque({TipoToken.PR_SINO,
                                         TipoToken.PR_FINSI,
                                         TipoToken.FIN_ARCHIVO})

        if self._actual().tipo == TipoToken.PR_SINO:
            self._consumir()
            nodo.bloque_sino = self._bloque({TipoToken.PR_FINSI,
                                              TipoToken.FIN_ARCHIVO})

        if self._actual().tipo == TipoToken.PR_FINSI:
            self._consumir()
        else:
            self._error("S002")

        return nodo

    # ---------- <mientras> ----------

    def _mientras(self) -> ast.Mientras:
        tok = self._consumir()  # 'Mientras'
        nodo = ast.Mientras(linea=tok.linea, columna=tok.columna)
        nodo.condicion = self._expresion()

        if self._actual().tipo == TipoToken.PR_HACER:
            self._consumir()
        else:
            self._error("S016")

        nodo.bloque = self._bloque({TipoToken.PR_FINMIENTRAS,
                                     TipoToken.FIN_ARCHIVO})

        if self._actual().tipo == TipoToken.PR_FINMIENTRAS:
            self._consumir()
        else:
            self._error("S003")

        return nodo

    # ---------- <para> ----------

    def _para(self) -> ast.Para:
        tok = self._consumir()  # 'Para'
        nodo = ast.Para(linea=tok.linea, columna=tok.columna)

        if self._actual().tipo == TipoToken.ID:
            nodo.identificador = self._consumir().lexema
        else:
            self._error("S015")

        if self._actual().tipo == TipoToken.ASIGNACION:
            self._consumir()
        else:
            self._error("S017")

        nodo.inicio = self._expresion()

        if self._actual().tipo == TipoToken.PR_HASTA:
            self._consumir()
        else:
            self._error("S018")

        nodo.fin = self._expresion()

        if self._actual().tipo == TipoToken.PR_CON:
            self._consumir()
            if self._actual().tipo == TipoToken.PR_PASO:
                self._consumir()
            else:
                self._error("S019")
            nodo.paso = self._expresion()

        if self._actual().tipo == TipoToken.PR_HACER:
            self._consumir()
        else:
            self._error("S016")

        nodo.bloque = self._bloque({TipoToken.PR_FINPARA,
                                     TipoToken.FIN_ARCHIVO})

        if self._actual().tipo == TipoToken.PR_FINPARA:
            self._consumir()
        else:
            self._error("S020")

        return nodo

    # ---------- <funcion> ----------

    def _definir_funcion(self) -> ast.DefinirFuncion:
        tok = self._consumir()  # 'Funcion'
        nodo = ast.DefinirFuncion(linea=tok.linea, columna=tok.columna)

        if self._actual().tipo == TipoToken.ID:
            nodo.nombre = self._consumir().lexema
        else:
            self._error("S021")

        if self._actual().tipo == TipoToken.PAR_IZQ:
            self._consumir()
        else:
            self._error("S022")

        # Lista de parámetros
        if self._actual().tipo != TipoToken.PAR_DER:
            nodo.parametros.append(self._parametro())
            while self._actual().tipo == TipoToken.COMA:
                self._consumir()
                nodo.parametros.append(self._parametro())

        if self._actual().tipo == TipoToken.PAR_DER:
            self._consumir()
        else:
            self._error("S004")

        nodo.bloque = self._bloque({TipoToken.PR_FINFUNCION,
                                     TipoToken.FIN_ARCHIVO})

        if self._actual().tipo == TipoToken.PR_FINFUNCION:
            self._consumir()
        else:
            self._error("S010")

        return nodo

    def _parametro(self) -> tuple:
        nombre = ""
        tipo = ""
        if self._actual().tipo == TipoToken.ID:
            nombre = self._consumir().lexema
        else:
            self._error("S015")

        if self._actual().tipo == TipoToken.PR_COMO:
            self._consumir()
        else:
            self._error("S007")

        if self._actual().tipo in TIPOS_VALIDOS:
            tipo = TIPOS_VALIDOS[self._consumir().tipo]
        else:
            self._error("S013")

        return (nombre, tipo)

    # ---------- <retornar> ----------

    def _retornar(self) -> ast.Retornar:
        tok = self._consumir()  # 'Retornar'
        nodo = ast.Retornar(linea=tok.linea, columna=tok.columna)
        nodo.expresion = self._expresion()
        return nodo

    # ============================================================
    # EXPRESIONES (gramática estructurada por precedencia)
    # ============================================================

    def _expresion(self) -> ast.Expresion:
        """<expresion> ::= <termino_l> { 'O' <termino_l> }"""
        izq = self._termino_logico()
        while self._actual().tipo == TipoToken.OP_O:
            tok = self._consumir()
            der = self._termino_logico()
            izq = ast.BinOp(linea=tok.linea, columna=tok.columna,
                             izq=izq, op="O", der=der)
        return izq

    def _termino_logico(self) -> ast.Expresion:
        """<termino_l> ::= <factor_l> { 'Y' <factor_l> }"""
        izq = self._factor_logico()
        while self._actual().tipo == TipoToken.OP_Y:
            tok = self._consumir()
            der = self._factor_logico()
            izq = ast.BinOp(linea=tok.linea, columna=tok.columna,
                             izq=izq, op="Y", der=der)
        return izq

    def _factor_logico(self) -> ast.Expresion:
        """<factor_l> ::= ['NO'] <relacion>"""
        if self._actual().tipo == TipoToken.OP_NO:
            tok = self._consumir()
            operando = self._relacion()
            return ast.UnOp(linea=tok.linea, columna=tok.columna,
                              op="NO", operando=operando)
        return self._relacion()

    def _relacion(self) -> ast.Expresion:
        """<relacion> ::= <suma> [ <op_rel> <suma> ]"""
        izq = self._suma()
        if self._actual().tipo in OPERADORES_RELACIONALES:
            tok = self._consumir()
            op = OPERADORES_RELACIONALES[tok.tipo]
            der = self._suma()
            return ast.BinOp(linea=tok.linea, columna=tok.columna,
                              izq=izq, op=op, der=der)
        return izq

    def _suma(self) -> ast.Expresion:
        """<suma> ::= <termino> { ('+'|'-') <termino> }"""
        izq = self._termino()
        while self._actual().tipo in (TipoToken.OP_SUMA, TipoToken.OP_RESTA):
            tok = self._consumir()
            op = "+" if tok.tipo == TipoToken.OP_SUMA else "-"
            der = self._termino()
            izq = ast.BinOp(linea=tok.linea, columna=tok.columna,
                             izq=izq, op=op, der=der)
        return izq

    def _termino(self) -> ast.Expresion:
        """<termino> ::= <potencia> { ('*'|'/'|'MOD') <potencia> }"""
        izq = self._potencia()
        while self._actual().tipo in (TipoToken.OP_MULT,
                                       TipoToken.OP_DIV,
                                       TipoToken.OP_MOD):
            tok = self._consumir()
            op = {TipoToken.OP_MULT: "*",
                   TipoToken.OP_DIV: "/",
                   TipoToken.OP_MOD: "MOD"}[tok.tipo]
            der = self._potencia()
            izq = ast.BinOp(linea=tok.linea, columna=tok.columna,
                             izq=izq, op=op, der=der)
        return izq

    def _potencia(self) -> ast.Expresion:
        """<potencia> ::= <factor> [ '^' <potencia> ]   (asociativa derecha)"""
        base = self._factor()
        if self._actual().tipo == TipoToken.OP_POT:
            tok = self._consumir()
            exp = self._potencia()
            return ast.BinOp(linea=tok.linea, columna=tok.columna,
                              izq=base, op="^", der=exp)
        return base

    def _factor(self) -> ast.Expresion:
        """<factor> ::= ID [ '(' [ <args> ] ')' ]
                      | LIT_ENTERO | LIT_REAL | LIT_CADENA
                      | 'Verdadero' | 'Falso' | '(' <expresion> ')'
                      | ('-'|'+') <factor>"""
        tok = self._actual()

        # Signo unario
        if tok.tipo in (TipoToken.OP_RESTA, TipoToken.OP_SUMA):
            self._consumir()
            operando = self._factor()
            op = "-" if tok.tipo == TipoToken.OP_RESTA else "+"
            return ast.UnOp(linea=tok.linea, columna=tok.columna,
                              op=op, operando=operando)

        # Literal entero
        if tok.tipo == TipoToken.LIT_ENTERO:
            self._consumir()
            try:
                valor = int(tok.lexema)
            except ValueError:
                valor = 0
            return ast.LitEntero(linea=tok.linea, columna=tok.columna, valor=valor)

        # Literal real
        if tok.tipo == TipoToken.LIT_REAL:
            self._consumir()
            try:
                valor = float(tok.lexema)
            except ValueError:
                valor = 0.0
            return ast.LitReal(linea=tok.linea, columna=tok.columna, valor=valor)

        # Literal cadena
        if tok.tipo == TipoToken.LIT_CADENA:
            self._consumir()
            return ast.LitCadena(linea=tok.linea, columna=tok.columna,
                                   valor=tok.lexema)

        # Literales lógicos
        if tok.tipo == TipoToken.PR_VERDADERO:
            self._consumir()
            return ast.LitLogico(linea=tok.linea, columna=tok.columna, valor=True)
        if tok.tipo == TipoToken.PR_FALSO:
            self._consumir()
            return ast.LitLogico(linea=tok.linea, columna=tok.columna, valor=False)

        # Paréntesis
        if tok.tipo == TipoToken.PAR_IZQ:
            self._consumir()
            expr = self._expresion()
            if self._actual().tipo == TipoToken.PAR_DER:
                self._consumir()
            else:
                self._error("S004")
            return expr

        # Identificador o llamada a función
        if tok.tipo == TipoToken.ID:
            self._consumir()
            if self._actual().tipo == TipoToken.PAR_IZQ:
                self._consumir()
                args = []
                if self._actual().tipo != TipoToken.PAR_DER:
                    args.append(self._expresion())
                    while self._actual().tipo == TipoToken.COMA:
                        self._consumir()
                        args.append(self._expresion())
                if self._actual().tipo == TipoToken.PAR_DER:
                    self._consumir()
                else:
                    self._error("S004")
                return ast.LlamadaFuncion(linea=tok.linea, columna=tok.columna,
                                            nombre=tok.lexema, argumentos=args)
            return ast.Identificador(linea=tok.linea, columna=tok.columna,
                                       nombre=tok.lexema)

        # No se pudo reconocer expresión
        self._error("S005")
        # Avanzar para evitar bucle
        if tok.tipo != TipoToken.FIN_ARCHIVO:
            self._consumir()
        return ast.LitEntero(linea=tok.linea, columna=tok.columna, valor=0)
