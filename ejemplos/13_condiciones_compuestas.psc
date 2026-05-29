Algoritmo CategoriasDeEdad
    // Demuestra el uso del operador Y para validar rangos
    // y del operador O para detectar valores fuera de los limites
    Definir edad Como Entero
    Escribir "Ingrese su edad:"
    Leer edad

    Si edad < 0 O edad > 120 Entonces
        Escribir "Edad fuera de rango (0-120)"
    Sino
        Si edad >= 0 Y edad <= 12 Entonces
            Escribir "Categoria: Nino"
        Sino
            Si edad >= 13 Y edad <= 17 Entonces
                Escribir "Categoria: Adolescente"
            Sino
                Si edad >= 18 Y edad <= 59 Entonces
                    Escribir "Categoria: Adulto"
                Sino
                    Escribir "Categoria: Adulto mayor"
                FinSi
            FinSi
        FinSi
    FinSi
FinAlgoritmo
