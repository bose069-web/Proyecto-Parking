<?php $esAdmin = $esAdmin ?? false; ?>
</main>

<footer class="site-footer">
    <div class="container footer-inner">
        <p>
            <strong>Tarraco Parkings</strong> · Proyecto de administración de sistemas
            informáticos en red (ASIX2 0379) · Grupo 6
        </p>
        <p class="footer-meta">
            Entorno de demostración. Los pagos y el control de acceso están simulados.
        </p>
    </div>
</footer>

<?php
// ?v=<fecha del fichero>: tras desplegar un JS nuevo, el navegador lo vuelve
// a pedir en lugar de seguir con el de la caché (pasaba con camara.js).
$conVersion = static function (string $ruta): string {
    $fichero = APP_ROOT . '/public' . $ruta;
    return is_file($fichero) ? $ruta . '?v=' . filemtime($fichero) : $ruta;
};
?>
<script src="<?= e($conVersion('/js/app.js')) ?>" defer></script>
<?php foreach ($scripts as $script): ?>
    <script src="<?= e($conVersion($script)) ?>" defer></script>
<?php endforeach; ?>
</body>
</html>
