try:
    with open('PRUEBA_20250129.txt', 'r', encoding='utf-8') as archivo:
        contenido = archivo.read()
        print(contenido)
except UnicodeDecodeError:
        print("Paila")