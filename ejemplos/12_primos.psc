Algoritmo NumerosPrimos
    Definir n, i Como Entero
    Escribir "Ingrese el límite superior:"
    Leer n
    Escribir "Números primos hasta ", n, ":"
    Para i <- 2 Hasta n Hacer
        Si esPrimo(i) Entonces
            Escribir i
        FinSi
    FinPara

    Funcion esPrimo(num Como Entero)
        Definir d Como Entero
        Si num < 2 Entonces
            Retornar Falso
        FinSi
        d <- 2
        Mientras d * d <= num Hacer
            Si num MOD d = 0 Entonces
                Retornar Falso
            FinSi
            d <- d + 1
        FinMientras
        Retornar Verdadero
    FinFuncion
FinAlgoritmo
