const B = [];

// Reglas de negocio agrupadas por ambito
const RN = [
  ['Cuenta y datos personales', [
    ['RN-01', 'La contraseña nunca se almacena en texto plano; se guarda el hash generado por <code>password_hash()</code> con su <i>salt</i> incluido.'],
    ['RN-02', 'El correo electrónico es obligatorio, único y se normaliza a minúsculas antes de compararlo.'],
    ['RN-03', 'Un cliente no puede tener dos métodos de pago marcados como por defecto. Se aplica con una restricción única parcial sobre (<code>id_cliente</code>, <code>por_defecto</code>).'],
    ['RN-04', 'No se guardan ni se rellenan nunca datos bancarios completos. El campo <code>token</code> solo contiene la referencia opaca de la pasarela.'],
    ['RN-05', 'Un vehículo no puede utilizarse en una reserva si <code>activo = FALSE</code>.'],
  ]],
  ['Reserva', [
    ['RN-06', 'La fecha y hora de salida prevista debe ser posterior a la de entrada prevista, y la duración mínima reservable es de 30 minutos.'],
    ['RN-07', 'Un vehículo no puede tener dos reservas activas que se solapen en el tiempo para el mismo aparcamiento.'],
    ['RN-08', 'Una plaza puede tener como mucho una reserva activa por franja horaria. La comprobación se hace al confirmar la reserva, dentro de una transacción de base de datos.'],
    ['RN-09', 'Las reservas no se eliminan. La cancelación implica cambiar el estado a <code>cancelada</code> y liberar la plaza.'],
    ['RN-10', 'Una reserva no se puede cancelar si ya se ha registrado la entrada efectiva del vehículo.'],
    ['RN-11', 'El código de reserva es único y sigue el patrón <code>RSV-AAAA-NNNN</code>, que evita exponer autoincrementos al cliente.'],
  ]],
  ['Cálculo económico', [
    ['RN-12', '<code>importe_base = horas × precio_hora</code>, redondeando a dos decimales.'],
    ['RN-13', '<code>importe_gestion = 10% × importe_base</code>, según el enunciado.'],
    ['RN-14', '<code>importe_total = importe_base + importe_gestion</code>.'],
    ['RN-15', 'El exceso de tiempo se calcula sobre la tarifa vigente en la salida y genera un pago independiente de tipo <code>EXCESO</code> asociado a la misma reserva.'],
    ['RN-16', 'Los importes se conservan tal como se calcularon. Un cambio posterior de tarifa no altera reservas ya creadas.'],
  ]],
  ['Acceso y control de entrada', [
    ['RN-17', 'Solo accede al aparcamiento un vehículo con reserva <code>ACTIVA</code> y dentro de su franja horaria. En caso contrario se deniega el acceso y se registra el motivo.'],
    ['RN-18', 'Toda lectura de matrícula genera un registro en <code>REGISTRO_ACCESO</code>, tanto si el paso se autoriza como si se deniega.'],
    ['RN-19', 'Un vehículo no puede registrar una salida sin haber registrado previamente la entrada correspondiente a la misma reserva.'],
    ['RN-20', 'La hora de entrada real no puede ser anterior a la prevista menos el tiempo de tolerancia de 15 minutos.'],
  ]],
  ['Administración', [
    ['RN-21', 'Un aparcamiento en estado <code>mantenimiento</code> no admite reservas nuevas, aunque conserve plazas libres.'],
    ['RN-22', 'Un administrador puede modificar y cancelar reservas, pero nunca eliminarlas.'],
    ['RN-23', 'El número de plazas creadas no puede superar <code>num_total_plazas</code> del aparcamiento correspondiente.'],
    ['RN-24', 'Las tarifas no pueden solaparse: una tarifa nueva para el mismo aparcamiento debe empezar cuando termine la anterior.'],
  ]],
  ['Equipamiento', [
    ['RN-25', 'El <code>num_serie</code> de un dispositivo es único: el mismo equipo no puede darse de alta dos veces.'],
    ['RN-26', 'Un aparcamiento no pasa a estado <code>operativo</code> si no tiene, como mínimo, un lector de matrícula y una barrera por vía.'],
    ['RN-27', 'Un dispositivo en estado <code>averiado</code> no genera lecturas válidas: la vía queda en modo manual y el sistema lo notifica al administrador.'],
    ['RN-28', 'Los dispositivos de una vía se alimentan por PoE desde el switch del recinto, y la suma de su consumo no puede superar el presupuesto de alimentación del switch.'],
  ]],
];

B.push(`
<h2 id="s3.5">3.5 Reglas de negocio</h2>
<p>Las reglas de negocio traducen las condiciones del enunciado —y las decisiones de diseño de los capítulos 3 y 4— en restricciones verificables sobre el modelo y la lógica de la aplicación. Al estar escritas de forma comprobable, en el Sprint 2 se convierten directamente en casos de prueba de aceptación.</p>
<table class="data compact fluida">
  <thead><tr><th style="width:13mm">Código</th><th style="width:38mm">Ámbito</th><th>Regla</th></tr></thead>
  <tbody>
    ${RN.flatMap(([ambito, reglas]) => {
      const rowspan = reglas.length;
      const ultimo = reglas[reglas.length - 1][0];
      return reglas.map(([cod, txt], j) => `<tr>${
        j === 0
          ? `<td class="num" rowspan="${rowspan}"><strong>${cod}</strong>${rowspan > 1 ? `<br/>a <strong>${ultimo}</strong>` : ''}</td><td rowspan="${rowspan}">${ambito}</td>`
          : ''
      }<td>${txt}</td></tr>`);
    }).join('\n    ')}
  </tbody>
</table>`);

export default B;
