---
name: inventario-ventas
description: Trabaja en el sistema de inventarios y ventas con Flask, SQLite y un dashboard en React. Úsala para implementar o revisar cambios en productos, existencias, ventas, reportes, gráficas y pronósticos.
---

# Sistema de inventarios y ventas

## Cómo empezar

1. Lee `KANBAN.md` y revisa `git status` para identificar la tarea y los cambios locales.
2. Abre los archivos del mapa que correspondan a esa tarea. Si falta contexto, busca primero la ruta, función o prueba relacionada.
3. Consulta `README.md` cuando necesites verificar comandos, configuración o el recorrido de la demo.
4. Usa el código actual como referencia. Si una ruta cambió, localiza su reemplazo. Respeta los cambios locales existentes.

## Mapa del repositorio

| Si trabajas en…                                  | Revisa primero…                                                |
| ------------------------------------------------ | -------------------------------------------------------------- |
| Arranque y registro de rutas Flask               | `inventario/__init__.py`                                       |
| Esquema, migraciones y cálculo de existencias    | `inventario/db.py`                                             |
| Productos, búsqueda y precios COP                | `inventario/productos.py`                                      |
| Entradas de inventario                           | `inventario/existencias.py`                                    |
| Ventas, historial y devolución de unidades       | `inventario/ventas.py`                                         |
| Formularios actuales y navegación                | `inventario/templates/`                                        |
| Datos de demostración                            | `inventario/demo.py`                                           |
| Pruebas de stock, precio histórico y eliminación | `tests/test_ventas.py`                                         |
| Dashboard React y API de reportes                | Usa las rutas registradas en `README.md` cuando se incorporen. |

## Reglas del proyecto

- Flask aplica las reglas de negocio. SQLite conserva los datos. React presenta los indicadores que entrega la API.
- Conserva los flujos existentes de productos, inventario y ventas mientras se incorpora React al dashboard.
- Una venta solo se registra si hay stock suficiente. Una anulación devuelve las unidades una sola vez.
- Calcula los importes en centavos enteros usando el precio histórico de cada venta. Presenta los montos en COP con formato `es-CO`.
- Excluye las ventas anuladas de los indicadores y reportes. Usa `America/Bogota` para los cortes diarios del dashboard.
- Mantén los datos ficticios en el entorno de demostración. Presenta el pronóstico como estimación y omítelo si falta historial.
- Conserva las bases SQLite existentes al cambiar el esquema. Verifica tanto una base nueva como una creada antes del cambio.

## Cómo cerrar una tarea

Ejecuta las pruebas relevantes. Para Flask, el comando base es `python -m unittest discover -s tests -v`. Si editas React, ejecuta también su compilación y revisa la pantalla si puedes abrirla. Actualiza `KANBAN.md` según los criterios que hayas comprobado y resume el resultado.
