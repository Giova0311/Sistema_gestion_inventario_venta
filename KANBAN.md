# Tablero Kanban

| Pendiente | En curso | Hecho | Cuándo moverla a **Hecho** |
| --- | --- | --- | --- |
| | | Preparar la estructura de Flask y SQLite | |
| | | Registrar y listar productos | |
| | | Registrar entradas de inventario y consultar existencias | |
| | | Registrar ventas y descontar existencias | |
| | | Permitir editar el precio de un producto desde la interfaz y comprobar que las ventas anteriores conservan su precio | |
| | | Incorporar pruebas automatizadas para el descuento de stock, el rechazo por stock insuficiente y la conservación del precio histórico | |
| | | **Validar los formularios de productos e inventario** | Un precio inválido, un nombre vacío o una entrada con cantidad negativa muestran un mensaje claro y no guardan cambios. |
| | | **Buscar productos por nombre o código** | Puedes encontrar un producto desde el listado por nombre o código, completo o parcial. Si no hay coincidencias, ves un mensaje claro. |
| | | **Preparar datos de demostración** | Puedes cargar productos, entradas y ventas de ejemplo para mostrar el sistema sin empezar con la base de datos vacía. |
| | | **Documentar la instalación en el README** | Otra persona puede clonar el repo, instalar las dependencias y ejecutar la aplicación en Windows siguiendo los pasos. |
| | | Comprobar en el navegador el formulario de ventas, el historial y el mensaje de stock insuficiente | |
| | | **Revisar la interfaz en celular** | Puedes consultar existencias y registrar una venta sin que los campos o botones queden cortados. |
| | | **Mostrar precios en formato colombiano (COP)** | Al escribir `1000`, el formulario muestra `1.000`. El listado y el historial usan el mismo formato y muestran los decimales con coma. |
| | | **Unificar el diseño y aplicar la paleta azul petróleo** | Productos, edición de precios, inventario y ventas comparten navegación y estilos. El foco de teclado y las alertas se distinguen en escritorio y móvil. |
| | | **Eliminar una venta del historial y devolver sus unidades** | La acción **Eliminar** se distingue en la tabla y pide confirmación. Al confirmar, la venta sale del historial, sus unidades vuelven al inventario y repetir la solicitud no devuelve más unidades. |
| | | **Preparar la demo para el portafolio** | El README incluye capturas y explica cómo probar una venta exitosa y otra rechazada por stock insuficiente. |
