# Automatizaciones

<!--
Avisos que el agente te manda por Telegram sin que preguntes. Los gestiona el propio agente cuando se lo pides
("avísame los lunes y martes a las 8 de cómo va la cartera", "pausa el resumen", "solo los lunes"); avisos.py,
lanzado por el cron, ejecuta las que tocan con un token de solo lectura.

Una tarea por sección "## Nombre", con estas líneas:
  - Cuándo: días y hora. Ejemplos: "lunes y martes, 08:00" · "laborables 07:30" · "todos los días 20:00" ·
    "fines de semana 10:00" · "día 1 09:00" (cada mes) · varias horas: "laborables 08:00 y 20:00"
  - Qué hacer: lo que tiene que mirar y contarte
  - Cuándo callar: cuándo no merece la pena escribirte (si no hay nada, no llega ningún mensaje)
  - Estado: activa | pausa

Comprueba el fichero con: python3 avisos.py --listar
Prueba una tarea sin enviarla: python3 avisos.py --ahora "Nombre" --en-seco
-->

## Resumen de la mañana
- Cuándo: lunes y martes, 08:00
- Qué hacer: resumen de cómo va mi cartera y noticias relevantes de lo que tengo
- Cuándo callar: si ninguna posición se ha movido más de un 3 % desde el último resumen y no hay noticias relevantes
- Estado: pausa
