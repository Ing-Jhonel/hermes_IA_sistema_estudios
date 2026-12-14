# ADR 0008 — El sistema de estudios no depende del workspace anterior

**Estado:** Aceptado e implementado. Sustituye al ADR 0002.

**Verificación:** 47 pruebas automatizadas. Una consulta de Moodle funcionó desde una copia aislada sin carpeta hermana, y el Programador de Windows confirmó 92 fuentes activas, cero cargas nuevas y código de salida 0.

## Contexto
El sistema de estudios se debe poder ejecutar sin `hermes_workspace`. Las importaciones de su código y la lectura de su inventario contradicen esa separación.

## Decisión
Implementar clientes propios de Moodle y NotebookLM y utilidades de persistencia dentro del proyecto. No importar, leer, copiar ni modificar archivos de `hermes_workspace`; no emitir llamadas al MCP `unjbg`. Conservar el contrato de los scripts, la tarea programada y el registro propio `fuentes.json` para verificar las fuentes existentes sin repetir la carga. El acceso autenticado ya configurado fuera de ambos proyectos se usa en tiempo de ejecución; no se copian credenciales al repositorio. Los servicios y cuadernos ya vinculados siguen siendo externos a ambos proyectos.

## Alternativas
Mantener los adaptadores anteriores como dependencia o copiar su código al proyecto nuevo. Ambas se descartan: se implementan clientes propios.

## Consecuencias
El proyecto puede moverse sin arrastrar el workspace anterior; sigue necesitando su entorno Python y los accesos a los servicios. Se verificará la consulta en vivo y la sincronización sin cargas de prueba duplicadas.
