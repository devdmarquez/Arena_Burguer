# Arena Burger

## Diseño frontend

Para tareas de diseño o implementación de interfaces de Arena Burger, leé y aplicá la skill Frontend Design de Anthropic en `.agents/skills/frontend-design/SKILL.md`. Conservá la identidad visual y los recorridos existentes salvo que el pedido indique cambiarlos.

## Separación de responsabilidades

- **Vistas de Django:** reciben la solicitud HTTP, validan su formato, verifican permisos, llaman a la lógica de negocio y devuelven la respuesta.
- **Lógica de negocio:** vive en módulos de servicio. Define reglas como calcular totales, registrar pedidos y decidir qué cambios de estado están permitidos. Coordina las operaciones que deben completarse juntas.
- **Acceso a la base de datos:** vive en módulos de persistencia. Encapsula las consultas y escrituras con el ORM de Django. Las vistas delegan ese acceso en los servicios, y los servicios usan los módulos de persistencia.

El flujo habitual es **vista → servicio → persistencia → PostgreSQL**.

Aplicá esta separación al implementar funciones nuevas. Cuando una tarea modifique una regla o consulta que todavía vive en una vista, extraé la parte afectada y preservá el comportamiento existente.
