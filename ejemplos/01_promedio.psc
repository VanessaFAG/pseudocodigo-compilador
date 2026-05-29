Algoritmo CalculoPromedio
    Definir n1, n2, n3 Como Real
    Definir promedio Como Real
    Escribir "Ingrese tres calificaciones:"
    Leer n1
    Leer n2
    Leer n3
    promedio <- (n1 + n2 + n3) / 3
    Si promedio >= 7 Entonces
        Escribir "Aprobado con ", promedio
    Sino
        Escribir "Reprobado con ", promedio
    FinSi
FinAlgoritmo
