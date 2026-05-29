Algoritmo ValidacionAcceso
    Definir edad Como Entero
    Definir intentos Como Entero
    Definir tieneCuenta Como Logico
    Definir esAdmin Como Logico
    Definir aceptado Como Logico

    Escribir "Ingrese su edad:"
    Leer edad
    Escribir "Tiene cuenta? (verdadero/falso):"
    Leer tieneCuenta
    Escribir "Es administrador? (verdadero/falso):"
    Leer esAdmin
    Escribir "Numero de intentos previos:"
    Leer intentos

    aceptado <- (edad >= 18 Y edad <= 99) Y tieneCuenta Y NO (intentos > 3)

    Si aceptado O esAdmin Entonces
        Si esAdmin Y NO aceptado Entonces
            Escribir "Acceso concedido como administrador (perfil normal bloqueado)"
        Sino
            Escribir "Acceso concedido"
        FinSi
    Sino
        Si intentos > 3 Entonces
            Escribir "Cuenta bloqueada por demasiados intentos"
        Sino
            Si NO tieneCuenta Entonces
                Escribir "Debe registrarse primero"
            Sino
                Escribir "Edad no permitida"
            FinSi
        FinSi
    FinSi
FinAlgoritmo
