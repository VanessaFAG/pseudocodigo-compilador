Algoritmo ClasificarTriangulo
    // Lee tres lados y clasifica el triangulo
    Definir a, b, c Como Real
    Escribir "Ingrese los tres lados del triangulo:"
    Leer a
    Leer b
    Leer c

    // Primero validamos que los lados sean positivos
    Si a <= 0 O b <= 0 O c <= 0 Entonces
        Escribir "Los lados deben ser positivos"
    Sino
        /* Desigualdad triangular: la suma de dos lados
           debe ser mayor que el tercero (todos los pares). */
        Si NO (a + b > c Y a + c > b Y b + c > a) Entonces
            Escribir "Los lados no forman un triangulo"
        Sino
            Si a = b Y b = c Entonces
                Escribir "Triangulo equilatero"
            Sino
                // Basta con que un par sea igual
                Si a = b O b = c O a = c Entonces
                    Escribir "Triangulo isosceles"
                Sino
                    Escribir "Triangulo escaleno"
                FinSi
            FinSi
        FinSi
    FinSi
FinAlgoritmo
