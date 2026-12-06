# Sistema de gestión de inventarios y ventas

Sistema de inventarios y ventas con Flask, SQLite y un dashboard en React. Permite gestionar productos y existencias, registrar y anular ventas, consultar indicadores en COP y descargar reportes CSV.

[Abrir la demo web con datos ficticios](https://inventario-ventas-demo.onrender.com/dashboard/)

![Dashboard con indicadores, ingresos diarios y ranking de productos de la demo](docs/capturas/dashboard-demo.png)

## Requisitos en Windows

- Python 3.9 o posterior. Comprueba que PowerShell lo encuentre con `python --version`.
- Node.js con npm para compilar React. Comprueba ambos con `node --version` y `npm.cmd --version`.
- Git si vas a clonar el repositorio.
- Conexión a internet para instalar dependencias desde PyPI y npm y cargar Bootstrap.

SQLite viene incluido con Python. Puedes usar la terminal de PowerShell de VS Code o abrir PowerShell directamente.

## Obtener el proyecto

Para clonar el repositorio desde PowerShell:

```powershell
git clone https://github.com/Giova0311/Sistema_gestion_inventario_venta.git inventario-ventas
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

### Compilar y abrir el dashboard

Con Node.js y npm disponibles, ejecuta desde la raíz del proyecto:

```powershell
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
```

Inicia Flask y abre **Dashboard** desde el menú. Elige **Hoy**, **Últimos 7 días** o **Últimos 30 días** para ver los ingresos en COP, la cantidad de ventas, las unidades vendidas y el ticket promedio. Cada período incluye el día actual y se corta a medianoche de Bogotá. El ticket promedio divide los ingresos por la cantidad de ventas y redondea al centavo.

Elige **Por mes** y selecciona un mes calendario para consultar sus indicadores y gráficas. El selector comienza en el mes actual de Bogotá.

Pasa el cursor sobre **Unidades vendidas** o pulsa **Ver desglose** para consultar las cantidades por producto. El **Top 5 de productos** se ordena por unidades o ingresos. Usa las tablas desplegables para consultar los valores exactos del ranking y de la gráfica diaria.

**Reposición de inventario** muestra el saldo actual. Un producto con cero unidades está **Agotado**. Si tiene entre una unidad y su umbral, aparece como **Stock bajo**. El umbral inicial es de cinco unidades y se puede ajustar por producto.

Usa **Descargar CSV** para exportar las ventas activas del período seleccionado. El archivo incluye la fecha y hora de Bogotá, el producto, la cantidad, el precio unitario histórico y el importe en COP. Usa punto y coma para separar columnas y coma decimal.

El **Pronóstico de ventas a 7 días** muestra una estimación desde hoy con el promedio de los siete días cerrados anteriores en Bogotá. Requiere 21 días de historial como mínimo. El error absoluto promedio compara las estimaciones con los ingresos reales en hasta cuatro semanas anteriores. Cada semana se estima con los datos disponibles antes de que empiece.

Flask sirve React y la API `/api/dashboard/indicadores?periodo=hoy` desde el mismo servidor. La API también acepta `7d`, `30d` y `mes`. Para elegir un mes específico usa, por ejemplo, `?periodo=mes&mes=2026-12`. Los importes se entregan en centavos.

### Si hay un problema al arrancar

- Si PowerShell no reconoce `python`, instala Python con la opción de agregarlo al PATH y abre una terminal nueva.
- Si aparece `No module named flask`, ejecuta de nuevo el comando de instalación usando el Python de `.venv`.
- Si el puerto 5000 está ocupado, agrega `--port 5002` al comando de inicio y abre [el puerto 5002](http://127.0.0.1:5002/).

## Usar la aplicación

### Navegación en pantallas pequeñas

Hasta **418 px de ancho**, la cabecera agrupa **Productos**, **Inventario**, **Ventas** y **Dashboard** en un menú hamburguesa. Pulsa el icono para abrirlo o cerrarlo. Con teclado, usa **Enter** o **Espacio** para abrir y **Esc** para cerrar y volver al botón. A partir de **419 px** se muestran los enlaces en la cabecera. Sin JavaScript, los enlaces siguen disponibles.

En el dashboard, **Ver desglose** aparece debajo del total de unidades vendidas. Los filtros **Período** y **Mes** se colocan juntos cuando hay espacio. En móvil puedes deslizar dentro del selector de mes para llegar a **Este mes** y **Aplicar**.

### Productos, inventario y ventas

1. En **Productos**, registra un producto con código, nombre, precio en COP y umbral de stock bajo. En el listado puedes buscarlo por nombre o código. Pulsa **Editar producto** para cambiar su código, nombre o precio, o **Atrás** para volver sin guardar. Los cambios de precio se aplican a las ventas futuras.
2. En **Inventario**, selecciona el producto y registra una entrada para sumar unidades. Los productos empiezan con cero unidades. Para corregir el saldo, pulsa **Editar unidades** junto al producto e indica el nuevo total disponible.
3. En **Ventas**, selecciona el producto y registra las unidades vendidas. Si hay existencias suficientes, el sistema descuenta las unidades y guarda el precio aplicado en el historial.
4. Para corregir una venta registrada por error, pulsa **Anular** en su fila, escribe el motivo y confirma. La venta queda en el historial con su fecha y motivo de anulación, las unidades vuelven al inventario y el importe deja de sumar en el dashboard.

## Cargar datos de demostración

Con el entorno virtual preparado, ejecuta estos dos comandos en PowerShell:

```powershell
.\.venv\Scripts\python.exe -m flask --app 'inventario:create_app(demostracion=True)' cargar-demo
.\.venv\Scripts\python.exe -m flask --app 'inventario:create_app(demostracion=True)' run --port 5001
```

Abre [la aplicación de demostración](http://127.0.0.1:5001/). La demo usa `instance/demo.sqlite3` y muestra el aviso **Modo demostración · Datos ficticios**. La carga agrega cinco productos con códigos `DEMO-H`, seis semanas de ventas anteriores al día de la carga y algunas ventas del día. Hay días sin ventas, productos agotados y productos con distintos niveles de stock. Puedes ejecutar la carga sobre una demo anterior. Se conservan sus datos y repetir el comando no duplica el historial.

### Recorrido de la demo

1. En **Productos**, registra **Lapicero negro** con el código `DEMO-004` y el precio `2500`. El formulario lo muestra como **2.500 COP**. Si ya usaste ese código, elige uno libre para empezar con un producto nuevo.
2. En el listado, pulsa **Editar producto** y guarda **1.500 COP**.
3. En **Inventario**, selecciona el lapicero y registra una entrada de **20 unidades**. Comprueba el saldo en **Existencias actuales**.
4. **Venta exitosa.** En **Ventas**, registra **5 unidades** del lapicero. Aparece «Venta registrada», el historial muestra un total de **7.500 COP** y quedan **15 unidades**.
5. **Venta rechazada.** Intenta vender **16 unidades** del mismo lapicero. Aparece «No hay existencias suficientes para esta venta». El historial conserva la venta anterior y el saldo sigue en **15 unidades**.
6. En **Dashboard**, selecciona **Hoy** y abre **Ver desglose**. Comprueba que el lapicero aporta **5 unidades** y **7.500 COP** a los indicadores. Cambia a **Últimos 7 días** y alterna el top 5 entre unidades e ingresos.
7. En **Productos**, cambia el umbral del lapicero a **15**. En **Dashboard → Reposición de inventario** debe aparecer como **Stock bajo**, con **15 unidades**. Al anular la venta desde **Ventas**, el saldo vuelve a **20**, sale del panel de reposición y su importe deja de sumar en los indicadores.

![Confirmación de una venta de 5 lapiceros y su total de 7.500 COP en el historial](docs/capturas/venta-registrada.png)

<details>
<summary>Ver las demás capturas del recorrido</summary>

| Paso                                  | Captura                                                                                                 |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Confirmación del registro de producto | ![Producto registrado y visible en el listado](docs/capturas/producto-registrado.png)                   |
| Edición de producto                   | ![Editor de código, nombre y precio en la demo](docs/capturas/editar-producto.png)                       |
| Registro de existencias               | ![Formulario de entrada con 20 unidades del lapicero](docs/capturas/inventario-formulario.png)          |
| Confirmación de la entrada            | ![Mensaje de entrada registrada](docs/capturas/entrada-registrada.png)                                  |
| Registro de una venta                 | ![Formulario de ventas con 20 disponibles y 5 unidades por vender](docs/capturas/ventas-formulario.png) |

</details>

### Demo web de solo consulta

La demo web inicia con una base SQLite temporal y datos ficticios. Permite consultar productos, inventario, ventas e indicadores, y descargar el CSV. Flask bloquea las solicitudes de escritura y SQLite abre las conexiones de la demo en modo de solo consulta.

Para probar esta modalidad en Windows, primero compila React y ejecuta:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-demo.txt
.\.venv\Scripts\python.exe -m inventario.demo_web
```

Abre el [dashboard de la demo web local](http://127.0.0.1:8080/dashboard/). Esta modalidad usa sus propios datos temporales. La demo editable del puerto 5001 conserva su base por separado.

La imagen Docker incluye la compilación de React y arranca Flask con Waitress. Para probarla con Docker:

```powershell
docker build -t inventario-demo .
docker run --rm -p 127.0.0.1:8080:8080 inventario-demo
```

#### Desplegar en Render

El [Blueprint de Render](render.yaml) configura un servicio Docker en el plan gratuito y usa `/dashboard/` para el chequeo de salud. El contenedor escucha en `0.0.0.0` y respeta la variable `PORT`. El servicio genera su SQLite temporal al arrancar, así que no requiere un disco persistente.

[Desplegar una copia en Render](https://render.com/deploy?repo=https://github.com/Giova0311/Sistema_gestion_inventario_venta) abre la configuración en tu cuenta para revisar y aprobar la creación del servicio.

## Ejecutar las pruebas

Desde la raíz del proyecto, con Flask instalado en el entorno virtual, ejecuta:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Las pruebas usan bases SQLite temporales y cubren la edición de productos, los ajustes de existencias, el precio histórico, la anulación, los filtros de Bogotá, la exportación CSV, la carga de la demo y el pronóstico. Para verificar la compilación de React, ejecuta `npm.cmd run build --prefix frontend`.

### Prueba de extremo a extremo

Desde la raíz del proyecto, con las dependencias de Python instaladas en `.venv`, ejecuta en PowerShell:

```powershell
npm.cmd ci --prefix frontend
npm.cmd exec --prefix frontend -- playwright install chromium
$env:INVENTARIO_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
npm.cmd run test:e2e --prefix frontend
```

La prueba compila React, inicia Flask en un puerto libre con una base SQLite temporal, registra y anula una venta desde el navegador y comprueba los ingresos, el ranking y el stock. Si tienes Chrome instalado, puedes definir `$env:INVENTARIO_NAVEGADOR = 'chrome'` y omitir la descarga de Chromium.

### Verificaciones en GitHub Actions

El [workflow de verificación](.github/workflows/ci.yml) se activa al enviar cambios a `main`, al abrir o actualizar una solicitud de cambios y mediante ejecución manual desde **Actions**. Usa Python 3.11 y Node.js 22 para ejecutar Ruff, las pruebas de Flask, la compilación de React y la prueba de navegador en Chromium.

Para ejecutar Ruff en Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check inventario tests
```

El [tablero Kanban](KANBAN.md) contiene los próximos incrementos.
