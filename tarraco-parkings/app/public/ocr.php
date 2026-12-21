<?php
declare(strict_types=1);

/**
 * Lector de matrículas para la página de la cámara.
 *
 * Recibe POST multipart con el campo `foto` (el recorte JPEG que el navegador
 * saca del vídeo), comprueba que la sesión es de administración con permiso de
 * registrar accesos y que el token CSRF es válido, y reenvía la imagen al
 * servicio OCR de la VM (sprint3-IOT/ocr), que es quien ejecuta Pillow y
 * Tesseract. Los clientes no usan la cámara: su camino es el formulario de
 * access-control.php. Responde JSON:
 *
 *     {"ok": true, "matricula": "4821KJM"}
 *     {"ok": false, "motivo": "sin_lectura", "mensaje": "..."}
 *
 * La imagen no se guarda en ningún sitio: se manda desde el fichero temporal
 * de PHP al servicio y se borra al terminar la petición.
 */

require_once __DIR__ . '/../src/bootstrap.php';

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
    header('Allow: POST');
    json_response(['ok' => false, 'motivo' => 'metodo', 'mensaje' => 'Solo se admite POST.'], 405);
}

// Solo administración. Un cliente (o una petición sin sesión de administración)
// recibe 403: la cámara no es para clientes.
if (Auth::admin() === null) {
    $mensaje = Auth::idCliente() !== null
        ? 'Solo las cuentas de administración pueden usar la cámara.'
        : 'La sesión de administración ha caducado. Vuelve a entrar.';
    json_response(['ok' => false, 'motivo' => 'sin_permiso', 'mensaje' => $mensaje], 403);
}
Auth::checkAdmin();

$puedeLeer = false;
foreach (Parking::allActive() as $p) {
    if (Auth::puedeRegistrarAcceso((int) $p['id_parking'])) {
        $puedeLeer = true;
        break;
    }
}
if (!$puedeLeer) {
    json_response([
        'ok'      => false,
        'motivo'  => 'sin_permiso',
        'mensaje' => 'Tu cuenta no puede registrar accesos en ningún parking.',
    ], 403);
}

if (!csrf_valido()) {
    json_response([
        'ok'      => false,
        'motivo'  => 'csrf',
        'mensaje' => 'La sesión ha caducado. Recarga la página.',
    ], 403);
}

$foto = $_FILES['foto'] ?? null;
if (!is_array($foto) || !isset($foto['tmp_name'])) {
    json_response([
        'ok'      => false,
        'motivo'  => 'sin_foto',
        'mensaje' => 'No se ha recibido ninguna imagen.',
    ], 400);
}

if ((int) ($foto['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
    $mensaje = in_array((int) $foto['error'], [UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE], true)
        ? 'La imagen es demasiado grande.'
        : 'No se ha podido recibir la imagen.';
    json_response(['ok' => false, 'motivo' => 'foto', 'mensaje' => $mensaje], 400);
}

$tamano = (int) ($foto['size'] ?? 0);
if (!is_uploaded_file((string) $foto['tmp_name']) || $tamano <= 0 || $tamano > 2 * 1024 * 1024) {
    json_response([
        'ok'      => false,
        'motivo'  => 'foto',
        'mensaje' => 'La imagen tiene que medir entre 1 byte y 2 MB.',
    ], 413);
}

// Se reconoce por el contenido, no por lo que diga el cliente. Pillow, en el
// servicio, volverá a abrirla; esto solo evita mandar un fichero que no es
// una imagen.
$info = @getimagesize((string) $foto['tmp_name']);
$mimes = [
    IMAGETYPE_JPEG => 'image/jpeg',
    IMAGETYPE_PNG  => 'image/png',
    IMAGETYPE_WEBP => 'image/webp',
    IMAGETYPE_BMP  => 'image/bmp',
];
if ($info === false || !isset($mimes[$info[2]])) {
    json_response([
        'ok'      => false,
        'motivo'  => 'formato',
        'mensaje' => 'La imagen tiene que ser JPEG, PNG, WEBP o BMP.',
    ], 415);
}

$url = trim((string) app_config('ocr.url', ''));
if ($url === '') {
    json_response([
        'ok'      => false,
        'motivo'  => 'no_configurado',
        'mensaje' => 'El lector de matrículas no está configurado en este servidor. Puedes teclear la matrícula en el control de acceso.',
    ], 503);
}
if (!function_exists('curl_init')) {
    error_log('OCR: la extensión curl de PHP no está disponible; no se puede llamar al lector.');
    json_response([
        'ok'      => false,
        'motivo'  => 'sin_curl',
        'mensaje' => 'El servidor no puede llamar al lector de matrículas.',
    ], 503);
}

// Tope de lecturas por sesión: el bucle de la cámara manda una por segundo
// mientras busca (las lecturas sin matrícula también cuentan), así que el tope
// es holgado; lo que corta es un script encadenando Tesseract sin pausa.
$ahora   = time();
$ventana = array_values(array_filter(
    $_SESSION['_ocr_peticiones'] ?? [],
    static fn (int $t): bool => $t > $ahora - 60
));
if (count($ventana) >= 120) {
    json_response([
        'ok'      => false,
        'motivo'  => 'demasiadas',
        'mensaje' => 'Demasiadas lecturas seguidas. Espera unos segundos y vuelve a intentarlo.',
    ], 429);
}
$ventana[] = $ahora;
$_SESSION['_ocr_peticiones'] = $ventana;

// La sesión se suelta antes de llamar al lector, que puede tardar hasta 15 s:
// PHP bloquea el fichero de sesión mientras está abierta, y cualquier otra
// petición del mismo usuario (el registro del acceso, otra pestaña) esperaría.
session_write_close();

$cuerpo = file_get_contents((string) $foto['tmp_name']);
if ($cuerpo === false) {
    json_response(['ok' => false, 'motivo' => 'foto', 'mensaje' => 'No se ha podido leer la imagen.'], 400);
}

$token      = (string) app_config('ocr.token', '');
$cabeceras  = ['Content-Type: ' . $mimes[$info[2]], 'Accept: application/json'];
if ($token !== '') {
    $cabeceras[] = 'X-Tarraco-Token: ' . $token;
}

$ch = curl_init($url);
curl_setopt_array($ch, [
    CURLOPT_POST              => true,
    CURLOPT_POSTFIELDS        => $cuerpo,
    CURLOPT_HTTPHEADER        => $cabeceras,
    CURLOPT_RETURNTRANSFER    => true,
    CURLOPT_CONNECTTIMEOUT_MS => 800,
    CURLOPT_TIMEOUT_MS        => 15000,
    // Servicio interno: sin proxy de salida y sin seguir redirecciones.
    CURLOPT_PROXY             => '',
    CURLOPT_FOLLOWLOCATION    => false,
]);
$respuesta = curl_exec($ch);
$codigo    = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
$fallo     = curl_error($ch);
curl_close($ch);

if ($respuesta === false || $codigo !== 200) {
    error_log(sprintf(
        'OCR: el servicio no ha respondido bien (HTTP %d%s)',
        $codigo,
        $fallo !== '' ? ', ' . $fallo : ''
    ));
    json_response([
        'ok'      => false,
        'motivo'  => 'servicio',
        'mensaje' => 'El lector de matrículas no responde. Puedes teclear la matrícula en el control de acceso.',
    ], 503);
}

$datos = json_decode((string) $respuesta, true);
if (!is_array($datos)) {
    error_log('OCR: respuesta del servicio que no es JSON.');
    json_response([
        'ok'      => false,
        'motivo'  => 'servicio',
        'mensaje' => 'El lector de matrículas ha devuelto algo que no se entiende.',
    ], 502);
}

if (($datos['ok'] ?? false) === true && is_string($datos['matricula'] ?? null)) {
    // Se revalida aquí también: la matrícula que llega al formulario tiene
    // que ser una matrícula española válida, venga de donde venga.
    if (preg_match('/^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$/', $datos['matricula']) === 1) {
        json_response(['ok' => true, 'matricula' => $datos['matricula']]);
    }
    error_log('OCR: el servicio ha devuelto una matrícula con un formato que no vale.');
}

json_response([
    'ok'      => false,
    'motivo'  => 'sin_lectura',
    'mensaje' => 'No se ha podido leer la matrícula. Acerca la matrícula al recuadro, mejora la luz e inténtalo otra vez.',
]);
