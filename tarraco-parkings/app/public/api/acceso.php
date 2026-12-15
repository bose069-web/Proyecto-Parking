<?php
declare(strict_types=1);

/**
 * Registra una entrada o una salida y responde en JSON.
 *
 * Solo para la página de la cámara, que es de administración. Hace la misma
 * decisión que el formulario de access-control.php —ámbito y CSRF, y las
 * mismas llamadas a AccessControl::entrada() y AccessControl::salida()—, pero
 * devuelve el resultado en JSON para que la página no tenga que recargarse en
 * cada lectura. Si el movimiento se autoriza, AccessControl avisa al puente y
 * la orden llega al servo (ESP32 o simulador) igual que con el formulario.
 */

require_once __DIR__ . '/../../src/bootstrap.php';

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
    header('Allow: POST');
    json_response(['ok' => false, 'mensaje' => 'Solo se admite POST.'], 405);
}

if (Auth::admin() === null) {
    $mensaje = Auth::idCliente() !== null
        ? 'Solo las cuentas de administración pueden registrar accesos desde la cámara.'
        : 'La sesión de administración ha caducado. Vuelve a entrar.';
    json_response(['ok' => false, 'motivo' => 'sin_permiso', 'mensaje' => $mensaje], 403);
}
Auth::checkAdmin();

if (!csrf_valido()) {
    json_response([
        'ok'      => false,
        'motivo'  => 'csrf',
        'mensaje' => 'La sesión ha caducado. Recarga la página.',
    ], 403);
}

$idParking  = (int) ($_POST['id_parking'] ?? 0);
$matricula  = Vehicle::normalizarMatricula((string) ($_POST['matricula'] ?? ''));
$movimiento = (string) ($_POST['movimiento'] ?? '');

if ($idParking <= 0) {
    json_response(['ok' => false, 'mensaje' => 'Selecciona un parking.'], 400);
}
if (!in_array($movimiento, ['ENTRADA', 'SALIDA'], true)) {
    json_response(['ok' => false, 'mensaje' => 'Selecciona entrada o salida.'], 400);
}
if ($matricula === '') {
    json_response(['ok' => false, 'mensaje' => 'Falta la matrícula.'], 400);
}

// Una cuenta de administración con ámbito solo registra en sus parkings;
// OPERADOR no registra; SUPERADMIN y ADMIN, en cualquiera.
if (!Auth::puedeRegistrarAcceso($idParking)) {
    json_response([
        'ok'      => false,
        'motivo'  => 'sin_permiso',
        'mensaje' => 'Tu cuenta no puede registrar movimientos en ese parking.',
    ], 403);
}

try {
    $resultado = match ($movimiento) {
        'ENTRADA' => AccessControl::entrada($idParking, $matricula),
        'SALIDA'  => AccessControl::salida($idParking, $matricula),
    };
} catch (DomainException $e) {
    json_response([
        'ok'         => false,
        'matricula'  => $matricula,
        'movimiento' => $movimiento,
        'mensaje'    => $e->getMessage(),
    ], 422);
}

$datos = [
    'ok'         => (bool) $resultado['ok'],
    'mensaje'    => (string) $resultado['mensaje'],
    'matricula'  => $matricula,
    'movimiento' => $movimiento,
    'barrera'    => $resultado['barrera'] ?? null,
    'reserva'    => null,
    'exceso'     => null,
];

if ($resultado['reserva'] !== null) {
    $r = $resultado['reserva'];
    $datos['reserva'] = [
        'codigo'           => $r['codigo_reserva'] ?? null,
        'estado'           => $r['estado'] ?? null,
        'estado_texto'     => etiqueta_estado((string) ($r['estado'] ?? '')),
        'plaza'            => $r['codigo_plaza'] ?? null,
        'entrada_prevista' => fecha($r['fecha_hora_entrada_prevista'] ?? null),
        'salida_prevista'  => fecha($r['fecha_hora_salida_prevista'] ?? null),
    ];
}

if ($resultado['exceso'] !== null && (float) ($resultado['exceso']['importe'] ?? 0) > 0) {
    $e = $resultado['exceso'];
    $datos['exceso'] = [
        'minutos' => (int) ($e['minutos'] ?? 0),
        'horas'   => (int) ($e['horas'] ?? 0),
        'importe' => money((float) $e['importe']),
    ];
}

json_response($datos);
