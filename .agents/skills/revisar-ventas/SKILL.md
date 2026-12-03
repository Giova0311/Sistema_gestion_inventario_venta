---
name: revisar-ventas
description: Revisa cambios de ventas o inventario en este proyecto Flask y SQLite cuando el usuario lo solicite. Comprueba el descuento de existencias, el rechazo por stock insuficiente y la conservación del precio histórico.
---

# Revisar ventas e inventario

Inspecciona los cambios y sigue el flujo desde la ruta de Flask hasta las escrituras en SQLite. Ejecuta las pruebas relevantes del repositorio si existen. Si falta cobertura, comprueba los casos por la ruta habitual de la aplicación con el cliente de pruebas de Flask y una base SQLite temporal, siempre que el flujo esté implementado.

1. Con 10 unidades, vende 3. Comprueba en SQLite que se registró una venta de 3 unidades y que quedan 7.
2. Con 7 unidades, intenta vender 8. Comprueba que la aplicación rechaza la operación, que siguen disponibles las 7 unidades y que no se creó ningún registro de la operación, ni de venta ni de detalle si el esquema los separa.
3. Registra una venta al precio vigente y cambia después el precio del producto. Consulta de nuevo la venta y verifica que conserva el precio unitario original y que su importe histórico sigue siendo el mismo.

Informa por caso qué se comprobó, con qué prueba y cuál fue el resultado. Indica qué queda por verificar y por qué. Si encuentras fallos, señala los archivos y las líneas responsables cuando puedas identificarlos, junto con la corrección necesaria.
