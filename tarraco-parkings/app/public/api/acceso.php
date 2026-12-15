<?php
declare(strict_types=1);

/**
 * Registra una entrada o una salida y responde en JSON.
 *
 * Hace exactamente la misma decisión que el formulario de access-control.php
 * —las mismas comprobaciones de sesión, ámbito y CSRF, y las mismas llamadas a
 * AccessControl::entrada() y AccessControl::salida()—, pero devuelve el
 * resultado en JSON para que la página de la cámara no tenga que recargarse en
 * cada lectura. La barrera se avisa igual: AccessControl se encarga dentro.
 */

require_once __DIR__ . '/../../src/bootstrap.php';

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
    header('Allow: POST');
    json_response(['ok' => false, 'mensaje' => 'Solo se admite POST.'], 405);
}

if (Auth::admin() !== null) {
    Auth::checkAdmin();
} else {
    if (Auth::idCliente() === null) {
        json_response(['ok' => false, 'motivo' => 'sin_sesion', 'mensaje' => 'La sesión ha caducado. Vuelve a entrar.'], 401);
    }
    Auth::checkAuth();
}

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

// El administrador puede mover cualquier matrícula; un cliente, solo las suyas.
// Los roles con ámbito solo registran en sus parkings; OPERADOR no registra.
$scope = Auth::admin() !== null ? null : Auth::idCliente();

if (Auth::admin() !== null && !Auth::puedeRegistrarAcceso($idParking)) {
    json_response([
        'ok'      => false,
        'mensaje' => 'Tu cuenta no puede registrar movimientos en ese parking.',
    ], 403);
}

try {
    $resultado = match ($movimiento) {
        'ENTRADA' => AccessControl::entrada($idParking, $matricula, $scope),
        'SALIDA'  => AccessControl::salida($idParking, $matricula, $scope),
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
