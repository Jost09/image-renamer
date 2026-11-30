# Image Renamer

## Selección de imágenes en Windows

Esta versión de desarrollo requiere Python 3.12 o posterior con Tkinter. Ábrela desde la carpeta del proyecto con este comando.

```powershell
python image_renamer.py
```

- **Abrir carpeta…** carga los archivos `.jpg` y `.jpeg` de una carpeta. Marca **Incluir subcarpetas** para actualizar la lista con las imágenes de los niveles inferiores. La casilla comienza desmarcada cada vez que abres la app.
- **Seleccionar archivos…** permite elegir varios JPG o JPEG en el selector de Windows. Cada selección confirmada reemplaza el lote anterior.

Para la prueba, elige una carpeta con al menos una imagen en el primer nivel y otra en una subcarpeta. Marca y desmarca la casilla para comprobar que la imagen de la subcarpeta aparece y desaparece. Luego selecciona varios archivos sueltos y comprueba los nombres y el total en pantalla.

## Detección de diseños

Al cargar imágenes, la app las agrupa por el número inicial del nombre y ordena los diseños numéricamente. La columna **Sufijo** conserva la escritura original del distintivo. Si el nombre contiene solo el número, la columna muestra **Sin sufijo**.

- En un lote, `2 N.jpg`, `2 O.jpg`, `2 S.jpg` y `2.jpg` deben aparecer bajo **Diseño 2**.
- En otro lote, `3 Black.jpg`, `3 Grey.jpg` y `3 White.jpg` deben aparecer bajo **Diseño 3**.
- `IMG_4821.jpg` aparece bajo **Sin número de diseño**. Los sufijos desconocidos (`2 Front.jpg`) o pegados al número (`2N.jpg`) quedan señalados en **Revisión**. La detección inicial reconoce `N`, `O`, `S`, `Black`, `Grey` y `White` sin distinguir mayúsculas y minúsculas. Si corriges un nombre en Windows, vuelve a cargar el lote para actualizar la detección.

## Distintivos por lote

Al cargar un lote con diseños detectados, el cuadro **Distintivos del lote** muestra un campo por sufijo. Por ejemplo, `2 N.jpg` y `3 n.jpg` comparten un campo, y `2.jpg` tiene su propio campo **Sin sufijo**. Elige un valor de la lista o escribe uno y pulsa **Confirmar distintivos** para verlo en la tabla. Los avisos de **Revisión** siguen visibles.

En **Configurar lista…** puedes editar los valores del menú, uno por línea. La lista y los últimos valores confirmados se guardan en Windows. Cuando vuelvas a cargar imágenes, esos valores aparecerán como sugerencias y el lote quedará pendiente hasta que los confirmes. Usa **Distintivos…** para abrir el cuadro de nuevo.

Para la prueba, abre un lote con `2 N.jpg` y `2.jpg`. Elige `non-private` para `N` y `semi-private recessed grip` para **Sin sufijo**. Carga otro lote con esos mismos sufijos, comprueba que se pide confirmación y cambia el valor de **Sin sufijo** a `semi-private t handle`. Revisa ambos resultados en la columna **Distintivo**.
