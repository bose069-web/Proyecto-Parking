<?php
declare(strict_types=1);

require_once __DIR__ . '/../src/bootstrap.php';

// El simulador escribe en RESERVA, PLAZA y PAGO: exige sesión. Un cliente
// puede usarlo para sus propios movimientos; el administrador, para cualquiera.
// checkAuth() y no solo "hay sesión": es lo que revalida contra la base que la
// cuenta siga ACTIVA, de modo que dar de baja a un cliente corta también aquí.
if (Auth::admin() !== null) {
    Auth::checkAdmin();
} else {
    Auth::checkAuth();
}

$parkings  = Parking::allActive();
if (Auth::admin() !== null) {
    // Un administrador de parking solo ve los parkings que tiene asignados.
    $parkings = array_values(array_filter(
        $parkings,
        static fn (array $p): bool => Auth::tieneParking((int) $p['id_parking'])
    ));
}
$resultado = null;
$error     = null;
$movimiento = '';
$matricula = trim((string) ($_GET['matricula'] ?? ''));
if ($matricula !== '') {
    $matricula = Vehicle::normalizarMatricula($matricula);
}
$idParking = (int) ($_POST['id_parking'] ?? $_GET['parking'] ?? 0);

// Si el cliente llega sin parking ni matrícula (o solo con uno de los dos),
// se propone el de su reserva en vigor: ACTIVA si aún no ha entrado o EN_CURSO
// si ya está dentro. Así «Registrar salida» no falla por estar en otro parking.
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST' && Auth::admin() === null) {
    $proxima = Reservation::proxima((int) Auth::idCliente());
    if ($proxima !== null) {
        if ($idParking <= 0) {
            $idParking = (int) $proxima['id_parking'];
        }
        if ($matricula === '') {
            $matricula = (string) $proxima['matricula'];
        }
    }
}
// Parkings con barrera física según el puente (null si no se sabe).
$conBarrera = AccessControl::parkingsConBarrera();
if ($idParking <= 0) {
    // Por defecto, el parking donde está la barrera; si no se sabe, el primero
    // por orden alfabético (Estació de Trens), que no es el de la placa.
    $idsParkings = array_map('intval', array_column($parkings, 'id_parking'));
    $candidatos = array_values(array_intersect($conBarrera ?? [], $idsParkings));
    $idParking = (int) ($candidatos[0] ?? $parkings[0]['id_parking'] ?? 0);
}

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
    verify_csrf();

    $matricula  = Vehicle::normalizarMatricula((string) ($_POST['matricula'] ?? ''));
    $movimiento = (string) ($_POST['movimiento'] ?? '');

    // El administrador puede mover cualquier matrícula; un cliente, solo las suyas.
    // Los roles de ámbito limitado solo pueden registrar movimientos en sus
    // parkings; OPERADOR es de solo consulta.
    $scope = Auth::admin() !== null ? null : Auth::idCliente();

    if (Auth::admin() !== null && !Auth::puedeRegistrarAcceso($idParking)) {
        $error = 'Tu cuenta no puede registrar movimientos en ese parking.';
    } else {
        try {
            $resultado = match ($movimiento) {
                'ENTRADA' => AccessControl::entrada($idParking, $matricula, $scope),
                'SALIDA'  => AccessControl::salida($idParking, $matricula, $scope),
                default   => throw new DomainException('Selecciona entrada o salida.'),
            };
        } catch (DomainException $e) {
            $error = $e->getMessage();
        }
    }
}

$permitidosHistorial = Auth::admin() !== null ? Auth::parkingsPermitidos() : null;
$historial = $idParking > 0 ? AccessControl::historial($idParking, 12, $permitidosHistorial) : [];

// Un cliente solo ve sus propias matrículas en el historial.
if (Auth::admin() === null) {
    $propias = array_column(Vehicle::listByCliente((int) Auth::idCliente()), 'matricula');
    $historial = array_values(array_filter(
        $historial,
        static fn (array $a): bool => in_array($a['matricula_leida'], $propias, true)
    ));
}

$parkingNombre = '';
$parkingHorario = '';
foreach ($parkings as $p) {
    if ((int) $p['id_parking'] === $idParking) {
        $parkingNombre = $p['nombre'];
        $parkingHorario = (string) $p['horario'];
    }
}

// Un cliente siempre puede registrar movimientos de sus vehículos. Un
// administrador solo si su rol y su ámbito se lo permiten (OPERADOR no).
$puedeRegistrar = Auth::admin() === null || Auth::puedeRegistrarAcceso($idParking);

render_header('Control de acceso', 'acceso', Auth::admin() !== null);
?>

<div class="page-head">
    <div>
        <p class="eyebrow">Simulación</p>
        <h1>Control de acceso</h1>
        <p>Teclea la matrícula como lo haría el sistema al leerla<?= $puedeRegistrar && Auth::admin() !== null ? ', o léela con la cámara' : '' ?>. La decisión y el aviso a la barrera son los mismos.</p>
    </div>
    <?php if ($puedeRegistrar && Auth::admin() !== null): ?>
        <div class="page-head-actions">
            <a class="btn btn-accent" href="/camara.php?parking=<?= (int) $idParking ?>">Leer con la cámara</a>
        </div>
    <?php endif; ?>
</div>

<div class="detail-grid">
    <section class="card">
        <div class="card-head"><h2>Movimiento</h2></div>

        <?php if ($puedeRegistrar): ?>
        <form method="post" action="/access-control.php" novalidate>
            <?= csrf_field() ?>
            <div class="form-grid">
                <div class="field">
                    <label for="id_parking">Parking</label>
                    <select id="id_parking" name="id_parking" required>
                        <?php foreach ($parkings as $p): ?>
                            <option value="<?= (int) $p['id_parking'] ?>" <?= $idParking === (int) $p['id_parking'] ? 'selected' : '' ?>>
                                <?= e($p['nombre']) ?><?php if ($p['horario'] !== '24 h'): ?> · <?= e($p['horario']) ?><?php endif; ?><?php if (in_array((int) $p['id_parking'], $conBarrera ?? [], true)): ?> · con barrera<?php endif; ?>
                            </option>
                        <?php endforeach; ?>
                    </select>
                    <?php if ($parkingHorario !== ''): ?>
                        <span class="hint">Horario: <?= e($parkingHorario) ?>.</span>
                    <?php endif; ?>
                </div>

                <div class="field">
                    <label for="matricula">Matrícula</label>
                    <input type="text" id="matricula" name="matricula" data-plate
                           value="<?= e($matricula) ?>" required maxlength="10" placeholder="1234JKL"
                           autocomplete="off">
                </div>
            </div>

            <div class="form-actions">
                <button class="btn btn-primary" type="submit" name="movimiento" value="ENTRADA">Registrar entrada</button>
                <button class="btn btn-ghost" type="submit" name="movimiento" value="SALIDA">Registrar salida</button>
            </div>
        </form>
        <?php else: ?>
            <div class="note">
                <?php if ($parkings === []): ?>
                    <strong>Sin parkings asignados.</strong> Tu cuenta no tiene ningún parking asignado; pide a un administrador global que te asigne uno.
                <?php else: ?>
                    <strong>Solo consulta.</strong> Tu rol permite ver el historial de accesos, pero no registrar entradas ni salidas.
                <?php endif; ?>
            </div>
        <?php endif; ?>

        <?php if ($error !== null): ?>
            <div class="alert alert-danger" role="alert" style="margin-top:1rem;"><?= e($error) ?></div>
        <?php endif; ?>

        <?php if ($resultado !== null): ?>
            <?php
            $tituloResultado = $resultado['ok']
                ? ($movimiento === 'SALIDA' ? 'Salida registrada' : 'Acceso autorizado')
                : 'Acceso denegado';
            ?>
            <div class="alert alert-<?= $resultado['ok'] ? 'success' : 'danger' ?>" style="margin-top:1rem;">
                <strong><?= $tituloResultado ?>.</strong>
                <?= e($resultado['mensaje']) ?>
            </div>

            <?php if ($resultado['ok'] && isset($resultado['barrera'])): ?>
                <?php $barrera = $resultado['barrera']; ?>
                <?php if (!empty($barrera['enviada'])): ?>
                    <div class="alert alert-info" role="status" style="margin-top:.6rem;">
                        <strong>Barrera.</strong> <?= e($barrera['aviso'] ?? 'Orden de apertura enviada al puente MQTT.') ?>
                    </div>
                <?php elseif (!empty($barrera['configurada'])): ?>
                    <div class="alert alert-warning" role="status" style="margin-top:.6rem;">
                        <strong>Barrera.</strong> <?= e($barrera['aviso'] ?? 'El movimiento se ha registrado, pero el puente no ha confirmado la orden de apertura.') ?>
                    </div>
                <?php else: ?>
                    <div class="note" style="margin-top:.6rem;">
                        <strong>Barrera no configurada.</strong> El movimiento se ha registrado;
                        no hay puente MQTT al que avisar.
                    </div>
                <?php endif; ?>
            <?php endif; ?>

            <?php if ($resultado['reserva'] !== null): ?>
                <dl class="dl">
                    <div><dt>Reserva</dt><dd class="mono"><?= e($resultado['reserva']['codigo_reserva']) ?></dd></div>
                    <div><dt>Estado</dt><dd><span class="badge badge-<?= e($resultado['reserva']['estado']) ?>"><?= e(etiqueta_estado($resultado['reserva']['estado'])) ?></span></dd></div>
                    <div><dt>Entrada prevista</dt><dd><?= fecha($resultado['reserva']['fecha_hora_entrada_prevista']) ?></dd></div>
                    <div><dt>Salida prevista</dt><dd><?= fecha($resultado['reserva']['fecha_hora_salida_prevista']) ?></dd></div>
                </dl>
            <?php endif; ?>

            <?php if (($resultado['exceso']['importe'] ?? 0) > 0): ?>
                <div class="total-box" style="margin-top:1rem;">
                    <div class="line"><span>Exceso</span><span><?= (int) $resultado['exceso']['minutos'] ?> min</span></div>
                    <div class="line"><span>Horas cobradas</span><span><?= (int) $resultado['exceso']['horas'] ?> h</span></div>
                    <div class="grand"><span>Importe</span><span><?= money((float) $resultado['exceso']['importe']) ?></span></div>
                </div>
            <?php endif; ?>
        <?php endif; ?>

        <div class="note" style="margin-top:1.2rem;">
            <strong>Cómo se decide.</strong> La entrada exige un vehículo registrado y una
            reserva <code>ACTIVA</code> en ese parking, con la hora actual dentro de la franja
            (30 minutos de margen antes). Al autorizar la entrada, la reserva pasa a
            <code>EN_CURSO</code>, la plaza queda ocupada y se envía la orden de apertura a la
            barrera: registrar la entrada es el paso entre «reserva pagada» y «vehículo dentro».
            La salida exige una reserva <code>EN_CURSO</code> y se puede registrar en cualquier
            momento, también antes de la hora prevista, aunque el parking esté cerrado y sin
            coste adicional. A partir de 15 minutos de retraso se cobra el exceso por horas
            completas. La entrada solo se permite con el parking abierto según su horario.
        </div>
    </section>

    <aside class="card">
        <div class="card-head">
            <h2>Últimos movimientos</h2>
            <span class="hint"><?= e($parkingNombre) ?></span>
        </div>

        <?php if ($historial === []): ?>
            <div class="empty">Todavía no hay movimientos registrados en este parking.</div>
        <?php else: ?>
            <div class="table-wrap historial">
                <table class="data" style="min-width: 0;">
                    <caption><span class="sr-only">Últimos accesos del parking</span></caption>
                    <thead><tr><th scope="col">Hora</th><th scope="col">Matrícula</th><th scope="col">Movimiento</th></tr></thead>
                    <tbody>
                    <?php foreach ($historial as $a): ?>
                        <tr>
                            <td><?= fecha($a['fecha_hora'], 'd/m H:i') ?></td>
                            <td class="mono"><?= e($a['matricula_leida']) ?></td>
                            <td>
                                <?= $a['tipo_movimiento'] === 'ENTRADA' ? 'Entrada' : 'Salida' ?>
                                <span class="badge badge-<?= (int) $a['autorizado'] === 1 ? 'si' : 'no' ?>">
                                    <?= (int) $a['autorizado'] === 1 ? 'Autorizado' : 'Denegado' ?>
                                </span>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
        <?php endif; ?>
    </aside>
</div>

<?php render_footer(); ?>
