const svgIn = (name) => `<img src="assets/${name}.svg" alt="Diagrama ${name}">`;

const B = [];

// Catálogo de casos de uso
const CU = [
  ['CU-01', 'Registrarse', 'Cliente / Visitante', 'Alta de cuenta con correo, documento de identidad y contraseña. El sistema valida el correo y el documento, calcula el hash de la contraseña y activa la cuenta.', 'Alta'],
  ['CU-02', 'Iniciar sesión', 'Cliente / Administrador', 'Autenticación mediante correo y contraseña. Incluye la gestión de la sesión y del token.', 'Alta'],
  ['CU-03', 'Cerrar sesión', 'Cliente / Administrador', 'Invalidación de la sesión activa y del token asociado.', 'Básica'],
  ['CU-04', 'Recuperar contraseña', 'Cliente / Visitante', 'Generación de un enlace de restablecimiento con caducidad temporal.', 'Básica'],
  ['CU-05', 'Modificar datos personales', 'Cliente', 'Edición del nombre, apellidos, correo, teléfono y documento. Requiere sesión iniciada.', 'Alta'],
  ['CU-06', 'Gestionar vehículos', 'Cliente', 'Alta, edición, baja lógica y listado de los vehículos asociados. La matrícula es única.', 'Alta'],
  ['CU-07', 'Gestionar métodos de pago', 'Cliente', 'Alta, edición, desactivación y designación del método por defecto. Solo se guarda el token.', 'Alta'],
  ['CU-08', 'Consultar aparcamientos y disponibilidad', 'Cliente / Visitante', 'Lista de aparcamientos operativos con tarifa vigente y plazas disponibles por franja.', 'Alta'],
  ['CU-09', 'Seleccionar horario y consultar precio', 'Cliente', 'Comprobación de disponibilidad y cálculo del precio: base + 10% de gastos de gestión.', 'Alta'],
  ['CU-10', 'Confirmar reserva y pagar', 'Cliente', 'Pago con la pasarela y generación de la reserva en estado ACTIVA con asignación de plaza.', 'Alta'],
  ['CU-11', 'Descargar PDF de la reserva', 'Cliente', 'Generación y descarga del documento con los datos de la reserva.', 'Básica'],
  ['CU-12', 'Consultar mis reservas', 'Cliente', 'Historial de reservas con estado, importe y fechas.', 'Básica'],
  ['CU-13', 'Cancelar reserva', 'Cliente', 'Cancelación de una reserva activa o pendiente, liberando la plaza.', 'Opcional'],
  ['CU-14', 'Gestionar aparcamientos', 'Administrador', 'Alta, modificación y baja de aparcamientos municipales.', 'Alta'],
  ['CU-15', 'Gestionar plazas y tipos de plaza', 'Administrador', 'Definición de plazas, tipos (estándar, adaptadas, eléctricas, de carga, moto) y estado.', 'Alta'],
  ['CU-16', 'Configurar tarifas', 'Administrador', 'Alta de tarifas con precio por hora, porcentaje de gestión y periodo de vigencia.', 'Alta'],
  ['CU-17', 'Visualizar y buscar reservas', 'Administrador', 'Consulta global con filtros por aparcamiento, estado, cliente o rango de fechas.', 'Alta'],
  ['CU-18', 'Modificar reserva', 'Administrador', 'Edición de fechas o vehículo. No permite eliminar la reserva.', 'Básica'],
  ['CU-19', 'Cancelar reserva', 'Administrador', 'Cambio de estado a cancelada con liberación de la plaza.', 'Básica'],
  ['CU-20', 'Consultar entradas y salidas', 'Administrador', 'Consulta de los registros de acceso con matrícula, hora y autorización.', 'Básica'],
  ['CU-21', 'Consultar plazas ocupadas', 'Administrador', 'Estado en tiempo real de las plazas de cada aparcamiento.', 'Básica'],
  ['CU-22', 'Generar informes básicos', 'Administrador', 'Indicadores de ocupación, ingresos e incidencias.', 'Opcional'],
  ['CU-23', 'Gestionar administradores', 'Administrador', 'Alta y baja de cuentas de administración.', 'Opcional'],
  ['CU-24', 'Leer matrícula', 'Sistema de control', 'Captura de la matrícula por parte del lector óptico.', 'Alta'],
  ['CU-25', 'Validar reserva activa', 'Sistema de control', 'Comprobación de reserva activa y vigente para el vehículo.', 'Alta'],
  ['CU-26', 'Abrir barrera', 'Sistema de control', 'Autorización del paso tras una validación correcta.', 'Alta'],
  ['CU-27', 'Registrar entrada / salida', 'Sistema de control', 'Persistencia del movimiento con hora real y matrícula leída.', 'Alta'],
  ['CU-28', 'Detectar exceso de tiempo', 'Sistema de control', 'Comparación entre la hora prevista y la real de salida.', 'Alta'],
  ['CU-29', 'Cobrar importe adicional', 'Sistema de control', 'Generación de un pago de tipo EXCESO con el método de la reserva.', 'Básica'],
  ['CU-30', 'Gestionar inventario de hardware', 'Administrador', 'Alta y baja de los dispositivos instalados en cada aparcamiento, con tipo, marca, modelo y número de serie. El número de serie es único.', 'Alta'],
  ['CU-31', 'Consultar estado de los dispositivos', 'Administrador', 'Estado en línea de cada dispositivo y aviso cuando alguno pasa a averiado, que es lo que obliga a poner la vía en modo manual.', 'Básica'],
];

B.push(`
<h2 id="s2.3">2.3 Casos de uso por área</h2>
<p>El enunciado pide un diagrama de casos de uso «tanto de la parte del usuario como de la parte de administración». En lugar de un único diagrama con los 31 casos, que resulta ilegible al proyectarlo, se entrega <strong>un diagrama por área</strong>. La notación es la estándar UML:</p>
<ul>
  <li><strong>Asociación</strong> (línea continua): une un actor con los casos de uso que puede ejecutar directamente.</li>
  <li><strong>Relación «include»</strong> (discontinua): el caso base incluye obligatoriamente el caso incluido. Por ejemplo, <em>Confirmar reserva y pagar</em> incluye siempre <em>Seleccionar horario y consultar precio</em>.</li>
  <li><strong>Relación «extend»</strong> (discontinua, naranja): el caso base puede ampliarse opcionalmente. <em>Cancelar reserva</em> extiende <em>Consultar mis reservas</em>.</li>
</ul>

<figure class="us">
  ${svgIn('casos_us_cliente')}
  <figcaption><b>Figura 2.2.</b> Casos de uso del área de cliente. El visitante sin registrar solo puede consultar, registrarse o iniciar sesión; el resto de casos exigen sesión iniciada.</figcaption>
</figure>

<figure class="us">
  ${svgIn('casos_us_admin')}
  <figcaption><b>Figura 2.3.</b> Casos de uso del área de administración. La última fila recoge el inventario y el estado de los dispositivos instalados en los aparcamientos. De acuerdo con el enunciado, el administrador puede <em>modificar</em> y <em>cancelar</em> reservas, pero nunca eliminarlas: esa restricción se traslada al modelo de datos como integridad referencial.</figcaption>
</figure>

<figure class="us">
  ${svgIn('casos_us_acceso')}
  <figcaption><b>Figura 2.4.</b> Casos de uso del área de control de acceso. Es la única área sin actor humano: el lector óptico dispara el proceso y la pasarela de pago interviene al cobrar el exceso.</figcaption>
</figure>`);

B.push(`
<h2 id="s2.4">2.4 Catálogo de casos de uso</h2>
<p>Los 31 casos de uso se priorizan con MoSCoW: <strong>Alta</strong> (obligatorio para el funcionamiento), <strong>Básica</strong> (importante pero no imprescindible) y <strong>Opcional</strong> (ampliable si hay tiempo).</p>
<table class="data compact">
  <thead><tr><th class="num">Código</th><th>Caso de uso</th><th>Actor</th><th>Descripción</th><th>Prio.</th></tr></thead>
  <tbody>
    ${CU.map(([c, n, a, d, p]) => `<tr><td class="num">${c}</td><td><strong>${n}</strong></td><td>${a}</td><td>${d}</td><td>${p}</td></tr>`).join('\n    ')}
  </tbody>
</table>`);

// Flujos
B.push(`
<h2 id="s2.5">2.5 Flujos funcionales</h2>
<p>Los flujos muestran los puntos de decisión internos, que el diagrama de casos de uso no expresa. Se han elaborado los tres procesos más críticos del sistema.</p>

<figure class="flow">
  ${svgIn('flux_reserva')}
  <figcaption><b>Figura 2.5.</b> <b>Proceso de reserva.</b> El precio aplica un 10% de gastos de gestión sobre el importe base. La reserva solo pasa a ACTIVA si el pago se confirma; si falla, queda en PENDIENTE y el cliente puede reintentar sin perder los datos.</figcaption>
</figure>

<figure class="flow">
  ${svgIn('flux_entrada')}
  <figcaption><b>Figura 2.6.</b> <b>Proceso de entrada.</b> Se aplica la política A: sin reserva activa y vigente el acceso se deniega y se registra la incidencia con su motivo.</figcaption>
</figure>

<figure class="flow">
  ${svgIn('flux_sortida')}
  <figcaption><b>Figura 2.7.</b> <b>Proceso de salida.</b> Se compara la estancia real con la prevista y, si hay exceso, se cobra un segundo pago de tipo EXCESO con el mismo método.</figcaption>
</figure>

<p>En la reserva se producen cinco validaciones: disponibilidad de plaza, corrección de las fechas, existencia del vehículo y del método de pago, aceptación de las condiciones y confirmación efectiva del pago.</p>
<p>En el control de acceso la cadena también es estricta: la matrícula debe existir, el vehículo debe tener una reserva <code>ACTIVA</code> y la fecha actual debe caer dentro de la franja reservada. Cualquier fallo bloquea la barrera y deja traza para el administrador.</p>
<p>Al salir se compara la estancia real con la prevista y, si hay exceso, se genera un pago independiente. Separar el pago de la reserva del cobro de la penalización permite auditarlos por separado, y la reserva queda en <code>CON_EXCESO</code> en lugar de <code>FINALIZADA</code>.</p>

<h2 id="s2.6">2.6 Máquina de estados de la reserva</h2>
<p>La reserva es la entidad central del modelo y su ciclo de vida condiciona la lógica de acceso y de cobro. Se definen seis estados posibles.</p>
<table class="sm">
  <thead><tr><th style="width:20%">Estado inicial</th><th style="width:20%">Evento</th><th style="width:20%">Estado final</th><th>Descripción</th></tr></thead>
  <tbody>
    <tr><td class="from">PENDIENTE</td><td class="ev">Pago confirmado</td><td class="to">ACTIVA</td><td>La reserva se crea en estado pendiente; si el pago se acepta, pasa a activa y se asigna la plaza.</td></tr>
    <tr><td class="from">PENDIENTE</td><td class="ev">Pago fallido o caducado</td><td class="to">EXPIRADA</td><td>El pago no se completa en el plazo establecido; la plaza se libera automáticamente.</td></tr>
    <tr><td class="from">ACTIVA</td><td class="ev">Entrada registrada</td><td class="to">ACTIVA</td><td>El vehículo ha accedido al parking. Se guarda la hora real de entrada.</td></tr>
    <tr><td class="from">ACTIVA</td><td class="ev">Salida sin exceso</td><td class="to">FINALIZADA</td><td>Salida dentro del horario previsto. Se genera el PDF final.</td></tr>
    <tr><td class="from">ACTIVA</td><td class="ev">Salida con exceso</td><td class="to">CON_EXCESO</td><td>Salida posterior a la hora prevista; se cobra el importe adicional.</td></tr>
    <tr><td class="from">ACTIVA</td><td class="ev">Cancelación (usuario o admin)</td><td class="to">CANCELADA</td><td>La reserva se anula y la plaza queda libre. No se permite la transición de vuelta.</td></tr>
    <tr><td class="from">CANCELADA</td><td class="ev">—</td><td class="to">—</td><td>Estado terminal. Se conserva por auditoría pero no se puede reactivar.</td></tr>
    <tr><td class="from">FINALIZADA</td><td class="ev">—</td><td class="to">—</td><td>Estado terminal. El ciclo de vida de la reserva concluye correctamente.</td></tr>
  </tbody>
</table>
<div class="note info">
  <b>Regla de transición.</b> Solo se permite pasar de <code>ACTIVA</code> a <code>CANCELADA</code> si no se ha registrado ninguna entrada real. Un vehículo que ya ha entrado en el parking no puede cancelar la reserva, porque existe una ocupación real que debería gestionarse con un movimiento de ajuste.
</div>`);

export default B;
