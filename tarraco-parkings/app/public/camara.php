<?php
declare(strict_types=1);

/**
 * Lector de matrículas con la cámara del dispositivo.
 *
 * Herramienta de administración, no de cliente: la cámara solo la usan las
 * cuentas de administración que pueden registrar accesos (SUPERADMIN, ADMIN,
 * ADMIN_PARKING y AUXILIAR_PARKING con su parking asignado). Un cliente sigue
 * usando el formulario de access-control.php para sus propios vehículos.
 *
 * El navegador pide permiso para usar la webcam, recorta el recuadro central
 * de la imagen y lo manda a /ocr.php. Cuando la misma matrícula sale dos veces
 * (dos capturas seguidas), /api/acceso.php registra la entrada o la salida
 * exactamente igual que el formulario de access-control.php: la decisión y la
 * orden a la barrera siguen viviendo en AccessControl.
 *
 * Funciona en Chrome y Firefox de escritorio y de móvil. Necesita HTTPS: el
 * navegador no da la cámara en una página en claro (salvo localhost).
 */

require_once __DIR__ . '/../src/bootstrap.php';

// Solo administración. Sin sesión de administración (o con una sesión de
// cliente) redirige al login de administración; una cuenta desactivada pierde
// la sesión aquí mismo.
Auth::checkAdmin();

$parkings = Parking::allActive();
// Solo los parkings en los que este rol puede registrar accesos.
$parkings = array_values(array_filter(
    $parkings,
    static fn (array $p): bool => Auth::puedeRegistrarAcceso((int) $p['id_parking'])
));

$idParking = (int) ($_GET['parking'] ?? 0);
$idsParkings = array_map('intval', array_column($parkings, 'id_parking'));
// Parkings con barrera física según el puente (null si no se sabe).
$conBarrera = AccessControl::parkingsConBarrera();
if (!in_array($idParking, $idsParkings, true)) {
    // Por defecto, el parking donde está la barrera; si no se sabe, el primero.
    $candidatos = array_values(array_intersect($conBarrera ?? [], $idsParkings));
    $idParking = (int) ($candidatos[0] ?? $parkings[0]['id_parking'] ?? 0);
}

$puedeRegistrar = $parkings !== [];

render_header('Lector de matrículas', 'camara', true);
?>

<div class="page-head">
    <div>
        <p class="eyebrow">Control de acceso</p>
        <h1>Lector de matrículas</h1>
        <p>Pon la matrícula dentro del recuadro. La cámara la lee, la aplicación comprueba la reserva y avisa a la barrera igual que si la hubieras tecleado.</p>
    </div>
    <div class="page-head-actions">
        <a class="btn btn-ghost" href="/access-control.php?parking=<?= (int) $idParking ?>">Teclear la matrícula</a>
    </div>
</div>

<noscript>
    <div class="alert alert-warning">
        El lector de la cámara necesita JavaScript. Puedes teclear la matrícula en
        <a href="/access-control.php?parking=<?= (int) $idParking ?>">Control de acceso</a>.
    </div>
</noscript>

<?php if (!$puedeRegistrar): ?>
    <div class="card">
        <div class="note">
            <?php if (Auth::rol() === 'OPERADOR'): ?>
                <strong>Solo consulta.</strong> Tu rol permite ver el historial de accesos,
                pero no registrar entradas ni salidas ni usar la cámara.
            <?php else: ?>
                <strong>Sin parkings asignados.</strong> Tu cuenta no tiene ningún parking
                donde pueda registrar accesos; pide a un administrador global que te asigne uno.
            <?php endif; ?>
        </div>
    </div>
<?php else: ?>
<div class="detail-grid camara-grid" data-camara data-csrf="<?= e(csrf_token()) ?>">
    <section class="card camara-card" aria-label="Cámara">
        <div class="form-grid camara-config">
            <div class="field">
                <label for="id_parking">Parking</label>
                <select id="id_parking" name="id_parking">
                    <?php foreach ($parkings as $p): ?>
                        <option value="<?= (int) $p['id_parking'] ?>" <?= $idParking === (int) $p['id_parking'] ? 'selected' : '' ?>>
                            <?= e($p['nombre']) ?><?php if ($p['horario'] !== '24 h'): ?> · <?= e($p['horario']) ?><?php endif; ?><?php if (in_array((int) $p['id_parking'], $conBarrera ?? [], true)): ?> · con barrera<?php endif; ?>
                        </option>
                    <?php endforeach; ?>
                </select>
            </div>

            <fieldset class="field campo-radio">
                <legend>Movimiento</legend>
                <div class="segmented">
                    <label class="segmented-opt">
                        <input type="radio" name="movimiento" value="ENTRADA" checked>
                        <span>Entrada</span>
                    </label>
                    <label class="segmented-opt">
                        <input type="radio" name="movimiento" value="SALIDA">
                        <span>Salida</span>
                    </label>
                </div>
            </fieldset>
        </div>

        <div class="camara-wrap" id="camara-wrap">
            <video id="camara-video" class="camara-video" playsinline muted autoplay hidden
                   aria-label="Vista de la cámara"></video>
            <div class="camara-placeholder" id="camara-placeholder">
                <p class="camara-placeholder-titulo">Cámara apagada</p>
                <p class="hint">Pulsa «Activar cámara». El navegador te pedirá permiso para usarla.</p>
            </div>
            <div class="camara-guia" id="camara-guia" hidden aria-hidden="true"></div>
        </div>

        <p class="camara-estado" id="camara-estado" role="status" aria-live="polite">Cámara apagada.</p>

        <div class="form-actions camara-acciones">
            <button type="button" class="btn btn-primary" id="btn-activar">Activar cámara</button>
            <button type="button" class="btn btn-ghost" id="btn-cambiar" hidden>Cambiar cámara</button>
            <button type="button" class="btn btn-ghost" id="btn-apagar" hidden>Apagar cámara</button>
        </div>

        <p class="hint camara-ayuda">
            Coloca la matrícula dentro del recuadro, recta y con buena luz. La cámara
            hace capturas cada segundo y media; cuando lee la misma matrícula dos veces,
            registra el movimiento. No se guarda ninguna foto.
        </p>
    </section>

    <aside class="card camara-panel" id="camara-panel" aria-labelledby="titulo-resultado">
        <div class="card-head">
            <h2 id="titulo-resultado">Resultado</h2>
        </div>

        <div id="camara-resultado" class="camara-resultado" aria-live="polite">
            <div class="empty">Todavía no se ha leído ninguna matrícula.</div>
        </div>

        <div class="note camara-nota">
            <strong>Cómo se decide.</strong> La matrícula leída pasa por el mismo control
            que el formulario: tiene que ser un vehículo registrado con una reserva
            <code>ACTIVA</code> en ese parking (o <code>EN_CURSO</code> para la salida). Si
            se autoriza, la plaza cambia de estado y se envía la orden de apertura a la
            barrera. Si no, queda anotado como acceso denegado.
        </div>
    </aside>
</div>
<?php endif; ?>

<?php render_footer(['/js/camara.js']); ?>
