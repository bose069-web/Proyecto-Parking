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

<script src="/js/app.js" defer></script>
<?php foreach ($scripts as $script): ?>
    <script src="<?= e($script) ?>" defer></script>
<?php endforeach; ?>
</body>
</html>
