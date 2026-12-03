# Sistema de gestión de inventarios y ventas

Aplicación local con Flask y SQLite para registrar productos, agregar entradas, consultar existencias y registrar ventas.

![Pantalla de productos con formulario de registro, búsqueda por nombre o código y precios en COP](docs/capturas/productos-formulario.png)

## Requisitos en Windows

- Python 3.9 o posterior. Comprueba que PowerShell lo encuentre con `python --version`.
- Git si vas a clonar el repositorio.
- Conexión a internet para instalar Flask desde PyPI y cargar los estilos compartidos de Bootstrap desde un CDN.

SQLite viene incluido con Python. Puedes usar la terminal de PowerShell de VS Code o abrir PowerShell directamente.

## Obtener el proyecto

Si tienes la URL del repositorio, reemplaza `URL_DEL_REPOSITORIO` por la URL que te compartieron:

```powershell
git clone URL_DEL_REPOSITORIO inventario-ventas
cd inventario-ventas
```

Si ya tienes los archivos, abre esa carpeta en VS Code y elige **Terminal → Nueva terminal**. Ejecuta los siguientes comandos desde la raíz, donde está `requirements.txt`.

## Instalar y ejecutar

La primera vez, crea un entorno virtual e instala las dependencias:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para iniciar la aplicación, ejecuta:

```powershell
.\.venv\Scripts\python.exe -m flask --app inventario run
```

Deja la terminal abierta y entra a [la aplicación](http://127.0.0.1:5000/). Para detener el servidor, pulsa **Ctrl+C**. Cuando vuelvas a usarlo, basta con repetir el comando de inicio.

La aplicación crea `instance/inventario.sqlite3` en el primer arranque y conserva allí los productos, las entradas y las ventas entre reinicios.

### Si hay un problema al arrancar

- Si PowerShell no reconoce `python`, instala Python con la opción de agregarlo al PATH y abre una terminal nueva.
- Si aparece `No module named flask`, ejecuta de nuevo el comando de instalación usando el Python de `.venv`.
- Si el puerto 5000 está ocupado, agrega `--port 5002` al comando de inicio y abre [el puerto 5002](http://127.0.0.1:5002/).

## Usar la aplicación

1. En **Productos**, registra un producto con código, nombre y precio en pesos colombianos. En el listado puedes buscarlo por nombre o código y editar su precio.
2. En **Consultar inventario**, selecciona el producto y registra una entrada. Los productos empiezan con cero unidades.
3. En **Ventas**, selecciona el producto y registra las unidades vendidas. Si hay existencias suficientes, el sistema descuenta las unidades y guarda el precio aplicado en el historial.
4. Para corregir una venta registrada por error, pulsa **Eliminar** en la fila del historial y confirma. La venta se retira del historial y sus unidades vuelven al inventario.

## Cargar datos de demostración

Con el entorno virtual preparado, ejecuta estos dos comandos en PowerShell:

```powershell
.\.venv\Scripts\python.exe -m flask --app 'inventario:create_app(demostracion=True)' cargar-demo
.\.venv\Scripts\python.exe -m flask --app 'inventario:create_app(demostracion=True)' run --port 5001
```

Abre [la aplicación de demostración](http://127.0.0.1:5001/). La demo usa `instance/demo.sqlite3` y puede ejecutarse en paralelo con la aplicación habitual. La carga agrega tres productos, sus entradas y dos ventas a una base demo vacía. Si vuelves a ejecutar el comando, conserva los datos existentes.

### Recorrido de la demo

1. En **Productos**, registra **Lapicero negro** con el código `DEMO-004` y el precio `2500`. El formulario lo muestra como **2.500 COP**. Si ya usaste ese código, elige uno libre para empezar con un producto nuevo.
2. En el listado, pulsa **Editar precio** y guarda **1.500 COP**.
3. En **Inventario**, selecciona el lapicero y registra una entrada de **20 unidades**. Comprueba el saldo en **Existencias actuales**.
4. **Venta exitosa.** En **Ventas**, registra **5 unidades** del lapicero. Aparece «Venta registrada», el historial muestra un total de **7.500 COP** y quedan **15 unidades**.
5. **Venta rechazada.** Intenta vender **16 unidades** del mismo lapicero. Aparece «No hay existencias suficientes para esta venta». El historial conserva la venta anterior y el saldo sigue en **15 unidades**.

![Confirmación de una venta de 5 lapiceros y su total de 7.500 COP en el historial](docs/capturas/venta-registrada.png)

<details>
<summary>Ver las demás capturas del recorrido</summary>

| Paso                                  | Captura                                                                                                 |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Confirmación del registro de producto | ![Producto registrado y visible en el listado](docs/capturas/producto-registrado.png)                   |
| Edición del precio                    | ![Formulario para editar el precio del lapicero](docs/capturas/editar-precio.png)                       |
| Confirmación del nuevo precio         | ![Precio actualizado a 1.500 COP en el listado](docs/capturas/precio-actualizado.png)                   |
| Registro de existencias               | ![Formulario de entrada con 20 unidades del lapicero](docs/capturas/inventario-formulario.png)          |
| Confirmación de la entrada            | ![Mensaje de entrada registrada](docs/capturas/entrada-registrada.png)                                  |
| Registro de una venta                 | ![Formulario de ventas con 20 disponibles y 5 unidades por vender](docs/capturas/ventas-formulario.png) |

</details>

## Ejecutar las pruebas

Desde la raíz del proyecto, con Flask instalado en el entorno virtual, ejecuta:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Las pruebas usan bases SQLite temporales y comprueban el descuento de existencias, el rechazo por stock insuficiente y la conservación del precio histórico.

El [tablero Kanban](KANBAN.md) contiene los próximos incrementos.
