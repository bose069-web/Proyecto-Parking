<?php
declare(strict_types=1);

require_once __DIR__ . '/../../src/bootstrap.php';

Auth::checkAdmin();
if (!Auth::esSuperadmin()) {
    Auth::denegarPermiso('Solo un superadministrador puede gestionar cuentas de administración.');
}
$idAdmin = (int) Auth::idAdmin();

/** Resumen de una cuenta para la auditoría, sin contraseña ni hash. */
function admin_para_auditoria(?array $a): ?array
{
    if ($a === null) {
        return null;
    }

    return [
        'nombre'   => $a['nombre'] ?? null,
        'email'    => $a['email'] ?? null,
        'rol'      => $a['rol'] ?? null,
        'activo'   => isset($a['activo']) ? (int) $a['activo'] : null,
        'parkings' => array_map(
            static fn (array $p): int => (int) $p['id_parking'],
            $a['parkings'] ?? []
        ),
    ];
}

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
    verify_csrf();
    $accion = (string) ($_POST['accion'] ?? '');
    $idEditPost = (int) ($_POST['id_admin'] ?? 0);

    try {
        if ($accion === 'crear') {
            $nuevo = Administrator::crear($_POST);
            Audit::log($idAdmin, 'ADMINISTRADOR', $nuevo, 'CREAR', null,
                admin_para_auditoria(Administrator::find($nuevo)));
            flash('success', 'Cuenta de administración creada.');
            redirect('/admin/admins.php?edit=' . $nuevo);
        }

        if ($accion === 'actualizar') {
            $antes = Administrator::find($idEditPost);
            Administrator::actualizar($idEditPost, $_POST, $idAdmin);
            Audit::log($idAdmin, 'ADMINISTRADOR', $idEditPost, 'MODIFICAR',
                admin_para_auditoria($antes), admin_para_auditoria(Administrator::find($idEditPost)));
            flash('success', 'Cuenta de administración actualizada.');
            redirect('/admin/admins.php?edit=' . $idEditPost);
        }
    } catch (DomainException $e) {
        flash('danger', $e->getMessage());
        redirect('/admin/admins.php' . ($idEditPost > 0 ? '?edit=' . $idEditPost : ''));
    }
}

$editando  = isset($_GET['edit']) ? Administrator::find((int) $_GET['edit']) : null;
$admins    = Administrator::all();
$parkings  = Parking::all();
$marcados  = $editando
    ? array_map(static fn (array $p): int => (int) $p['id_parking'], $editando['parkings'])
    : [];

render_header('Administradores', 'admins', true);
?>

<div class="page-head">
    <div>
        <p class="eyebrow">Panel de gestión · Superadministrador</p>
        <h1>Administradores</h1>
        <p>Cuentas del panel, roles y parkings asignados. Solo un superadministrador puede entrar aquí.</p>
    </div>
</div>

<div class="grid grid-2" style="align-items:start;">
    <section class="card">
        <div class="card-head">
            <h2><?= $editando ? 'Editar administrador' : 'Nuevo administrador' ?></h2>
            <?php if ($editando): ?>
                <a class="btn btn-ghost btn-small" href="/admin/admins.php">Cancelar</a>
            <?php endif; ?>
        </div>

        <form method="post" action="/admin/admins.php" novalidate>
            <?= csrf_field() ?>
            <input type="hidden" name="accion" value="<?= $editando ? 'actualizar' : 'crear' ?>">
            <?php if ($editando): ?>
                <input type="hidden" name="id_admin" value="<?= (int) $editando['id_admin'] ?>">
            <?php endif; ?>

            <div class="form-grid">
                <div class="field field-full">
                    <label for="a-nombre">Nombre</label>
                    <input type="text" id="a-nombre" name="nombre" required maxlength="80"
                           value="<?= e($editando['nombre'] ?? '') ?>">
                </div>
                <div class="field field-full">
                    <label for="a-email">Correo</label>
                    <input type="email" id="a-email" name="email" required maxlength="120"
                           autocomplete="off" value="<?= e($editando['email'] ?? '') ?>">
                </div>
                <div class="field field-full">
                    <label for="a-rol">Rol</label>
                    <select id="a-rol" name="rol" required>
                        <?php foreach (Administrator::ROLES as $rol): ?>
                            <option value="<?= e($rol) ?>" <?= ($editando['rol'] ?? 'AUXILIAR_PARKING') === $rol ? 'selected' : '' ?>>
                                <?= e(Auth::etiquetaRol($rol)) ?>
                            </option>
                        <?php endforeach; ?>
                    </select>
                    <span class="hint">
                        Superadministrador: todo, también esta página. Administrador global: todos los parkings,
                        sin cuentas de administración. Administrador de parking: solo los parkings asignados.
                        Auxiliar de parking: consulta y registra entradas y salidas en los asignados.
                        Operador: solo consulta en todo el sistema.
                    </span>
                </div>
                <div class="field field-full">
                    <label for="a-password">Contraseña <?= $editando ? '<span class="hint">(déjala vacía para no cambiarla)</span>' : '' ?></label>
                    <input type="password" id="a-password" name="password" minlength="10" maxlength="72"
                           autocomplete="new-password" <?= $editando ? '' : 'required' ?>>
                    <span class="hint">Mínimo 10 caracteres, con letras y números.</span>
                </div>
                <div class="field field-full">
                    <fieldset style="border:1px solid var(--line);border-radius:8px;padding:.6rem .8rem;margin:0;">
                        <legend class="hint" style="padding:0 .3rem;">Parkings asignados</legend>
                        <p class="hint" style="margin:0 0 .4rem;">
                            Solo se aplican a los roles «Administrador de parking» y «Auxiliar de parking».
                        </p>
                        <div style="display:flex;flex-wrap:wrap;gap:.5rem 1rem;">
                            <?php foreach ($parkings as $p): ?>
                                <?php $idP = (int) $p['id_parking']; ?>
                                <label class="check" style="margin:0;">
                                    <input type="checkbox" name="parkings[]" value="<?= $idP ?>"
                                        <?= in_array($idP, $marcados, true) ? 'checked' : '' ?>>
                                    <span><?= e($p['nombre']) ?></span>
                                </label>
                            <?php endforeach; ?>
                        </div>
                    </fieldset>
                </div>
                <div class="field field-full">
                    <label class="check">
                        <input type="checkbox" name="activo" value="1"
                            <?= $editando === null || (int) $editando['activo'] === 1 ? 'checked' : '' ?>>
                        Cuenta activa
                    </label>
                </div>
            </div>

            <div class="form-actions">
                <button class="btn btn-primary" type="submit"><?= $editando ? 'Guardar cambios' : 'Crear cuenta' ?></button>
            </div>
        </form>
    </section>

    <section class="card">
        <div class="card-head"><h2>Cuentas de administración (<?= count($admins) ?>)</h2></div>
        <div class="table-wrap">
            <table class="data compacta">
                <caption><span class="sr-only">Cuentas de administración</span></caption>
                <thead>
                    <tr>
                        <th scope="col">Nombre</th>
                        <th scope="col">Correo</th>
                        <th scope="col">Rol</th>
                        <th scope="col">Parkings</th>
                        <th scope="col">Estado</th>
                        <th scope="col">Acciones</th>
                    </tr>
                </thead>
                <tbody>
                <?php foreach ($admins as $a): ?>
                    <tr>
                        <td>
                            <strong><?= e($a['nombre']) ?></strong>
                            <?php if ((int) $a['id_admin'] === $idAdmin): ?>
                                <span class="hint">(tú)</span>
                            <?php endif; ?>
                        </td>
                        <td><?= e($a['email']) ?></td>
                        <td><?= e(Auth::etiquetaRol((string) $a['rol'])) ?></td>
                        <td>
                            <?php if ($a['parkings'] === []): ?>
                                <span class="hint"><?= in_array($a['rol'], Administrator::ROLES_CON_PARKINGS, true) ? 'Ninguno asignado' : 'Todos' ?></span>
                            <?php else: ?>
                                <?= e(implode(', ', array_column($a['parkings'], 'nombre'))) ?>
                            <?php endif; ?>
                        </td>
                        <td>
                            <span class="badge badge-<?= (int) $a['activo'] === 1 ? 'LIBRE' : 'FUERA_SERVICIO' ?>">
                                <?= (int) $a['activo'] === 1 ? 'Activa' : 'Inactiva' ?>
                            </span>
                        </td>
                        <td>
                            <a class="btn btn-ghost btn-small" href="/admin/admins.php?edit=<?= (int) $a['id_admin'] ?>">Editar</a>
                        </td>
                    </tr>
                <?php endforeach; ?>
                </tbody>
            </table>
        </div>
    </section>
</div>

<?php render_footer(); ?>
