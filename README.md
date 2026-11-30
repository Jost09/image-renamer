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

## Asignación y reutilización de IDs

Abre **Asignar IDs…** y escribe el **ID inicial para diseños nuevos**. El campo empieza vacío en cada lote. Al lado, la app sugiere `000001` si el registro está vacío o el número que sigue al mayor ID registrado. Para confirmar una asignación con diseños nuevos, debes escribir el valor inicial. Los diseños nuevos se numeran en orden por su número original y saltan los IDs registrados. Cada ID se muestra con seis dígitos y se comparte entre las imágenes del diseño.

Para reutilizar un ID, selecciona el diseño en el cuadro y elige el valor en **ID del diseño seleccionado**. Pulsa **Confirmar IDs** para guardar las asignaciones nuevas en el registro local y verlas en la columna **ID**. Los IDs registrados se conservan al editar un lote y al cerrar la app. Puedes revisar la asignación actual en **Editar IDs…**.

Para la prueba, abre un lote con los diseños `2`, `3` y `10` y escribe `42` como valor inicial. Comprueba que reciben `000042`, `000043` y `000044`. Abre otro lote con una variante adicional del primer diseño y un diseño nuevo. Comprueba que el campo empieza vacío, selecciona `000042` para la variante y escribe `45` como valor inicial para asignar `000045` al diseño nuevo.

## Formato del nombre final

Escribe un **Título común** para el lote. Con el ID y el distintivo confirmados, la columna **Nombre de salida** muestra el título, el ID de seis dígitos y el distintivo, seguidos de la extensión original. Cada lote nuevo empieza con el título vacío.

En **Formato del nombre…**, puedes guardar un separador de un carácter y elegir minúsculas, mayúsculas o capitalización por palabra. El formato inicial usa minúsculas y guiones. El separador reemplaza los espacios y une el título, el ID y el distintivo. Se conservan los guiones que ya forman parte del texto. La app quita las tildes y convierte `ñ` en `n` en el título y el distintivo.

Para la prueba, asigna `000042` al diseño de `2 N.jpg` y confirma `non-private` para el sufijo `N`. Escribe `sliding barn door` y elige **Capitalización por palabra** para ver `Sliding-Barn-Door-000042-Non-Private.jpg`. Cambia el separador a `_` y escribe `Puerta de diseño` para ver `Puerta_De_Diseno_000042_Non-Private.jpg`. Al reiniciar, comprueba que el separador y la capitalización siguen seleccionados.

## Detección de archivos idénticos

Al cargar un lote, la app calcula el SHA-256 del contenido de cada archivo. En la columna **Archivos idénticos**, las imágenes con el mismo contenido reciben el mismo número de grupo, aunque tengan nombres distintos o estén en carpetas diferentes. La columna **Carpeta de origen** permite distinguir archivos con el mismo nombre. Los archivos que la app no puede leer quedan señalados en la misma columna de resultados.

Si encuentra coincidencias, la app abre **Archivos idénticos** antes de pedir los distintivos. Selecciona un archivo y pulsa **Incluir solo el archivo seleccionado**, o pulsa **Incluir todo el grupo** para conservar todas sus imágenes en el lote. Pulsa **Confirmar decisiones** para aplicar la selección. También puedes elegir **Decidir después** y volver al cuadro con **Duplicados…**.

Para la prueba, haz una copia de un JPG con otro nombre y abre ambas junto con dos fotos visualmente parecidas entre sí. Comprueba que solo el original y su copia comparten un grupo. Elige cuál incluir y confirma. La otra fila debe indicar **Excluido** y quedar sin nombre final. Abre **Duplicados…** y vuelve a incluir todo el grupo. Comprueba que ambos archivos siguen en sus carpetas originales. Vuelve a cargar la selección para analizar cambios hechos en los archivos.

## Vista previa y resolución de conflictos

Elige una carpeta existente en **Carpeta de salida…**. La tabla muestra el original, su diseño, el ID y el nombre que tendría en esa carpeta. **Estado de salida** señala los nombres repetidos en el lote y los que ya están ocupados en el destino, sin distinguir mayúsculas y minúsculas. Si cambia el contenido de la carpeta, pulsa **Comprobar**.

Selecciona una foto y pulsa **Corregir distintivo…** para editar su valor y recalcular el nombre. Deja el campo vacío para volver al valor del lote. **Excluir foto** retira su nombre de la comprobación y **Volver a incluir** la restaura.

Para probar ambos conflictos, carga dos fotos distintas llamadas `2 N.jpg` y `2 O.jpg`. Asígnales el ID `000042`, el título `sliding barn door` y el mismo distintivo `non-private`. Elige una carpeta que ya contenga `SLIDING-BARN-DOOR-000042-NON-PRIVATE.JPG`. Las dos filas deben mostrar ambos avisos. Corrige el distintivo de `2 N.jpg` a `non-private front` y comprueba que solo `2 O.jpg` sigue en conflicto. Excluye `2 O.jpg` y vuelve a incluirla para comprobar que su aviso desaparece y vuelve a aparecer.

## Copia con los nombres aprobados

Pulsa **Nueva carpeta…**, elige dónde crearla y escribe su nombre. Cuando todas las fotos incluidas tengan un nombre listo, pulsa **Copiar imágenes…** y confirma la cantidad y el destino. La app vuelve a comprobar los nombres y guarda todas las copias en la misma carpeta, con los nombres y extensiones de la vista previa. Los originales conservan su nombre y ubicación y los archivos del destino se conservan.

Al terminar, la app muestra cuántas imágenes se copiaron. Si alguna falla, el informe muestra su origen, el destino previsto y el motivo. Puedes corregir la causa y volver a copiar las que queden listas.

Para la prueba, carga dos fotos distintas de un mismo diseño, confirma su ID y sus distintivos y crea una carpeta nueva. Compara los nombres y el total con la vista previa. Usa `Get-FileHash -Algorithm SHA256` con cada original y su copia para comprobar que tienen el mismo contenido. Para comprobar el informe de fallos, cambia temporalmente el nombre de una foto después de preparar la vista previa y ejecuta la copia. Comprueba que la otra foto se copia y que el informe identifica la que falta.

## Funciones especiales por lote

Con las fotos cargadas, abre **Funciones especiales…** y marca **Activar reglas para este lote**. Escribe un texto por línea en **Agrupar por texto**. La app busca cada palabra, número o frase completa en cualquier posición del nombre sin extensión, sin distinguir mayúsculas y minúsculas. Por ejemplo, `4` coincide con `Puerta 4 N.jpg` y `Puerta_4_S.jpg`. Si una foto coincide con varios textos de agrupación, quedará pendiente para revisión. Para las fotos sin coincidencia se usa el número inicial.

En **Buscar o reemplazar distintivos**, escribe una regla por línea. Usa `N = non-private` para definir el valor de salida o escribe solo `N` para elegirlo al confirmar los distintivos del lote. La app combina las coincidencias en el orden en que aparecen en el nombre. El texto que sigue al identificador de diseño y queda sin cubrir por las reglas sigue disponible para confirmar en **Distintivos…**.

Pulsa **Aplicar al lote** para ver los grupos y los distintivos actualizados. Los grupos que cambian de composición requieren confirmar sus IDs de nuevo. Al desmarcar las reglas vuelve la detección por número inicial. Cada lote nuevo empieza con las reglas desactivadas.

Para la prueba, carga fotos distintas llamadas `Puerta 4 N Black.jpg`, `Puerta 4 S Black.jpg` y `Puerta 14 N.jpg`. Agrupa por `4` y añade las reglas `N = non-private`, `S = semi-private` y `Black`. Confirma `black` en **Distintivos…**. Comprueba que las primeras dos fotos comparten el mismo diseño y que sus distintivos son `non-private black` y `semi-private black`. La foto con `14` queda pendiente. Desmarca las reglas y comprueba que vuelve el aviso por falta de número inicial en las tres fotos.
