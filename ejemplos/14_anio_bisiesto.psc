Algoritmo AnioBisiesto
    /*
       Determina si un anio es bisiesto segun la regla del
       calendario gregoriano:
         - divisible entre 4
         - y NO divisible entre 100
         - excepto si tambien es divisible entre 400
       La expresion combina Y, O, NO y MOD en una sola linea.
    */
    Definir anio Como Entero
    Definir esBisiesto Como Logico
    Escribir "Ingrese un anio:"
    Leer anio

    Si anio < 1 Entonces
        Escribir "El anio debe ser positivo"
    Sino
        // Regla gregoriana en una sola expresion booleana
        esBisiesto <- (anio MOD 4 = 0 Y NO (anio MOD 100 = 0)) O (anio MOD 400 = 0)
        Si esBisiesto Entonces
            Escribir "El anio ", anio, " ES bisiesto"
        Sino
            Escribir "El anio ", anio, " NO es bisiesto"
        FinSi
    FinSi
FinAlgoritmo
